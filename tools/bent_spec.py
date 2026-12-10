"""bent_spec.py - Squashz's BENT page: the compressor's board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on Squashz's board).

The board: an OTA gain cell (U1) that does the squashing, a detector (U2) with its rectifier diodes (D1, D2), the
timing cap (C9) that sets how long it holds on, a sample-and-hold daughterboard (U3) the bender bodged on, a supply pot
(RV1) and the LED. The bends:
  PUMP    a fat electrolytic across the timing cap        -> attack and release stretch, the squash breathes
  STARVE  a pot spliced into the supply rail              -> the ceiling sags and rounds off
  RIPPLE  a bodge wire from the rectifier into the control line -> rectifier ripple leaks in: growl
  GASP    a lifted pin on the detector                    -> quiet notes are shut out
  CRUSH   kapton over the S&H board's low bits            -> fewer bits
  HISS    a resistor bridging the gain cell               -> the OTA's noise rises with the squash
  CHIP    three jumpers on the OTA's control pins         -> Stock / Swap (loud gets louder) / Dice (the gain jitters)
  BEND    the toggle that switches all of it in (down = the stock pedal)
Pistachio solder mask, a citrus press squeezing a lemon in the copper, REV GC-70.

Q-Links in COLUMNS (the house direction): left column (bank 1) Pump, Starve, Ripple, Gasp; right column (bank 2)
Crush, Hiss, Chip, BEND. The two-column layout is registered here at import (the Lost Hertz / Puddlez way), so
bent_board.py stays identical to MoodRing's master. The pistachio mask and the press are registered here too.
"""

import math

import bent_board as bb

# ---- Squashz's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("pistachio", dict(sub=(30, 46, 16), pour=(98, 138, 54), hi=(114, 156, 66), hi2=(146, 186, 92),
                                      hatch=(132, 172, 82), panel=(16, 24, 9), line=(236, 246, 218),
                                      dim=(208, 226, 180), edge=(16, 28, 8), bevel=(124, 166, 74)))

_mascot_mask = bb.mascot_mask


def _press_mask(kind, x, y, s=1.0):
    """A citrus press squeezing a lemon: a tray, a lemon half on the cone, the press head on its stem and lever, drops."""
    if kind != "citrus press":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    def ell(cx, cy, rx, ry, fill=255):
        a, b = T(cx - rx, cy - ry), T(cx + rx, cy + ry)
        d.ellipse([bb.P(a[0]), bb.P(a[1]), bb.P(b[0]), bb.P(b[1])], fill=fill)

    def rrect(x0, y0, x1, y1, r, fill=255):
        (ax, ay), (bx, by) = T(x0, y0), T(x1, y1)
        d.rounded_rectangle([bb.P(ax), bb.P(ay), bb.P(bx), bb.P(by)], radius=bb.P(r * s), fill=fill)

    rrect(40, 186, 240, 206, 8)                                              # base plate
    poly([(78, 186), (66, 132), (214, 132), (202, 186)])                     # the juice tray
    ell(140, 132, 74, 10, 0)                                                 # its rim, cut
    ell(140, 134, 70, 7)
    poly([(128, 134), (140, 98), (152, 134)])                                # the reamer cone
    # the lemon half, squashed flat under the press head
    ell(140, 112, 56, 28)
    poly([(76, 112), (60, 106), (76, 102)])                                  # its tips
    poly([(204, 112), (220, 106), (204, 102)])
    ell(140, 112, 44, 18, 0)                                                 # the pith ring (cut), then the flesh
    ell(140, 112, 38, 13)
    for k in range(8):                                                       # segment lines through the flesh
        a = k * 22.5
        x0, y0 = 140 + math.cos(math.radians(a)) * 6, 112 + math.sin(math.radians(a)) * 3
        x1, y1 = 140 + math.cos(math.radians(a)) * 37, 112 + math.sin(math.radians(a)) * 12
        d.line(bb.pts([T(x0, y0), T(x1, y1)]), fill=0, width=max(2, int(2 * s * bb.K)))
    # the press: a head on a stem, a lever arm on a pivot
    rrect(92, 58, 188, 86, 10)                                               # head
    rrect(132, 14, 148, 60, 4)                                               # stem
    ell(140, 14, 14, 10)
    rrect(140, 6, 270, 20, 6)                                                # lever
    ell(258, 13, 9, 9, 0); ell(258, 13, 4, 4)                                # pivot hole
    rrect(250, 20, 268, 70, 5)                                               # the post
    # drops
    for k, (cx, cy) in enumerate(((60, 150), (50, 170), (40, 190), (226, 156), (240, 172))):
        dots.append((T(cx, cy)[0], T(cx, cy)[1], (6 - k * 0.5) * s))
    extras.append((bb.bezier(T(70, 124), T(40, 130), T(30, 150), T(30, 176), 24), 2.0))   # a juice stream
    return m, extras, dots


