# Install Chwezi PDF Suite from source

Use Python 3.11 or later. The quality workflow tests Python 3.11 and 3.12.
Run the following commands from a terminal. If you already have a checkout, open
its root folder and start with the virtual environment.

```sh
git clone https://github.com/peterbamuhigire/Chwezi-PDF-Suite.git
cd Chwezi-PDF-Suite
python -m venv .venv
```

Activate the environment for your shell.

| Shell | Command |
| --- | --- |
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Windows Command Prompt | `.venv\Scripts\activate.bat` |
| macOS or Linux | `source .venv/bin/activate` |

## Install and open the suite

```sh
python -m pip install -e ".[suite]"
python index-app.py
```

The launcher opens **Organize PDFs**, **Sign PDFs** and **Convert to Markdown**.
The `suite` extra also installs the local Flask interface and watch mode. The
launcher needs Tk and a graphical session. Run `python -m tkinter` to check that
a test window opens. If Tk is missing, install the Tk support for your Python
distribution. The command-line signer can run without a graphical session.

## Choose a smaller installation

Run the command for the features you need. Keep the checkout for the top-level
scripts and the desktop assets.

| Task | Install | Check |
| --- | --- | --- |
| Sign PDFs only | `python -m pip install -e ".[sign]"` | `python pdf_signature.py --help` |
| Extract Markdown | `python -m pip install -e ".[extract]"` | `chwezi capabilities` |
| Develop and test all tools | `python -m pip install -e ".[dev,suite]"` | `python -m pytest` |

The `desktop` and `web` extras are for other interface dependencies. Use `suite`
for the current launcher and Flask app. For legacy `.doc` files, install LibreOffice
or use Microsoft Word on Windows with `python -m pip install -e ".[suite,office]"`.
Run `chwezi capabilities` to see which conversions work on your machine.

## Reproduce the locked environment with uv

From the repository root, run `uv sync --locked --extra suite --extra dev`.
Activate the resulting `.venv` as above, then run `python index-app.py`.
The [Windows packaging guide](docs/guides/DESKTOP_DISTRIBUTION.md) covers the
separate verification build.

## Check the installation

- **Signer** — open `python pdf_signature.py`, select a PNG and a disposable PDF,
  enter `1` in **Sign only** and save a copy. Check the first page.
- **Browser** — run `python web_interface.py` and open
  [the local app](http://127.0.0.1:5000). Stop the server with Ctrl+C.
- **Conversion** — run `chwezi version` and `chwezi capabilities`.

If a command cannot find a module, check `python -c "import sys; print(sys.executable)"`
and install the relevant extra in that same environment. Applications do not
install missing dependencies at runtime.

[Getting started](docs/guides/GET_STARTED.md) · [Dependency details](docs/reference/DEPENDENCIES.md)
