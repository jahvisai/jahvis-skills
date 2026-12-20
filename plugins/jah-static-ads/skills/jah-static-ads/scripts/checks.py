"""Pixel checks for a finished ad page. No packages needed (Pillow is used only if it happens to be installed).

1. Contrast: every text block is compared with the REAL pixels behind it (a picture of the page drawn with the text hidden).
   WCAG: 4.5 to 1 for small text, 3 to 1 for large text. On a phone the 1440 px canvas shows at about 27% size, so
   "large" here means 88 px, or 69 px in bold (that is 24 px or 18.7 px bold on the phone).
2. Product box: where the product sits on each picture. Mapped onto the canvas, the words must never cross it, and the
   whole product must stay inside the frame (unless the shot is a planned close-up).
"""
from __future__ import annotations

import re
import struct
import zlib

LARGE_PX = 88
LARGE_BOLD_PX = 69


# ---------- reading pictures ----------

def image_size(path):
    """Width and height of a PNG or JPEG."""
    with open(path, "rb") as f:
        head = f.read(24)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", head[16:24])
        if head[:2] == b"\xff\xd8":
            f.seek(2)
            while True:
                b = f.read(1)
                while b and b != b"\xff":
                    b = f.read(1)
                m = f.read(1)
                while m == b"\xff":
                    m = f.read(1)
                if not m:
                    break
                if m[0] in range(0xC0, 0xD0) and m[0] not in (0xC4, 0xC8, 0xCC):
                    f.read(3)
                    h, w = struct.unpack(">HH", f.read(4))
                    return w, h
                ln = struct.unpack(">H", f.read(2))[0]
                f.seek(ln - 2, 1)
    raise ValueError(f"cannot read the size of {path}")


def read_png_rows(path):
    """(width, height, rows) where rows[y] is bytes of R,G,B per pixel."""
    try:
        from PIL import Image  # type: ignore
        im = Image.open(path).convert("RGB")
        w, h = im.size
        raw = im.tobytes()
        return w, h, [raw[y * w * 3:(y + 1) * w * 3] for y in range(h)]
    except ImportError:
        pass
    data = open(path, "rb").read()
    pos, idat, w = 8, b"", 0
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, bd, ct, _, _, il = struct.unpack(">IIBBBBB", body)
        elif typ == b"IDAT":
            idat += body
    if bd != 8 or il != 0 or ct not in (2, 6):
        raise ValueError("unsupported PNG (need 8-bit RGB or RGBA, not interlaced)")
    bpp = 3 if ct == 2 else 4
    stride = w * bpp
    raw = zlib.decompress(idat)
    rows, prev = [], bytearray(stride)
    for y in range(h):
        off = y * (stride + 1)
        f = raw[off]
        line = bytearray(raw[off + 1:off + 1 + stride])
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = line
        rows.append(bytes(line) if bpp == 3 else bytes(v for i in range(0, stride, 4) for v in line[i:i + 3]))
    return w, h, rows


# ---------- contrast ----------

def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(rgb):
    return 0.2126 * _lin(rgb[0]) + 0.7152 * _lin(rgb[1]) + 0.0722 * _lin(rgb[2])


def ratio(rgb1, rgb2):
    a, b = luminance(rgb1), luminance(rgb2)
    if a < b:
        a, b = b, a
    return (a + 0.05) / (b + 0.05)


def css_color(text):
    nums = [float(x) for x in re.findall(r"[\d.]+", text or "")]
    if len(nums) < 3:
        return 0.0, 0.0, 0.0, 1.0
    return nums[0], nums[1], nums[2], (nums[3] if len(nums) > 3 else 1.0)


def is_large(fs, fw):
    return fs >= LARGE_PX or (fw >= 700 and fs >= LARGE_BOLD_PX)


def contrast_problems(items, png_path, W, H, label=""):
    """items: the text runs the page reported (x, y, w, h, c, fs, fw, o, t). Returns a list of plain-words problems."""
    pw, ph, rows = read_png_rows(png_path)
    k = pw / float(W)
    probs = []
    for it in items:
        x0, y0 = max(0, int(it["x"] * k)), max(0, int(it["y"] * k))
        x1, y1 = min(pw, int((it["x"] + it["w"]) * k) + 1), min(ph, int((it["y"] + it["h"]) * k) + 1)
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        r, g, b, a = css_color(it["c"])
        a *= it.get("o", 1.0)
        sx, sy = max(1, (x1 - x0) // 24), max(1, (y1 - y0) // 8)
        ratios = []
        for y in range(y0, y1, sy):
            row = rows[y]
            for x in range(x0, x1, sx):
                bg = (row[x * 3], row[x * 3 + 1], row[x * 3 + 2])
                fg = (r * a + bg[0] * (1 - a), g * a + bg[1] * (1 - a), b * a + bg[2] * (1 - a))
                ratios.append(ratio(fg, bg))
        if not ratios:
            continue
        ratios.sort()
        worst = ratios[max(0, int(len(ratios) * 0.10) - 1)]    # the weakest 10% of spots behind the words
        need = 3.0 if is_large(it["fs"], it["fw"]) else 4.5
        if worst < need:
            probs.append(f"{label}text '{it['t']}' has contrast {worst:.1f} to 1, needs {need:g} to 1 ({'large' if need == 3 else 'small'} text)")
    return probs


# ---------- product box ----------

def _pct(pair):
    nums = re.findall(r"-?[\d.]+", str(pair))
    if len(nums) < 2:
        return 0.5, 0.38
    return float(nums[0]) / 100.0, float(nums[1]) / 100.0


def map_box(box, src_wh, rect, focus_pos):
    """Box in fractions of the source picture -> pixels on the canvas, for a picture drawn with CSS 'cover' into rect.
    Returns (canvas_box, cut_off) where cut_off is True when part of the product falls outside the frame."""
    sw, sh = src_wh
    rx, ry, rw, rh = rect
    k = max(rw / float(sw), rh / float(sh))
    dw, dh = sw * k, sh * k
    fx, fy = _pct(focus_pos)
    ox, oy = (rw - dw) * fx, (rh - dh) * fy
    cb = [rx + ox + box[0] * dw, ry + oy + box[1] * dh, rx + ox + box[2] * dw, ry + oy + box[3] * dh]
    tol = 3
    cut = cb[0] < rx - tol or cb[1] < ry - tol or cb[2] > rx + rw + tol or cb[3] > ry + rh + tol
    return cb, cut


def box_valid(box):
    return (isinstance(box, (list, tuple)) and len(box) == 4 and all(isinstance(v, (int, float)) for v in box)
            and 0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1)


def touches_edge(box, margin=0.004):
    return box[0] <= margin or box[1] <= margin or box[2] >= 1 - margin or box[3] >= 1 - margin
