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


# ---------- where the words go beside a person ----------
# A person is not a rectangle: an arm reaches out, a head sits above the shoulders. So the subject is kept as a short list of boxes
# (fractions of the picture), and the words go in the largest empty rectangle that touches none of them.

SIDE_WORDS = (("right", ("right",)), ("left", ("left",)), ("top", ("top", "above", "upper")), ("bottom", ("bottom", "below", "lower", "under")))
COMPOSE_SIDE = {"right": "left", "left": "right", "low": "top", "high": "bottom"}      # where the subject is -> where the words go


def boxes_of(value) -> list:
    """The subject boxes saved for a picture: one box [x0, y0, x1, y1] or a list of them. Returns a list of valid boxes (may be empty)."""
    if box_valid(value):
        return [list(value)]
    if isinstance(value, (list, tuple)) and value and all(box_valid(b) for b in value):
        return [list(b) for b in value]
    return []


def union(boxes) -> list:
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def wanted_side(compose, words_at="") -> str:
    """The side the shot was composed to leave empty: what spec.words_at says, else the opposite of shot.compose. Empty when neither says."""
    words = re.findall(r"[a-z]+", str(words_at or "").lower())
    for side, keys in SIDE_WORDS:
        if any(k in words for k in keys):
            return side
    return COMPOSE_SIDE.get(str(compose or ""), "")


def text_zones(cboxes, safe, gap: int, want: str = "") -> list:
    """The empty rectangles beside the subject, as places for the whole text block. cboxes are the subject boxes in canvas pixels, safe is
    (left, top, width, height). Returns [{"side", "rect": [x0, y0, x1, y1]}], best first: the largest empty rectangle inside the safe box
    that keeps `gap` pixels away from every subject box, with the side the shot was composed for preferred. Too small for words: left out."""
    sl, st, sw, sh = safe
    sr, sb = sl + sw, st + sh
    live = [b for b in cboxes if b[0] < sr and b[2] > sl and b[1] < sb and b[3] > st]
    if not live:                                  # the subject is outside the safe box: the whole safe box is free
        return [{"side": want or "top", "rect": [float(sl), float(st), float(sr), float(sb)]}]
    fat = [[b[0] - gap, b[1] - gap, b[2] + gap, b[3] + gap] for b in live]
    xs = sorted({sl, sr} | {min(max(v, sl), sr) for b in fat for v in (b[0], b[2])})
    ys = sorted({st, sb} | {min(max(v, st), sb) for b in fat for v in (b[1], b[3])})
    u = union(live)
    ux, uy = (u[0] + u[2]) / 2.0, (u[1] + u[3]) / 2.0
    found = []
    for i, x0 in enumerate(xs):
        for x1 in xs[i + 1:]:
            w = x1 - x0
            if w < sw * 0.34:
                continue
            for j, y0 in enumerate(ys):
                for y1 in ys[j + 1:]:
                    h = y1 - y0
                    if h < sh * 0.2:
                        continue
                    if any(x0 < b[2] and x1 > b[0] and y0 < b[3] and y1 > b[1] for b in fat):
                        continue
                    if w >= sw * 0.8:
                        side = "top" if (y0 + y1) / 2 < uy else "bottom"
                    else:
                        side = "left" if (x0 + x1) / 2 < ux else "right"
                    score = w * h * (0.6 + 0.4 * min(1.0, w / (0.6 * sw))) * (1.3 if side == want else 1.0)
                    found.append((score, side, [float(x0), float(y0), float(x1), float(y1)]))
    found.sort(key=lambda z: -z[0])
    out = []
    for score, side, r in found:                  # keep the best rectangle of each side
        if all(side != o["side"] for o in out):
            out.append({"side": side, "rect": r, "score": score})
    return [{"side": z["side"], "rect": z["rect"]} for z in out]


def map_boxes(boxes, src_wh, rect, focus_pos) -> list:
    return [map_box(b, src_wh, rect, focus_pos)[0] for b in boxes]


def head_is_cut(cboxes, rect, room: float = 0.0) -> bool:
    """True when the frame cuts the top of the subject. The topmost box is the head (or a raised hand): its top must be inside the
    frame with the headroom asked for, and at least 80% of its width must show. The body below may run off an edge, the head may not."""
    rx, ry, rw, _ = rect
    head = min(cboxes, key=lambda b: (b[1], b[0]))
    seen = max(0.0, min(head[2], rx + rw) - max(head[0], rx))
    return head[1] < ry + room - 3 or seen < 0.8 * max(1.0, head[2] - head[0])


