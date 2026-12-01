import inspect

import pytest

from pdf_signature import PDFSignature


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2,5", {2, 5}),
        ("2, 5, 7", {2, 5, 7}),
        (" 3 ,", {3}),
        ("1-3,10", {1, 2, 3, 10}),
        ("1 - 3, 10", {1, 2, 3, 10}),
        ("2 5", {2, 5}),
        ("2;5", {2, 5}),
        ("4,4,4", {4}),
    ],
)
def test_parse_page_range_accepts_comma_separated_lists(text, expected):
    assert PDFSignature._parse_page_range(text) == expected


@pytest.mark.parametrize("text", ["abc", "0", "5-2", "2,x", "1-"])
def test_parse_page_range_rejects_invalid_input_with_clear_message(text):
    with pytest.raises(ValueError, match="page"):
        PDFSignature._parse_page_range(text)


def test_default_signature_size_is_eleven_percent():
    default = inspect.signature(PDFSignature.__init__).parameters["scale"].default
    assert default == pytest.approx(0.11)


def test_signing_compiles_large_ranges_and_skip_takes_precedence():
    signer = PDFSignature.__new__(PDFSignature)
    signer.pages = "1-1000000000,2000000000-2000000005"
    signer._page_intervals = signer._parse_page_intervals(signer.pages)
    signer._skip_intervals = signer._parse_page_intervals("5-7,2000000002")

    assert signer._page_intervals == ((1, 1_000_000_000), (2_000_000_000, 2_000_000_005))
    assert signer._should_sign_page(1, 2_000_000_005)
    assert signer._should_sign_page(1_000_000_000, 2_000_000_005)
    assert not signer._should_sign_page(5, 2_000_000_005)
    assert not signer._should_sign_page(2_000_000_002, 2_000_000_005)
    assert not signer._should_sign_page(1_000_000_001, 2_000_000_005)


def test_compiled_range_rejects_invalid_and_reversed_entries():
    with pytest.raises(ValueError, match="page"):
        PDFSignature._parse_page_intervals("1-")
    with pytest.raises(ValueError, match="page"):
        PDFSignature._parse_page_intervals("8-2")
