# Watch a folder for incoming PDFs

Watch mode files new arrivals automatically. To review individual names before moving files, use the desktop organizer. To file a folder that already contains PDFs, run the batch command. [Sorting and filename examples](SMART_RENAMING_GUIDE.md)

## Start and stop the watcher

Run the interactive setup with `python watch_setup.py`, or specify both folders on the command line. This example needs no API key.

```shell
python watch_organizer.py --downloads incoming --ebooks library --provider local --delay 10
```

Leave the process running while documents arrive. Press Ctrl+C to stop it and print totals. The destination library's `organization_log.json` records successful moves and final filenames. The terminal lists individual failures.

## How arrivals are processed

The watcher queues new PDFs and browser downloads that finish by renaming a temporary file to `.pdf`. It ignores events inside the destination library. Each arrival resets the batch timer, which defaults to 10 seconds. After the timer fires, the watcher waits two seconds and samples size and modification time twice across the whole group, half a second apart. A file that changes is queued again. Simultaneous downloads share that half-second wait. A writer that pauses between samples can still appear stable.

Ready files go through the same naming rules as the desktop organizer. A failure moving one document leaves other ready documents eligible to move. Inspect the log and source folder before retrying a failed batch. A fresh batch run can pick up leftover files.

## Local and hosted classification

`--provider local` applies local category rules and uses no provider requests. For hosted classification select `gemini`, `anthropic` or `deepseek` and supply a key. Filenames, PDF title/author metadata and category options go to the chosen provider. The separate `--content-analysis` option allows opening text from PDFs with unclear names to inform classification. With local rules, that text stays on this computer. Opening-text analysis starts disabled.

A longer `--delay` can group more arrivals but increases the time before filing. Provider-call counts depend on the classifier, batch size, retries and splitting. Watch duration or the number of PDFs alone cannot establish cost. For unattended operation use an account that can read the source and write to the library, and avoid placing provider keys in shared task definitions.

For research, record arrival-to-file elapsed time, batch size, changes during the stability window, final paths, retries, and the hash of each moved file. The [workflow audit](../audits/2026-12-01-document-workflows.md) describes automated checks. The [research protocol](../research/WORKFLOW_EVALUATION.md) covers operator trials.
