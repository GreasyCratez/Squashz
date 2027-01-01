#!/usr/bin/env python3
"""Squashz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The PEDAL page: on the left the pedal upright, drawn from a straight-on photo of the real compressor pedal
(briefs/Squashz-ref/): a small die-cast box in satin red with a lit hammer grain, two big glossy black knobs with a
white line and a dot at its foot (OUTPUT, SENSITIVITY), the vertical INPUT / OUTPUT side texts, a rounded-rectangle logo
box, a red LED in a black bezel, a satin footswitch button in its stacked chrome nut and the light lowercase wordmark.
All of it is drawn as lit hardware: one light at the top left, drawn at 4 x and scaled down. Our spin: the maker's logo in
the rounded box holds our Greasy.wtf logo, and the wordmark reads "squashz". The reds are muted a little (the
house "loud pedals softened" rule). No brand, logo or product name of the real pedal anywhere.

On the right, the deck (ours, labelled so): three Q-Link columns in the pedal's own colours,
  A  SQUASH       Sensitivity, Output, Blend, Attack
  B  MODE + FEEL  Release, Knee, Mode (Dyna / Opto), Auto makeup
  C  FINISH       Bright, SC HPF, Link, Level
and a picture panel, THE SQUASH: the transfer curve (in vs out, dB) and a sketch of the pick-attack click, both bound to
Sensitivity and Mode, plus one big touch key (the footswitch, with its state). The face knobs turn too (touch), and the
footswitch on the face and the big key both toggle Effect On.

BENT: the circuit-bent compressor board (tools/bent_board.py, shared by the family; tools/bent_spec.py), two Q-Link
columns: Pump, Starve, Ripple, Gasp | Crush, Hiss, Chip, BEND.

One layout table drives both the TUI.json and the preview renders, so the previews show exactly the geometry the MPC
gets (text is approximate: the MPC draws live values in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
import argparse
import json
import math
import os
import random
import shutil
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")          # OFL
FONT_JURA = os.path.join(HERE, "fonts", "Jura-VF.ttf")                # OFL (the light, wide lowercase wordmark)

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/squash_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Output", "Sensitivity", "Effect On", "Blend", "Attack", "Release", "Knee", "Mode", "Auto", "Bright",
          "SC HPF", "Link", "Pump", "Starve", "Ripple", "Gasp", "Crush", "Hiss", "Chip", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Chip": ["Stock", "Swap", "Dice"]}
BOOLS = ["Effect On", "Mode", "Auto", "Bend"]
BOOL_TEXT = {"Mode": ["Dyna", "Opto"]}
RANGES = {}


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette (sampled from the photo, muted a little) and geometry
# ------------------------------------------------------------------------------------------------------------------
BODY = (198, 58, 48)             # photo about (203, 56, 62), orange-red; satin, a touch calmer
BODY_HI = (224, 104, 98)
BODY_LO = (146, 42, 46)
BODY_EDGE = (96, 24, 28)
PRINT_K = (38, 12, 16)           # the black print on the red
PRINT_W = (240, 238, 236)        # white print on the deck
RUBBER = (34, 37, 41)
LED_RED = (255, 40, 52)
LED_UNLIT = (78, 14, 18)         # the lens with no light behind it
BG_TOP, BG_BOT = (44, 42, 44), (14, 14, 15)
DECK = (17, 16, 18)
DECK_LINE = (236, 124, 108)      # the accent: a lit coral from the pedal's red
VAL_COL = (240, 238, 236)
W, HT = 1280, 628
SS = 4

# the pedal (the photo's box measures 495 x 910, 0.544 : 1); fractions below are of the box
PX, PY, PW, PH = 40, 4, 326, 600


def fx(f):
    return PX + f * PW


def fy(f):
    return PY + f * PH


KR = 77                                        # the face knobs' radius, px (they nearly touch, as in the photo)
OUT_C = (fx(0.262), fy(0.160))
SENS_C = (fx(0.738), fy(0.160))
LED_C = (fx(0.495), fy(0.586))
FS_C = (fx(0.495), fy(0.712))                  # the footswitch's washer centre
LOGO_BOX = (0.245, 0.402, 0.755, 0.518)        # the rounded rectangle round the logo
FS_BOX = (0.14, 0.655, 0.86, 0.835)            # the touch area of the footswitch

# the 3D plate (tools/render_pedal.py, checked in): desk.png is the butcher-block desk, pedal.png the pedal alone (RGBA,
# with its own shadow), anchors.json says where every live control sits (handbook pedal-3d-process.md, desk-and-margins.md)
CHASSIS = os.path.join(HERE, "chassis")
MARGIN = 26                  # wood showing round the deck
GAP = 22                     # wood between the pedal and the deck


def _pedal_right():
    """The pedal's right-most solid pixel on the screen (its side jacks), read off the plate."""
    a = np.asarray(Image.open(os.path.join(CHASSIS, "pedal.png")).convert("RGBA"))[..., 3]
    return int(np.where((a > 200).any(axis=0))[0].max())


# the deck
DX0, DX1 = _pedal_right() + GAP, W - MARGIN
DY0, DY1 = MARGIN, HT - MARGIN
COL_CX = (DX0 + 90, DX0 + 266, DX0 + 442)
ROW_CY = (126, 248, 370, 492)
DKNOB = 72
NAME_DY = 13                  # knob name centre below the knob
PILL_DY = 26                  # value pill top below the knob
VAL_H = 24
CELL_W = 140
CARD_X0, CARD_X1 = DX1 - 340, DX1 - 12
DISP = (CARD_X0 + 12, 72, 304, 230)    # the picture panel (x, y, w, h)
KEY_BOX = (CARD_X0 + 16, 446, 296, 110)

with open(os.path.join(CHASSIS, "anchors.json"), encoding="utf-8") as _f:
    ANCH = json.load(_f)
FACE_S = 116                                   # a face knob's film strip cell (the white pointer only)
POINTER = (0.10, 0.72, 0.0)                    # the pointer's span on the knob top, share of the anchor radius; no side run
INK = (20, 20, 22)
SILVER_DIM = (150, 152, 158)


def font(path, size):
    return ImageFont.truetype(path, size)


