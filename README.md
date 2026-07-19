<div align="center">

<img src="assets/logo.png" width="96" alt="PDF InstaSign logo">

# PDF InstaSign

**Sign PDFs in seconds.** Open, click, done.

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

</div>

Every "free" PDF signing tool wants an account, a subscription, or your
document on their server. PDF InstaSign is one Python file that does the
one thing you actually need: put your signature and today's date on a PDF
and get on with your life. **No cloud. No accounts. Your documents never
leave your machine.**

![PDF InstaSign screenshot](assets/screenshot.png)

## Why you'll like it

- ⚡ **Two clicks per signature.** First click drops your signature, second
  click drops the date. A live ghost preview follows your mouse so you
  always know exactly what you're placing.
- ✍️ **Bring your real signature.** Point it at a photo or scan of your
  signature once — white backgrounds are stripped automatically, and it's
  remembered forever.
- 📝 **Arbitrary text too.** Names, "Approved", initials — the *Text…*
  button places any string wherever you click.
- 🖱️ **Frictionless navigation.** Scroll wheel or arrow keys to flip pages,
  Shift+scroll to resize the signature or text you're about to place,
  right-click (Ctrl+click on macOS) to remove a stamp, Ctrl/Cmd+Z to undo.
- 📎 **Right-click integration.** Windows Explorer, macOS Finder Quick
  Actions, and Linux "Open With" — right-click any PDF →
  *Sign with PDF InstaSign*.
- 🔒 **Safe by default.** Output is written as `<name>_signed.pdf` — the
  original file is never touched. Rotated scans come out perfectly upright.
- 🪶 **Genuinely slim.** One script, two dependencies (PyMuPDF + Pillow),
  runs on Windows, macOS, and Linux.

The result — a real ink-like signature stamped into the PDF:

![Signed output](assets/result.png)

## Quick start

```bash
git clone https://github.com/T-Ev/pdf_instasign.git
cd pdf_instasign
pip install -r requirements.txt
python pdf_instasign.py            # or:  python pdf_instasign.py contract.pdf
```

Requires Python 3.10+ with tkinter (bundled with the standard installers on
Windows/macOS; on Linux `sudo apt install python3-tk` or equivalent).

## Right-click menu integration (optional)

All three are per-user and need no admin rights.

### Windows

```powershell
powershell -ExecutionPolicy Bypass -File install_context_menu.ps1
```

On Windows 11 the entry lives under **Show more options** (Shift+right-click).
`uninstall_context_menu.ps1` removes it.

### macOS (Finder Quick Action)

1. Open **Automator** → New Document → **Quick Action**.
2. Set *Workflow receives current* to **PDF files** in **Finder**.
3. Add a **Run Shell Script** action and set *Pass input* to **as arguments**.
4. Replace the script body with (adjust the path to your clone):

   ```bash
   /usr/bin/env python3 "$HOME/pdf_instasign/pdf_instasign.py" "$1" &
   ```

5. Save as **Sign with PDF InstaSign**.

Now right-click any PDF → **Quick Actions** → *Sign with PDF InstaSign*.
To remove it, delete `~/Library/Services/Sign with PDF InstaSign.workflow`.

### Linux

```bash
bash install_context_menu_linux.sh
```

Adds **Open With → PDF InstaSign** on every desktop environment (via a
`.desktop` entry) and, on GNOME Files, a right-click **Scripts** entry.
The script prints the uninstall one-liner.

## How it works

1. Open a PDF (button, command-line argument, or right-click menu).
2. First time only: pick your signature image.
3. **Click** where the signature goes → **click** where the date goes.
   Repeat anywhere, on any page. Uncheck **Date** for signature-only mode.
4. Fine-tune with the **Size** slider or edit the date text freely.
5. **Save signed PDF.** Done — open it straight from the success dialog.

Settings are stored in `pdf_instasign.json` next to the script; the
processed signature is cached in `tmp/`. Both stay on your machine and are
git-ignored.

## Tests

```bash
pip install pytest
pytest
```

- `tests/test_stamp.py` — stamps generated PDFs at page rotations
  0°/90°/180°/270°, re-renders them, and pixel-checks that every signature,
  date, and text lands exactly where it was placed.
- `tests/test_gui.py` — drives the real tkinter UI through the full
  click-sign → click-date → text → undo → remove flow (needs a display).

## License

[MIT](LICENSE) — do whatever you like with it.
