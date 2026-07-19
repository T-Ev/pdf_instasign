"""GUI smoke test (needs a display): two-click sign/date flow, arbitrary
text placement, removal, undo, and pending-state transitions."""
import sys
import tempfile
import tkinter as tk
from pathlib import Path

import fitz
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pdf_instasign


def test_gui_flow():
    tmp = Path(tempfile.mkdtemp())
    # keep the developer's real settings out of the test run
    pdf_instasign.CONFIG_PATH = tmp / "config.json"
    pdf = tmp / "blank.pdf"
    doc = fitz.open()
    doc.new_page(width=612, height=792)
    doc.save(pdf)
    doc.close()

    # opaque white-background signature (exercises white-removal)
    sig_path = tmp / "sig_white_bg.png"
    im = Image.new("RGB", (300, 120), "white")
    for x in range(30, 270):
        im.putpixel((x, 60), (20, 20, 140))
    im.save(sig_path)

    root = tk.Tk()
    app = pdf_instasign.App(root)  # no pdf arg: load deterministically below
    for _ in range(5):
        root.update()
    app.load_sig(str(sig_path))
    app.load_pdf(str(pdf))
    root.update()
    assert app.doc is not None
    assert app.sig_im is not None
    assert app.sig_im.getchannel("A").getextrema()[0] == 0, "white bg kept"

    cx = app.canvas.winfo_width() // 2
    cy = app.canvas.winfo_height() // 2

    # click 1 = signature, click 2 = date
    assert app.pending == "sig"
    app.canvas.event_generate("<Button-1>", x=cx, y=cy)
    root.update()
    assert [i["kind"] for i in app.items] == ["sig"]
    assert app.pending == "date"
    app.canvas.event_generate("<Motion>", x=cx + 40, y=cy + 40)  # date ghost
    app.canvas.event_generate("<Button-1>", x=cx + 80, y=cy + 80)
    root.update()
    assert [i["kind"] for i in app.items] == ["sig", "date"]
    assert app.pending == "sig"

    # undo re-arms the date
    app.undo()
    assert app.pending == "date"

    # right-click removes a placed date
    app.canvas.event_generate("<Button-1>", x=cx + 80, y=cy + 80)
    root.update()
    d = app.items[-1]
    z, ox, oy = app.zoom, app.img_ox, app.img_oy
    dw, dh = app.date_dims_pt()
    app.canvas.event_generate("<Button-3>", x=int(ox + (d["x"] + dw / 2) * z),
                              y=int(oy + (d["y"] + dh / 2) * z))
    root.update()
    assert [i["kind"] for i in app.items] == ["sig"]
    assert app.pending == "date"

    # arbitrary text interrupts, then flow resumes
    app.pending_text = "John Doe"       # what the Text… dialog would set
    app.resume_pending = app.pending
    app.pending = "text"
    app.canvas.event_generate("<Motion>", x=cx, y=cy)  # text ghost
    app.canvas.event_generate("<Button-1>", x=cx + 120, y=cy + 120)
    root.update()
    assert app.items[-1]["kind"] == "text"
    assert app.items[-1]["text"] == "John Doe"
    assert app.pending == "date", "flow did not resume"

    # undo of text re-arms it; Esc cancels back
    app.undo()
    assert app.pending == "text" and app.pending_text == "John Doe"
    app.cancel_text()
    assert app.pending == "date"

    # Shift+scroll: date/text pending resizes font, sig pending resizes signature
    f0 = app.font_pt
    app.resize_pending(+1)
    assert app.font_pt == f0 + 1
    app.resize_pending(-1)
    assert app.font_pt == f0
    saved_pending, app.pending = app.pending, "sig"
    w0 = app.size_var.get()
    app.resize_pending(+1)
    assert app.size_var.get() == w0 + 6
    app.resize_pending(-1)
    assert app.size_var.get() == w0
    app.pending = saved_pending

    # date checkbox off -> clicks place signatures only
    app.date_on.set(False)
    app.on_date_toggle()
    assert app.pending == "sig"
    app.canvas.event_generate("<Button-1>", x=cx - 100, y=cy - 100)
    root.update()
    assert [i["kind"] for i in app.items] == ["sig", "sig"]

    app.goto(5)  # out of range must not crash
    root.destroy()


if __name__ == "__main__":
    test_gui_flow()
    print("GUI SMOKE TEST PASS")