def mont(size, weight=800):
    f = ImageFont.truetype(FONT_MONT, size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy, 'lm' = left, 'rm' = right."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def linear(w, h, c1, c2, angle_deg=90):
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    proj = xx * dx + yy * dy
    lo, hi = proj.min(), proj.max()
    t = ((proj - lo) / max(1e-6, hi - lo))[:, :, None]
    c1a, c2a = np.array(c1, np.float32), np.array(c2, np.float32)
    return Image.fromarray(np.clip(c1a + (c2a - c1a) * t, 0, 255).astype(np.uint8), "RGB")


def noise(w, h, seed, blur=0.0, amp=1.0):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, (h, w)).astype(np.float32)
    if blur > 0:
        im = Image.fromarray(np.clip(n * 40 + 128, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(blur))
        n = (np.asarray(im, np.float32) - 128) / 40
    return n * amp


LIGHT_A = math.radians(-135)       # screen angle towards the one light (top left; y runs down)
KNOB_TOP, KNOB_GRIP = 0.64, 0.72   # the knob seen from above: flat top, knurled wall, flared skirt (fractions of r)


def angdiff(a, b):
    return np.abs((a - b + np.pi) % (2 * np.pi) - np.pi)


def cover(dist_px):
    """Anti-aliased coverage from a signed distance in (supersampled) pixels, positive inside."""
    return np.clip(dist_px + 0.5, 0.0, 1.0)


def over(dst, rgb, alpha):
    """Composites rgb (h, w, 3 floats) with alpha (h, w) over dst (h, w, 4 floats, straight alpha), in place."""
    a0 = dst[:, :, 3]
    out_a = alpha + a0 * (1 - alpha)
    k = np.where(out_a > 1e-6, alpha / np.maximum(out_a, 1e-6), 0.0)[:, :, None]
    dst[:, :, :3] = rgb * k + dst[:, :, :3] * (1 - k)
    dst[:, :, 3] = out_a


def to_image(arr):
    out = arr.copy()
    out[:, :, 3] *= 255.0
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def stomp_knob(big, r, cx, cy, ridges=48, amb=0.0):
    """The pedal's own knob, lit: glossy black, seen from above. A flat top with a soft window reflection and a rim
    light, a knurled wall round it, a flared skirt with one long specular sweep at the top left and a cold bounce low
    right, a lit lip. The pointer (a white line on the top, a dot at its foot on the skirt) is drawn per frame."""
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = (xx - cx) / r, (yy - cy) / r
    rr = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    lit = np.cos(ang - LIGHT_A)
    up, dn = np.clip(lit, 0, 1), np.clip(-lit, 0, 1)
    T, G = KNOB_TOP, KNOB_GRIP
    # the skirt: a glossy cone
    sk = np.clip((rr - G) / (1 - G), 0, 1)
    bump = np.clip(np.sin(sk * np.pi), 0, 1) ** 0.6
    streak = np.exp(-(angdiff(ang, LIGHT_A + 0.10) / 0.30) ** 2)
    core = np.exp(-(angdiff(ang, LIGHT_A + 0.04) / 0.085) ** 2)
    glint = np.exp(-(angdiff(ang, LIGHT_A - 0.62) / 0.07) ** 2)
    back = np.exp(-(angdiff(ang, LIGHT_A + np.pi) / 0.42) ** 2)
    lum = 0.032 + amb * 0.25 + 0.055 * up + (0.46 * streak + 0.40 * core + 0.16 * glint) * bump * (0.50 + 0.50 * sk)
    cold = 0.15 * back * bump
    lipk = np.clip((rr - 0.945) / 0.055, 0, 1)
    lum = lum * (1 - lipk) + (0.05 + amb + 0.52 * up ** 2.0 + 0.06 * dn) * lipk
    # the knurled wall
    rid = 0.5 + 0.5 * np.cos(ang * ridges)
    grip = 0.014 + (0.026 + 0.26 * up ** 1.6 + 0.06 * dn) * rid ** 2
    lum = np.where(rr < G, grip, lum)
    cold = np.where(rr < G, 0.03 * dn * rid, cold)
    # the top: flat gloss, a soft window reflection, a rim light on the lit side
    ca, sa = math.cos(math.radians(-38)), math.sin(math.radians(-38))
    hx, hy = (dx + 0.22) * ca - (dy + 0.25) * sa, (dx + 0.22) * sa + (dy + 0.25) * ca
    blob = np.exp(-((hx / 0.27) ** 2 + (hy / 0.13) ** 2))
    top = 0.036 + amb * 0.2 + 0.030 * (1 - rr / T) + 0.20 * blob + 0.50 * np.exp(-((rr - T * 0.945) / 0.026) ** 2) * up ** 3
    topcold = 0.10 * np.exp(-((rr - T * 0.90) / 0.05) ** 2) * dn ** 2
    lum = np.where(rr < T, top, lum)
    cold = np.where(rr < T, topcold, cold)
    for edge in (T, G):                                     # the two grooves
        lum = lum * (1 - 0.80 * np.exp(-((rr - edge) / 0.011) ** 2))
    rgb = lum[:, :, None] * np.array([236, 238, 246], np.float32) + cold[:, :, None] * np.array([70, 104, 196], np.float32) + 5.0
    arr = np.zeros((big, big, 4), np.float32)
    # a tight contact shadow under the skirt, thrown to the lower right
    sd = np.hypot(dx - 0.028, dy - 0.042)
    over(arr, np.zeros((big, big, 3), np.float32), 0.60 * np.clip((1.015 - sd) / 0.05, 0, 1))
    over(arr, rgb, cover((1 - rr) * r))
    return to_image(arr)


def knob_strip(r, frames, start, sweep, pad=6, ridges=48, line=(0.07, KNOB_TOP), line_w=0.088, dot_at=0.86, dot_r=0.058, amb=0.0):
    """A knob film strip (the knob only, transparent round it). The pointer turns; the light stays where it is.
    (line[1] is kept for callers; the line always runs from line[0] to the dot.)"""
    size = 2 * (r + pad)
    big = size * SS
    c = big / 2
    base = stomp_knob(big, r * SS, c, c, ridges=ridges, amb=amb)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    white = (246, 246, 242, 255)
    for fi in range(frames):
        v = fi / max(1, frames - 1)
        im = base.copy()
        d = ImageDraw.Draw(im)
        a_ = math.radians(start + sweep * v - 90)
        ux, uy = math.cos(a_), math.sin(a_)
        # one pointer: the line crosses the top, goes over its edge and down the wall and skirt (a little dimmer
        # there, it faces away from the light) and ends in the dot at its foot
        pointer_bar(d, c, c, start + sweep * v, r * SS * (KNOB_TOP - 0.02), r * SS * dot_at, r * SS * line_w * 0.94, col=(204, 204, 200, 255))
        pointer_bar(d, c, c, start + sweep * v, r * SS * line[0], r * SS * KNOB_TOP, r * SS * line_w, col=white)
        px_, py_, pr_ = c + ux * r * SS * dot_at, c + uy * r * SS * dot_at, r * SS * dot_r
        d.ellipse([px_ - pr_, py_ - pr_, px_ + pr_, py_ + pr_], fill=white)
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def pointer_bar(d, cx, cy, ang_deg, r0, r1, w, col=(246, 246, 244, 255)):
    a = math.radians(ang_deg - 90)
    ux, uy = math.cos(a), math.sin(a)
    nx, ny = -uy, ux
    p = [(cx + ux * r0 + nx * w / 2, cy + uy * r0 + ny * w / 2), (cx + ux * r1 + nx * w / 2, cy + uy * r1 + ny * w / 2),
         (cx + ux * r1 - nx * w / 2, cy + uy * r1 - ny * w / 2), (cx + ux * r0 - nx * w / 2, cy + uy * r0 - ny * w / 2)]
    d.polygon(p, fill=col)


def blank(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def rubber_pad(w, h, seed, radius=16, ridge=True):
    """A rubber pad seen from above: fine stipple, a raised lip along the top edge, soft shading."""
    big_w, big_h = w * 2, h * 2
    base = np.zeros((big_h, big_w, 3), np.float32) + np.array(RUBBER, np.float32)
    yy = np.linspace(0, 1, big_h, dtype=np.float32)[:, None]
    base += (6 - 12 * yy)[:, :, None]                                     # a little lighter at the top
    n = noise(big_w, big_h, seed, blur=0.7, amp=3.2)
    base += n[:, :, None]
    im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    m = Image.new("L", (big_w, big_h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, big_w - 1, big_h - 1], radius=radius * 2, fill=255)
    out = Image.new("RGBA", (big_w, big_h), (0, 0, 0, 0))
    out.paste(im, (0, 0), m)
    d = ImageDraw.Draw(out, "RGBA")
    d.rounded_rectangle([1, 1, big_w - 2, big_h - 2], radius=radius * 2, outline=(76, 80, 86, 230), width=3)
    d.rounded_rectangle([5, 5, big_w - 6, big_h - 6], radius=radius * 2 - 4, outline=(18, 19, 22, 200), width=3)
    if ridge:
        d.line([(radius * 2, 8), (big_w - radius * 2, 8)], fill=(96, 100, 108, 150), width=3)
    return downsample(out, w, h)


def emboss_text(im, xy, text, fnt, track=2.0, anchor="mm", depth=1, outline=True):
    """Tone-on-tone moulded letters (outlined, like the logo moulded into the pedal's rubber)."""
    w, h = im.size
    m = Image.new("L", (w, h), 0)
    tracked(ImageDraw.Draw(m), xy, text, fnt, 255, track=track, anchor=anchor)
    emboss_mask(im, m, depth, outline)


def emboss_mask(im, m, depth=1, outline=True):
    if outline:
        edge = ImageChops.subtract(m.filter(ImageFilter.MaxFilter(5)), m.filter(ImageFilter.MinFilter(3)))
    else:
        edge = m
    dark = Image.new("RGBA", im.size, (8, 9, 11, 0))
    dark.putalpha(edge.point(lambda v: int(v * 0.85)))
    lite = Image.new("RGBA", im.size, (92, 96, 104, 0))
    lite.putalpha(ImageChops.offset(edge, -depth, -depth).point(lambda v: int(v * 0.55)))
    im.alpha_composite(lite)
    im.alpha_composite(dark)


_GREASY = None


def greasy_alpha(w=None, h=None):
    """The Greasy.wtf logo (dripping Greasy script and the .wtf crate) as an L mask, w pixels wide or h tall. It comes
    from brand/greasy-wtf-mask.png (the current mark), so the panel shows through the crate's lattice."""
    global _GREASY
    if _GREASY is None:
        _GREASY = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "brand", "greasy-wtf-mask.png")).convert("L")
    if h is None:
        h = w * _GREASY.height / _GREASY.width
    h = max(1, int(round(h)))
    w = max(1, int(round(_GREASY.width * h / _GREASY.height)))
    return _GREASY.resize((w, h), Image.LANCZOS)




