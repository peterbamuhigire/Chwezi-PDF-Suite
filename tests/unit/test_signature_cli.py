"""CLI contract tests for the documented direct signer entry point."""

import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("PIL")
pytest.importorskip("reportlab")
pytest.importorskip("pypdf")

from PIL import Image
from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parents[2]


def _fixture(tmp_path):
    signature = tmp_path / "signature.png"
    Image.new("RGBA", (100, 30), (20, 80, 160, 255)).save(signature)
    source = tmp_path / "source.pdf"
    writer = PdfWriter()
    writer.add_blank_page(595, 842)
    writer.add_blank_page(595, 842)
    with source.open("wb") as handle:
        writer.write(handle)
    return signature, source


def test_cli_signs_real_pdf_and_honours_skip_pages(tmp_path):
    signature, source = _fixture(tmp_path)
    output = tmp_path / "signed.pdf"
    completed = subprocess.run(  # noqa: S603 - run the local signer on generated fixtures.
        [
            sys.executable,
            "pdf_signature.py",
            "--signature",
            str(signature),
            "--input",
            str(source),
            "--output",
            str(output),
            "--x-offset",
            "3.5",
            "--y-offset",
            "7",
            "--pages",
            "1-2",
            "--skip-pages",
            "2",
            "--quiet",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert output.exists()
    pages = PdfReader(output).pages
    assert len(pages) == 2
    assert pages[0]["/Resources"].get("/XObject")
    assert not pages[1]["/Resources"].get("/XObject")


def test_cli_returns_failure_for_missing_input(tmp_path):
    signature = tmp_path / "signature.png"
    Image.new("RGBA", (100, 30), (20, 80, 160, 255)).save(signature)
    completed = subprocess.run(  # noqa: S603 - run the local signer on generated fixtures.
        [
            sys.executable,
            "pdf_signature.py",
            "--signature",
            str(signature),
            "--input",
            str(tmp_path / "missing.pdf"),
            "--quiet",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 1
