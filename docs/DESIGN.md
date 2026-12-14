# Squashz: design notes

## What it recreates

The MXR Dyna Comp (M-102), the small red OTA compressor stompbox, in its box-logo edition with an LED. The reference is a
straight-on photo (Wikimedia Commons, CC BY-SA 2.0, saved in `briefs/Squashz-ref/`, reference only, never shipped) plus general
published descriptions of the circuit (an OTA gain cell with a rectifier-and-cap detector: fast attack, medium release, a high
ratio that rises with SENSITIVITY, the pick "click" through the attack, a slight treble loss). Nothing was copied: every number
below that no source gives is "our reading".

## Engine (src/squash_engine.h)

- Detector: rectified input (after a one-pole SC high-pass), stereo linkable (Link 0..100 % pulls each side's detector to the louder
  one), a peak follower with separate attack and release.
- Gain computer in dB with a soft knee: threshold T and ratio R follow SENSITIVITY s (0..1). Dyna: T = -6 - 34 s dB, R = 3 + 17 s
  (our reading: the real pedal has one knob that moves threshold and ratio together). Opto: T = -4 - 30 s, R = 2.5 + 6 s (our
  reading of a program-dependent LA-style compressor; PEAK REDUCTION = SENSITIVITY).
- Dyna timing: attack 0.3 .. 18 ms (default 2.3), release 60 ms .. 1.2 s (default 270 ms). The real values are not published
  (the brief says 1-5 ms and 200-500 ms; ours default inside that).
- Opto: a fast peak follower, then two gain-reduction stages from the same target: a fast one (attack from the Attack knob, at least
  10 ms; release 60 ms) and a slow one (release 0.5 .. 5 s from RELEASE, stretched up to 3x by a hold accumulator that rises while
  the reduction exceeds 3 dB, 1.5 s up, 3 s down). The two are averaged, so after a note the first half of the recovery is fast and
  the rest slow, and it slows the longer it was held.
