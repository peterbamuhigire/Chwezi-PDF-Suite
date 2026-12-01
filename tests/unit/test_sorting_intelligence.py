"""Focused contracts for deterministic sorting and reviewed application."""

from pathlib import Path

import pytest
from pypdf import PdfWriter

from organize_batch import BatchPDFOrganizer
from pdf_content_analyzer import PDFContentAnalyzer


def test_gibberish_metadata_produces_unicode_safe_title():
    analyzer = PDFContentAnalyzer()
    assert (
        analyzer.suggested_title("123456789.pdf", {"title": "  Kampala — Café Guide  "})
        == "Kampala — Café Guide"
    )


def test_descriptive_name_is_never_replaced():
    analyzer = PDFContentAnalyzer()
    assert analyzer.suggested_title("Python Cookbook 2024.pdf", {"title": "Other"}) is None


def test_local_provider_and_reviewed_apply_preserve_source_on_change(tmp_path: Path):
    downloads, library = tmp_path / "downloads", tmp_path / "library"
    downloads.mkdir()
    source = downloads / "123456789.pdf"
    source.write_bytes(b"original")
    organizer = BatchPDFOrganizer(downloads, library, provider="local")
    info = organizer.get_pdf_info(source)
    result = organizer.make_sort_result(
        {**info, "suggested_title": "Kampala Guide", "is_gibberish": True},
        {"category": "Books", "confidence": "low", "rename": None},
    )
    source.write_bytes(b"changed")
    outcome = organizer.apply_results([result])
    assert outcome["moved"] == 0
    assert outcome["failed"]
    assert source.exists()


def test_apply_results_uses_collision_suffix_without_overwrite(tmp_path: Path):
    downloads, library = tmp_path / "downloads", tmp_path / "library"
    downloads.mkdir()
    source = downloads / "book.pdf"
    source.write_bytes(b"new")
    existing = library / "Books" / "book.pdf"
    existing.parent.mkdir(parents=True)
    existing.write_bytes(b"old")
    organizer = BatchPDFOrganizer(downloads, library, provider="local")
    result = {"source": str(source), "filename": source.name, "category": "Books"}
    outcome = organizer.apply_results([result])
    assert outcome["moved"] == 1
    assert existing.read_bytes() == b"old"
    assert (existing.parent / "book_1.pdf").read_bytes() == b"new"


def test_local_classifier_uses_whole_tokens_and_template_paths(tmp_path: Path):
    organizer = BatchPDFOrganizer(tmp_path / "d", tmp_path / "l", provider="local")
    categories = {
        "Computer & ICT/Programming/Java": {},
        "Computer & ICT/Programming/JavaScript": {},
        "Business/Accounting/Tax Returns": {},
    }
    items = [
        {"filename": "javascript_syntax.pdf", "title": "JavaScript syntax"},
        {"filename": "tax_return___2024@@.pdf", "title": "tax return"},
    ]
    classified = organizer.simple_fallback_categorization(items, categories)
    assert classified[0]["category"].endswith("JavaScript")
    assert classified[1]["category"].endswith("Tax Returns")
    result = organizer.make_sort_result(
        {"path": "x", "filename": items[1]["filename"], "is_gibberish": False},
        classified[1],
    )
    assert result["rename_to"] == "tax return 2024"


@pytest.mark.parametrize(
    ("source_name", "expected"),
    [
        ("Quarterly___Report@@.pdf", "Quarterly Report.pdf"),
        ("Field%20Guide.pdf", "Field Guide.pdf"),
        ("C++ 2.1 \u2013 résumé (2024).pdf", "C++ 2.1 \u2013 résumé (2024).pdf"),
        ("आय_विवरण.pdf", "आय विवरण.pdf"),
        ("SAJSABC4345.pdf", "Lake Victoria Survey.pdf"),
        ("%E2%80%94%20%F0%9F%93%9A.pdf", "Lake Victoria Survey.pdf"),
    ],
)
def test_preview_and_move_use_the_same_safe_name(tmp_path, source_name, expected):
    source = tmp_path / "incoming"
    source.mkdir()
    library = source / "library"
    pdf = source / source_name
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    writer.add_metadata({"/Title": "Lake Victoria Survey"})
    writer.write(pdf)
    organizer = BatchPDFOrganizer(source, library, provider="local", dry_run=True)
    [row] = organizer.organize_pdfs()
    assert list(source.glob("*.pdf")) == [pdf]
    assert organizer.apply_results([row])["moved"] == 1
    assert [path.name for path in library.rglob("*.pdf")] == [expected]
    assert organizer.find_pdfs() == []


def test_duplicate_preview_names_match_applied_names(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    library = tmp_path / "library"
    for name in ("12345678", "scan-001"):
        writer = PdfWriter()
        writer.add_blank_page(200, 200)
        writer.add_metadata({"/Title": "Local Survey"})
        writer.write(source / f"{name}.pdf")
    organizer = BatchPDFOrganizer(source, library, dry_run=True, provider="local")
    rows = organizer.organize_pdfs()
    assert {row["rename_to"] for row in rows} == {"Local Survey.pdf", "Local Survey_1.pdf"}
    organizer.apply_results(rows)
    assert {p.name for p in library.rglob("*.pdf")} == {row["rename_to"] for row in rows}


def test_overlapping_runs_append_their_own_log_entries(tmp_path):
    from json import loads

    library = tmp_path / "lib"
    one, two = (
        BatchPDFOrganizer(tmp_path / "incoming", library, provider="local") for _ in range(2)
    )
    for organizer, name in ((one, "one.pdf"), (two, "two.pdf"), (one, "three.pdf")):
        organizer.log["organized_files"].append({"filename": name})
        organizer.save_log()
    rows = loads((library / "organization_log.json").read_text())["organized_files"]
    assert [row["filename"] for row in rows] == ["one.pdf", "two.pdf", "three.pdf"]


def test_title_skips_copyright_on_opening_page(tmp_path):
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    pdf = tmp_path / "scan-001.pdf"
    page = canvas.Canvas(str(pdf))
    page.drawString(50, 700, "All rights reserved.")
    page.drawString(50, 640, "Lake Victoria Hydrology")
    page.save()
    organizer = BatchPDFOrganizer(
        tmp_path, tmp_path / "library", provider="local", dry_run=True, use_content_analysis=True
    )
    [row] = organizer.organize_pdfs()
    assert row["rename_to"] == "Lake Victoria Hydrology.pdf"
