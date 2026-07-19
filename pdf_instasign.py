#!/usr/bin/env python3
"""PDF InstaSign — minimal GUI to stamp a signature image + date onto a PDF.

Usage:  python pdf_instasign.py [file.pdf]
First left-click places the signature, second click places the date; repeat
as needed. Scroll to flip pages, Shift+scroll to resize what you're placing.
Right-click (Ctrl+click on macOS) a stamp to remove it, Ctrl/Cmd+Z undoes
the last one. "Save signed PDF" writes a copy.
"""
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

import fitz  # PyMuPDF
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from PIL import Image, ImageChops, ImageTk

APP_DIR = Path(__file__).resolve().parent
APP_NAME = "PDF InstaSign"
CONFIG_PATH = APP_DIR / "pdf_instasign.json"
TMP_DIR = APP_DIR / "tmp"
LOGO_PNG = APP_DIR / "assets" / "logo.png"
DATE_FONT_PT = 11
MAC = sys.platform == "darwin"


def open_file(path):
    """Open a file with the platform's default application."""
    if sys.platform == "win32":
        os.startfile(path)
    elif MAC:
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


# ----------------------------------------------------------------- config
def load_config():
    try:
        return json.loads(CONFIG_PATH.read_text("utf-8"))
    except Exception:
        return {}


def save_config(cfg):
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2), "utf-8")
    except Exception:
        pass


# ------------------------------------------------------- signature image
def prepare_signature(path):
    """Load signature image and make near-white pixels transparent so the
    stamp doesn't cover the document (existing transparency is preserved —
    images can be partially transparent yet still have a white background).
    Returns (PIL RGBA image, path of PNG to embed in the PDF)."""
    im = Image.open(path).convert("RGBA")
    im.thumbnail((1600, 1600))  # cap size — plenty for print, keeps UI snappy
    r, g, b, a = im.split()
    darkest = ImageChops.darker(ImageChops.darker(r, g), b)
    not_white = darkest.point(lambda v: 0 if v > 235 else 255)
    im.putalpha(ImageChops.darker(a, not_white))
    TMP_DIR.mkdir(exist_ok=True)
    tmp = TMP_DIR / "signature.png"
    im.save(tmp)
    return im, tmp


# ------------------------------------------------------------- stamping
def visible_to_unrotated_rect(page, rect):
    """Map a rect given in visible (rotated) page coords to the unrotated
    coordinate system that insert_image/insert_text expect."""
    if page.rotation == 0:
        return rect
    return fitz.Rect(rect) * page.derotation_matrix


def date_width_pt(text, fs=DATE_FONT_PT):
    return fitz.get_text_length(text, fontname="helv", fontsize=fs)


def stamp_pdf(src_path, out_path, items, sig_png):
    """Apply items and save. Each item is a dict with kind 'sig'
    (page, x, y, w, h) or 'date' (page, x, y, text); coordinates are in
    visible page points, x/y = top-left."""
    doc = fitz.open(src_path)
    for it in items:
        page = doc[it["page"]]
        rot = page.rotation
        if it["kind"] == "sig":
            rect = fitz.Rect(it["x"], it["y"], it["x"] + it["w"], it["y"] + it["h"])
            page.insert_image(
                visible_to_unrotated_rect(page, rect),
                filename=str(sig_png),
                keep_proportion=True,
                rotate=rot,
            )
        else:
            fs = it.get("fs", DATE_FONT_PT)
            # insert_text wants the text baseline; helv ascent ~0.8em
            pt = fitz.Point(it["x"], it["y"] + 0.8 * fs)
            if rot:
                pt = pt * page.derotation_matrix
            page.insert_text(
                pt, it["text"], fontsize=fs,
                fontname="helv", color=(0, 0, 0), rotate=rot,
            )
    doc.save(out_path)
    doc.close()


