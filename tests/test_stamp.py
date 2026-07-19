"""Verify stamp_pdf places the signature, date and arbitrary text exactly
where requested — on pages with rotation 0/90/180/270 — by rendering the
output and checking pixel positions."""
import sys
import tempfile
from pathlib import Path

import fitz
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pdf_instasign import stamp_pdf, date_width_pt, prepare_signature, DATE_FONT_PT

DATE = "07/16/2026"


def make_sig(path):
    """Red top-left quadrant, blue bottom-right — position AND orientation check."""
    sig = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
    for yy in range(50):
        for xx in range(100):
            sig.putpixel((xx, yy), (255, 0, 0, 255))
    for yy in range(50, 100):
        for xx in range(100, 200):
            sig.putpixel((xx, yy), (0, 0, 255, 255))
    sig.save(path)


def bbox_of(img, pred):
    xs, ys = [], []
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            if pred(px[x, y]):
                xs.append(x)
                ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def near(a, b, tol=4):
    return a is not None and abs(a - b) <= tol


@pytest.mark.parametrize("rot", [0, 90, 180, 270])
def test_placement(rot, tmp_path=None):
    tmp = Path(tmp_path) if tmp_path else Path(tempfile.mkdtemp())
    sig_png = tmp / "sig.png"
    make_sig(sig_png)

    src = tmp / "blank.pdf"
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.set_rotation(rot)
    doc.save(src)
    doc.close()

    out = tmp / "stamped.pdf"
    stamp_pdf(str(src), str(out), [
        dict(kind="sig", page=0, x=150, y=200, w=150, h=75),
        dict(kind="date", page=0, x=350, y=420, text=DATE),
        dict(kind="text", page=0, x=350, y=460, text="John Doe"),
    ], sig_png)

    doc = fitz.open(str(out))
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(1, 1))
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    doc.close()

    red = bbox_of(img, lambda p: p[0] > 180 and p[1] < 90 and p[2] < 90)
    blue = bbox_of(img, lambda p: p[2] > 180 and p[0] < 90 and p[1] < 90)
    crop = img.crop((0, 0, img.width, 445))
    dark = bbox_of(crop, lambda p: max(p) < 120)
    crop2 = img.crop((0, 445, img.width, img.height))
    txt = bbox_of(crop2, lambda p: max(p) < 120)
    txt = (txt[0], txt[1] + 445, txt[2], txt[3] + 445) if txt else None

    dw = date_width_pt(DATE)
    # signature: red quadrant at visible (150,200)-(225,237.5), blue at BR
    assert red and near(red[0], 150) and near(red[1], 200) \
        and near(red[2], 225) and near(red[3], 237), f"rot={rot} sig red {red}"
    assert blue and near(blue[0], 225) and near(blue[1], 237) \
        and near(blue[2], 300) and near(blue[3], 275), f"rot={rot} sig blue {blue}"
    assert dark and near(dark[0], 350, 6) and near(dark[2], 350 + dw, 8) \
        and 418 <= dark[1] <= 428 and dark[3] <= 420 + DATE_FONT_PT + 3, f"rot={rot} date {dark}"
    assert txt and near(txt[0], 350, 6) and 458 <= txt[1] <= 468 \
        and txt[3] <= 460 + DATE_FONT_PT + 3, f"rot={rot} text {txt}"


def test_white_removal_preserves_existing_transparency():
    """A signature can be partially transparent AND have an opaque white
    background (regression: such images were left untouched)."""
    tmp = Path(tempfile.mkdtemp())
    src = tmp / "sig.png"
    im = Image.new("RGBA", (60, 30), (255, 255, 255, 255))  # opaque white bg
    for x in range(10, 50):
        im.putpixel((x, 15), (20, 20, 120, 255))            # ink stroke
    im.putpixel((0, 0), (0, 0, 0, 0))                       # existing transparency
    im.save(src)
    out, _ = prepare_signature(str(src))
    a = out.getchannel("A")
    assert a.getpixel((5, 5)) == 0, "white background not stripped"
    assert a.getpixel((30, 15)) == 255, "ink stroke lost"
    assert a.getpixel((0, 0)) == 0, "existing transparency lost"


if __name__ == "__main__":
    for r in (0, 90, 180, 270):
        test_placement(r)
        print(f"rot={r}: PASS")
    test_white_removal_preserves_existing_transparency()
    print("white-removal: PASS")
    print("ALL PASS")
