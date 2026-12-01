"""Focused regressions for conversion resource use and output safety."""

from pathlib import Path
from typing import ClassVar

import pytest

pytest.importorskip("pdfplumber")
pytest.importorskip("pptx")

import documents_to_markdown as d2m


def test_pdf_extraction_uses_one_parser_context(monkeypatch, tmp_path: Path) -> None:
    opened: list[str] = []
    closed: list[bool] = []

    class FakePdf:
        metadata: ClassVar[dict[str, str]] = {"Title": "One Pass PDF"}
        pages: ClassVar[list[object]] = []

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def close(self):
            closed.append(True)

    class FakePage:
        def extract_words(self, **_kwargs):
            return []

        def close(self):
            closed.append(True)

    FakePdf.pages = [FakePage()]

    def fake_open(path: str):
        opened.append(path)
        return FakePdf()

    monkeypatch.setattr(d2m.pdfplumber, "open", fake_open)
    title, blocks = d2m.DocumentToMarkdownConverter().extract_blocks(tmp_path / "book.pdf")

    assert title == "One Pass PDF"
    assert blocks == []
    assert opened == [str(tmp_path / "book.pdf")]
    assert closed == [True]


def test_markdown_write_failure_cleans_temporary_output(monkeypatch, tmp_path: Path) -> None:
    source = tmp_path / "book.docx"
    output = tmp_path / "out" / "book.md"
    source.write_bytes(b"fixture")
    converter = d2m.DocumentToMarkdownConverter()
    monkeypatch.setattr(
        converter,
        "extract_document_blocks",
        lambda _source: ("Book", [d2m.MarkdownBlock(kind="paragraph", text="Text")]),
    )

    def fail_replace(_source: Path, _destination: Path) -> None:
        raise OSError("simulated atomic replace failure")

    monkeypatch.setattr(d2m.os, "replace", fail_replace)

    with pytest.raises(OSError, match="atomic replace"):
        converter.build_markdown(source, output)

    assert not output.exists()
    assert not list(output.parent.glob(".book.md.*.tmp"))
