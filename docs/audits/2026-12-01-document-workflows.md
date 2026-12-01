# Document workflow Kaizen, 1 December 2026

Baseline commit `37eb1fe3a795a8f98741d821844011a8548e9fec`. Candidate application and
benchmark commit `9ed2f1c308d18d1ebb5d82776785c9a8f1400a13`.
The three tasks were filing an incoming folder under readable names,
placing a visual signature on selected pages, and converting documents to Markdown. Desktop
reviewers need to see what will move before applying a batch. The original organizer printed
category totals and classified the files again when switching from preview to a real run.

## Results on synthetic documents

Windows 11 x64, Intel Core i7-1355U, 15.72 GiB installed usable RAM, Balanced power plan.
Both conditions used the same Python 3.12.10 environment with candidate-locked pypdf 6.21.4,
Pillow 13.0.0, ReportLab 5.0.0 and pdfplumber 0.11.10. Each checkout ran in a separate process.
Fixtures were regenerated deterministically. For each harness the baseline ran first, followed
by the candidate. No warm-up runs were discarded. Ordinary background activity was uncontrolled.
This comparison isolates application code at a common set of dependency versions.

| Measure | Baseline | Changed | Observed difference |
| --- | ---: | ---: | ---: |
| Stamp 80 equal-size text pages with pypdf | 179.26 ms | 51.52 ms | 71.3% less elapsed time |
| Convert 3 text pages, 30 lines per page | 52.49 ms | 50.73 ms | 3.3% less elapsed time in this run |
| Peak traced Python allocations during conversion | 4,360,913 bytes | 1,707,606 bytes | 60.8% lower |
| Accepted destination names with fixed classifier replies | 4/10 | 10/10 | Six additional exact matches |
| Classification batches for preview and then move | 2 | 1 | One fewer invocation per ten-file review |
| Preview plus move with a zero-network-latency classifier | 20.15 ms | 24.92 ms | 4.77 ms more elapsed time |

Document timings are medians of nine measured repetitions per revision. The signing timer
covers the file operation. A separate read of the output found stamp resources on all 80 pages.
All 18 conversions retained the 90 expected lines in order and produced the same Markdown
SHA-256, `81bab05e5da10d7af14e1d38bf25e25bd9dd590ff25c2246aad9a2296c9794a9`.
All source hashes were unchanged. Conversion memory was measured in a separate, traced pass
after garbage collection. Native allocations and process RSS are outside that measure.
The small conversion-time difference reversed in an exploratory run under build load.
Treat the conversion time result as inconclusive. [Baseline document runs](../research/evidence/2026-12-01/baseline-documents.json) · [Candidate document runs](../research/evidence/2026-12-01/candidate-documents.json)

Sorting used five repetitions of the same ten authored files, five category paths, identical
fixed classification replies and disabled opening-text analysis. Pairing observed outputs to
sources by SHA-256 verified all ten arrived exactly once in each repetition. Both versions
filed the fixed replies into the expected categories. The candidate also normalized display
names and used embedded titles. The harness counted calls at the batch-classifier boundary.
Selecting a paid provider can introduce additional network time, retries and charges. Those
costs were not measured. The timing above is the median of per-run preview-plus-apply totals.
The additional local work in this setup makes a general sorting speedup claim unwarranted.
[Baseline sorting runs](../research/evidence/2026-12-01/baseline-sorting.json) · [Candidate sorting runs](../research/evidence/2026-12-01/candidate-sorting.json)

In the candidate's separate offline-only preview, 10/10 names and 7/10 folders matched.
An oral history of East Africa matched the travel folder, and the café menu and Cyrillic
history title went to Uncategorized. This illustrates where operator folder edits help.
The symbol-only URL-encoded filename was a development case that informed a fix. These ten
files have no standing as a held-out sample, and repeating them does not increase the
accuracy denominator. [Fixture definitions](../research/sorting-fixtures.json)

To repeat the measurements, use the PowerShell commands in the [evaluation protocol](../research/WORKFLOW_EVALUATION.md).
Both harnesses save per-run JSON, implementation and fixture hashes and package versions.
Source hashes refer to actual checkout bytes, so check Git line-ending settings when comparing
across operating systems. Record human trials in a private copy of the [observation template](../research/workflow-observations.csv).

## Algorithm and evidence

- **Sorting.** An inverted index maps words to category paths. Smoothed inverse document
  frequency weights rare words, with additional weight for the folder's final component and
  for matches in the filename or title. The rules support the bundled 696-folder template.
  Whole-token regressions distinguish Java from JavaScript. Accuracy on an independently
  labelled library is unmeasured. [Information retrieval background](https://nlp.stanford.edu/IR-book/html/htmledition/inverse-document-frequency-1.html)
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

The first hosted verification passed the application tests and package builds on Windows
and Ubuntu. Its Python 3.11 environment audit flagged three advisories in the runner-supplied
setuptools 79.0.1. The CI setup now upgrades that package before running the same full audit.
The measured application revision and its locked runtime dependencies are identified above.
[Initial hosted quality run](https://github.com/peterbamuhigire/Chwezi-PDF-Suite/actions/runs/46734080045) · [Setuptools release](https://pypi.org/project/setuptools/84.1.0/)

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
