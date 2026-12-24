# Organize and sign PDFs in a local browser

Start the server with `python web_interface.py`, then open `http://127.0.0.1:5000`. The server accepts loopback hosts and rejects cross-origin browser writes. It is intended for a single computer and has no account authentication.

## Review and file documents

1. Open **Settings**, enter a **Destination library** and save. A new session uses **Local rules** and needs no key.
2. Under **Organize**, choose files or drop PDFs, then select **Analyze and categorize**. The browser sends copies to this computer's local server. The request limit is 100 MiB across the upload.
3. In **Review files**, check the destination name and category for each document. Both fields are editable. Select individual documents or use **Select all**.
4. Choose **Move selected files** and confirm. Only successful rows leave the review screen. Correct or retry pending rows. **Library** shows the folder tree. **Statistics** reads the organization log.

The move uses the edited plan without another classification request. An occupied destination receives a numeric suffix. Moving a browser upload files the server's copy and leaves the original selected in the browser's file picker in place. The desktop organizer instead moves the actual source. [Naming rules and examples](SMART_RENAMING_GUIDE.md)

## Select a provider

Choosing Gemini, Anthropic or DeepSeek enables external classification and requires a provider key. Those modes send filenames, title and author metadata and available category paths. The separate opening-text option adds an excerpt for unclear filenames. With **Local rules**, text extraction and category ranking run entirely on this computer.

The server keeps the key in memory. For the same provider a blank key field retains the existing key. Switching providers clears it. A settings change clears the current review so the next preview uses the selected settings.

## Sign and download

1. Open **Sign PDFs** and upload a PNG signature.
2. Choose a preset or enter a page, range or list in **Sign only**. For example, enter `1,3-5` and put `4` in **Skip pages** to sign pages 1, 3 and 5.
3. Set size, rotation and opacity. Click or drag on the blank A4 preview, or use the horizontal and vertical margins. Select **Landscape preview** if appropriate. The image stays inside the sheet.
4. Upload the PDFs, run **Sign PDFs** and check the page counts. If no pages match, correct the selection and try again.
5. Download each successful result before the session expires. Check the image against the actual text in the copy.

The tool adds a visible image. [Placement, page ranges and CLI options](SIGNATURE_GUIDE.md)

Uploads and downloads use opaque session-specific IDs. Two inputs named `agreement.pdf` can produce separate downloads. Invalid or expired IDs require a new upload. On later requests the server evicts state idle for over 12 hours and attempts to delete its temporary files. Restarting the server also invalidates old sessions. Files already moved into the library stay there.

## Local HTTP API

| Endpoint | Purpose |
| --- | --- |
| `GET` or `POST /api/settings` | Read or set `ebooks_folder`, `provider`, `content_analysis` and a write-only `api_key`. Readback exposes `has_api_key`. |
| `POST /api/upload` | Multipart `files` returns upload IDs, names and sizes. |
| `POST /api/analyze` | Submit a `files` array with upload IDs. Receive proposed categories and filenames. |
| `POST /api/organize` | Submit selected IDs with `category` and `rename`. Inspect `moved_ids` and `failed` for item-level outcomes. |
| `GET /api/browse`, `/api/stats`, `/api/categories` | Read the library tree, organization statistics and category choices. |
| `POST /api/signature/upload-image` | Upload one multipart `signature` PNG. |
| `POST /api/signature/upload-pdfs` | Upload multipart `files` to obtain signing input IDs. |
| `POST /api/signature/process` | Send `files` and `config` with page and placement options. Successful results contain a `download_id`. |
| `GET /api/signature/download/<download_id>` | Download the signed PDF in the session that created it. |

For interface checks on two viewport sizes and paired operator tasks, see the [workflow audit](../audits/2026-12-01-document-workflows.md) and [research protocol](../research/WORKFLOW_EVALUATION.md).