# ------------------------------------------------------------------ GUI
class App:
    def __init__(self, root, pdf_path=None):
        self.root = root
        root.title(APP_NAME)
        root.geometry("980x760")
        try:
            root.state("zoomed")            # maximize: Windows, some Linux WMs
        except tk.TclError:
            try:
                root.attributes("-zoomed", True)  # other Linux WMs
            except tk.TclError:
                pass                        # macOS: keep default size
        try:
            self._logo = tk.PhotoImage(file=str(LOGO_PNG))
            root.iconphoto(True, self._logo)
        except Exception:
            pass

        self.cfg = load_config()
        self.doc = None
        self.pdf_path = None
        self.page_no = 0
        self.zoom = 1.0
        self.img_ox = self.img_oy = 0
        self.items = []           # placed stamps: kind 'sig', 'date' or 'text'
        self.pending = "sig"      # what the next click places
        self.pending_text = ""    # text for a pending 'text' placement
        self.resume_pending = "sig"  # sig/date state to return to after text
        self.sig_im = None        # PIL RGBA original
        self.sig_png = None       # processed PNG path for embedding
        self._sig_cache = {}      # (w, h, alpha) -> PhotoImage
        self._resize_job = None
        self._last_mouse = None
        self.font_pt = int(self.cfg.get("text_pt", DATE_FONT_PT))

        # ---- toolbar
        bar = ttk.Frame(root, padding=4)
        bar.pack(side="top", fill="x")
        ttk.Button(bar, text="Open PDF…", command=self.open_pdf).pack(side="left")
        ttk.Button(bar, text="Signature…", command=self.choose_sig).pack(side="left", padx=(4, 12))

        ttk.Button(bar, text="◀", width=3, command=lambda: self.goto(self.page_no - 1)).pack(side="left")
        self.page_lbl = ttk.Label(bar, text="– / –", width=9, anchor="center")
        self.page_lbl.pack(side="left")
        ttk.Button(bar, text="▶", width=3, command=lambda: self.goto(self.page_no + 1)).pack(side="left", padx=(0, 12))

        ttk.Label(bar, text="Size").pack(side="left")
        self.size_var = tk.IntVar(value=int(self.cfg.get("sig_width", 150)))
        tk.Scale(bar, from_=60, to=300, orient="horizontal", variable=self.size_var,
                 showvalue=False, length=110, command=lambda _e: self.redraw_overlays()).pack(side="left", padx=(2, 12))

        self.date_on = tk.BooleanVar(value=self.cfg.get("date_on", True))
        ttk.Checkbutton(bar, text="Date:", variable=self.date_on,
                        command=self.on_date_toggle).pack(side="left")
        self.date_var = tk.StringVar(value=datetime.date.today().strftime(
            self.cfg.get("date_fmt", "%m/%d/%Y")))
        e = ttk.Entry(bar, textvariable=self.date_var, width=12)
        e.pack(side="left", padx=(2, 12))
        e.bind("<KeyRelease>", lambda _e: self.redraw_overlays())

        ttk.Button(bar, text="Text…", command=self.add_text).pack(side="left", padx=(0, 12))

        ttk.Button(bar, text="Save signed PDF", command=self.save).pack(side="right")

        # ---- canvas
        self.canvas = tk.Canvas(root, bg="#606060", highlightthickness=0, cursor="tcross")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self.on_click)
        # right-click is Button-2 on macOS aqua Tk, Button-3 elsewhere
        self.canvas.bind("<Button-2>", self.on_rclick)
        self.canvas.bind("<Button-3>", self.on_rclick)
        if MAC:
            self.canvas.bind("<Control-Button-1>", self.on_rclick)
        self.canvas.bind("<Motion>", self.on_motion)
        self.canvas.bind("<Leave>", lambda _e: self.canvas.delete("ghost"))
        self.canvas.bind("<Configure>", self.on_resize)
        self._wheel_acc = 0
        self.canvas.bind("<MouseWheel>", self.on_wheel)          # Windows / macOS
        self.canvas.bind("<Button-4>", lambda _e: self.goto(self.page_no - 1))  # Linux
        self.canvas.bind("<Button-5>", lambda _e: self.goto(self.page_no + 1))
        # horizontal scroll (Shift+wheel) resizes what you're placing
        self.canvas.bind("<Shift-MouseWheel>", self.on_hwheel)
        self.canvas.bind("<Shift-Button-4>", lambda _e: self.resize_pending(+1))
        self.canvas.bind("<Shift-Button-5>", lambda _e: self.resize_pending(-1))
        root.bind("<Left>", lambda _e: self.goto(self.page_no - 1))
        root.bind("<Right>", lambda _e: self.goto(self.page_no + 1))
        root.bind("<Command-z>" if MAC else "<Control-z>", lambda _e: self.undo())
        root.bind("<Escape>", lambda _e: self.cancel_text())
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        # ---- status bar
        self.status = ttk.Label(root, padding=(6, 3), text="Open a PDF to begin.")
        self.status.pack(side="bottom", fill="x")

        # restore signature
        sp = self.cfg.get("sig_path")
        if sp and Path(sp).is_file():
            self.load_sig(sp)
        if pdf_path:
            root.after(50, lambda: self.load_pdf(pdf_path))

    # ------------------------------------------------------------ files
    def open_pdf(self):
        p = filedialog.askopenfilename(title="Open PDF", filetypes=[("PDF files", "*.pdf")])
        if p:
            self.load_pdf(p)

    def load_pdf(self, path):
        try:
            doc = fitz.open(path)
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Could not open PDF:\n{exc}")
            return
        if self.doc:
            self.doc.close()
        self.doc, self.pdf_path = doc, path
        self.page_no, self.items = 0, []
        self.pending = self.resume_pending = "sig"
        self.root.title(f"{APP_NAME} — {Path(path).name}")
        self.render()
        if not self.sig_im:
            self.hint("Now pick your signature image (Signature… button).")
            self.choose_sig()
        else:
            self.hint("Click where you want to sign. Right-click a stamp to remove it.")

    def choose_sig(self):
        p = filedialog.askopenfilename(
            title="Choose signature image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.bmp"), ("All files", "*.*")])
        if p:
            self.load_sig(p)

    def load_sig(self, path):
        try:
            self.sig_im, self.sig_png = prepare_signature(path)
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Could not load signature image:\n{exc}")
            return
        self.cfg["sig_path"] = path
        self._sig_cache.clear()
        save_config(self.cfg)
        self.redraw_overlays()
        if self.doc:
            self.hint("Click where you want to sign. Right-click a stamp to remove it.")

    # -------------------------------------------------------- rendering
    def render(self):
        if not self.doc:
            return
        self.canvas.delete("all")
        page = self.doc[self.page_no]
        cw = max(self.canvas.winfo_width(), 100)
        ch = max(self.canvas.winfo_height(), 100)
        pr = page.rect
        self.zoom = min((cw - 16) / pr.width, (ch - 16) / pr.height, 3.0)
        pix = page.get_pixmap(matrix=fitz.Matrix(self.zoom, self.zoom))
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        self._page_photo = ImageTk.PhotoImage(img)
        self.img_ox = (cw - pix.width) // 2
        self.img_oy = (ch - pix.height) // 2
        self.canvas.create_image(self.img_ox, self.img_oy, anchor="nw",
                                 image=self._page_photo, tags="page")
        self.page_lbl.config(text=f"{self.page_no + 1} / {len(self.doc)}")
        self.redraw_overlays()

    def sig_dims_pt(self):
        w = self.size_var.get()
        h = w * self.sig_im.height / self.sig_im.width
        return w, h

    def text_dims_pt(self, text, fs=None):
        fs = fs or self.font_pt
        return date_width_pt(text or " ", fs), fs

    def date_dims_pt(self, fs=None):
        return self.text_dims_pt(self.date_var.get().strip() or "00/00/0000", fs)

    def redraw_overlays(self):
        self.canvas.delete("stamp")
        if not self.doc:
            return
        for it in self.items:
            if it["page"] != self.page_no:
                continue
            if it["kind"] == "sig":
                self._draw_sig(it["x"], it["y"], it["w"], it["h"], tag="stamp", alpha=255)
            elif it["kind"] == "date":
                self._draw_text(it["x"], it["y"], self.date_var.get().strip(),
                                tag="stamp", ghost=False, fs=it.get("fs"))
            else:
                self._draw_text(it["x"], it["y"], it["text"], tag="stamp",
                                ghost=False, fs=it.get("fs"))

    def _draw_sig(self, x, y, w, h, tag, alpha):
        z = self.zoom
        pw, ph = max(1, int(w * z)), max(1, int(h * z))
        key = (pw, ph, alpha)
        ph_img = self._sig_cache.get(key)
        if ph_img is None:
            if len(self._sig_cache) > 32:  # bound growth during slider drags
                self._sig_cache.clear()
            im = self.sig_im.resize((pw, ph), Image.LANCZOS)
            if alpha < 255:
                im.putalpha(im.getchannel("A").point(lambda v: v * alpha // 255))
            ph_img = self._sig_cache[key] = ImageTk.PhotoImage(im)
        self.canvas.create_image(self.img_ox + x * z, self.img_oy + y * z,
                                 anchor="nw", image=ph_img, tags=tag)

    def _draw_text(self, x, y, text, tag, ghost, fs=None):
        z = self.zoom
        px = max(6, int((fs or self.font_pt) * z))
        self.canvas.create_text(self.img_ox + x * z, self.img_oy + y * z,
                                anchor="nw", text=text,
                                font=("Helvetica", -px),
                                fill="gray35" if ghost else "black", tags=tag)

    # ------------------------------------------------------ interaction
    def canvas_to_pdf(self, ex, ey):
        return (ex - self.img_ox) / self.zoom, (ey - self.img_oy) / self.zoom

    def _item_dims(self, it):
        if it["kind"] == "sig":
            return it["w"], it["h"]
        if it["kind"] == "date":
            return self.date_dims_pt(it.get("fs"))
        return self.text_dims_pt(it["text"], it.get("fs"))

    def on_click(self, ev):
        if not self.doc:
            return
        x, y = self.canvas_to_pdf(ev.x, ev.y)
        pr = self.doc[self.page_no].rect
        if self.pending == "text":
            w, h = self.text_dims_pt(self.pending_text)
            x = min(max(x - w / 2, 0), pr.width - w)
            y = min(max(y - h / 2, 0), pr.height - h)
            self.items.append(dict(kind="text", page=self.page_no, x=x, y=y,
                                   text=self.pending_text, fs=self.font_pt))
            self.pending = self.resume_pending
            self.hint("Text placed.")
        elif self.pending == "date":
            w, h = self.date_dims_pt()
            x = min(max(x - w / 2, 0), pr.width - w)   # click = centre
            y = min(max(y - h / 2, 0), pr.height - h)
            self.items.append(dict(kind="date", page=self.page_no, x=x, y=y,
                                   fs=self.font_pt))
            self.pending = "sig"
            self.hint("Date placed. Click to place another signature, or save.")
        else:
            if not self.sig_im:
                self.choose_sig()
                return
            w, h = self.sig_dims_pt()
            x = min(max(x - w / 2, 0), pr.width - w)
            y = min(max(y - h / 2, 0), pr.height - h)
            self.items.append(dict(kind="sig", page=self.page_no, x=x, y=y, w=w, h=h))
            if self.date_on.get():
                self.pending = "date"
                self.hint("Signature placed — now click where the date should go.")
            else:
                self.hint("Signature placed. Save when ready.")
        self.redraw_overlays()

    def on_rclick(self, ev):
        x, y = self.canvas_to_pdf(ev.x, ev.y)
        for it in reversed(self.items):
            w, h = self._item_dims(it)
            if it["page"] == self.page_no and it["x"] <= x <= it["x"] + w \
                    and it["y"] <= y <= it["y"] + h:
                last = it is self.items[-1]
                self.items.remove(it)
                if last:
                    self._rearm(it)
                self.redraw_overlays()
                self.hint(f"{it['kind'].capitalize()} removed.")
                return

    def _rearm(self, it):
        """After removing the last item, make the next click re-place its kind."""
        if it["kind"] == "text":
            self.pending_text = it["text"]
            if self.pending != "text":
                self.resume_pending = self.pending
        self.pending = it["kind"]

    def undo(self):
        if self.items:
            it = self.items.pop()
            self._rearm(it)
            self.redraw_overlays()
            self.hint("Undone.")

    def add_text(self):
        if not self.doc:
            messagebox.showinfo(APP_NAME, "Open a PDF first.")
            return
        s = simpledialog.askstring("Place text", "Text to place:", parent=self.root)
        if s and s.strip():
            self.pending_text = s.strip()
            if self.pending != "text":
                self.resume_pending = self.pending
            self.pending = "text"
            self.hint("Click where the text should go (Esc to cancel).")

    def cancel_text(self):
        if self.pending == "text":
            self.pending = self.resume_pending
            self.canvas.delete("ghost")
            self.hint("Text placement cancelled.")

    def on_date_toggle(self):
        if not self.date_on.get():
            if self.pending == "date":
                self.pending = "sig"
            if self.resume_pending == "date":
                self.resume_pending = "sig"
        self.redraw_overlays()

    def on_motion(self, ev):
        self._last_mouse = (ev.x, ev.y)
        self.canvas.delete("ghost")
        if not self.doc:
            return
        x, y = self.canvas_to_pdf(ev.x, ev.y)
        if self.pending == "text":
            w, h = self.text_dims_pt(self.pending_text)
            self._draw_text(x - w / 2, y - h / 2, self.pending_text, tag="ghost", ghost=True)
        elif self.pending == "date":
            w, h = self.date_dims_pt()
            self._draw_text(x - w / 2, y - h / 2, self.date_var.get().strip(),
                            tag="ghost", ghost=True)
        elif self.sig_im:
            w, h = self.sig_dims_pt()
            self._draw_sig(x - w / 2, y - h / 2, w, h, tag="ghost", alpha=110)

    def on_hwheel(self, ev):
        self.resize_pending(1 if ev.delta > 0 else -1)

    def resize_pending(self, direction):
        """Shift+scroll: grow/shrink whatever the next click will place."""
        if self.pending in ("date", "text"):
            self.font_pt = min(max(self.font_pt + direction, 6), 36)
        else:
            self.size_var.set(min(max(self.size_var.get() + direction * 6, 60), 300))
        self.redraw_overlays()
        if self._last_mouse:  # live-update the ghost under the cursor
            self.on_motion(type("E", (), {"x": self._last_mouse[0],
                                          "y": self._last_mouse[1]}))

    def on_wheel(self, ev):
        # one page per wheel notch (delta ±120 on Windows); macOS trackpads
        # report small continuous deltas, so accumulate to a lower threshold
        self._wheel_acc += ev.delta
        threshold = 5 if MAC else 120
        if abs(self._wheel_acc) >= threshold:
            self.goto(self.page_no + (1 if self._wheel_acc < 0 else -1))
            self._wheel_acc = 0

    def on_resize(self, _ev):
        if self._resize_job:
            self.root.after_cancel(self._resize_job)
        self._resize_job = self.root.after(120, self.render)

    def goto(self, n):
        if self.doc and 0 <= n < len(self.doc):
            self.page_no = n
            self.render()

    def hint(self, text):
        self.status.config(text=text)

    # ------------------------------------------------------------- save
    def save(self):
        if not self.doc:
            messagebox.showinfo(APP_NAME, "Open a PDF first.")
            return
        if not self.items:
            messagebox.showinfo(APP_NAME, "Click on the page to place your signature first.")
            return
        src = Path(self.pdf_path)
        out = filedialog.asksaveasfilename(
            title="Save signed PDF", defaultextension=".pdf",
            initialdir=str(src.parent), initialfile=f"{src.stem}_signed.pdf",
            filetypes=[("PDF files", "*.pdf")])
        if not out:
            return
        if Path(out).resolve() == src.resolve():
            messagebox.showerror(APP_NAME, "Please choose a different name — "
                                 "overwriting the original is not allowed.")
            return
        date_text = self.date_var.get().strip()
        items = [dict(it, text=date_text) if it["kind"] == "date" else dict(it)
                 for it in self.items if not (it["kind"] == "date" and not date_text)]
        try:
            stamp_pdf(self.pdf_path, out, items, self.sig_png)
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Saving failed:\n{exc}")
            return
        self.save_settings()
        if messagebox.askyesno(APP_NAME, f"Saved:\n{out}\n\nOpen it now?"):
            open_file(out)

    def save_settings(self):
        self.cfg["sig_width"] = self.size_var.get()
        self.cfg["date_on"] = self.date_on.get()
        self.cfg["text_pt"] = self.font_pt
        save_config(self.cfg)

    def on_close(self):
        self.save_settings()
        self.root.destroy()


def main():
    if sys.platform == "win32":
        try:  # crisp text on high-DPI displays
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    pdf = sys.argv[1] if len(sys.argv) > 1 and Path(sys.argv[1]).suffix.lower() == ".pdf" else None
    App(root, pdf)
    root.mainloop()


if __name__ == "__main__":
    main()