def best_crop(boxes, src_wh, rect, safe, gap: int, want: str = ""):
    """For a picture that is taller or wider than the frame: the crop that keeps the top of the subject in the frame and leaves the
    most room for the words. Returns (focus 'X% Y%', zones, head_cut)."""
    rx, ry, rw, rh = rect
    k = max(rw / float(src_wh[0]), rh / float(src_wh[1]))
    slack_x, slack_y = src_wh[0] * k - rw > 2, src_wh[1] * k - rh > 2
    steps = [i / 10.0 for i in range(11)]
    best = None
    for fx in (steps if slack_x else [0.5]):
        for fy in (steps if slack_y else [0.5]):
            pos = f"{fx * 100:.0f}% {fy * 100:.0f}%"
            cb = map_boxes(boxes, src_wh, rect, pos)
            u = union(cb)
            room = min(0.07 * rh, union(boxes)[1] * src_wh[1] * k)             # headroom the picture itself has, up to 7% of the frame
            head_cut = head_is_cut(cb, rect, room)                             # the head is cut or jammed against the edge
            zones = text_zones(cb, safe, gap, want)
            top = zones[0] if zones else None
            area = (top["rect"][2] - top["rect"][0]) * (top["rect"][3] - top["rect"][1]) * (1.3 if top["side"] == want else 1.0) if top else 0.0
            shown = max(0.0, min(u[2], rx + rw) - max(u[0], rx)) * max(0.0, min(u[3], ry + rh) - max(u[1], ry))     # how much of the subject is in the frame
            rank = (not head_cut, area > 0, round(min(area, safe[2] * safe[3] * 0.5)), shown, -abs(fx - 0.5) - abs(fy - 0.5))
            if best is None or rank > best[0]:
                best = (rank, pos, zones, head_cut)
    return best[1], best[2], best[3]


def find_subject(path, bands: int = 8):
    """A first guess at where the subject sits in a picture with a plain background: everything that differs from the colour of the
    picture's edges, as one box per horizontal band (so an arm that reaches out does not block the space above it). Returns a list of
    boxes in fractions of the picture, or None when it cannot tell (no Pillow, or a busy background). A guess: look at the box picture."""
    try:
        from PIL import Image  # type: ignore
    except Exception:
        return None
    im = Image.open(path).convert("RGB")
    im.thumbnail((160, 160))
    w, h = im.size
    px = im.load()
    edge = [px[x, y] for x in range(w) for y in (0, 1)] + [px[x, y] for y in range(h) for x in (0, 1, w - 2, w - 1)]
    edge.sort(key=lambda c: c[0] + c[1] + c[2])
    bgc = edge[len(edge) // 4]                    # the subject may touch an edge, so take the darker quarter, not the middle
    calm = sorted(sum(abs(c[i] - bgc[i]) for i in range(3)) for c in edge)[len(edge) // 2]
    if calm > 40:                                 # the edges are not one colour: a busy scene, no honest guess
        return None
    thr = 46
    on = [[sum(abs(px[x, y][i] - bgc[i]) for i in range(3)) > thr for x in range(w)] for y in range(h)]
    if sum(map(sum, on)) > w * h * 0.85 or sum(map(sum, on)) < w * h * 0.01:
        return None
    out = []
    for n in range(bands):
        y0, y1 = n * h // bands, (n + 1) * h // bands
        cols = [x for x in range(w) if sum(1 for y in range(y0, y1) if on[y][x]) >= max(2, (y1 - y0) * 0.25)]
        rows = [y for y in range(y0, y1) if sum(on[y]) >= max(2, w * 0.03)]
        if cols and rows:
            out.append([round(max(0.0, (cols[0] - 1) / w), 3), round(max(0.0, (rows[0] - 1) / h), 3),
                        round(min(1.0, (cols[-1] + 2) / w), 3), round(min(1.0, (rows[-1] + 2) / h), 3)])
    if out:
        out[0][1] = round(max(0.0, out[0][1] - 0.04), 3)      # dark hair on a dark background is easy to miss: leave room above the head
    return out or None
