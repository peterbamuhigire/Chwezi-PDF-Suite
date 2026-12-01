#!/usr/bin/env python3
"""
PDF Organizer - Canonical batch organizer with CLI and GUI.

This is the single organizer implementation for the repository:
- batch AI categorization for cost-effective sorting
- optional content analysis for gibberish filenames
- CLI mode for automation
- Tkinter GUI for day-to-day use
"""

from __future__ import annotations

import argparse
import errno
import json
import math
import os
import re
import shutil
import sys
import tempfile
import unicodedata
from collections import defaultdict
from collections.abc import Callable
from contextlib import contextmanager, suppress
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote

from pypdf import PdfReader

from pdf_content_analyzer import PDFContentAnalyzer

LogCallback = Callable[[str], None]
ProgressCallback = Callable[[int, int, str], None]

DEFAULT_CATEGORY = "Uncategorized"
CONSENT_VERSION = 2
DEFAULT_MODELS = {
    "gemini": "gemini-3.8-flash",
    "anthropic": "claude-haiku-5-5",
    "deepseek": "deepseek-flash",
    "local": "deterministic-rules",
}
WINDOWS_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)
_ILLEGAL_NAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_MAX_SEGMENT_LENGTH = 150
_STOP_WORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "of",
        "for",
        "in",
        "on",
        "to",
        "the",
        "with",
        "pdf",
        "book",
        "books",
        "guide",
        "notes",
        "handbook",
        "manual",
        "edition",
    ]
)


def _tokens(value):
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return set(re.findall(r"[^\W_]+(?:\+\+|#)?", text)) - _STOP_WORDS


@lru_cache(maxsize=4)
def _category_index(paths):
    """Map each term to matching folders, weighting rare and leaf terms more heavily."""
    postings = defaultdict(list)
    for path in paths:
        leaf = _tokens(path.rsplit("/", 1)[-1])
        for term in _tokens(path):
            postings[term].append((path, 1 + 1 / math.sqrt(len(leaf)) if term in leaf else 1))
    return {
        term: [
            (path, weight * (1 + math.log((len(paths) + 1) / (len(matches) + 1))))
            for path, weight in matches
        ]
        for term, matches in postings.items()
    }


def _readable_stem(filename):
    stem = unicodedata.normalize("NFC", Path(filename).stem)
    if re.search(r"%[0-9A-Fa-f]{2}", stem):
        with suppress(UnicodeDecodeError):
            stem = unquote(stem, errors="strict")
    cleaned = re.sub(r"[_@|~/]+|[-.]{2,}|[!$^={}\[\]\\]+", " ", stem)
    return " ".join(cleaned.split()).strip(" .-_") or stem


def saved_content_analysis_consent(payload) -> bool:
    """Opt-ins saved before content analysis became opt-in do not count as consent."""
    return (
        isinstance(payload, dict)
        and payload.get("consent_version") == CONSENT_VERSION
        and payload.get("use_content_analysis") is True
    )


def sanitize_path_segment(value) -> str | None:
    """Return one safe folder or file name, or None when nothing usable remains."""
    if value is None:
        return None
    cleaned = unicodedata.normalize("NFKC", str(value))
    cleaned = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]", "", cleaned)
    cleaned = _ILLEGAL_NAME_CHARS.sub("_", cleaned).strip().rstrip(". ")
    if not cleaned or set(cleaned) <= {".", "_"}:
        return None
    if cleaned.split(".")[0].upper() in WINDOWS_RESERVED_NAMES:
        cleaned = f"_{cleaned}"
    # Leave room for the extension, collision suffix and upload prefix on byte-limited systems.
    return (
        cleaned[:_MAX_SEGMENT_LENGTH].encode("utf-8")[:205].decode("utf-8", "ignore").rstrip(". ")
    )


def safe_category_path(category) -> Path:
    """Turn an untrusted category such as 'A/B/C' into a relative path with no traversal."""
    parts = re.split(r"[\\/]+", str(category or ""))
    segments = [segment for segment in map(sanitize_path_segment, parts) if segment]
    return Path(*segments) if segments else Path(DEFAULT_CATEGORY)


