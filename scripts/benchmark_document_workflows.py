"""Benchmark pypdf signing and PDF-to-Markdown against one source checkout per invocation."""

from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.metadata
import json
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import tracemalloc
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image
from pypdf import PdfReader
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas


def make_pdf(path: Path, pages: int) -> None:
    canvas = Canvas(str(path), pagesize=letter, invariant=1)
    for page in range(pages):
        canvas.setFont("Helvetica", 10)
        for line in range(30):
            canvas.drawString(54, 750 - line * 22, f"Benchmark page {page + 1}, line {line + 1}")
        canvas.showPage()
    canvas.save()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def revision(root: Path):
    git = shutil.which("git")
    if not git or not (root / ".git").exists():
        return None
    result = subprocess.run(  # noqa: S603 - read revision of the selected checkout
        [git, "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=False
    )
    return result.stdout.strip() if result.returncode == 0 else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--output", type=Path, help="Write JSON to a new file")
    args = parser.parse_args()
    if args.output and args.output.exists():
        parser.error("--output must name a new file")
    started = datetime.now(UTC)
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    root = args.project_root.resolve(strict=True)
    sys.path.insert(0, str(root))
    import documents_to_markdown
    import pdf_signature

    for module in (documents_to_markdown, pdf_signature):
        if Path(module.__file__).resolve().parent != root:
            raise RuntimeError(f"Wrong checkout for {module.__name__}")

    pdf_signature.fitz = None
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        signing_input, conversion_input = work / "80-pages.pdf", work / "3-pages.pdf"
        make_pdf(signing_input, 80)
        make_pdf(conversion_input, 3)
        signature = work / "signature.png"
        Image.new("RGBA", (160, 48), (30, 90, 180, 200)).save(signature)
        signer = pdf_signature.PDFSignature(str(signature))
        converter = documents_to_markdown.DocumentToMarkdownConverter()
        signed, markdown = work / "signed.pdf", work / "output.md"
        inputs = (signing_input, conversion_input, signature)
        fixture_hashes = {p.name: sha256(p) for p in inputs}
        expected_lines = [(str(page), str(line)) for page in range(1, 4) for line in range(1, 31)]
        records = []
        for repeat in range(1, args.repeats + 1):
            row = {"repetition": repeat}
            gc.collect()
            try:
                start = time.perf_counter()
                result = signer.add_signature_to_pdf(str(signing_input), str(signed))
                row["sign_seconds"] = time.perf_counter() - start
                if not result["success"]:
                    raise RuntimeError(result["error"])
                with signed.open("rb") as stream:
                    pages = PdfReader(stream).pages
                    row["signed_pages"] = sum(
                        bool(page["/Resources"].get("/XObject")) for page in pages
                    )
                    row["sign_ok"] = len(pages) == row["signed_pages"] == 80
                    row["signed_bytes"] = signed.stat().st_size
            except Exception as exc:
                row.update(sign_ok=False, sign_error=type(exc).__name__)
            try:
                start = time.perf_counter()
                converter.build_markdown(conversion_input, markdown)
                row["convert_seconds"] = time.perf_counter() - start
                row["markdown_sha256"] = sha256(markdown)
                content = markdown.read_text(encoding="utf-8")
                extracted = re.findall(r"Benchmark page (\d+), line (\d+)\b", content)
                row["text_lines_observed"] = len(extracted)
                row["convert_ok"] = extracted == expected_lines
                gc.collect()
                tracemalloc.start()
                try:
                    converter.build_markdown(conversion_input, markdown)
                    row["convert_peak_python_bytes"] = tracemalloc.get_traced_memory()[1]
                finally:
                    tracemalloc.stop()
            except Exception as exc:
                row.update(convert_ok=False, convert_error=type(exc).__name__)
            row["sources_unchanged"] = all(
                p.exists() and sha256(p) == fixture_hashes[p.name] for p in inputs
            )
            records.append(row)
        summary = {}
        for metric, ok in (
            ("sign_seconds", "sign_ok"),
            ("convert_seconds", "convert_ok"),
            ("convert_peak_python_bytes", "convert_ok"),
        ):
            values = [
                r[metric] for r in records if r[ok] and r["sources_unchanged"] and metric in r
            ]
            summary[metric] = statistics.median(values) if values else None
        report = {
            "schema_version": 1,
            "started_utc": started.isoformat(),
            "revision": revision(root),
            "harness_sha256": sha256(Path(__file__)),
            "implementation_sha256": {
                p: sha256(root / p) for p in ("pdf_signature.py", "documents_to_markdown.py")
            },
            "platform": {
                "os": platform.system(),
                "os_release": platform.release(),
                "architecture": platform.machine(),
                "python": platform.python_version(),
            },
            "packages": {
                name: importlib.metadata.version(name)
                for name in ("pypdf", "Pillow", "reportlab", "pdfplumber", "pdfminer.six")
            },
            "fixture_sha256": fixture_hashes,
            "repetitions": args.repeats,
            "sign_backend": "pypdf",
            "records": records,
            "median_successful": summary,
        }
        data = json.dumps(report, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as handle:
                handle.write(data)
        else:
            print(data, end="")
        return (
            0
            if all(r["sign_ok"] and r["convert_ok"] and r["sources_unchanged"] for r in records)
            else 1
        )


if __name__ == "__main__":
    raise SystemExit(main())