bb.mascot_mask = _press_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
RV1 = (400, 176)         # STARVE pot in the supply rail
UIN = (640, 100)         # the input buffer
U1 = (650, 400)          # the OTA gain cell
U2 = (470, 290)          # detector
D1 = (730, 296)          # rectifier diodes
D2 = (730, 324)
U3 = (470, 470)          # the sample-and-hold board the bender bodged on
C9 = (790, 424)          # the timing cap (PUMP)
R12 = (690, 800, 528)    # HISS resistor (x0, x1, y)
JMP = (850, 470)         # CHIP jumpers
U4 = (850, 100)          # output buffer
U5 = (850, 220)          # control driver


def parts(d, lyr):
    _ = lyr
    bb.dip(d, UIN[0], UIN[1], 8, 120, 46, ["IN", "BUFFER"], print_size=13)
    bb.silk_text(d, (UIN[0] - 96, UIN[1] + 30), "U6", 14)
    bb.dip(d, U1[0], U1[1], 8, 150, 54, ["OTA", "GAIN CELL"], print_size=14)
    bb.silk_text(d, (U1[0] - 100, U1[1] - 40), "U1", 14)
    bb.dip(d, U2[0], U2[1], 8, 130, 48, ["DETECTOR", "PEAK"], print_size=13)
    bb.silk_text(d, (U2[0] - 96, U2[1] + 22), "U2", 14)
    bb.glass_diode(d, D1[0], D1[1], (210, 120, 60), (20, 20, 20))
    bb.glass_diode(d, D2[0], D2[1], (210, 120, 60), (20, 20, 20))
    bb.silk_text(d, (D1[0] + 40, D1[1] - 8), "D1", 13)
    bb.silk_text(d, (D2[0] + 40, D2[1] - 8), "D2", 13)
    bb.dip(d, U3[0], U3[1], 8, 96, 40, ["S+H", "BODGE"], print_size=13)
    bb.silk_text(d, (U3[0] - 92, U3[1] + 6), "U3", 14)
    bb.dip(d, U4[0], U4[1], 8, 90, 38, ["OUT", "BUFFER"], print_size=13)
    bb.silk_text(d, (U4[0] + 52, U4[1] - 6), "U4", 14)
    bb.dip(d, U5[0], U5[1], 8, 100, 40, ["CONTROL", "DRIVE"], print_size=13)
    bb.silk_text(d, (U5[0] + 60, U5[1] - 6), "U5", 14)
    bb.trimpot(d, RV1[0], RV1[1], 28, 60)
    bb.silk_text(d, (RV1[0] - 12, RV1[1] + 22), "RV1", 13)
    bb.electrolytic(d, C9[0], C9[1], 22, None)
    bb.silk_text(d, (C9[0] + 32, C9[1] + 8), "C9 470u", 13)              # beside the cap, clear of the traces under it
    bb.resistor(d, R12[0], R12[1], R12[2])
    bb.silk_text(d, (R12[0] + 44, R12[2] - 30), "R12", 13)
    for k in range(3):
        bb.silk_rect(d, (JMP[0] - 30 + k * 34 - 12, JMP[1] - 10, JMP[0] - 30 + k * 34 + 12, JMP[1] + 10), r=3)
    bb.silk_text(d, (JMP[0] - 48, JMP[1] + 16), "JP1  STOCK SWAP DICE", 12)
    bb.ceramic(d, 920, 300, 9, "10n")
    bb.led(d, 920, 380, 9, (222, 30, 38))
    bb.silk_text(d, (934, 373), "LED", 12)