def safe_pdf_filename(name, fallback: str) -> str:
    """Turn an untrusted filename suggestion into a plain '<name>.pdf'."""
    text = "" if name is None else str(name).strip()
    if text.lower().endswith(".pdf"):
        text = text[:-4]
    stem = sanitize_path_segment(text) or sanitize_path_segment(Path(fallback).stem) or "document"
    return f"{stem}.pdf"


def normalise_categorizations(items, pdf_count: int) -> list[dict]:
    """Keep only well-formed AI categorisation items, coercing field types."""
    normalised = []
    seen = set()
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        number = item.get("number")
        if isinstance(number, bool) or (isinstance(number, float) and not number.is_integer()):
            continue
        try:
            number = int(number)
        except (TypeError, ValueError):
            continue
        if not 1 <= number <= pdf_count or number in seen:
            continue
        seen.add(number)
        category = item.get("category")
        rename = item.get("rename")
        normalised.append(
            {
                "number": number,
                "category": (
                    category if isinstance(category, str) and category.strip() else DEFAULT_CATEGORY
                ),
                "confidence": (
                    item.get("confidence")
                    if item.get("confidence") in {"high", "medium", "low"}
                    else "low"
                ),
                "rename": None if rename is None else str(rename),
            }
        )
    return normalised


class BatchPDFOrganizer:
    """Cost-effective organizer that categorizes PDFs in large batches."""

    DEFAULT_CHUNK_SIZE = 150

    def __init__(
        self,
        downloads_folder,
        ebooks_folder,
        api_key=None,
        dry_run=False,
        category_template=None,
        provider="gemini",
        model_name=None,
        use_content_analysis=False,
        require_api_key=True,
        logger: LogCallback | None = None,
        progress_callback: ProgressCallback | None = None,
        chunk_size=DEFAULT_CHUNK_SIZE,
    ):
        if not downloads_folder:
            raise ValueError("downloads_folder is required")
        if not ebooks_folder:
            raise ValueError("ebooks_folder is required")

        self.downloads_folder = Path(downloads_folder)
        self.ebooks_folder = Path(ebooks_folder)
        downloads_resolved = self.downloads_folder.resolve()
        ebooks_resolved = self.ebooks_folder.resolve()
        if downloads_resolved == ebooks_resolved:
            raise ValueError("downloads_folder and ebooks_folder must be different")
        self.dry_run = dry_run
        self.api_key = (api_key or "").strip()
        self.provider = (provider or "gemini").strip().lower()
        self.use_content_analysis = use_content_analysis
        self.require_api_key = require_api_key
        self.logger = logger
        self.progress_callback = progress_callback
        self.chunk_size = max(1, int(chunk_size or self.DEFAULT_CHUNK_SIZE))

        default_template = Path(__file__).resolve().parent / "category_template.json"
        self.category_template_path = (
            Path(category_template) if category_template else default_template
        )
        self.content_analyzer = PDFContentAnalyzer() if use_content_analysis else None

        if self.provider not in DEFAULT_MODELS:
            raise ValueError(f"Unsupported provider: {provider}")
        self.model_name = model_name or DEFAULT_MODELS[self.provider]

        if self.provider != "local" and self.require_api_key and not self.api_key:
            raise ValueError("API key required for the selected provider")

        self.client = None
        if self.api_key and self.provider != "local":
            if self.provider == "gemini":
                from google import genai

                self.client = genai.Client(api_key=self.api_key)
            elif self.provider == "anthropic":
                from anthropic import Anthropic

                self.client = Anthropic(api_key=self.api_key)
            else:
                from openai import OpenAI

                self.client = OpenAI(
                    api_key=self.api_key,
                    base_url="https://api.deepseek.com",
                )

        self.log_file = self.ebooks_folder / "organization_log.json"
        self.summary = {}
        self.load_log()

    def _emit(self, message):
        if self.logger:
            self.logger(message)
        else:
            print(message)

    def _progress(self, current, total, message):
        if self.progress_callback:
            self.progress_callback(current, total, message)

    def cleanup(self):
        if hasattr(self, "client"):
            self.client = None
        if hasattr(self, "api_key"):
            self.api_key = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
        return False

    def __del__(self):
        self.cleanup()

    def _read_log(self, preserve_corrupt=True):
        empty = {"organized_files": [], "category_map": {}, "last_run": None}
        try:
            with self.log_file.open(encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict) or not isinstance(
                loaded.get("organized_files", []), list
            ):
                raise ValueError("expected a log with a list of organized files")
        except FileNotFoundError:
            return empty
        except (UnicodeError, ValueError) as exc:
            if preserve_corrupt:
                stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                backup = self.log_file.with_name(f"{self.log_file.stem}.corrupt-{stamp}.json")
                os.replace(self.log_file, backup)
                self._emit(f"Unreadable log preserved as {backup.name}: {exc}")
            return empty
        return {**empty, **loaded}

    def load_log(self):
        self.log = self._read_log(preserve_corrupt=not self.dry_run)
        self._saved_entries = len(self.log["organized_files"])

    @contextmanager
    def _log_lock(self):
        # The stable sibling stays in place across atomic replacements of the JSON log.
        # Closing its descriptor releases the OS lock even if a process exits.
        with self.log_file.with_suffix(".lock").open("a+b") as handle:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl

                fcntl.flock(handle, fcntl.LOCK_EX)
            yield

    def save_log(self):
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        with self._log_lock():
            current = self._read_log()
            current["organized_files"].extend(self.log["organized_files"][self._saved_entries :])
            current["last_run"] = datetime.now().isoformat()
            handle = tempfile.NamedTemporaryFile(  # noqa: SIM115 - close before replacement
                "w", encoding="utf-8", dir=self.log_file.parent, suffix=".tmp", delete=False
            )
            try:
                with handle:
                    json.dump(current, handle, indent=2, ensure_ascii=False)
                os.replace(handle.name, self.log_file)
            finally:
                Path(handle.name).unlink(missing_ok=True)
            self.log = current
            self._saved_entries = len(current["organized_files"])

    def analyze_existing_structure(self):
        self._emit("Analyzing existing ebooks folder structure...")
        categories = {}

        for root, _dirs, files in os.walk(self.ebooks_folder):
            rel_path = Path(root).relative_to(self.ebooks_folder)
            if rel_path == Path("."):
                continue

            pdf_count = len([name for name in files if name.lower().endswith(".pdf")])
            category_path = "/".join(rel_path.parts)
            categories[category_path] = {
                "count": pdf_count,
                "depth": len(rel_path.parts),
            }

        if categories:
            self._emit(f"Found {len(categories)} existing categories")
        else:
            self._emit("No existing categories found")

        return categories

    def load_category_template(self):
        template_path = self.category_template_path
        if not template_path or not Path(template_path).exists():
            return None

        try:
            with open(template_path, encoding="utf-8") as handle:
                data = json.load(handle)
        except Exception as exc:
            self._emit(f"Warning: failed to load category template {template_path}: {exc}")
            return None

        categories = {}
        for entry in data.get("categories", []):
            raw_path = entry.get("path")
            if not raw_path:
                continue
            path_str = str(raw_path).replace("\\", "/").strip("/")
            categories[path_str] = {
                "count": entry.get("count", 0),
                "depth": entry.get("depth") or len(path_str.split("/")),
            }

        self._emit(f"Using category template: {template_path} ({len(categories)} categories)")
        return categories

    def load_or_analyze_categories(self):
        template_categories = self.load_category_template()
        if template_categories:
            existing = self.analyze_existing_structure()
            for path, info in existing.items():
                if path in template_categories:
                    template_categories[path]["count"] = info.get(
                        "count",
                        template_categories[path].get("count", 0),
                    )
                else:
                    template_categories[path] = info
            return template_categories
        return self.analyze_existing_structure()

    def get_pdf_info(self, pdf_path, filename=None):
        pdf_path = Path(pdf_path)
        name = filename or pdf_path.name
        stat = pdf_path.stat()
        analyzer = self.content_analyzer or PDFContentAnalyzer()
        unclear, _checks = analyzer.is_gibberish_filename(name)
        if self.use_content_analysis and unclear:
            data = analyzer.extract_text_content(pdf_path)
            metadata, preview = data["metadata"], data["text_content"][:1000]
        else:
            # Stream just the cross-reference table and metadata. Supplying a Path to
            # pypdf can copy the entire input into memory, even for metadata-only use.
            try:
                with pdf_path.open("rb") as handle:
                    meta = PdfReader(handle).metadata
                    metadata = {"title": meta.title, "author": meta.author} if meta else {}
            except Exception:
                metadata = {}
            preview = ""
        return {
            "path": str(pdf_path),
            "filename": name,
            "stem": Path(name).stem,
            "title": metadata.get("title") or Path(name).stem,
            "author": metadata.get("author") or "",
            "is_gibberish": unclear,
            "text_content": preview,
            "has_content": bool(preview),
            "suggested_title": analyzer.suggested_title(name, metadata, preview)
            if unclear
            else None,
            "source_size": stat.st_size,
            "source_mtime_ns": stat.st_mtime_ns,
        }

    def make_sort_result(self, pdf_info, categorization):
        """Use title evidence for opaque names and keep meaningful identifiers in readable ones."""
        name = pdf_info["filename"]
        title = pdf_info.get("suggested_title") or categorization.get("rename")
        stem = _readable_stem(name)
        if title and pdf_info.get("is_gibberish"):
            stem = _readable_stem(safe_pdf_filename(title, name))
        return {
            "source": pdf_info["path"],
            "filename": name,
            "category": safe_category_path(categorization.get("category")).as_posix(),
            "confidence": categorization.get("confidence", "low"),
            "rename_to": stem if stem != Path(name).stem else None,
            "source_size": pdf_info.get("source_size"),
            "source_mtime_ns": pdf_info.get("source_mtime_ns"),
        }

    def build_category_text(self, categories):
        if not categories:
            return "No existing categories. Create new structure."

        lines = ["EXISTING CATEGORIES:"]
        by_depth = defaultdict(list)
        for cat, info in categories.items():
            by_depth[info["depth"]].append((cat, info["count"]))

        for depth in sorted(by_depth.keys()):
            lines.append(f"\nLevel {depth}:")
            for cat, count in sorted(by_depth[depth]):
                lines.append(f"  - {cat} ({count} PDFs)")

        return "\n".join(lines)

    def batch_categorize_all(self, pdf_list, categories):
        if self.provider == "local":
            return self.simple_fallback_categorization(pdf_list, categories)
        if not self.client:
            raise RuntimeError(
                "AI client not initialized. Provide an API key before organizing PDFs."
            )

        category_text = self.build_category_text(categories)
        pdf_descriptions = []
        for index, pdf_info in enumerate(pdf_list, 1):
            desc = f"{index}. {pdf_info['filename'][:100]}"
            if pdf_info["title"] and pdf_info["title"] != pdf_info["stem"]:
                desc += f" | Title: {str(pdf_info['title'])[:100]}"
            if pdf_info.get("is_gibberish") and pdf_info.get("has_content"):
                preview = pdf_info["text_content"][:200].replace("\n", " ")
                desc += f" | Content: {preview}..."
            pdf_descriptions.append(desc)

        prompt = f"""You are organizing {len(pdf_list)} PDFs. Categorize each one and suggest better filenames for gibberish names.

EXISTING CATEGORIES:
{category_text}

PDFs TO CATEGORIZE:
{chr(10).join(pdf_descriptions)}

IMPORTANT: Return ONLY valid JSON. No explanations, no markdown, just pure JSON.

For each PDF, provide:
- number: PDF number (1-{len(pdf_list)})
- category: matching existing category structure
- confidence: "high" or "medium" or "low"
- rename: suggested filename without .pdf extension if the current name is gibberish or unclear, otherwise null

Return a JSON array like this:
[
  {{"number": 1, "category": "Computer & ICT/Programming/Python", "confidence": "high", "rename": "Python Machine Learning Guide"}},
  {{"number": 2, "category": "Business/Finance", "confidence": "medium", "rename": null}}
]

Return ONLY the JSON array."""  # noqa: E501 - prompt text kept verbatim

        self._emit(f"Sending batch request to {self.provider.title()} for {len(pdf_list)} PDFs...")

        if self.provider == "gemini":
            message = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config={"temperature": 0.2, "max_output_tokens": 8000},
            )
            response_text = (message.text or "").strip()
        elif self.provider == "anthropic":
            # Current Claude models reject sampling parameters, and thinking shares max_tokens.
            # Low effort suits this high-volume classification route.
            response = self.client.messages.create(
                model=self.model_name,
                max_tokens=16000,
                output_config={"effort": "low"},
                messages=[{"role": "user", "content": prompt}],
            )
            if response.stop_reason in {"refusal", "max_tokens"}:
                self._emit(f"Claude stopped early ({response.stop_reason}).")
            response_text = "".join(
                block.text for block in (response.content or []) if hasattr(block, "text")
            ).strip()
        else:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=8000,
            )
            if response.choices[0].finish_reason == "length":
                if len(pdf_list) > 1:
                    midpoint = len(pdf_list) // 2
                    self._emit("AI response truncated; retrying as smaller batches.")
                    first = self.batch_categorize_all(pdf_list[:midpoint], categories)
                    second = self.batch_categorize_all(pdf_list[midpoint:], categories)
                    for item in second:
                        item["number"] += midpoint
                    return first + second
                raise RuntimeError("AI classification exceeded the response limit; no files moved.")
            response_text = (response.choices[0].message.content or "").strip()

        if "```json" in response_text:
            response_text = response_text.split("```json", 1)[1].split("```", 1)[0].strip()
        elif "```" in response_text:
            response_text = response_text.split("```", 1)[1].split("```", 1)[0].strip()

        start_idx = response_text.find("[")
        end_idx = response_text.rfind("]")
        if start_idx != -1 and end_idx != -1:
            response_text = response_text[start_idx : end_idx + 1]

        try:
            categorizations = json.loads(response_text)
        except json.JSONDecodeError:
            response_text = response_text.replace(",]", "]").replace(",}", "}").replace("'", '"')
            try:
                categorizations = json.loads(response_text)
            except json.JSONDecodeError as exc:
                self._emit(f"Could not parse AI response as JSON: {exc}")
                raise RuntimeError(
                    "AI classification returned invalid JSON; no files moved. Try a smaller batch."
                ) from exc

        if not isinstance(categorizations, list):
            self._emit(f"Expected a JSON list, got {type(categorizations).__name__}.")
            raise RuntimeError("AI classification returned no usable results; no files moved.")

        categorizations = [
            item
            for item in categorizations
            if isinstance(item, dict)
            and isinstance(item.get("category"), str)
            and item["category"].strip()
        ]
        valid = normalise_categorizations(categorizations, len(pdf_list))
        if len(valid) != len(pdf_list):
            raise RuntimeError(
                f"AI classification returned {len(valid)} of {len(pdf_list)} results; "
                "no files moved. Retry with a smaller batch."
            )
        if not valid:
            self._emit("AI response contained no usable categorizations.")
            raise RuntimeError("AI classification returned no usable results; no files moved.")
        if len(valid) < len(categorizations):
            self._emit(f"Ignored {len(categorizations) - len(valid)} malformed AI item(s)")
        self._emit(f"Received categorizations for {len(valid)} PDFs")
        return valid

    def simple_fallback_categorization(self, pdf_list, categories=None):
        """Classify by whole-token category matches, constrained to the template."""
        postings = _category_index(tuple(sorted(categories or {})))
        results = []
        for index, pdf_info in enumerate(pdf_list, 1):
            title_terms = _tokens(pdf_info.get("title")) | _tokens(Path(pdf_info["filename"]).stem)
            terms = title_terms | _tokens(pdf_info.get("text_content"))
            scores = defaultdict(float)
            for term in sorted(terms):
                for path, weight in postings.get(term, ()):
                    scores[path] += weight * (3 if term in title_terms else 1)
            category = DEFAULT_CATEGORY
            if scores:
                best = max(scores.values())
                leaders = [path for path, score in scores.items() if math.isclose(score, best)]
                if len(leaders) == 1:
                    category = leaders[0]
                elif len({path.rsplit("/", 1)[-1].casefold() for path in leaders}) == 1:
                    # Duplicate shelves for the same subject. Prefer the more populated shelf.
                    category = min(
                        leaders,
                        key=lambda p: (-categories[p].get("count", 0), p.count("/"), len(p), p),
                    )
                else:
                    # If the same evidence fits multiple branches, retain only shared ancestry.
                    parts = zip(*(path.split("/") for path in leaders), strict=False)
                    prefix = []
                    for level in parts:
                        if len(set(level)) != 1:
                            break
                        prefix.append(level[0])
                    category = "/".join(prefix) or DEFAULT_CATEGORY
            results.append(
                {
                    "number": index,
                    "category": category,
                    "confidence": "low",
                    "rename": (
                        pdf_info.get("suggested_title") if pdf_info.get("is_gibberish") else None
                    ),
                }
            )

        self._emit(f"Categorized {len(results)} PDFs using keyword fallback")
        return results

    def find_pdfs(self):
        pdf_files = []
        library_root = self.ebooks_folder.resolve()
        for root, _dirs, files in os.walk(self.downloads_folder):
            root_path = Path(root)
            resolved_root = root_path.resolve()
            if resolved_root == library_root:
                _dirs[:] = []
                continue
            for file_name in files:
                if file_name.lower().endswith(".pdf"):
                    pdf_files.append(Path(root) / file_name)
        return sorted(pdf_files)

    def move_pdf(self, result):
        """Move one PDF into the library; category and rename are untrusted AI output."""
        source = Path(result["source"])
        if not source.is_file():
            raise FileNotFoundError(f"Source PDF is no longer available: {source}")
        expected_size = result.get("source_size")
        expected_mtime = result.get("source_mtime_ns")
        stat = source.stat()
        if expected_size is not None and stat.st_size != expected_size:
            raise RuntimeError(f"Source changed since review: {source.name}")
        if expected_mtime is not None and stat.st_mtime_ns != expected_mtime:
            raise RuntimeError(f"Source changed since review: {source.name}")
        library = self.ebooks_folder.resolve()
        category_path = library / safe_category_path(result.get("category"))
        filename = safe_pdf_filename(
            result.get("rename_to") or result["filename"], result["filename"]
        )

        destination = category_path / filename
        if not destination.resolve().is_relative_to(library):
            raise ValueError(f"Refusing to move outside the library: {destination}")
        category_path.mkdir(parents=True, exist_ok=True)
        # Reserve a name using the filesystem so independent desktop and watch processes
        # cannot both select the same free destination.
        counter = 0
        while True:
            try:
                with destination.open("xb"):
                    pass
                break
            except FileExistsError:
                counter += 1
                destination = category_path / f"{Path(filename).stem}_{counter}.pdf"
        try:
            try:
                os.replace(source, destination)
            except OSError as exc:
                if exc.errno != errno.EXDEV:
                    raise
                shutil.copy2(source, destination)
                source.unlink()
        except OSError:
            destination.unlink(missing_ok=True)
            raise
        self._emit(f"Moved: {source.name} -> {destination}")
        return destination

    def resolve_preview_names(self, results):
        """Allocate stable preview names for existing files and duplicates in this batch."""
        planned = set()
        next_suffix = {}
        for row in results:
            name = safe_pdf_filename(row.get("rename_to") or row["filename"], row["filename"])
            desired = self.ebooks_folder / safe_category_path(row["category"]) / name
            candidate = desired
            count = next_suffix.get(desired, 0)
            while candidate in planned or os.path.lexists(candidate):
                count += 1
                candidate = desired.with_name(f"{desired.stem}_{count}.pdf")
            next_suffix[desired] = count
            planned.add(candidate)
            if candidate.name != row["filename"]:
                row["rename_to"] = candidate.name

    def apply_results(self, results):
        """Apply previously reviewed results without re-running classification."""
        moved = 0
        failed = []
        for index, result in enumerate(results, 1):
            self._progress(index, len(results), f"Moving {Path(result['source']).name}")
            try:
                destination = self.move_pdf(result)
            except Exception as exc:
                failed.append({**result, "error": str(exc)})
                self._emit(f"Failed to move {Path(result['source']).name}: {exc}")
                continue
            self.log["organized_files"].append({**result, "destination": str(destination)})
            moved += 1
        if moved:
            self.save_log()
        self.summary = {
            "total_files": len(results),
            "processed": len(results),
            "moved": moved,
            "failed": failed,
            "dry_run": False,
        }
        return {"moved": moved, "failed": failed}

    def organize_pdfs(self):
        self._emit(f"Scanning {self.downloads_folder} for PDFs...")
        pdf_files = self.find_pdfs()
        total_files = len(pdf_files)
        if not pdf_files:
            self.summary = {"total_files": 0, "processed": 0, "moved": 0, "dry_run": self.dry_run}
            self._emit("No PDFs found")
            return []

        self._emit(f"Found {total_files} PDFs")
        categories = self.load_or_analyze_categories()

        pdf_list = []
        self._emit("Reading PDF metadata and optional content previews...")
        for index, pdf_path in enumerate(pdf_files, 1):
            self._progress(index, total_files, f"Reading {pdf_path.name}")
            pdf_list.append(self.get_pdf_info(pdf_path))
        self._emit(f"Prepared metadata for {len(pdf_list)} PDFs")

        all_categorizations = []
        chunk_total = (len(pdf_list) + self.chunk_size - 1) // self.chunk_size

        for start in range(0, len(pdf_list), self.chunk_size):
            chunk = pdf_list[start : start + self.chunk_size]
            chunk_index = (start // self.chunk_size) + 1
            self._emit(f"Processing chunk {chunk_index}/{chunk_total} ({len(chunk)} PDFs)...")
            categorizations = self.batch_categorize_all(chunk, categories)
            for item in categorizations:
                item["number"] += start
            all_categorizations.extend(categorizations)

        if not all_categorizations:
            self.summary = {
                "total_files": total_files,
                "processed": 0,
                "moved": 0,
                "dry_run": self.dry_run,
            }
            self._emit("Categorization failed")
            return []

        categorization_map = {item["number"]: item for item in all_categorizations}
        results = []
        for index, pdf_info in enumerate(pdf_list, 1):
            cat_result = categorization_map.get(
                index,
                {"category": "Uncategorized", "confidence": "low", "rename": None},
            )
            results.append(self.make_sort_result(pdf_info, cat_result))

        self.resolve_preview_names(results)
        category_counts = defaultdict(int)
        for result in results:
            category_counts[result["category"]] += 1

        self._emit("=" * 70)
        self._emit("CATEGORIZATION SUMMARY")
        self._emit("=" * 70)
        for category, count in sorted(category_counts.items()):
            self._emit(f"{category}: {count} file(s)")

        if self.dry_run:
            for result in results:
                name = safe_pdf_filename(
                    result["rename_to"] or result["filename"], result["filename"]
                )
                self._emit(f"{result['source']} -> {result['category']}/{name}")
            self._emit("Preview complete. No files were moved.")
            self.summary = {
                "total_files": total_files,
                "processed": len(results),
                "moved": 0,
                "failed": [],
                "dry_run": True,
            }
        else:
            self.apply_results(results)
            self._emit(f"Organized {self.summary['moved']} PDFs")
        self.summary["categories"] = dict(category_counts)
        return results


def launch_gui():
    import tkinter as tk

    from organizer_gui import OrganizerApp

    root = tk.Tk()
    OrganizerApp(root, BatchPDFOrganizer)
    root.mainloop()


def run_cli(args):
    with BatchPDFOrganizer(
        downloads_folder=args.downloads,
        ebooks_folder=args.ebooks,
        api_key=args.api_key,
        provider=args.provider,
        dry_run=args.dry_run,
        category_template=args.category_template,
        use_content_analysis=args.content_analysis,
    ) as organizer:
        results = organizer.organize_pdfs()
        if organizer.summary.get("failed"):
            return 1
        return 0 if results or organizer.summary.get("total_files", 0) == 0 else 1


def build_arg_parser():
    parser = argparse.ArgumentParser(description="Batch PDF organizer with CLI and GUI.")
    parser.add_argument("--gui", action="store_true", help="Launch the organizer GUI")
    parser.add_argument(
        "--downloads", default=str(Path.home() / "Downloads"), help="Downloads folder to scan"
    )
    parser.add_argument("--ebooks", help="Ebooks folder destination")
    parser.add_argument(
        "--provider", choices=["gemini", "anthropic", "deepseek", "local"], default="deepseek"
    )
    parser.add_argument("--api-key", help="API key for the selected provider")
    parser.add_argument("--dry-run", action="store_true", help="Preview only; do not move files")
    parser.add_argument("--category-template", help="Optional category template JSON file")
    parser.add_argument(
        "--content-analysis",
        action="store_true",
        help="Send text previews of unclear files to the AI provider (off by default)",
    )
    parser.add_argument("--no-content-analysis", action="store_true", help=argparse.SUPPRESS)
    return parser


def main(argv=None):
    parser = build_arg_parser()
    argv = sys.argv[1:] if argv is None else argv

    if not argv or "--gui" in argv:
        launch_gui()
        return 0

    args = parser.parse_args(argv)
    if not args.ebooks:
        parser.error("--ebooks is required in CLI mode")
    if args.provider != "local" and not args.api_key:
        parser.error("--api-key is required in CLI mode")
    return run_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
