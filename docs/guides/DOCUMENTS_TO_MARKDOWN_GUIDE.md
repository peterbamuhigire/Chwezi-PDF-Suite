# Documents to Markdown Guide

`documents_to_markdown.py` is the single legacy GUI and CLI for extracting structured Markdown from supported documents. It accepts PDF, EPUB, DOCX, legacy DOC, and PowerPoint PPTX files in one workflow.

## Current operating contract

The converter extracts text and structure locally. With a folder input it walks
subdirectories and preserves relative paths in the output tree. Same-stem inputs in a
single batch receive an extension suffix such as `brief_pptx.md`.

The legacy script and desktop app write each output to a temporary sibling and replace the
destination on success. A rerun can replace an existing Markdown file with the same name.
An extraction or write failure preserves the previous output. A partially successful batch
continues processing and reports created and skipped files. The script exits nonzero on
failures. The typed `chwezi convert` command exposes a separate collision policy and chooses
a free name by default.

For PDF input, one pdfplumber document supplies metadata and page text. The converter
releases each page's cached layout after extraction and groups lines using a running
vertical mean. The [workflow audit](../audits/2026-12-01-document-workflows.md) reports
timing, memory and output equality. The [evaluation protocol](../research/WORKFLOW_EVALUATION.md)
defines mixed-format and operator tasks.

## Start the GUI

```powershell
python documents_to_markdown.py --gui
```

The same screen accepts one file or recursively scans a directory. Directory output preserves relative subdirectories. When two source files in the same directory share a stem, the converter adds the source extension, such as `brief_pptx.md`, to avoid overwriting `brief.md`.

## Use the CLI

Single file:

```powershell
python documents_to_markdown.py --input "C:\documents\brief.pptx" --output-dir "C:\exports\markdown"
```

Mixed directory:

```powershell
python documents_to_markdown.py --input "C:\documents" --output-dir "C:\exports\markdown"
```

The packaged command supports one file at a time:

```powershell
chwezi convert "C:\documents\report.docx" --to markdown --output-dir "C:\exports\markdown"
```

## Extraction behavior

| Input | Preserved | Known omissions or limits |
| --- | --- | --- |
| PDF | inferred title, headings, paragraphs, lists, basic code blocks | scanned pages without OCR, images, precise layout, complex tables |
| DOCX | headings, paragraphs, basic lists and tables | advanced styles, drawings, comments, tracked changes |
| DOC | content converted through LibreOffice or Word automation | requires a local office converter; platform-dependent |
| EPUB | spine order, headings, paragraphs, lists, preformatted text | styling, media, interactive content |
| PPTX | deck title, slide boundaries, text, nested bullets, simple tables | images, charts, speaker notes, animations, exact placement |

All routes are intentionally lossy text extraction. The generated Markdown is for reading, search, AI ingestion, and documentation workflows; it is not a visual replica of the source.

## Batch failures

Directory conversion processes smaller files first. A failed file is skipped and reported in the activity log while remaining files continue. Check the created and skipped counts before treating a folder as complete.

## Characterisation check

```powershell
python test_documents_to_markdown.py
```

The script covers PDF, DOCX, EPUB, PPTX, mixed-format directories, and same-stem output collisions.