- Wet path: gain, then (Dyna only) a one-pole low-pass at 9.5 kHz (the OTA path's slight treble loss, our reading), then the BRIGHT
  high shelf (RBJ, 3 kHz, 0..+9 dB), then auto makeup (1.3 x the gain reduction at a -14 dB reference level, at most 28 dB, scaled by
  Blend so the dry share needs none), then BLEND with the dry, then OUTPUT and Level, then a soft ceiling that keeps every
  sample under 0.9. Bypass is a bit-exact copy (the footswitch crossfades over 10 ms).
- Bends only run while BEND is up, with their own RNG: Pump (attack and release x up to 6 and 8, opto slow stage x5), Starve (a soft,
  asymmetric ceiling that drops to 0.3), Ripple (a fast gain term from the rectified input), Gasp (an expander below about -50 dB,
  raised by the knob), Crush (down to 3 bits), Hiss (noise from a filtered RNG, louder with the gain reduction), Chip: Swap (the
  gain control reversed, loud gets up to about +6 dB louder, no makeup) / Dice (an 8 Hz random gain offset).
- CPU: fast log2 / exp2 (no libm per sample), coefficients per block, two channels.

## The face (tools/make_skin.py)

Reference: `briefs/Squashz-ref/photo_front.jpg` (617 x 967). Body measured 0.544 : 1; colours sampled (about 203, 56, 62), then muted
a little (the loud-pedals rule): 202, 64, 58, satin.

| Real pedal | Ours |
|---|---|
| Bright red die-cast box, fine hammer sparkle, a wear chip at the lower right | Same colour, muted; fine glitter plus a coarse blotchy hammer grain, softer bevels, a few worn flecks at the lower right |
| Two big glossy black knobs with a white line pointer and a small dot at its foot, labels OUTPUT, SENSITIVITY under them | Same layout and size (r 74 px), glossy cap with faint knurl, a dot at the pointer's foot, labels in a wide light sans |
| Vertical OUTPUT (left) and INPUT (right) on the sides | Same, rotated the same way |
| The maker's logo in a thick rounded rectangle | Our crate icon over GREASYCRATEZ in the same rounded rectangle |
| Small red LED in a dark bezel | A film strip (dark when off, lit with a halo when on, via led_glow.py) bound to Effect On |
| Round chrome footswitch in a stacked, threaded nut, shadow to the right | Silver stack of offset discs and a short silver cylinder button, shadow to the right; the touch area covers it |
| "dyna comp", lowercase, light, wide-spaced | "squashz", lowercase, the same weight and rhythm (Montserrat Light-ish), a faint lip highlight |
| Jack nubs on the sides | Same, small chrome nubs |

What still differs: the real knobs are irregular and tilted by the photo's perspective; ours are round. The real print is slightly
heavier, and the real texture is coarser than a 1x screen shows.

## Reskin 2026-12-10 (0.1.1, skin only)

A second designer's pass over the face, against `briefs/Squashz-ref/photo_front.jpg` and the Slicez page. No parameter, Q-Link
slot, layout rectangle on the deck or source file changed; `skins/Q-Links.json` is byte-identical to 0.1.0. The table above
describes 0.1.0; this one is the face as it is now.

| Part | Real pedal (photo) | Ours now | What changed from 0.1.0 |
|---|---|---|---|
| Box | Orange-red die-cast box, hammer paint whose bumps catch the light, rounded-over edges | 198, 58, 48 satin (photo about 203, 56, 62), a lit hammer grain from a height map (bump shoulders and tops catch the one top-left light), a rounded-over edge lit top-left and shaded bottom-right, corner radius 21 px | Was a flat fill with salt-noise glitter and a side-only bevel; warmer and a touch deeper; corner radius 24 to 21 |
| Knobs | Two big glossy black knobs that nearly touch, white line on the top, a dot at its foot on the skirt | r 77 px, nearly touching; flat gloss top with a soft window reflection and rim light, knurled wall, flared skirt with one specular sweep top-left and a cold bounce low right, lit lip, contact shadow; one pointer: the line crosses the top, runs over its edge and down the wall and skirt (a little dimmer there) into the dot at its foot | Were flat black discs (r 74) with the dot on the wrong side of the centre |
| Deck knobs | (ours) | The same knob, small, with a lighter lip so it reads on the dark deck | Were the family's knurled cap with a bar |
| Print | Black, bold grotesque caps | Montserrat 665 squeezed to 93 % width, drawn at 4 x, one ink, a faint lit lower-right edge | Crisper; medium weight as the photo (730 in the first draft of this pass read extra-bold) |
| Logo box | The maker's logo in a thick rounded rectangle | Crate over GREASYCRATEZ (wide, heavy) centred in the same box, 5.5 px stroke, drawn at 4 x | Crisp edges; the crate was drawn at 1 x |
| LED | Small red lens deep in a black bezel | Black bezel with a lit shoulder, small domed lens; dark when off, lit with led_glow's halo when on | Bezel had a chrome rim the photo does not have |
| Footswitch | Plain satin button standing out of a stacked, threaded chrome nut | Washer, three stacked rings with turned-metal (two bright, two dark lobes) reflections, thread lines and the red box mirrored in the dark bands, a well, the button's wall and a satin brushed top with a chamfer; shadow to the lower right | Was a pile of grey discs |
| Wordmark | "dyna comp": light, wide, squarish lowercase | "squashz" in Jura (OFL) 420, tracked to 74 % of the box width | Was Montserrat Light, a different letter shape |
| Wear | A few chips along the right edge and at the lower right | Six small bare-metal chips in the same places | Smoother, inside the plate |
| Jacks | Barely visible nubs on both sides | Small chrome barrels with a bright and a dark band | Were grey tabs |
| BENT | (ours) | Every label reads: "C9 470u" beside the cap, "U3" left of its chip, "leak the ripple" off the mascot (under U5, by D1 / D2), "pick an OTA" under the jumpers, "fat cap" clear of the LED's label, a star off a trace; the WARRANTY sticker stays tucked behind the Chip card, as on every board of the family | Label collisions only |

What still differs, and why:
- The photo is taken from above the pedal's centre, so its knob tops lean up and its footswitch button leans far down the face.
  Ours is drawn straight on: round knobs, and the button only 17 px down the face (the photo's is about 33 px at our scale).
- The real paint is brighter and its flecks sharper. Ours is muted on purpose (the "loud pedals softened" rule).
- The real labels are a narrower grotesque; Montserrat is wider, so ours is squeezed to 93 % width.
- The photo's knobs show no knurl (blur); ours show the knurled wall, calmly, so the knob has form at 1 x.
- THE SQUASH panel still switches film strips on the two-way Mode switch: works offline, untested on hardware.

Rounds: six look-and-fix rounds against `compare.png` (1: lit knob, finish, footswitch, LED, print; 2: gloss, pebbled grain, chips,
wordmark weight; 3: colour, knob and footswitch size, positions; 4: knob margins, chips, jacks, off states; 5: button size, BENT
labels; 6, after the central review: label weight, the pointer joined to its dot, four BENT labels). Not installed on any MPC, not seen on the MPC screen.

## The deck (ours)

Three Q-Link columns of four, the same size and evenly spaced: A SQUASH (Sensitivity, Output, Blend, Attack), B MODE + FEEL (Release,
Knee, Mode, Auto), C FINISH (Bright, SC HPF, Link, Level). Mode and Auto are pills the height of a knob cell with a caption. Every
face parameter (Output, Sensitivity, Effect On) is also on the deck or the big key. Picture panel THE SQUASH: 32 frames of the
transfer curve per mode, bound to Sensitivity and switched by Mode (IndexedEnabling), and the click sketch (an envelope that
starts at full level and settles to the squashed level with the attack time constant). The big key toggles Effect On and shows its
state.

## Level and tests

`tests/dsp_test.cpp` measures the ratio at three settings, attack and release in both modes, the pick click, Init level, blend,
clicks, every program, a 30 s fuzz and CPU. `briefs/level_check.exe` is the arbiter for levels: Init pluck -0.2 dB, pad -1.2 dB;
programs span -2.3 .. +2.6 dB; peaks 0.9 or under.

## Reviews

2026-12-10: four look-and-fix rounds against `briefs/Squashz-ref/compare.png` (knobs and footswitch hardware, body grain, labels,
the pointer dot, wear, BENT layout). Not yet reviewed by a second agent.

2026-12-10, later: the reskin above (0.1.1), five more rounds by a second designer; waiting for the central review.
