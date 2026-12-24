"""Focused signing-engine regression tests for repeated-page work and recovery."""

from pathlib import Path

import pytest

pytest.importorskip("PIL")
pytest.importorskip("reportlab")
pytest.importorskip("pypdf")

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject

import pdf_signature
from pdf_signature import PDFSignature


class _FakePage:
    def __init__(self):
        self.cropbox = self.rect = type("Box", (), {"width": 595, "height": 842})()
        self.rotation = 0
        self.calls = 0

    def show_pdf_page(self, _rect, _source, _page, overlay=True):
        assert overlay is True
        self.calls += 1


class _FakeDocument:
    def __init__(self, source=None, *, overlay=False):
        self.pages = [] if overlay else [_FakePage() for _ in range(4)]
        self.page_count = len(self.pages)
        self.closed = False

    def load_page(self, index):
        return self.pages[index]

    def save(self, path):
        Path(path).write_bytes(b"synthetic signed pdf")

    def close(self):
        self.closed = True


class _FakeFitz:
    Document = _FakeDocument

    def __init__(self):
        self.input = None
        self.overlays = []

    def open(self, source, data=None):
        if source == "pdf":
            overlay = _FakeDocument(overlay=True)
            self.overlays.append(overlay)
            return overlay
        self.input = _FakeDocument(source)
        return self.input


@pytest.fixture
def signer(tmp_path):
    image = tmp_path / "signature.png"
    Image.new("RGBA", (80, 30), (10, 30, 90, 255)).save(image)
    return PDFSignature(str(image), scale=0.11)


def test_pymupdf_reuses_overlay_for_repeated_page_geometry(signer, tmp_path, monkeypatch):
    fake_fitz = _FakeFitz()
    monkeypatch.setattr(pdf_signature, "fitz", fake_fitz)
    source = tmp_path / "source.pdf"
    source.write_bytes(b"synthetic input")

    total, signed = signer._add_signature_to_pdf_with_pymupdf(
        str(source), str(tmp_path / "signed.pdf")
    )

    assert (total, signed) == (4, 4)
    assert len(fake_fitz.overlays) == 1
    assert all(page.calls == 1 for page in fake_fitz.input.pages)
    assert fake_fitz.overlays[0].closed is True


def test_pymupdf_failure_does_not_replace_existing_output(signer, tmp_path, monkeypatch):
    class FailingDocument(_FakeDocument):
        def save(self, _path):
            raise OSError("synthetic save failure")

    class FailingFitz(_FakeFitz):
        def open(self, source, data=None):
            if source == "pdf":
                overlay = _FakeDocument(overlay=True)
                self.overlays.append(overlay)
                return overlay
            self.input = FailingDocument(source)
            return self.input

    fake_fitz = FailingFitz()
    monkeypatch.setattr(pdf_signature, "fitz", fake_fitz)
    source = tmp_path / "source.pdf"
    output = tmp_path / "signed.pdf"
    source.write_bytes(b"synthetic input")
    output.write_bytes(b"previous valid output")

    with pytest.raises(OSError, match="synthetic save failure"):
        signer._add_signature_to_pdf_with_pymupdf(str(source), str(output))

    assert output.read_bytes() == b"previous valid output"
    assert not list(tmp_path.glob(".signed-*.tmp"))


def test_pypdf_path_retains_metadata_and_links(signer, tmp_path, monkeypatch):
    monkeypatch.setattr(pdf_signature, "fitz", None)
    source = tmp_path / "source.pdf"
    output = tmp_path / "signed.pdf"
    writer = PdfWriter()
    writer.add_blank_page(595, 842)
    writer.add_metadata({"/Title": "Keep this title"})
    writer.add_uri(0, "https://example.test/", RectangleObject((20, 20, 120, 60)))
    with source.open("wb") as handle:
        writer.write(handle)

    result = signer.add_signature_to_pdf(str(source), str(output))
    assert result["success"] is True
    signed = PdfReader(output)
    assert signed.metadata.title == "Keep this title"
    annotations = signed.pages[0].get("/Annots")
    assert annotations and annotations[0].get_object()["/A"]["/URI"] == "https://example.test/"