# ------------------------------------------------------------------------------------------------------------------
# Hardware that is new here: the LED in its bezel, chrome (the footswitch and its stacked nut, the jack nubs)
# ------------------------------------------------------------------------------------------------------------------
def led_strip_bezel(size, colours):
    """The LED: a small red lens deep in a black bezel, as on the pedal (no chrome). Frame 0 = unlit, 1 = lit."""
    big = size * SS
    c = big / 2
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    R = big * 0.40
    dx, dy = (xx - c) / R, (yy - c) / R
    rr = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    up, dn = np.clip(np.cos(ang - LIGHT_A), 0, 1), np.clip(-np.cos(ang - LIGHT_A), 0, 1)
    strip = Image.new("RGBA", (size, size * len(colours)), (0, 0, 0, 0))
    for fi, col in enumerate(colours):
        unlit = col is None
        if unlit:
            col = LED_UNLIT
        arr = np.zeros((big, big, 4), np.float32)
        # the bezel: a rounded black ring, lit on its top-left shoulder, a lip round the hole
        t = np.clip((rr - 0.56) / 0.44, 0, 1)                       # 0 at the hole, 1 at the outer edge
        ring = 0.055 + 0.20 * up ** 2 * np.clip(np.sin(t * np.pi), 0, 1) ** 1.5 + 0.05 * dn * np.clip(1 - t * 3, 0, 1)
        ring = ring * (1 - 0.6 * np.clip((rr - 0.93) / 0.07, 0, 1))
        over(arr, ring[:, :, None] * np.array([232, 228, 230], np.float32) + 6.0, cover((1 - rr) * R))
        over(arr, np.zeros((big, big, 3), np.float32) + 5.0, cover((0.56 - rr) * R))          # the hole
        # the lens: a little dome
        lr = rr / 0.44
        dome = np.clip(1 - lr ** 2, 0, 1) ** 0.5
        base = np.array(col, np.float32)
        if unlit:
            lens = base[None, None, :] * (0.55 + 0.55 * dome[:, :, None])
        else:
            lens = base[None, None, :] * (0.72 + 0.28 * dome[:, :, None]) + (255 - base)[None, None, :] * (0.55 * dome[:, :, None] ** 3)
        spec = np.exp(-(((dx + 0.13) / 0.10) ** 2 + ((dy + 0.16) / 0.07) ** 2))
        lens = lens + spec[:, :, None] * (70.0 if unlit else 150.0)
        over(arr, lens, cover((0.44 - rr) * R))
        strip.paste(downsample(to_image(arr), size, size), (0, fi * size))
    return strip


FS_NUT_R = 44            # the footswitch's washer radius, px
FS_RISE = 17             # how far the button's top is drawn toward the viewer (down the face), px


def conic_chrome(ang, rr=None):
    """Turned metal seen from above: two bright lobes (towards and away from the light), two dark ones between."""
    lum = 0.47 + 0.27 * np.cos(2 * (ang - LIGHT_A))
    lum = lum + 0.30 * np.exp(-(angdiff(ang, LIGHT_A) / 0.20) ** 2) + 0.13 * np.exp(-(angdiff(ang, LIGHT_A + np.pi) / 0.26) ** 2)
    lum = lum - 0.10 * np.exp(-(angdiff(ang, LIGHT_A + 1.15) / 0.22) ** 2)
    return np.clip(lum, 0.05, 1.0)


def footswitch_sprite():
    """The footswitch as on the photo: a plain satin button standing out of a stacked, threaded chrome nut on a washer.
    Returned at SS x; the washer's centre is at (c, c), c = (FS_NUT_R + 4) * SS; the button rises down the face."""
    half = FS_NUT_R + 4
    wb, hb = 2 * half * SS, (2 * half + FS_RISE + 4) * SS
    c = half * SS
    yy, xx = np.mgrid[0:hb, 0:wb].astype(np.float32)
    arr = np.zeros((hb, wb, 4), np.float32)
    red = np.array(mix(BODY, (60, 20, 22), 0.35), np.float32)         # the box, mirrored in the chrome's dark bands

    def polar(oy, r):
        dx, dy = (xx - c) / (r * SS), (yy - c - oy * SS) / (r * SS)
        return dx, dy, np.hypot(dx, dy), np.arctan2(dy, dx)

    def chrome(lum, tint=0.0):
        g = lum[:, :, None] * np.array([246, 244, 244], np.float32) + 6.0
        if tint:
            k = (np.clip(0.55 - lum, 0, 1) * tint)[:, :, None]
            g = g * (1 - k) + red[None, None, :] * k * 1.6
        return g

    # the washer, then the stacked nut: each ring a little nearer the viewer, each with its own dark edge
    for r, oy, gain, threads in ((FS_NUT_R, 0.0, 0.78, 0), (41.0, 1.8, 0.98, 0), (38.0, 4.0, 0.84, 5.0), (35.0, 6.0, 1.0, 4.0)):
        dx, dy, rr, ang = polar(oy, r)
        lum = conic_chrome(ang) * gain
        if threads:
            lum = lum * (0.80 + 0.20 * np.cos(rr * threads * 2 * np.pi))
        lum = lum * (1 - 0.72 * np.clip((rr - 0.90) / 0.10, 0, 1) ** 2)                 # the ring's own shaded edge
        lum = lum + 0.30 * np.exp(-((rr - 0.955) / 0.02) ** 2) * np.clip(np.cos(ang - LIGHT_A), 0, 1) ** 2   # lit rim
        over(arr, chrome(lum, tint=0.55), cover((1 - rr) * r * SS))
    # the well the button stands in, the button's wall, the button's top
    BR = 29.0
    dx, dy, rr, ang = polar(7.6, BR + 2.8)
    over(arr, np.zeros((hb, wb, 3), np.float32) + 16.0, cover((1 - rr) * (BR + 2.8) * SS))
    steps = int((FS_RISE - 7.6) * 2) + 1
    for k in range(steps):
        oy = 7.6 + (FS_RISE - 7.6) * k / max(1, steps - 1)
        dx, dy, rr, ang = polar(oy, BR)
        wall = 0.16 + 0.60 * np.exp(-((dx + 0.42) / 0.26) ** 2) + 0.20 * np.exp(-((dx - 0.66) / 0.16) ** 2)
        wall = wall * (0.62 + 0.38 * k / max(1, steps - 1))
        over(arr, chrome(wall, tint=0.35), cover((1 - rr) * BR * SS))
    dx, dy, rr, ang = polar(FS_RISE, BR)
    lit = np.cos(ang - LIGHT_A)
    brush = noise(wb, hb, 31, blur=0.0, amp=1.0)
    brush = np.asarray(Image.fromarray(np.clip(brush * 40 + 128, 0, 255).astype(np.uint8), "L").filter(
        ImageFilter.GaussianBlur(SS * 0.5)), np.float32) / 255.0 - 0.5
    topl = 0.68 + 0.10 * np.cos(2 * (ang - LIGHT_A)) * rr + 0.15 * np.exp(-(((dx + 0.30) / 0.55) ** 2 + ((dy + 0.34) / 0.42) ** 2))
    topl = topl - 0.12 * np.exp(-(((dx - 0.36) / 0.5) ** 2 + ((dy - 0.40) / 0.4) ** 2)) + brush * 0.08
    cham = np.clip((rr - 0.86) / 0.14, 0, 1)                                           # the chamfer round the top
    topl = topl + cham * (0.16 * np.clip(lit, 0, 1) - 0.42 * np.clip(-lit, 0, 1) - 0.06)
    over(arr, chrome(np.clip(topl, 0.05, 1.0)), cover((1 - rr) * BR * SS))
    return to_image(arr)


