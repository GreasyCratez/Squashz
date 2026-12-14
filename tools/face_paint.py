"""The Squashz face print (0.2.0): the flat artwork laid on the 3D box by tools/render_pedal.py.

    python tools/face_paint.py            writes tools/chassis/face.png (the texture)

Satin red enamel with a black screen print, after the real pedal's layout (briefs/Squashz-ref, never shipped): OUTPUT
and SENSITIVITY under the two knobs, vertical OUTPUT / INPUT beside the jacks, a rounded logo box that holds our
Greasy.wtf mark where the maker's logo sits, and the light lowercase wordmark "squashz" at the foot. The paint is a
little calmer than the photo's (house rule: loud pedals softened). Drawn from code with fixed seeds, nothing traced.
MIT, (c) 2026 GreasyCratez.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 5
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")
FONT_JURA = os.path.join(HERE, "fonts", "Jura-VF.ttf")
RED = (198, 58, 48)                                  # the box uses the same colour
INK = (30, 10, 14)


def vfont(path, size, weight):
    f = ImageFont.truetype(path, int(round(size * K)))
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def tracked(d, xy, text, fnt, fill, track, anchor_mid=True):
    widths = [d.textlength(c, font=fnt) for c in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - (total / 2 if anchor_mid else 0)
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2
    for c, w in zip(text, widths):
        d.text((x, y), c, font=fnt, fill=fill)
        x += w + track
    return total


def label(ink, uv, text, size, weight, track, angle=0, sx=0.93):
    tmp = Image.new("L", (G.FW * K, 80 * K), 0)
    tracked(ImageDraw.Draw(tmp), (G.FW * K / 2, 40 * K), text, vfont(FONT_MONT, size, weight), 255, track * K)
    tmp = tmp.crop(tmp.getbbox())
    tmp = tmp.resize((int(tmp.width * sx), tmp.height), Image.LANCZOS)
    if angle:
        tmp = tmp.rotate(angle, expand=True, resample=Image.BICUBIC)
    full = Image.new("L", ink.size, 0)
    full.paste(tmp, (int(uv[0] * K - tmp.width / 2), int(uv[1] * K - tmp.height / 2)))
    return ImageChops.lighter(ink, full)


def value_noise(w, h, cell, rng):
    small = rng.random((h // cell + 3, w // cell + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cell, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cell, cell, cell + w, cell + h)), np.float32) / 255.0


def paint():
    W, Hh = G.FW * K, G.FH * K
    ink = Image.new("L", (W, Hh), 0)
    d = ImageDraw.Draw(ink)
    ink = label(ink, (G.OUTPUT[0] + 4, 213), "OUTPUT", 16.5, 640, 1.5)
    ink = label(ink, (G.SENS[0] - 4, 213), "SENSITIVITY", 16.5, 640, 1.5)
    ink = label(ink, (27, 289), "OUTPUT", 14.5, 640, 1.5, angle=90)
    ink = label(ink, (313, 287), "INPUT", 14.5, 640, 1.5, angle=-90)
    d = ImageDraw.Draw(ink)
    x0, y0, x1, y1 = G.LOGO_BOX
    d.rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], radius=17 * K, outline=255, width=int(4.2 * K))
    m = gc_mark.mask(int((x1 - x0) * 0.84 * K))
    if m.height > (y1 - y0) * 0.74 * K:
        m = gc_mark.mask(int(((y1 - y0) * 0.74 * K) * gc_mark.ASPECT))
    full = Image.new("L", ink.size, 0)
    full.paste(m, (int((x0 + x1) / 2 * K - m.width / 2), int((y0 + y1) / 2 * K - m.height / 2)))
    ink = ImageChops.lighter(ink, full)
    d = ImageDraw.Draw(ink)
    wm = vfont(FONT_JURA, 49, 420)
    plain = sum(d.textlength(c, font=wm) for c in "squashz")
    tracked(d, (G.FW / 2 * K + 2 * K, 549 * K), "squashz", wm, 255, (0.74 * G.FW * K - plain) / 6.0)

    rng = np.random.default_rng(7)
    lum = 1.0 + 0.05 * (value_noise(W, Hh, 40, rng) - 0.5) - 0.03 * np.linspace(0, 1, Hh, dtype=np.float32)[:, None]
    fine = rng.random((Hh, W)).astype(np.float32)
    spk_hi = (fine > 0.985).astype(np.float32)               # the textured finish: pale and dark specks
    spk_lo = (fine < 0.012).astype(np.float32)
    base = np.array(RED, np.float32)[None, None, :] * lum[..., None]
    base = base + spk_hi[..., None] * np.array([34, 30, 30], np.float32) - spk_lo[..., None] * np.array([40, 22, 20], np.float32)
    a = (np.asarray(ink, np.float32) / 255.0)[..., None] * 0.97
    out = base * (1 - a) + np.array(INK, np.float32)[None, None, :] * a
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "chassis"), exist_ok=True)
    paint().save(os.path.join(HERE, "chassis", "face.png"))
    print("face.png written")
