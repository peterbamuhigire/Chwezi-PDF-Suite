"""Check rendered placement, page selection and safe handling of empty selections."""

from contextlib import closing
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image, ImageChops
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject

import pdf_signature
from pdf_signature import PDFSignature


@pytest.fixture
def mark(tmp_path: Path) -> Path:
    path = tmp_path / "mark.png"
    Image.new("RGB", (200, 70), "black").save(path)
    return path


@pytest.mark.parametrize("backend", ["pypdf", "fitz"])
@pytest.mark.parametrize("rotation", [0, 30, 90])
def test_rotated_mark_fits_opposite_edges(mark, tmp_path, monkeypatch, backend, rotation):
    pdfium = pytest.importorskip("pypdfium2")
    if backend == "pypdf":
        monkeypatch.setattr(pdf_signature, "fitz", None)
    else:
        pytest.importorskip("fitz")

    source, output = tmp_path / "source.pdf", tmp_path / "output.pdf"
    writer = PdfWriter()
    for angle in [0, 90, 180, 270]:
        page = writer.add_blank_page(655, 922)
        page.cropbox = RectangleObject((30, 40, 625, 882))
        page.rotate(angle)
    writer.write(source)
    signer = PDFSignature(mark, x_offset=12, y_offset=12, scale=0.21, rotation=rotation)
    assert signer.add_signature_to_pdf(str(source), str(output))["success"]
    # A 125 x 44 pt rectangle, rotated about its centre and placed at top right.
    expected_width, expected_height = {0: (125, 44), 30: (130, 100), 90: (44, 125)}[rotation]
    with closing(pdfium.PdfDocument(output)) as document:
        for page in document:
            image = page.render().to_pil().convert("RGB")
            bounds = ImageChops.difference(image, Image.new("RGB", image.size, "white")).getbbox()
            assert bounds == pytest.approx(
                (image.width - expected_width, 0, image.width, expected_height), abs=2
            )


@pytest.mark.parametrize(
    ("pages", "skip", "expected"),
    [("3", "", [3]), ("2-4", "", [2, 3, 4]), ("1,3-5,6", "4,6", [1, 3, 5])],
)
def test_sign_only_at_interior_position(mark, tmp_path, monkeypatch, pages, skip, expected):
    monkeypatch.setattr(pdf_signature, "fitz", None)
    source, output = tmp_path / "source.pdf", tmp_path / "output.pdf"
    writer = PdfWriter()
    for _ in range(6):
        writer.add_blank_page(595, 842)
    writer.write(source)
    signer = PDFSignature(mark, pages=pages, skip_pages=skip, x_offset=3.5, y_offset=7)
    result = signer.add_signature_to_pdf(str(source), str(output))
    assert result["pages_signed"] == len(expected)
    signed = PdfReader(output)
    assert [n for n, page in enumerate(signed.pages, 1) if "/Contents" in page] == expected
    assert signer._calculate_position(595, 842, 100, 35) == pytest.approx((252, 504))


@pytest.mark.parametrize(("pages", "skip"), [("1", "1"), ("5-7", "")])
def test_no_matching_pages_preserves_previous_output(mark, tmp_path, pages, skip):
    source, output = tmp_path / "source.pdf", tmp_path / "output.pdf"
    writer = PdfWriter()
    writer.add_blank_page(595, 842)
    writer.write(source)
    output.write_bytes(b"previous output")
    result = PDFSignature(mark, pages=pages, skip_pages=skip).add_signature_to_pdf(
        str(source), str(output)
    )
    assert not result["success"] and "No pages match" in result["error"]
    assert output.read_bytes() == b"previous output"


@pytest.mark.parametrize("text", ["", ",", "all", "first", "0", "4-2"])
def test_sign_only_requires_explicit_page_numbers(text):
    with pytest.raises(ValueError, match="page"):
        PDFSignature.parse_page_list(text)


@pytest.mark.parametrize("offset", [-1, float("nan"), float("inf")])
def test_rejects_invalid_distances(mark, offset):
    with pytest.raises(ValueError, match="offset"):
        PDFSignature(mark, x_offset=offset)
    with pytest.raises(ValueError, match="offset"):
        PDFSignature(mark, y_offset=offset)


def test_zero_margins_touch_selected_corner(mark):
    signer = PDFSignature(mark, position="top-right", x_offset=0, y_offset=0)
    assert signer._calculate_position(595, 842, 100, 35) == (495, 807)


def test_desktop_selection_and_full_sheet_controls(mark):
    # The launcher runs each Tk application in its own process. A second Tk
    # interpreter in the organiser tests can inherit native window state on macOS.
    pytest.importorskip("tkinter")
    process = get_context("spawn").Process(target=_exercise_signer, args=(mark,))
    process.start()
    process.join(timeout=30)
    if process.is_alive():
        process.terminate()
        process.join(timeout=5)
        pytest.fail("Signer controls did not respond within 30 seconds")
    if process.exitcode == 77:
        pytest.skip("No display available for Tk")
    assert process.exitcode == 0


def _exercise_signer(mark):
    import tkinter as tk

    from signature_gui import SignatureApp

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        if "display" in str(exc).lower():
            raise SystemExit(77) from exc
        raise
    root.withdraw()
    try:
        app = SignatureApp(root, PDFSignature)
        app.sig_path.set(str(mark))
        app.range_var.set("3,5-7")
        assert app.pages_var.get() == "Sign only"
        app.range_var.set("")
        with patch("signature_gui.messagebox.showerror") as error:
            app._sign()
            error.assert_called_once()
            assert "page" in error.call_args.args[1]
        app.range_var.set("2")
        app.pages_var.set("last")
        app._on_pages_change()
        assert app.range_var.get() == ""

        horizontal, vertical = (control[0] for control in app._margin_controls)
        assert float(horizontal["to"]) > 6 and float(vertical["to"]) > 10
        app.landscape.set(True)
        assert float(horizontal["to"]) > 9
        app._nudge_margin(horizontal, 0.01)
        assert app.x_offset.get() == pytest.approx(0.51)
        app.landscape.set(False)
        app.scale.set(100)
        assert app.x_offset.get() == pytest.approx(0)
    finally:
        root.destroy()
