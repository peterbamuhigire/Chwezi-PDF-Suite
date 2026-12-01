# Document workflow Kaizen, 1 December 2026

Baseline commit `37eb1fe`. The three tasks were filing an incoming folder under readable names,
placing a visual signature on selected pages, and converting documents to Markdown. Desktop
reviewers need to see what will move before applying a batch. The original organizer printed
category totals and classified the files again when switching from preview to a real run.

## Results on synthetic documents

Windows, CPython 3.12.10, pypdf 6.21.4, Pillow 13.0.0 and pdfplumber 0.11.10. Each checkout ran
in its own Python process with the same installed libraries and deterministic inputs. Values are
medians of nine runs. Conversion memory was measured in a separate pass with tracemalloc.

| Measure | Baseline | Changed | Observed difference |
| --- | ---: | ---: | ---: |
| Stamp 80 equal-size text pages with pypdf | 177.2 ms | 49.7 ms | 72% less elapsed time |
| Convert 3 text pages, 30 lines per page | 51.7 ms | 48.2 ms | 7% less elapsed time |
| Peak traced Python allocations during conversion | 4.16 MiB | 1.63 MiB | 61% lower |

All 80 signed pages had stamp resources. The Markdown output hash matched across revisions.
The small conversion time difference is sensitive to machine load. An earlier five-run trial
alongside a desktop build measured 63 ms and 80 ms respectively. The memory reduction was
consistent across both trials. Peak Python allocations exclude native allocations and process RSS.

To repeat from this checkout, pass the baseline's source directory to the first command. Use
the same Python environment for both commands.

```shell
python scripts/benchmark_document_workflows.py --project-root /path/to/baseline --repeats 9
python scripts/benchmark_document_workflows.py --project-root . --repeats 9
```

## Algorithm and evidence

