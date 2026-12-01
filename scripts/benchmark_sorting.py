"""Compare organizer previews and moves using synthetic PDFs and a fixed classifier."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from reportlab.pdfgen.canvas import Canvas


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create_inputs(folder: Path, cases: list[dict]) -> dict[str, str]:
    folder.mkdir()
    inputs = {}
    for i, case in enumerate(cases, 1):
        path = folder / case["name"]
        canvas = Canvas(str(path), invariant=1)
        canvas.setTitle(case["title"])
        canvas.drawString(72, 720, f"Synthetic sorting document {i}")
        canvas.save()
        inputs[case["name"]] = sha256(path)
    return inputs


def evaluate(filename, category, original, case):
    return {
        "source": original,
        "destination_name": filename,
        "category": category,
        "name_matches": filename in case["filenames"],
        "category_matches": category in case["category"],
        "renamed": filename != original,
    }


def score(rows):
    changed = [r for r in rows if r["renamed"]]
    return {
        "files": len(rows),
        "exact_name_matches": sum(r["name_matches"] for r in rows),
        "exact_category_matches": sum(r["category_matches"] for r in rows),
        "renamed": len(changed),
        "incorrect_changes": sum(not r["name_matches"] for r in changed),
    }


def review_rows(module, plan, cases):
    return [
        evaluate(
            module.safe_pdf_filename(row.get("rename_to"), row["filename"])
            if row.get("rename_to")
            else row["filename"],
            row["category"],
            row["filename"],
            cases[row["filename"]],
        )
        for row in plan
    ]


def measure(module, fixture, root, repeats):
    cases = {c["name"]: c for c in fixture["cases"]}
    template = root / "template.json"
    template.write_text(
        json.dumps(
            {
                "categories": [
                    {"path": c, "depth": len(c.split("/")), "count": 0}
                    for c in fixture["categories"]
                ]
            }
        ),
        encoding="utf-8",
    )
    runs = []
    issues = []
    for repeat in range(1, repeats + 1):
        source = root / f"in-{repeat}"
        library = root / f"lib-{repeat}"
        before = create_inputs(source, fixture["cases"])
        options = {
            "downloads_folder": source,
            "ebooks_folder": library,
            "provider": "deepseek",
            "require_api_key": False,
            "category_template": template,
            "use_content_analysis": False,
            "logger": lambda _message: None,
        }
        calls = []

        def classify(items, _categories, calls=calls):
            calls.append(len(items))
            return [
                {"number": i, "confidence": "high", **cases[item["filename"]]["provider"]}
                for i, item in enumerate(items, 1)
            ]

        with module.BatchPDFOrganizer(**options, dry_run=True) as planner:
            planner.batch_categorize_all = classify
            start = time.perf_counter()
            plan = planner.organize_pdfs()
            planning = time.perf_counter() - start
        plan_calls = len(calls)
        preview = review_rows(module, plan, cases)
        preview_intact = {p.name: sha256(p) for p in source.glob("*.pdf")} == before
        with module.BatchPDFOrganizer(**options, dry_run=False) as mover:
            mover.batch_categorize_all = classify
            start = time.perf_counter()
            reviewed = hasattr(mover, "apply_results")
            if reviewed:
                mover.apply_results(plan)
            else:
                mover.organize_pdfs()
            moving = time.perf_counter() - start
            failures = len(mover.summary.get("failed", []))
        # Pair outputs to original documents by their actual bytes, independent of the proposal.
        actual = []
        hash_to_source = {digest: name for name, digest in before.items()}
        fingerprints = []
        for dest in sorted(library.rglob("*.pdf")):
            digest = sha256(dest)
            fingerprints.append(digest)
            original = hash_to_source.get(digest)
            if original is not None:
                category = dest.parent.relative_to(library).as_posix()
                actual.append(evaluate(dest.name, category, original, cases[original]))
        calls_apply = len(calls) - plan_calls
        checks = {
            "every_file_previewed": sorted(r["source"] for r in preview) == sorted(cases),
            "preview_preserved_inputs": preview_intact,
            "all_hashes_preserved_once": sorted(fingerprints) == sorted(before.values()),
            "all_sources_moved": not any(source.glob("*.pdf")),
            "no_failed_moves": failures == 0,
            "expected_classifier_calls": plan_calls == 1 and calls_apply == (0 if reviewed else 1),
        }
        issues.extend(f"repeat {repeat}: {key}" for key, ok in checks.items() if not ok)
        runs.append(
            {
                "repetition": repeat,
                "preview_seconds": planning,
                "apply_seconds": moving,
                "apply_mode": "reviewed_plan" if reviewed else "reclassify_and_move",
                "classifier_batches": {"preview": plan_calls, "apply": calls_apply},
                "preview": preview,
                "destinations": actual,
                "preview_scores": score(preview),
                "destination_scores": score(actual),
                "failed_moves": failures,
                "integrity": checks,
            }
        )
    local = {"supported": "local" in module.DEFAULT_MODELS}
    if local["supported"]:
        source = root / "local-input"
        create_inputs(source, fixture["cases"])
        with module.BatchPDFOrganizer(
            source,
            root / "local-library",
            provider="local",
            dry_run=True,
            category_template=template,
            logger=lambda _message: None,
        ) as organizer:
            start = time.perf_counter()
            plan = organizer.organize_pdfs()
            elapsed = time.perf_counter() - start
        rows = review_rows(module, plan, cases)
        local.update(preview_seconds=elapsed, preview=rows, preview_scores=score(rows))
        if sorted(r["source"] for r in rows) != sorted(cases):
            issues.append("local preview missing inputs")
    return {"input_sha256": before, "runs": runs, "local": local, "integrity_failures": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", required=True, type=Path)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.repeats < 1 or args.output.exists():
        parser.error("Choose a positive repeat count and a new output file")
    root = args.project_root.resolve(strict=True)
    script = Path(__file__).resolve()
    fixture_path = script.parents[1] / "docs/research/sorting-fixtures.json"
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    sys.path.insert(0, str(root))
    import organize_batch

    if Path(organize_batch.__file__).resolve().parent != root:
        raise RuntimeError("Organizer did not load from the requested checkout")
    started = datetime.now(UTC)
    with tempfile.TemporaryDirectory() as tmp:
        results = measure(organize_batch, fixture, Path(tmp), args.repeats)
    git = shutil.which("git")
    revision = None
    if git and (root / ".git").exists():
        revision = subprocess.check_output(  # noqa: S603 - read revision of selected checkout
            [git, "-C", str(root), "rev-parse", "HEAD"], text=True
        ).strip()
    payload = dict(
        schema_version=1,
        started_utc=started.isoformat(),
        revision=revision,
        harness_sha256=sha256(script),
        fixture_sha256=sha256(fixture_path),
        implementation_sha256={
            f: sha256(root / f) for f in ("organize_batch.py", "pdf_content_analyzer.py")
        },
        python=platform.python_version(),
        os=platform.system(),
        packages={p: importlib.metadata.version(p) for p in ("pypdf", "reportlab")},
        repetitions=args.repeats,
        **results,
    )
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(payload, out, indent=2, ensure_ascii=False)
        out.write("\n")
    return 1 if results["integrity_failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