def edge_light(mask, width):
    """A rounded-over edge for a flat plate: +1 where the edge faces the light (top left), -1 where it faces away,
    0 on the flat. mask: the plate's shape (L)."""
    m = np.asarray(mask.filter(ImageFilter.GaussianBlur(width)), np.float32) / 255.0
    gy, gx = np.gradient(m)
    k = gx + gy
    return k / max(1e-6, np.abs(k).max())


def soft_shadow(im, box, radius, alpha=150, blur=6, off=(0, 0), ellipse=False):
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    x0, y0, x1, y1 = box
    sd = ImageDraw.Draw(sh)
    shape = sd.ellipse if ellipse else (lambda b, fill: sd.rounded_rectangle(b, radius=radius, fill=fill))
    shape([x0 + off[0], y0 + off[1], x1 + off[0], y1 + off[1]], fill=(0, 0, 0, alpha))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))


# ------------------------------------------------------------------------------------------------------------------
# The pedal
# ------------------------------------------------------------------------------------------------------------------
def side_jack(im, x, y, side):
    """A jack's chrome barrel and nut, seen from above, standing out of the enclosure's side."""
    sg = -1 if side == "L" else 1
    for (depth, hh) in ((12, 17), (7, 27)):                      # the barrel's tip, then the nut against the box
        yy = np.linspace(-1, 1, hh * SS, dtype=np.float32)[:, None]
        lum = 0.30 + 0.62 * np.exp(-((yy + 0.40) / 0.28) ** 2) + 0.20 * np.exp(-((yy - 0.55) / 0.22) ** 2) - 0.14 * np.exp(-((yy - 0.05) / 0.2) ** 2)
        lum = np.repeat(np.clip(lum, 0.08, 1.0), depth * SS, axis=1)
        g = Image.fromarray(np.clip(lum[:, :, None] * np.array([240, 240, 244], np.float32), 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        m = Image.new("L", g.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, g.width - 1, g.height - 1], radius=2 * SS, fill=255)
        g.putalpha(m)
        ImageDraw.Draw(g).rounded_rectangle([0, 0, g.width - 1, g.height - 1], radius=2 * SS, outline=(40, 38, 42, 255), width=SS // 2)
        g = downsample(g, depth, hh)
        x0 = x - depth + 2 if side == "L" else x - 2
        im.alpha_composite(g, (int(x0), int(y - hh / 2)))


def body_texture(w, h, seed=70, base=BODY, radius=22, bevel=5.0):
    """The box's finish, lit: satin red with a hammer grain (small bumps that catch the one light on their top-left
    side), calmer than the real paint, on a die-cast plate with a rounded-over edge. Drawn at 2 x and scaled down."""
    S = 2
    W_, H_ = w * S, h * S
    yy = np.linspace(0, 1, H_, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, W_, dtype=np.float32)[None, :]
    hmap = noise(W_, H_, seed + 1, blur=1.25 * S, amp=1.0)
    big_ = noise(W_, H_, seed + 2, blur=3.4 * S, amp=1.0)
    hmap = hmap / (hmap.std() + 1e-6) + 1.1 * big_ / (big_.std() + 1e-6)     # bumps on a slow orange-peel swell
    gy, gx = np.gradient(hmap)
    sh = gx + gy                                               # slopes that face the top-left light
    sh = sh / (sh.std() + 1e-6)
    fine = noise(W_, H_, seed + 1, blur=1.25 * S, amp=1.0)
    sh = 0.62 * sh + 0.62 * fine / (fine.std() + 1e-6)          # the bumps' tops are lit too: pebbles, not scratches
    sh = sh / (sh.std() + 1e-6)
    lightfall = 1.045 - 0.085 * (0.45 * xx + 0.55 * yy)        # a touch brighter towards the light
    img = np.array(base, np.float32)[None, None, :] * lightfall[:, :, None]
    img = img * (1.0 + 0.028 * np.clip(sh, -2.5, 2.5))[:, :, None]
    fleck = np.clip((sh - 1.50) / 1.3, 0, 1) ** 1.1            # the bumps' lit shoulders: the hammer "sparkle"
    img += fleck[:, :, None] * np.array([20.0, 17.0, 15.0], np.float32)
    pit = np.clip((-sh - 1.7) / 1.4, 0, 1)
    img -= pit[:, :, None] * np.array([13.0, 7.0, 7.0], np.float32)
    img += noise(W_, H_, seed + 3, blur=0.6, amp=0.7)[:, :, None]
    sheen = np.exp(-(((xx * 0.8 + yy * 0.2) - 0.16) / 0.16) ** 2)                # a soft satin band down the left
    img += (sheen * 9.0)[:, :, None] * np.array([1.0, 0.75, 0.72], np.float32)
    m = Image.new("L", (W_, H_), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, W_ - 1, H_ - 1], radius=radius * S, fill=255)
    if bevel > 0:
        k = edge_light(m, bevel * S)
        img += (np.clip(k, 0, 1) ** 0.8)[:, :, None] * np.array([70.0, 66.0, 60.0], np.float32)
        img *= (1.0 - 0.52 * np.clip(-k, 0, 1) ** 0.8)[:, :, None]
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    out.putalpha(m)
    return out.resize((w, h), Image.LANCZOS)


def jura(size, weight=300):
    f = ImageFont.truetype(FONT_JURA, size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


BOX_R = 21                    # the die-cast box's corner radius, px


def paint_chips(im, chips):
    """Small chips in the paint (bare metal, a dark lower edge), where the photo has them. Drawn at SS x."""
    big = Image.new("RGBA", (PW * SS, PH * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    for k, (fxp, fyp, r) in enumerate(chips):
        rng = random.Random(40 + k)
        x, y = fxp * PW * SS, fyp * PH * SS
        pts = []
        for j in range(9):
            a = 2 * math.pi * j / 9
            rr_ = r * SS * rng.uniform(0.75, 1.1)
            pts.append((x + math.cos(a) * rr_, y + math.sin(a) * rr_ * 0.8))
        d.polygon([(px_ + 0.5 * SS, py_ + 0.7 * SS) for px_, py_ in pts], fill=(74, 20, 20, 210))
        d.polygon(pts, fill=(158, 150, 150, 235))
    im.alpha_composite(downsample(big, PW, PH), (PX, PY))


def draw_pedal(im):
    # jack nubs first (they sit behind the body's sides)
    side_jack(im, PX, fy(0.470), "L")
    side_jack(im, PX + PW, fy(0.452), "R")
    # the box: its shadow on the table, the lit plate, a thin dark outline
    soft_shadow(im, [PX + 4, PY + 9, PX + PW + 5, PY + PH + 11], BOX_R, alpha=190, blur=10)
    im.alpha_composite(body_texture(PW, PH, radius=BOX_R, bevel=5.0), (PX, PY))
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([PX, PY, PX + PW - 1, PY + PH - 1], radius=BOX_R, outline=rgba(BODY_EDGE, 210), width=1)
    paint_chips(im, ((0.962, 0.972, 2.6), (0.983, 0.945, 1.8), (0.930, 0.988, 1.6), (0.983, 0.350, 2.0),
                     (0.986, 0.374, 1.4), (0.985, 0.895, 1.4)))                             # worn paint, as in the photo
    d = ImageDraw.Draw(im, "RGBA")
    # the knobs' shadows on the box (the knobs themselves are film strips): tall knobs, one light at the top left
    for c in (OUT_C, SENS_C):
        soft_shadow(im, [c[0] - KR + 9, c[1] - KR + 14, c[0] + KR + 9, c[1] + KR + 14], 0, alpha=120, blur=11, ellipse=True)
        soft_shadow(im, [c[0] - KR + 3, c[1] - KR + 5, c[0] + KR + 3, c[1] + KR + 5], 0, alpha=120, blur=4, ellipse=True)

    # --- the print (black, a little heavy, as screened on the real box): drawn at SS x and scaled down ---
    ink = Image.new("L", (PW * SS, PH * SS), 0)
    bd = ImageDraw.Draw(ink)

    def bx(f):
        return f * PW * SS

    def by(f):
        return f * PH * SS

    lab = mont(18 * SS, 665)                       # medium weight, as the photo's print; all four labels one ink
    for text, f_xy, angle in (("OUTPUT", (0.263, 0.343), 0), ("SENSITIVITY", (0.741, 0.343), 0),
                              ("OUTPUT", (0.098, 0.464), 90), ("INPUT", (0.902, 0.452), -90)):
        tmp = Image.new("L", (300 * SS, 60 * SS), 0)
        tracked(ImageDraw.Draw(tmp), (150 * SS, 30 * SS), text, lab, 255, track=1.9 * SS)
        tmp = tmp.crop(tmp.getbbox())
        tmp = tmp.resize((int(tmp.width * 0.93), tmp.height), Image.LANCZOS)        # Montserrat is wider than the real grotesque
        if angle:
            tmp = tmp.rotate(angle, expand=True, resample=Image.BICUBIC)
        full = Image.new("L", ink.size, 0)
        full.paste(tmp, (int(bx(f_xy[0]) - tmp.width / 2), int(by(f_xy[1]) - tmp.height / 2)))
        ink = ImageChops.lighter(ink, full)
    bd = ImageDraw.Draw(ink)
    # the logo box: a thick rounded outline, our mark inside it where the maker's logo sits: the Greasy.wtf logo
    x0, y0, x1, y1 = bx(LOGO_BOX[0]), by(LOGO_BOX[1]), bx(LOGO_BOX[2]), by(LOGO_BOX[3])
    bd.rounded_rectangle([x0, y0, x1, y1], radius=19 * SS, outline=255, width=int(5.5 * SS))
    gm = greasy_alpha(w=(x1 - x0) * 0.86)
    if gm.height > (y1 - y0) * 0.80:
        gm = greasy_alpha(h=(y1 - y0) * 0.80)
    full = Image.new("L", ink.size, 0)
    full.paste(gm, (int((x0 + x1) / 2 - gm.width / 2), int((y0 + y1) / 2 - gm.height / 2)))
    ink = ImageChops.lighter(ink, full)
    # the wordmark: lowercase, light, wide, the pedal's own rhythm
    bd = ImageDraw.Draw(ink)
    wm = jura(54 * SS, 420)
    plain = sum(bd.textlength(ch, font=wm) for ch in "squashz")
    tracked(bd, (bx(0.497), by(0.876)), "squashz", wm, 255, track=(0.74 * PW * SS - plain) / 6.0)
    ink = downsample(ink, PW, PH)
    lip = Image.new("RGBA", (PW, PH), (255, 176, 164, 0))                                  # the print's edge catches the light
    lip.putalpha(ink.point(lambda v: int(v * 0.26)))
    im.alpha_composite(lip, (PX + 1, PY + 1))
    blk = Image.new("RGBA", (PW, PH), rgba(PRINT_K))
    blk.putalpha(ink)
    im.alpha_composite(blk, (PX, PY))

    # the footswitch: a satin button standing out of its stacked, threaded nut; its shadow thrown to the lower right
    cx, cy = FS_C
    soft_shadow(im, [cx - 32 + 22, cy - 30 + 30, cx + 40 + 22, cy + 48 + 30], 0, alpha=150, blur=12, ellipse=True)
    soft_shadow(im, [cx - FS_NUT_R + 4, cy - FS_NUT_R + 6, cx + FS_NUT_R + 4, cy + FS_NUT_R + 6], 0, alpha=165, blur=4, ellipse=True)
    fs = footswitch_sprite()
    half = FS_NUT_R + 4
    fs = downsample(fs, fs.width // SS, fs.height // SS)
    im.alpha_composite(fs, (int(round(cx - half)), int(round(cy - half))))
    # the LED's bezel throws a little shadow too (the LED is a film strip)
    lx, ly = LED_C
    soft_shadow(im, [lx - 20 + 2, ly - 20 + 3, lx + 20 + 2, ly + 20 + 3], 0, alpha=120, blur=3, ellipse=True)


# ------------------------------------------------------------------------------------------------------------------
# The deck (ours) and the picture panel
# ------------------------------------------------------------------------------------------------------------------
DECK_COLS = (("SQUASH", ("Sensitivity", "Output", "Blend", "Attack")),
             ("MODE + FEEL", ("Release", "Knee", "Mode", "Auto")),
             ("FINISH", ("Bright", "SC HPF", "Link", "Level")))
DECK_NAMES = {"Sensitivity": "SENSITIVITY", "Output": "OUTPUT", "Blend": "BLEND", "Attack": "ATTACK", "Release": "RELEASE",
              "Knee": "KNEE", "Bright": "BRIGHT", "SC HPF": "SC HPF", "Link": "LINK", "Level": "LEVEL"}


def value_noise(w, h, cell, rng, sx=1.0):
    cw = max(1, int(cell * sx))
    small = rng.random((h // cell + 3, w // cw + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cw, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cw, cell, cw + w, cell + h)), np.float32) / 255.0


def deck_panel(w, h, seed=9):
    """The deck: a black screen-printed plate, a faint brush in the paint, a silver double frame."""
    rng = np.random.default_rng(seed)
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    lum = 1.0 + 0.10 * (value_noise(w, h, 1, rng, sx=60.0) - 0.5) + 0.12 * (value_noise(w, h, 80, rng) - 0.5) - 0.18 * v
    col = np.array(INK, np.float32)[None, None, :] * lum[..., None] + np.array([6.0, 6.0, 7.0])
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=16, fill=255)
    im = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    im.putalpha(m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([1, 1, w - 2, h - 2], radius=15, outline=(70, 72, 76, 255), width=2)
    d.rounded_rectangle([9, 9, w - 10, h - 10], radius=11, outline=rgba(SILVER_DIM), width=2)
    d.rounded_rectangle([14, 14, w - 15, h - 15], radius=8, outline=rgba(SILVER_DIM, 120), width=1)
    return im


def desk():
    """Behind everything: the butcher-block desk, lit like the pedal (tools/chassis/desk.png, render_pedal.py --desk)."""
    im = Image.open(os.path.join(CHASSIS, "desk.png")).convert("RGBA")
    if im.size != (W, HT):
        sys.exit("make_skin: tools/chassis/desk.png is %s, expected %s" % (im.size, (W, HT)))
    return im


def lay_panel(im, pan, x, y):
    """Lay a deck panel on the desk: a tight contact shadow and a wider soft one, thrown right and down like the
    pedal's (the key light is up and to the left)."""
    a = pan.getchannel("A")
    for dx, dy, blur, alpha in ((2, 3, 2.5, 150), (7, 10, 13, 115)):
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.paste((18, 10, 4, alpha), (x + dx, y + dy), a)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    im.alpha_composite(pan, (x, y))


def draw_deck(im):
    # the deck: a black screen-printed plate with a silver double frame, as on Howlz, lying on the desk
    lay_panel(im, deck_panel(DX1 - DX0, DY1 - DY0), DX0, DY0)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (DX0 + 26, 53), "SQUASH DECK", font(FONT_SEMI, 17), rgba(PRINT_W), track=3.0, anchor="lm")
    tracked(d, (CARD_X0 - 16, 53), "OURS: NOT ON THE PEDAL", font(FONT_MED, 14), rgba(DECK_LINE), track=2.0, anchor="rm")
    for (title, params), cx in zip(DECK_COLS, COL_CX):
        tracked(d, (cx, 74), title, font(FONT_SEMI, 15), rgba(DECK_LINE), track=2.4)
        for r, p in enumerate(params):
            if p in DECK_NAMES:
                tracked(d, (cx, ROW_CY[r] + DKNOB // 2 + NAME_DY), DECK_NAMES[p], font(FONT_SEMI, 17), rgba(PRINT_W), track=1.2)
    # the picture panel
    d.line([(CARD_X0 - 6, 50), (CARD_X0 - 6, 578)], fill=rgba(PRINT_W, 50), width=1)
    tracked(d, ((CARD_X0 + CARD_X1) / 2, 54), "THE SQUASH", font(FONT_SEMI, 17), rgba(PRINT_W), track=3.0)
    x, y, w, h = DISP
    d.rounded_rectangle([x - 4, y - 4, x + w + 4, y + h + 4], radius=8, fill=(6, 6, 7, 255), outline=(66, 60, 62, 255), width=1)
    leg = font(FONT_MED, 15)
    lx, ly = CARD_X0 + 14, 322
    d.line([(lx, ly), (lx + 26, ly)], fill=(150, 146, 148, 255), width=2)
    for k in range(0, 26, 8):                                   # dashed = no squash
        d.line([(lx + k, ly), (lx + k + 4, ly)], fill=(6, 6, 7, 255), width=3)
    d.text((lx + 38, ly - 10), "dashed = no squash (1 : 1)", font=leg, fill=rgba(PRINT_W, 220))
    d.line([(lx, ly + 26), (lx + 26, ly + 26)], fill=rgba(DECK_LINE), width=3)
    d.text((lx + 38, ly + 16), "line = what comes out for what goes in", font=leg, fill=rgba(PRINT_W, 220))
    d.ellipse([lx + 7, ly + 46, lx + 19, ly + 58], outline=rgba(DECK_LINE), width=2)
    d.text((lx + 38, ly + 42), "ring = where the squash starts", font=leg, fill=rgba(PRINT_W, 220))
    d.text((lx, ly + 76), "right: the pick click gets through", font=leg, fill=rgba(PRINT_W, 170))
    d.text((lx, ly + 98), "before the gain closes", font=leg, fill=rgba(PRINT_W, 170))
    tracked(d, ((CARD_X0 + CARD_X1) / 2, 570), "OPTO: SENSITIVITY IS THE PEAK REDUCTION", font(FONT_MED, 15),
            rgba(DECK_LINE, 200), track=0.8)


# --- the picture panel: one film strip per mode, one frame per Sensitivity step ----------------------------------------
NFR = 32                       # frames per mode (Sensitivity 0..127 in 32 steps)
GX0, GY0, GW, GH = 44, 48, 156, 148     # the transfer curve's box inside the panel
DB_LO = -60.0


def sens_of(frame):
    return frame / (NFR - 1) * 127.0


def gr_db(lvl, thr, ratio, knee):
    over = lvl - thr
    slope = 1.0 - 1.0 / ratio
    if knee > 0.01:
        if 2 * over < -knee:
            return 0.0
        if 2 * over <= knee:
            t = over + knee * 0.5
            return slope * t * t / (2 * knee)
    elif over <= 0:
        return 0.0
    return slope * over


def squash_params(sens, opto):
    s = sens / 127.0
    thr = (-4.0 - 30.0 * s) if opto else (-6.0 - 34.0 * s)
    ratio = (2.5 + 6.0 * s) if opto else (3.0 + 17.0 * s)
    knee = (7.5 + 10.0) if opto else 7.5
    return thr, ratio, knee


def display_strip(opto):
    x, y, w, h = DISP
    strip = Image.new("RGBA", (w, h * NFR), (0, 0, 0, 0))
    S = 2
    for fi in range(NFR):
        sens = sens_of(fi)
        thr, ratio, knee = squash_params(sens, opto)
        im = Image.new("RGBA", (w * S, h * S), (6, 6, 7, 255))
        d = ImageDraw.Draw(im, "RGBA")
        tracked(d, (14 * S, 18 * S), "OPTO" if opto else "DYNA", font(FONT_SEMI, 19 * S), rgba(PRINT_W), track=2.0 * S, anchor="lm")
        tracked(d, (w * S - 14 * S, 18 * S), "SENS %d %%" % round(sens / 127.0 * 100), font(FONT_SEMI, 19 * S), rgba(DECK_LINE),
                track=1.5 * S, anchor="rm")
        # the transfer curve
        gx0, gy0, gw, gh = GX0 * S, GY0 * S, GW * S, GH * S
        d.rectangle([gx0, gy0, gx0 + gw, gy0 + gh], outline=(60, 56, 58, 255), width=S)
        for k in range(1, 6):
            t = k / 6.0
            d.line([(gx0 + gw * t, gy0), (gx0 + gw * t, gy0 + gh)], fill=(30, 28, 30, 255), width=S)
            d.line([(gx0, gy0 + gh * t), (gx0 + gw, gy0 + gh * t)], fill=(30, 28, 30, 255), width=S)

        def pt(i, o):
            return (gx0 + gw * (i - DB_LO) / (-DB_LO), gy0 + gh * (1 - (max(o, DB_LO) - DB_LO) / (-DB_LO)))

        n = 60
        for k in range(0, n, 2):                                   # the dashed unity line
            a, b = DB_LO + 60.0 * k / n, DB_LO + 60.0 * (k + 1) / n
            d.line([pt(a, a), pt(b, b)], fill=(150, 146, 148, 255), width=S)
        curve = []
        for k in range(121):
            i = DB_LO + 60.0 * k / 120
            curve.append(pt(i, i - gr_db(i, thr, ratio, knee)))
        poly = curve + [pt(0, DB_LO), pt(DB_LO, DB_LO)]
        d.polygon(poly, fill=rgba(DECK_LINE, 34))
        d.line(curve, fill=rgba(DECK_LINE), width=3 * S)
        tx, ty = pt(thr, thr)
        d.ellipse([tx - 6 * S, ty - 6 * S, tx + 6 * S, ty + 6 * S], outline=rgba(PRINT_W), width=2 * S)
        tracked(d, (gx0 + gw / 2, gy0 + gh + 15 * S), "IN  -60 TO 0 dB", font(FONT_MED, 15 * S), rgba(PRINT_W, 200), track=0.6 * S)
        tmp = Image.new("RGBA", (60 * S, 24 * S), (0, 0, 0, 0))
        tracked(ImageDraw.Draw(tmp), (30 * S, 12 * S), "OUT", font(FONT_MED, 15 * S), rgba(PRINT_W, 200), track=0.6 * S)
        tmp = tmp.rotate(90, expand=True)
        im.alpha_composite(tmp, (int(gx0 - 26 * S), int(gy0 + gh / 2 - tmp.height / 2)))
        # the pick-attack click: the envelope of a pluck through the compressor, 0 .. 30 ms
        bx0, by0, bw, bh = 222 * S, 70 * S, 70 * S, 110 * S
        d.rectangle([bx0, by0, bx0 + bw, by0 + bh], outline=(60, 56, 58, 255), width=S)
        gr_ss = gr_db(-8.0, thr, ratio, knee)
        settle = 10 ** (-gr_ss / 20.0)
        tau = 14.0 if opto else 3.0            # ms: how long before the gain has closed
        env = [min(1.0, settle + (1.0 - settle) * math.exp(-(k / 100.0 * 30.0) / tau)) for k in range(101)]
        top = [(bx0 + bw * k / 100.0, by0 + bh / 2 - bh * 0.46 * env[k]) for k in range(101)]
        bot = [(bx0 + bw * k / 100.0, by0 + bh / 2 + bh * 0.46 * env[k]) for k in range(101)]
        d.polygon(top + bot[::-1], fill=rgba(DECK_LINE, 90))
        d.line(top, fill=rgba(DECK_LINE), width=2 * S)
        d.line(bot, fill=rgba(DECK_LINE), width=2 * S)
        d.line([(bx0, by0 + bh / 2), (bx0 + bw, by0 + bh / 2)], fill=(90, 86, 88, 255), width=S)
        tracked(d, (bx0 + bw / 2, by0 - 11 * S), "THE CLICK", font(FONT_MED, 15 * S), rgba(PRINT_W, 220), track=0.6 * S)
        tracked(d, (bx0 + bw / 2, by0 + bh + 14 * S), "0 - 30 ms", font(FONT_MED, 15 * S), rgba(PRINT_W, 200), track=0.6 * S)
        strip.paste(downsample(im, w, h), (0, fi * h))
    return strip


# ------------------------------------------------------------------------------------------------------------------
# Buttons on the deck
# ------------------------------------------------------------------------------------------------------------------
PILL_H = 52


def deck_pill(text, on, w, h, caption):
    """A deck switch: a pill the height of a knob, with its caption under it where a knob has its name, so the button
    fills the same cell as a knob (and the Q-Link frame sits evenly round the column)."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    y0, y1 = (DKNOB - PILL_H) / 2 * SS, (DKNOB + PILL_H) / 2 * SS
    r = PILL_H * SS / 2 - SS
    if on:
        glow = Image.new("RGBA", big.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle([SS * 2, y0, w * SS - SS * 2, y1], radius=r, fill=rgba(DECK_LINE, 140))
        big = Image.alpha_composite(big, glow.filter(ImageFilter.GaussianBlur(SS * 3)))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS * 2, y0, w * SS - SS * 2, y1], radius=r,
                        fill=rgba(DECK_LINE) if on else (30, 28, 30, 255), outline=rgba(DECK_LINE) if on else (96, 90, 94, 255),
                        width=int(SS * 1.6))
    tracked(d, (w * SS / 2, (y0 + y1) / 2), text, font(FONT_SEMI, int(PILL_H * SS * 0.40)), (26, 8, 10, 255) if on else rgba(PRINT_W),
            track=SS * 1.4)
    tracked(d, (w * SS / 2, (DKNOB + NAME_DY + 4) * SS), caption, font(FONT_MED, 15 * SS), rgba(DECK_LINE if on else PRINT_W, 230),
            track=SS * 1.0)
    return downsample(big, w, h)


def key_image(on):
    """The big touch key: the footswitch's state at a glance. A rubber pad; lit coral edge and word when on."""
    tw, th = KEY_BOX[2], KEY_BOX[3]
    im = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    im.alpha_composite(rubber_pad(tw, th - 4, seed=9 if on else 10, radius=12), (0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    if on:
        d.rounded_rectangle([2, 2, tw - 3, th - 3], radius=11, outline=rgba(DECK_LINE, 230), width=2)
    col = rgba(DECK_LINE) if on else (120, 116, 120, 255)
    emboss_text(im, (tw / 2, th / 2 - 12), "SQUASH", mont(40, 900), track=4.0)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (tw / 2, th / 2 - 12), "SQUASH", mont(40, 900), col if on else (140, 136, 140, 255), track=4.0)
    tracked(d, (tw / 2, th - 24), "ON: TOUCH TO BYPASS" if on else "BYPASSED: TOUCH TO SQUASH", font(FONT_MED, 15),
            rgba(DECK_LINE, 230) if on else (150, 146, 150, 255), track=1.0)
    return im


# ------------------------------------------------------------------------------------------------------------------
# TUI helpers
# ------------------------------------------------------------------------------------------------------------------
FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def knob_cell_def(strip, size, frames):
    """Deck knob + value readout (the name is printed in the background between them)."""
    w, h = CELL_W, size + PILL_DY + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, frames), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(VAL_COL), 22.0), "%d %d %d %d" % ((w - 118) // 2, size + PILL_DY - 1, 118, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def face_knob_def(strip, size, frames):
    children = [focus_child(size, size),
                entry("knob", "Knob", knob_filmstrip_data(strip, frames), "0 0 %d %d" % (size, size), "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def readout_def(w, h):
    children = [entry("value", "Label", label("Value", argb(VAL_COL), 24.0), "0 0 %d %d" % (w, h), "No", "Show", "Always")]
    return component_definition([action("Mouse Down", "Q-Link", "Data", "")], children, "00000000")




# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
FACE_FRAMES = 64
FACE_PAD = 5                   # transparent margin round a face knob's film strip, px


def frames_of(p):
    return len(CHOICES[p]) if p in CHOICES else 127


def face_origin(name):
    c = ANCH["knobs"][name]["c"]
    return int(round(c[0] - FACE_S / 2.0)), int(round(c[1] - FACE_S / 2.0))


def face_pointer_strip(name, frames=127, sweep=300.0):
    """The white line on a rendered knob, along its flat top from near the centre toward the rim. The knob's plane comes
    from projected points (anchors.json), so the line turns in the plate's own perspective."""
    a_ = ANCH["knobs"][name]
    c = np.array(a_["c"])
    ex, ey = np.array(a_["ex"]) - c, np.array(a_["ey"]) - c
    ox, oy = face_origin(name)
    r0, r1, _ = POINTER
    strip = Image.new("RGBA", (FACE_S, FACE_S * frames), (0, 0, 0, 0))
    white = (248, 248, 246, 255)
    wd = 4.6 * SS

    def px(rho, ang):
        v = c + ex * (rho * math.sin(ang)) + ey * (rho * math.cos(ang))
        return ((v[0] - ox) * SS, (v[1] - oy) * SS)

    for fi in range(frames):
        ang = math.radians(-sweep / 2 + sweep * fi / (frames - 1))
        im = Image.new("RGBA", (FACE_S * SS, FACE_S * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        top = [px(r0, ang), px(r1, ang)]
        d.line(top, fill=white, width=int(wd))
        for q in top:
            d.ellipse([q[0] - wd / 2, q[1] - wd / 2, q[0] + wd / 2, q[1] + wd / 2], fill=white)
        strip.paste(downsample(im, FACE_S, FACE_S), (0, fi * FACE_S))
    return strip


def led_lit_strip(size):
    """The LED on the plate: frame 0 nothing (the plate's own dark lens shows), frame 1 the lens lit with a soft glow."""
    big = size * SS
    c = big / 2
    r = ANCH["led_r"] / 1.9 * SS
    strip = Image.new("RGBA", (size, size * 2), (0, 0, 0, 0))
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([c - r * 2.4, c - r * 2.4, c + r * 2.4, c + r * 2.4], fill=(255, 40, 40, 150))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(r * 0.9)))
    d = ImageDraw.Draw(im)
    d.ellipse([c - r, c - r * 0.94, c + r, c + r * 0.94], fill=(236, 30, 36, 255))
    d.ellipse([c - r * 0.58, c - r * 0.52, c + r * 0.58, c + r * 0.52], fill=(255, 150, 130, 255))
    d.ellipse([c - r * 0.55, c - r * 0.65, c - r * 0.05, c - r * 0.25], fill=(255, 255, 255, 160))
    strip.paste(downsample(im, size, size), (0, size))
    return strip


def fs_box():
    f = ANCH["footswitch"]
    x0, x1 = int(f["left"][0]) - 2, int(f["right"][0]) + 3
    y0, y1 = int(f["top"][1]) - 2, int(f["bottom"][1]) + 3
    return x0, y0, x1 - x0, y1 - y0


def face_widgets():
    wg = []
    for p in ("Output", "Sensitivity"):
        x, y = face_origin(p)
        wg.append(dict(kind="face", param=p, x=x, y=y, size=FACE_S, strip="face_%s.png" % p.lower(), frames=127))
    ls = 52
    lc = ANCH["leds"][0]
    wg.append(dict(kind="led", param="Effect On", x=int(lc[0] - ls / 2), y=int(lc[1] - ls / 2), size=ls, strip="led_squash.png", frames=2))
    x, y, w, h = fs_box()
    wg.append(dict(kind="button", param="Effect On", x=x, y=y, w=w, h=h, on="pad_on.png", off="pad_off.png"))
    return wg


def deck_widgets():
    wg = []
    for c, ((title, params), cx) in enumerate(zip(DECK_COLS, COL_CX)):
        for r, p in enumerate(params):
            cy = ROW_CY[r]
            if p in ("Mode", "Auto"):
                pw, ph = CELL_W, DKNOB + PILL_DY + VAL_H
                wg.append(dict(kind="pill", param=p, x=cx - pw // 2, y=cy - DKNOB // 2, w=pw, h=ph, img="pill_" + p.lower(),
                               text=("DYNA", "OPTO") if p == "Mode" else ("AUTO", "AUTO"),
                               caption="MODE" if p == "Mode" else "MAKEUP", col=c))
            else:
                wg.append(dict(kind="knob", param=p, cx=cx, cy=cy, size=DKNOB, frames=frames_of(p),
                               strip="deck_knob_%d.png" % frames_of(p), col=c))
    for m in range(2):
        wg.append(dict(kind="display", param="Sensitivity", mode=m, x=DISP[0], y=DISP[1], w=DISP[2], h=DISP[3],
                       strip="disp_%d.png" % m))
    kx, ky, kw, kh = KEY_BOX
    wg.append(dict(kind="button", param="Effect On", x=kx, y=ky, w=kw, h=kh, on="key_on.png", off="key_off.png"))
    return wg


def pedal_widgets():
    return face_widgets() + deck_widgets()



def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        return wd["cx"] - CELL_W // 2, wd["cy"] - wd["size"] // 2, CELL_W, wd["size"] + PILL_DY + VAL_H
    if k in ("face", "led"):
        return wd["x"], wd["y"], wd["size"], wd["size"]
    return wd["x"], wd["y"], wd["w"], wd["h"]


def column_qrect(col, gap=8):
    """A column's Q-Link frame: fitted round its own cells sideways, the same top and bottom for every column."""
    boxes = [widget_box(wd) for wd in deck_widgets() if wd.get("col") == col]
    every = [widget_box(wd) for wd in deck_widgets() if wd.get("col") is not None]
    l = min(b[0] for b in boxes) - gap
    t = min(b[1] for b in every) - gap
    r = max(b[0] + b[2] for b in boxes) + gap
    btm = max(b[1] + b[3] for b in every) + gap
    return "%d %d %d %d" % (l, t, r - l, btm - t)


def pedal_qrects():
    return [column_qrect(c) for c in range(3)]


def build_tui(widgets, defs_extra):
    defs = list(defs_extra.items())
    bgc = "ff101214"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if k == "knob":
            name = "deck_knob_%d" % wd["frames"]
            x, y, w, h = widget_box(wd)
            ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")), "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always",
                            remap=remap))
        elif k == "face":
            name = "face_" + wd["strip"].split(".")[0]
            ch.append(entry(p + " face", name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["size"], wd["size"]), "Yes", "Hide", "Always", remap=remap))
        elif k == "pill":
            ch.append(entry(p, "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "button":
            ch.append(entry(p + " button", "Button", button_data(wd["on"], wd["off"], 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "led":
            s = wd["size"]
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (wd["x"], wd["y"], s, s), "No", "Hide", "Always", remap=remap))
        elif k == "display":
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", NFR), ("handleName", "Data"))
            ch.append(entry("squash %d" % wd["mode"], "Image", strip, "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]),
                            "No", "Hide", "Always", remap=remap,
                            invalidating=["IndexedEnabling/%d/%d/%s" % (wd["mode"], 2, H("Mode"))]))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs = [obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], ch, "ff5e4330", bg_image="bg_pedal.png")),
                ("qlinkBoundsData", pedal_qrects())),
            obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], bchildren, "ff101214", bg_image="bg_bent.png")),
                ("qlinkBoundsData", brects))]
    replacements = []
    for n, c in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(c))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", BOOL_TEXT.get(n, ["Off", "On"]))))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def build_qlinks():
    def qmap(groups):
        m = {}
        for c, params in enumerate(groups):
            for r, p in enumerate(params):
                if p:
                    m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    face = [list(DECK_COLS[0][1]), list(DECK_COLS[1][1]), list(DECK_COLS[2][1]), [None] * 4]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(face))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap(bent_spec.qlink_columns(bent_spec.SPEC))))]
    prog = qmap([list(DECK_COLS[0][1]), list(DECK_COLS[1][1]), list(DECK_COLS[2][1]), ["Effect On", None, None, None]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Level": 64, "Output": 82, "Sensitivity": 88, "Effect On": 1, "Blend": 127, "Attack": 64, "Release": 64, "Knee": 40,
        "Mode": 0, "Auto": 1, "Bright": 32, "SC HPF": 0, "Link": 127}
DEMO_TEXT = {"Level": "+0.0 dB", "Output": "+4.1 dB", "Sensitivity": "69 %", "Blend": "100 %", "Attack": "2.3 ms",
             "Release": "268 ms", "Knee": "8 dB", "Bright": "+2.3 dB", "SC HPF": "20 Hz", "Link": "100 %"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    return v / 127.0


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=None):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * (wd["frames"] - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            tracked(d, (wd["cx"], wd["cy"] - s // 2 + s + PILL_DY + VAL_H / 2), DEMO_TEXT.get(p, ""), vf, rgba(VAL_COL), track=0.5)
        elif k == "face":
            fi = int(round(norm_of(p) * (wd["frames"] - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, wd["frames"]), (wd["x"], wd["y"]))
        elif k == "pill":
            on = norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k == "button":
            im.alpha_composite(assets[wd["on"] if norm_of(p) >= 0.5 else wd["off"]], (wd["x"], wd["y"]))
        elif k == "led":
            im.alpha_composite(frame(assets[wd["strip"]], int(DEMO.get(p, 0)), wd["frames"]), (wd["x"], wd["y"]))
        elif k == "display":
            if wd["mode"] == DEMO["Mode"]:
                im.alpha_composite(frame(assets[wd["strip"]], int(round(norm_of("Sensitivity") * (NFR - 1))), NFR), (wd["x"], wd["y"]))
    for q in (qrects or []):
        x, y, w, h = map(int, q.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def draw_pedal_tab():
    plate = Image.open(os.path.join(CHASSIS, "pedal.png")).convert("RGBA")
    if plate.size != (W, HT):
        sys.exit("make_skin: tools/chassis/pedal.png is %s, expected %s" % (plate.size, (W, HT)))
    im = desk()
    draw_deck(im)
    # value slots printed into the background (an Image widget under the value label was not drawn on the MPC)
    dd = ImageDraw.Draw(im, "RGBA")
    for wd in deck_widgets():
        if wd["kind"] == "knob":
            x0 = wd["cx"] - 59
            y0 = wd["cy"] - wd["size"] // 2 + wd["size"] + PILL_DY
            dd.rounded_rectangle([x0, y0, x0 + 118, y0 + VAL_H], radius=5, fill=(4, 4, 5, 255), outline=(66, 60, 62, 255))
    # last: the pedal's shadow lies on the desk and on the deck's first 12 px, and fades out there so it never dims the
    # deck's print (everything right of DX0 on the plate is shadow; the solid pedal ends GAP px before it)
    a = np.asarray(plate, np.float32).copy()
    a[DY0:DY1, :, 3] *= np.clip((DX0 + 12 - np.arange(W, dtype=np.float32)) / 12.0, 0.0, 1.0)
    im.alpha_composite(Image.fromarray(a.astype(np.uint8), "RGBA"))
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    # the face's knobs: 300 degrees from 7 o'clock, a white line on a black knurled cap
    save("face_output.png", face_pointer_strip("Output"))
    save("face_sensitivity.png", face_pointer_strip("Sensitivity"))
    save("led_squash.png", led_lit_strip(52))
    _x, _y, pad_w, pad_h = fs_box()
    save("pad_on.png", blank(pad_w, pad_h))
    save("pad_off.png", blank(pad_w, pad_h))
    # the deck: the same knob, smaller, with its own sweep (choices step through their positions)
    r = DKNOB // 2 - 6
    for fr in sorted({wd["frames"] for wd in deck_widgets() if wd["kind"] == "knob"}):
        if fr == 127:
            save("deck_knob_127.png", knob_strip(r, 127, -150, 300, ridges=30, line=(0.04, KNOB_TOP), line_w=0.14, dot_r=0.085, amb=0.14))
        else:
            sweep = 300 if fr > 3 else 120
            save("deck_knob_%d.png" % fr, knob_strip(r, fr, -sweep / 2, sweep, ridges=30, line=(0.04, KNOB_TOP), line_w=0.14, dot_r=0.085, amb=0.14))
    for wd in deck_widgets():
        if wd["kind"] == "pill":
            save(wd["img"] + "_on.png", deck_pill(wd["text"][1], True, wd["w"], wd["h"], wd["caption"]))
            save(wd["img"] + "_off.png", deck_pill(wd["text"][0], False, wd["w"], wd["h"], wd["caption"]))
    save("key_on.png", key_image(True))
    save("key_off.png", key_image(False))
    for m in range(2):
        save("disp_%d.png" % m, display_strip(bool(m)))

    bg_pedal = draw_pedal_tab()
    bg_pedal.convert("RGB").save(os.path.join(a.out, "bg_pedal.png"), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    defs = {}
    for fr in sorted({wd["frames"] for wd in deck_widgets() if wd["kind"] == "knob"}):
        defs["deck_knob_%d" % fr] = knob_cell_def("deck_knob_%d.png" % fr, DKNOB, fr)
    for wd in face_widgets():
        if wd["kind"] == "face":
            nm = "face_" + wd["strip"].split(".")[0]
            if nm not in defs:
                defs[nm] = face_knob_def(wd["strip"], wd["size"], wd["frames"])
    tui = build_tui(pedal_widgets(), defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        render_preview(bg_pedal, pedal_widgets(), assets, pedal_qrects()).convert("RGB").save(os.path.join(a.preview, "Squashz - PEDAL.png"))
        render_preview(bg_pedal, pedal_widgets(), assets, None).convert("RGB").save(os.path.join(a.preview, "Squashz - PEDAL (clean).png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Squashz - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
