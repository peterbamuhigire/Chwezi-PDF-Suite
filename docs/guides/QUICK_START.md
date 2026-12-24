# Quick Start

From the project folder, [activate your virtual environment](../../INSTALLATION.md) and install the suite.

```powershell
python -m pip install -e ".[suite]"
```

Launch the suite:

```powershell
python index-app.py
```

Select **Sign PDFs** to [place a PNG on selected pages](SIGNATURE_GUIDE.md) or
**Organize PDFs** to [review filenames and folders](SMART_RENAMING_GUIDE.md).
You can also [work in a local browser](WEB_INTERFACE_GUIDE.md).

To launch the converter directly, run the following command.

```powershell
python documents_to_markdown.py --gui
```

CLI examples:

```powershell
python documents_to_markdown.py --input "C:\documents\report.pdf" --output-dir "C:\exports\markdown"
python documents_to_markdown.py --input "C:\documents\deck.pptx" --output-dir "C:\exports\markdown"
python documents_to_markdown.py --input "C:\documents" --output-dir "C:\exports\markdown"
```

The directory command accepts mixed PDF, EPUB, Word, and PowerPoint inputs. Output is structured text, not a visual copy of the original document.
