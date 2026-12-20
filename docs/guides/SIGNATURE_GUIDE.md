# Sign PDFs with a PNG image

Use the signer to add one visible image to selected pages of a PDF or to a folder
of PDFs. You can use a signature, initials or a stamp. Processing runs locally.
The image carries no certificate or proof of identity.

## Sign a PDF on the desktop

1. [Install the suite](../../INSTALLATION.md). Run `python pdf_signature.py`, or open
   **Sign PDFs** from `python index-app.py`.
2. In **Files**, select a PNG, an input PDF and a destination. The suggested filename
   for `agreement.pdf` is `agreement_signed.pdf`. Choose a different destination if
   you want to keep an earlier signed copy.
3. In **Placement**, select the pages. Leave **Pages** on **all** to sign every page,
   or type page numbers in **Sign only**. Use **Skip pages** for exceptions.
4. Set the size and rotation. Click the A4 preview where you want the centre of the
   image, or drag to reposition it. Focus a margin slider and press the left or
   right arrow key to adjust it by 0.01 inch.
5. Choose **Sign selected PDF files**. Check **Activity** for the output path and
   page count. Open the copy and check the position against the text.

The preview shows your image on a blank reference sheet. **Landscape preview**
changes the orientation of that sheet. Your source PDF keeps its own dimensions,
orientation and page order.

## Choose pages

Count from the first physical page of the PDF, including any cover. Printed page
labels may differ. Type a page, an inclusive range or a comma-separated list.
Typing in **Sign only** selects that mode automatically. Choosing a preset clears
the list. If you clear the list yourself, select a preset or enter another list
before signing.

| Goal | Sign only | Skip pages | Result on a six-page PDF |
| --- | --- | --- | --- |
| Sign one page | `3` | Empty | 3 |
| Sign a range | `2-5` | Empty | 2, 3, 4, 5 |
| Sign several pages | `1,3,6` | Empty | 1, 3, 6 |
| Exclude one page from a selection | `1,3-5` | `4` | 1, 3, 5 |
| Sign all except the covers | Use **all** | `1,6` | 2, 3, 4, 5 |

**Skip pages takes priority.** Repeating a number never adds a second stamp.
Pages beyond the end of a PDF are ignored. If no pages remain, the signer reports
a failure for that file and leaves any previous output in place.

The other presets are `first`, `last`, `odd` and `even`. To select the first and
last pages of a six-page PDF, enter `1,6`. Use `last` on its own when the last page
number varies between files.

## Position the image anywhere on A4

The corner buttons set the edges from which the margins are measured. For example,
choose **Top Right** and set the horizontal margin to 3 inches and the vertical
margin to 5 inches. The image starts 3 inches in from the right and 5 inches below
the top. A zero margin places the image against the corresponding edge.

A portrait A4 sheet measures about 8.27 by 11.69 inches. The usable horizontal
distance is the sheet width minus the width of the rotated image. The same rule
applies vertically. A two-inch-wide image can therefore travel about 6.27 inches
across a portrait sheet. The sliders adjust as you resize or rotate the image.
The signer checks each PDF page separately and stops at its visible edge. If
the image itself is too large, it scales down proportionally to fit.

Size uses the width of a portrait A4 sheet as its reference, including in landscape.
Desktop size starts at 25%. The browser, command line and setup wizard start at
11%. Both margins start at 0.5 inches from the bottom-left corner. A transparent
PNG background helps keep lines and text visible. Empty padding in the PNG counts
towards its dimensions, so trim excess padding if the ink appears too far from an edge.

## Use the local browser

Run `python web_interface.py` and open [Sign PDFs in the local app](http://127.0.0.1:5000).
Choose **Sign PDFs**, upload the PNG, set the pages and placement, then upload the PDFs.
Run **Sign PDFs** and download each successful result. Save the files before closing
the server. The [browser guide](WEB_INTERFACE_GUIDE.md) explains local storage and sessions.

## Use the terminal

Run `python sign_setup.py` for guided prompts or `python pdf_signature.py --help`
for the available options. The examples below run from the project folder.

### Sign page 3 only

```sh
python pdf_signature.py --signature mark.png --input agreement.pdf --pages 3
```

### Place the signature inside the page

This example signs pages 1, 3 and 5, measured from the top right.

```sh
python pdf_signature.py --signature mark.png --input agreement.pdf --pages "1,3-5" --skip-pages 4 --position top-right --x-offset 3 --y-offset 5
```

### Sign the last page of every PDF in a folder

```sh
python pdf_signature.py --signature mark.png --input incoming --output completed --pages last --position bottom-right --scale 0.20
```

The desktop **Batch mode** option handles the same task. A folder run walks
subfolders, keeps their relative paths and excludes the output folder from the
scan. Without `--output` the destination is `signed` inside the input folder.
A failed file does not stop the rest of the batch. Successful files are recorded
in `signature_log.json` in the output folder. The log contains local paths and
placement settings. Treat it as private.

### Command reference

| Option | Accepted input |
| --- | --- |
| `--signature` | Path to a PNG file. Required for terminal signing. |
| `--input` | A PDF file or a directory of PDFs. |
| `--output` | Destination file or folder. Use a different path from the input. |
| `--pages` | `all`, `first`, `last`, `odd`, `even` or a list such as `2,5-7`. |
| `--skip-pages` | Page numbers and ranges to leave unsigned. |
| `--position` | `bottom-left`, `bottom-right`, `top-left` or `top-right`. |
| `--x-offset`, `--y-offset` | Non-negative distances in inches from the chosen corner. |
| `--scale` | Fraction of A4 portrait width from `0.1` to `1.0`. Use `0.25` for 25%. |
| `--opacity` | `0.1` to `1.0`. The default `1.0` is fully opaque. |
| `--rotation` | Counterclockwise degrees from `0` to `360`. Default `0`. |
| `--quiet` | Suppress normal command-line progress messages. |

The command exits with a non-zero status on a signing failure, an empty input
folder or a partially failed batch. Completed copies replace their destination
only after the write succeeds. The signer refuses to overwrite the source PDF.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| No pages match | Check the physical page count and remove unintended entries from **Skip pages**. |
| The signature appears in the wrong place | Match the preview orientation to the PDF and check which corner is selected. For a mixed batch, preview a representative copy of each layout. |
| The signature covers text | Reduce the size, use a PNG with a transparent background or lower the opacity. |
| The signature looks blurred | Start with a higher-resolution PNG and reduce its displayed size. |
| A PDF cannot be opened or saved | Check the input, destination permissions and whether another app has locked the output. The signer has no password prompt for encrypted inputs. |

[Placement and selection tests](../../tests/integration/test_signature_placement.py) ·
[Command-line tests](../../tests/unit/test_signature_cli.py) ·
[Workflow measurements](../audits/2026-12-01-document-workflows.md)
