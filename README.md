# Chwezi PDF Suite

Organise a folder of PDFs, place a PNG signature on selected pages, or turn documents
into Markdown. All three tasks can run on your computer without an API key.

| I want to… | Open from the desktop launcher | What happens to my files? |
| --- | --- | --- |
| [Sort and rename PDFs](docs/guides/SMART_RENAMING_GUIDE.md) | **Organize PDFs** | Review proposed names and folders before moving the selected originals. |
| [Sign a document or folder](docs/guides/SIGNATURE_GUIDE.md) | **Sign PDFs** | Save a separate PDF with a visible image on the pages you choose. |
| [Extract text and headings](docs/guides/DOCUMENTS_TO_MARKDOWN_GUIDE.md) | **Convert to Markdown** | Write `.md` files from PDF, EPUB, DOCX, DOC or PPTX files. |

## Run the desktop suite

Use a source checkout with Python 3.11 or later and Tk. The examples below use a
virtual environment so the suite has its own dependencies.

```sh
git clone https://github.com/peterbamuhigire/Chwezi-PDF-Suite.git
cd Chwezi-PDF-Suite
python -m venv .venv
```

Activate it with `.\.venv\Scripts\Activate.ps1` in PowerShell or
`source .venv/bin/activate` on macOS and Linux. Then run the following from the project folder.

```sh
python -m pip install -e ".[suite]"
python index-app.py
```

Each tool opens in its own window. For a smaller install, the locked environment or
help with Tk and legacy Word files, see [Installation](INSTALLATION.md).

## Sign only the pages you choose

Open **Sign PDFs** or run `python pdf_signature.py`. Under **Files**, choose your
signature PNG, the PDF and a destination. Under **Placement**, type directly into
**Sign only** or choose a preset such as **last**. Page numbers start at 1.

| Sign only | Skip pages | Pages that receive the image |
| --- | --- | --- |
| `3` | Empty | 3 |
| `2-5` | `4` | 2, 3 and 5 |
| `1,4,7-9` | `8` | 1, 4, 7 and 9 |

Click or drag on the A4 preview to position the signature. Select **Landscape preview**
for a wider sheet. For precise placement, choose a corner and adjust the two margins
in inches. You can go all the way to an edge. The sliders account for the size and
rotation of the image.

Select **Sign selected PDF files** and check **Activity**. The preview shows a reference
sheet. Open the signed copy to check alignment with the actual text. This tool adds a
visible stamp and provides no certificate-based identity verification.

The same selection works from the terminal. This example writes `agreement_signed.pdf`
with the image 3 inches from the left and 5 inches from the bottom.

```sh
python pdf_signature.py --signature mark.png --input agreement.pdf --pages "1,4,7-9" --skip-pages 8 --x-offset 3 --y-offset 5
```

[More placement examples, batch output and troubleshooting](docs/guides/SIGNATURE_GUIDE.md)

## Review a folder before moving files

Choose **Organize PDFs**, select the source folder and library, then choose **Preview files**.
Edit a name with **F2** or a folder with **F3**. Select the rows you want and choose
**Move selected**. A file that changed after preview needs a fresh review.

To preview a folder from the terminal, use two different directories. Keep `--dry-run`
until you are ready to move files.

```sh
python organize_batch.py --provider local --downloads incoming --ebooks library --dry-run
```

For ongoing imports, [watch mode](docs/guides/WATCH_MODE_README.md) automatically moves
new PDFs while the watcher is running. Use the desktop tool when you want to review each move.

## Convert a document or a whole folder

The packaged `chwezi` command reports which converters are available and converts
one document at a time. By default it picks a free output name such as `report_1.md`
if `report.md` already exists.

```sh
chwezi version
chwezi capabilities
chwezi convert report.pdf --to markdown --output-dir notes
```

For a mixed directory, use the desktop converter or the following command. It walks
subfolders and keeps their relative paths. A rerun can replace earlier Markdown files
in the destination.

```sh
python documents_to_markdown.py --input documents --output-dir notes
```

The converter extracts text and structure. Image-only scans need OCR first. Legacy
`.doc` files require an external Word conversion backend.

### Use the Python API

```python
from pathlib import Path
from chwezi_docs import DocumentSuite

result = DocumentSuite().convert(
    source=Path("report.docx"),
    target_format="markdown",
    output_dir=Path("notes"),
)
print(result.output_files)
```

## Work in a browser

Run `python web_interface.py` and open [the local interface](http://127.0.0.1:5000).
You can organise PDFs or sign and download copies. The browser works with uploaded
copies, so filing one leaves the original in its source folder. Keep the server on
this computer. It has no user login. [Browser guide and local API](docs/guides/WEB_INTERFACE_GUIDE.md)

## Privacy and file handling

- **Local rules** keep classification on this computer. New desktop and web profiles
  start in local mode. Specify `--provider local` for terminal sorting and watch mode.
- Choosing a hosted classifier sends filenames, document title and author metadata,
  and category choices to that provider. Enabling content analysis can also send
  opening text from documents with unclear filenames.
- Keep signature images, source documents and logs private. Check the output path
  before repeating a signing or conversion run. [Report a security issue](SECURITY.md)

## Development and distribution

The package is in alpha. The `chwezi` command supports `version`, `capabilities` and
`convert`. Use the source scripts above for signing, sorting, watching and the local
web interface. [Command migration status](docs/migration/LEGACY_COMMANDS.md)

```sh
python -m pip install -e ".[dev,suite]"
python -m ruff check . --extend-exclude skills --extend-exclude auto-agents
python -m ruff format --check src tests
python -m mypy src/chwezi_docs
python -m pytest --cov=chwezi_docs
```

- [Changes](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Quality workflow](.github/workflows/quality.yml)
- [Workflow measurements](docs/audits/2026-12-01-document-workflows.md) · [Evaluation protocol](docs/research/WORKFLOW_EVALUATION.md)
- [Architecture decisions](docs/architecture/decisions/README.md) · [Roadmap](docs/planning/IMPLEMENTATION_ROADMAP.md) · [Threat model](docs/security/THREAT_MODEL.md)
- [Windows development builds](docs/guides/DESKTOP_DISTRIBUTION.md) · [Dependencies](docs/reference/DEPENDENCIES.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

The repository has no project licence file. Distribution terms remain unresolved.
The Windows build workflow produces an unsigned verification bundle for testing.