- **Sorting.** An inverted index maps words to category paths. Smoothed inverse document
  frequency weights rare words, with additional weight for the folder's final component and
  for matches in the filename or title. This is a deterministic ranking rule. The local path
  placed seven deliberately chosen labels as expected with the bundled 696-folder template,
  including JavaScript, C++, C#, and an unmatched identifier. A warm index classified 1,050
  repetitions of those inputs in 11 ms (median of seven runs, excluding PDF I/O). Accuracy on
  an independently labelled library is unmeasured. [Information retrieval background](https://nlp.stanford.edu/IR-book/html/htmledition/inverse-document-frequency-1.html)
- **Naming and review.** Filename normalization, embedded titles and optional opening text
  feed the same preview for desktop and web. Applying selected desktop rows avoids a second
  provider request per classification batch. Existing destinations retain their contents.
  Tests exercise Unicode, duplicate names, stale sources, generic title lines and nested
  libraries. [pypdf metadata](https://pypdf.readthedocs.io/en/stable/user/metadata.html) · [Windows filename rules](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file)
- **Signing.** The signer caches repeated overlay geometries and compiles page ranges into
  merged intervals. Both signing engines stage outputs beside the requested destination before
  replacement. PDFium comparisons covered seven cropped and rotated pages, including repeated
  geometries. An independent check preserved a URI link and an AcroForm value. Optional
  PyMuPDF rotation tests ran in a separate environment. [PyMuPDF page composition](https://pymupdf.readthedocs.io/en/latest/page.html#Page.show_pdf_page)
- **Conversion.** A single parser supplies PDF metadata and text. A running line-position mean
  removes repeated scans while grouping words, and page caches are released after each page.
  Markdown writes use a sibling temporary file. [pdfplumber page cache documentation](https://github.com/jsvine/pdfplumber#the-pdfplumberpage-class)

## Interface and release checks

The native Windows launcher fitted an 816 × 420 window. Its original requested width exceeded
the 1536-pixel desktop. Native Tab traversal reached the tool actions. The organizer previewed
two PDFs, applied a manually edited name to one selected row and retained the other source.
The converter produced one Markdown file and reported one skipped invalid document in the same
batch. The signer uses Files, Placement and Activity tabs with a persistent action at 980 × 680.
Headless Edge completed the local review and move flow at desktop and 390-pixel viewport widths.
Two signed web uploads with identical names retained separate downloadable results.

The desktop uses native Tk controls for focus and keyboard operation. Screen-reader evaluation,
representative-user observation, physical low-end device timings and live paid-provider calls
are **NOT_ASSESSED**. The design verdict is conditional on those checks.
[WCAG focus guidance](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible)

The inherited Quality workflow applied application lint to a managed copy of Jidoka and failed
with 1,021 findings on the baseline. CI now validates Jidoka against its release manifest and
runs the application lint rules across suite code, tests and scripts. The runner source stays
under upstream release management.

## Change and measurement register

| Workflow | Observable change | Regression check or study measure |
| --- | --- | --- |
| Directory discovery and category ranking | Prunes a nested destination library. Shares a weighted term index across files. A tie can return a common parent. | [Sorting regressions](../../tests/unit/test_sorting_intelligence.py) and [labelled cases](../research/sorting-fixtures.json). Record exact category hits, unassigned items and time by corpus. |
| Destination naming | Cleans repeated separators and URL encoding, preserves meaningful programming and Unicode names, and rejects generic extracted titles. | [Naming rules](../guides/SMART_RENAMING_GUIDE.md). Score proposed names before operator edits, approved names after edits, and count collisions separately. |
| Review and moves | Desktop rows can be renamed with F2, moved to another category with F3 and applied as a subset. A changed size or mtime invalidates that source. Exclusive filename reservation and serialized log updates protect concurrent batches. | Six concurrent local CLI processes filed six different inputs under the same proposed name. Six hashes survived and six moves were logged. Physical cross-volume transfers were not exercised. |
| Watch mode | Samples all pending files over one half-second stability interval after the initial wait, then requeues the changing files together. | The [watch tests](../../tests/unit/test_legacy_watch.py) exercise a growing file, a renamed download, and a three-file batch sharing one interval. The former delay was 0.5 s per file. This is scheduled sleep, distinct from end-to-end watch latency. [Watch guide](../guides/WATCH_MODE_README.md) |
| Signing | Compiles page ranges once and reuses overlays for repeated sizes and rotations. Staging preserves previous output after a write failure. The direct CLI accepts skip pages. | [Signer regressions](../../tests/unit/test_signature_efficiency.py), [selection and rendering](../../tests/unit/test_legacy_signature_pages.py) and [CLI tests](../../tests/unit/test_signature_cli.py). Count expected and observed stamped pages and inspect links/forms. [Signature guide](../guides/SIGNATURE_GUIDE.md) |
| Conversion | One PDF parser handles title and text. The legacy batch reports partial success and stages each Markdown replacement. | [Parser and failure regressions](../../tests/unit/test_conversion_efficiency.py). Compare all 90 synthetic lines in order and output hashes, then inspect representative structure separately. [Conversion guide](../guides/DOCUMENTS_TO_MARKDOWN_GUIDE.md) |
| Desktop and browser | Native task launcher and themed controls, preview/edit workflow, persistent signing action, browser selection and edits, and session-scoped downloads. | [Desktop checks](../../tests/unit/test_desktop_suite_ui.py) and [web regressions](../../tests/unit/test_legacy_web_security.py). Operator completion time, hints, correction counts and independently scored results belong in the [paired study](../research/WORKFLOW_EVALUATION.md). [Web guide](../guides/WEB_INTERFACE_GUIDE.md) |
| Dependencies, CI and distribution | Raised the supported pypdf and Pillow floors and refreshed the locked suite, including PDFium. Added managed-runner integrity checking and a portable frozen-launcher test. | Locked suite audit returned no known vulnerabilities on 1 December. Built the wheel and sdist and checked both with Twine. A local PyInstaller build opened all four Windows executables. The frozen tools filed a PDF, converted text and stamped one of two pages as requested. |

The full local suite passed 150 tests with one skip and 91.21% coverage of the typed
`chwezi_docs` package. The optional PyMuPDF rotation checks were also exercised in a
separate environment. This percentage measures the typed package only. The raw benchmark
records cover deterministic synthetic inputs. They contain no user documents or API keys.

## Model currentness check

Checked 1 December 2026. OpenAI announced `gpt-6.2-sol` and `gpt-6.2-astra` on 17 November.
Both appear in the host catalogue, alongside `gpt-5.6-luna` and `gpt-6-astra`. The latter pair
was available for the requested bounded execution and independent review roles. Vendor pricing
and benchmark results cannot establish cost, latency or quality on this project. No controlled
model comparison was run. Retain the owner-selected model policy and revisit on the next catalogue
or release change. The executing root's precise model ID was not independently verified.
[Model release notes](https://help.openai.com/en/articles/9624314-model-release-notes) · [OpenAI announcement](https://openai.com/index/introducing-gpt-6-2-astra-sol/)
