# <img src="assets/logo.png" width="36" align="top"> PDF InstaSign

**Sign PDFs in seconds.** A super-slim desktop tool to sign and date PDF documents.
One Python file, two clicks per signature, no cloud, no accounts — your
documents never leave your machine.

## Features

- **Two-click signing** — first click places your signature, second click
  places the date. Repeat on any page. A ghost preview follows your mouse.
- **Arbitrary text** — the *Text…* button places any text (name, "Approved",
  etc.) wherever you click, then the sign/date flow resumes.
- **Signature image handling** — point it at a photo/scan of your signature
  once; white backgrounds are made transparent automatically and the choice
  is remembered.
- **Windows Explorer integration** — right-click any PDF → *Sign with PDF
  InstaSign*.
- **Safe by default** — output is written as `<name>_signed.pdf`; the
  original file is never modified. Rotated (scanned) pages are handled
  correctly.

## Install

Requires Python 3.10+ with tkinter (included in the standard Windows installer).

```
git clone https://github.com/T-Ev/pdf_instasign.git
cd pdf_instasign
pip install -r requirements.txt
```

Optional — add the Explorer right-click entry (current user, no admin):

```
powershell -ExecutionPolicy Bypass -File install_context_menu.ps1
```

On Windows 11 the entry appears under **Show more options** (Shift+right-click).
Remove it anytime with `uninstall_context_menu.ps1`.

## Use

```
python pdf_instasign.py [file.pdf]
```

1. First time: pick your signature image (PNG/JPG of your signature).
2. **Click** where the signature goes, **click again** where the date goes.
   Uncheck **Date** to place signatures only.
3. **Text…** places arbitrary text (**Esc** cancels placement).
4. **Right-click** a stamp removes it; **Ctrl+Z** undoes the last one.
5. Adjust the **Size** slider or the date text in the toolbar as needed.
6. **Save signed PDF**.

Settings live in `pdf_instasign.json` next to the script; the processed
signature is cached in `tmp/`. Both are local-only and git-ignored.

## Tests

```
pip install pytest
pytest
```

`tests/test_stamp.py` renders stamped output and pixel-checks placement on
pages rotated 0/90/180/270°. `tests/test_gui.py` drives the tkinter UI
(needs a display).

## License

[MIT](LICENSE)