SPEC = dict(
    mask="pistachio",
    title="SQUASHZ",
    rev="REV GC-70",
    mascot=("citrus press", 520, 150, 0.82),
    seed=70,
    top=[
        dict(kind="knob", param="Pump", name="Pump", pad_dx=LPAD, to=(C9[0] - 20, C9[1] - 14),
             path=bb.route_hv(lpad(0), (C9[0] - 20, C9[1] - 14))),
        dict(kind="knob", param="Starve", name="Starve", pad_dx=LPAD, to=(RV1[0] - 14, RV1[1] + 10),
             path=bb.route_hv(lpad(1), (RV1[0] - 14, RV1[1] + 10))),
        dict(kind="knob", param="Ripple", name="Ripple", pad_dx=LPAD, to=(D1[0] - 52, D1[1]),
             path=bb.route_hv(lpad(2), (D1[0] - 52, D1[1]))),
        dict(kind="knob", param="Gasp", name="Gasp", pad_dx=LPAD, to=(U2[0] - 60, U2[1] - 26),
             path=bb.route_hv(lpad(3), (U2[0] - 60, U2[1] - 26))),
    ],
    bottom=[
        dict(kind="knob", param="Crush", name="Crush", pad_dx=RPAD, to=(U3[0] + 44, U3[1] - 20),
             path=bb.route_hv(rpad(0), (U3[0] + 44, U3[1] - 20))),
        dict(kind="knob", param="Hiss", name="Hiss", pad_dx=RPAD, to=(R12[1] - 6, R12[2]),
             path=bb.route_hv(rpad(1), (R12[1] - 6, R12[2]))),
        dict(kind="seg", param="Chip", name="Chip", options=["Stock", "Swap", "Dice"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(UIN[0] + 60, UIN[1]), (U4[0] - 46, U4[1])],                                  # input buffer -> out buffer
        [(U2[0] + 66, U2[1]), (D1[0] - 50, D1[1] + 12)],                               # detector -> rectifier
        [(D2[0] + 50, D2[1]), (U5[0] - 52, U5[1] + 16)],                               # rectifier -> control drive
        [(U5[0], U5[1] + 22), (U5[0], 340), (U1[0] + 60, U1[1] - 10)],                 # control drive -> OTA control pin
        [(U3[0] + 48, U3[1]), (U2[0] - 40, U2[1] + 24)],                               # S+H -> detector
        [(C9[0], C9[1] - 22), (U5[0] + 10, U5[1] + 40)],                               # timing cap
        [(UIN[0] - 60, UIN[1]), (U2[0] - 40, UIN[1]), (U2[0] - 40, U2[1] - 24)],       # input path
        [(U1[0] - 76, U1[1]), (U2[0] + 10, 360), (U2[0] + 10, U2[1] + 26)],            # OTA <- detector tap
    ],
    parts=parts,
    tape=[(560, 470, 70, 20, -8, 70)],
    wires=[
        ((D2[0] + 12, D2[1] + 6), (740, 360), (720, 380), (U1[0] + 56, U1[1] - 10), (226, 60, 60)),             # RIPPLE
        ((RV1[0] + 12, RV1[1] - 10), (410, 140), (420, 120), (UIN[0] - 56, UIN[1] - 6), (60, 160, 236)),        # STARVE
        ((U2[0] + 56, U2[1] + 22), (560, 330), (600, 360), (U1[0] - 40, U1[1] - 18), (240, 200, 40)),           # GASP
    ],
    leads=[((R12[0] - 6, R12[2]), (U1[0] + 30, U1[1] + 22), 20, 160, (220, 40, 40), 50)],                      # HISS
    glue=[(C9[0], C9[1], 36, 28)],
    kapton=[(U3[0] + 4, U3[1] + 30, 70, 14, 6, 70)],
    sticker=(1190, 396),
    notes=[
        (838, 396, "fat cap", 19, 3),
        (340, 226, "starve the rail", 19, -3),
        (805, 263, "leak the ripple", 17, -3),
        (380, 40, "lift a pin", 19, 4),
        (380, 520, "cut the low bits", 19, -4),
        (770, 556, "let it hiss", 19, 3),
        (836, 498, "pick an OTA", 19, 4),
        (1130, 548, "flip it", 20, -5),
    ],
    arrows=[[(900, 560), (920, 552), (944, 540)]],
    skulls=[(1150, 120, 10)],
    stars=[(352, 128), (938, 252)],
    tag=(852, 322),
    legend=(360, 566),
)

PRODUCT = "Squashz"
TABS = ["PEDAL", "BENT"]
ACTIVE = 1
DEMO = {"Pump": (0.4, "40 %"), "Starve": (0.25, "25 %"), "Ripple": (0.0, "Off"), "Gasp": (0.35, "35 %"),
        "Crush": (0.5, "50 %"), "Hiss": (0.15, "15 %"), "Chip": (1, ""), "Bend": (1, "")}
