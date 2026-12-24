# Getting Started

## Requirements

Use Python 3.11 or newer. Python 3.12 is the primary development version.

```powershell
python -m pip install -e ".[suite]"
```

## Open the document launcher

```powershell
python index-app.py
```

The launcher opens centered and provides the PDF organiser, PDF signer, and unified Documents to Markdown converter.

## Sign a PDF

Open **Sign PDFs**, choose the PNG and PDF, then select **Placement**. Enter
`1,3-5` in **Sign only** and `4` in **Skip pages** to sign pages 1, 3 and 5.
Click or drag on the A4 preview and choose **Sign selected PDF files**. Open
the saved copy to check it. [Full signing guide](SIGNATURE_GUIDE.md)

## Sort a folder

Open **Organize PDFs** and choose separate input and library folders. Select
**Preview files**, edit any proposed names or folders, then choose **Move selected**
for the documents you want to file. [Sorting guide](SMART_RENAMING_GUIDE.md)

## Convert documents to Markdown

Open the converter GUI:

```powershell
python documents_to_markdown.py --gui
```

Convert one file from the CLI:

```powershell
python documents_to_markdown.py --input "C:\documents\deck.pptx" --output-dir "C:\exports\markdown"
```

Convert a mixed directory recursively:

```powershell
python documents_to_markdown.py --input "C:\documents" --output-dir "C:\exports\markdown"
```

Supported inputs are `.pdf`, `.epub`, `.docx`, `.doc`, and `.pptx`. See the [conversion guide](DOCUMENTS_TO_MARKDOWN_GUIDE.md) for fidelity limits and collision behavior.

## Verify the converter

```powershell
python test_documents_to_markdown.py
```

For packaged automation, use `chwezi capabilities` before `chwezi convert` so optional parser availability is explicit.
