# Sort and rename PDFs

Open **Organize PDFs** from the desktop launcher. Choose the folder to scan and the library to
receive the files. **Preview files** shows the original relative path, proposed destination name
and category. Select a row and choose **Edit name** or press F2. To correct its category, choose **Edit folder** or press F3 and enter a
folder relative to the library, such as `History/Africa`. Use Ctrl or Shift to select a
subset, then choose **Move selected**. Applying the preview uses the reviewed names and folders.
A source whose size or modification time changed needs a new preview. The Activity tab records
individual failures and opens the library's organization log.

## How names are chosen

| Incoming PDF | Information available | Proposed name |
| --- | --- | --- |
| `Quarterly___Report@@.pdf` | Filename | `Quarterly Report.pdf` |
| `%E2%80%94%20%F0%9F%93%9A.pdf` | Decodes to symbols only, embedded title “Public Health Field Notes” | `Public Health Field Notes.pdf` |
| `Field%20Guide.pdf` | Filename | `Field Guide.pdf` |
| `123456789.pdf` | Embedded title “Lake Victoria Survey” | `Lake Victoria Survey.pdf` |
| `C++ 2.1 – résumé (2024).pdf` | Descriptive filename | `C++ 2.1 – résumé (2024).pdf` |

The sorter cleans separators and URL escapes and retains meaningful identifiers. For opaque
names it looks for a descriptive PDF title. Turning on opening-page analysis also allows a
short title line to supply a missing title. Image-only scans may need a manual name.
Destination names exclude reserved filesystem characters. Existing files and duplicate names
receive a numeric suffix. If another process takes a proposed name after preview, the move
chooses the next available suffix. The library log records the final path.

## Local and provider-assisted sorting

Select **local** to work without a key. Local rules match words in the filename and title
against the category template and existing library folders. Rare terms and terms in the final
folder name carry more weight. Tied matches use their common parent when possible. Files without
a match go to **Uncategorized**.

The optional Gemini, Anthropic and DeepSeek modes use a provider key. They send filenames,
titles and authors with the category list. The separate opening-text option sends up to 1,000
characters of extracted text for an unclear name. In local mode the text stays on the computer.
A preview can incur provider charges. Applying the desktop preview makes no further classification
request.

## Command line and watch mode

```bash
python organize_batch.py --provider local --downloads incoming --ebooks library --dry-run
python watch_organizer.py --provider local --downloads incoming --ebooks library
```

The batch command prints each proposed destination. Removing `--dry-run` starts a fresh run and
moves the files. Watch mode applies its own batches automatically. Add `--content-analysis`
to enable opening-page text in either command. Set `--category-template` on the batch command
to use your own category paths.
