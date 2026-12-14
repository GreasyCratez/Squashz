"""Squashz face geometry, shared by the painter (face_paint.py) and the 3D bake (render_pedal.py). No dependencies.

Face units: 340 wide x 625 tall, origin top left, laid out from the reference photo (briefs/Squashz-ref, never shipped):
the small die-cast compressor pedal, two big knobs on top, a logo box, one LED, one footswitch, seen straight down.
Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the box's centre.
"""
FW, FH = 340, 625
PED_W = 2.60                         # inches across
PED_L = PED_W * FH / FW              # 4.78 long
PED_H = 1.30                         # box height
UNIT = PED_W / FW                    # inches per face unit

OUTPUT = (82, 102)                   # the two big knobs
SENS = (258, 102)
KNOB_R = 70                          # face units (they nearly touch, as in the photo)
LED = (168, 370)
LED_R = 8.5                          # the lens; the bezel round it is 1.8x
FS = (168, 458)                      # footswitch
JACK_V = 288                         # the side jacks, face units from the top
LOGO_BOX = (82, 254, 256, 324)       # the rounded rectangle round the mark


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT
