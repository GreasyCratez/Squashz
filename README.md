# Squashz

![Squashz](docs/screenshots/squashz.png)

A squash compressor for Akai MPC standalones, by GreasyCratez. Modelled on the classic OTA "squash" stompbox:
SENSITIVITY and OUTPUT as on the pedal, the fast attack that lets the pick "click" through, plus our own opto mode, parallel
BLEND, a bright shelf, a sidechain high-pass, stereo link, auto makeup and a BENT page of circuit bends.

Status: 0.1.1 (2026-12-10) is a skin-only pass over 0.1.0 (the face redrawn as lit hardware, see docs/DESIGN.md
"Reskin 2026-12-10"); built and tested offline; tested on the MPC Key 61 (MPC OS 3.10.1.12) on 2026-12-10.

Needs MPC OS 3.10.1 or later with External plugins enabled (Preferences > Enhancements (Beta) > Enable Enhancements and
External Plugin Support). It runs on the MPC Sample as Knob FX (firmware v1.4.0 or later; see the table below).

## Pages

- **PEDAL**: on the left the real pedal, upright and touch only (turn OUTPUT and SENSITIVITY, tap the footswitch; the red LED
  shows Effect On). On the right the SQUASH DECK (ours, marked "not on the pedal") with three Q-Link columns, THE SQUASH
  picture (the transfer curve and the pick-click sketch, following Sensitivity and Mode) and one big touch key that toggles
  the effect like the footswitch.
- **BENT**: the circuit-bent compressor board, two Q-Link columns.

## Controls

| Q-Link column (Key 61) | Top to bottom |
|---|---|
| A SQUASH | Sensitivity, Output, Blend, Attack |
| B MODE + FEEL | Release, Knee, Mode (Dyna / Opto), Auto makeup |
| C FINISH | Bright, SC HPF, Link, Level |
| BENT left | Pump, Starve, Ripple, Gasp |
| BENT right | Crush, Hiss, Chip, BEND |

- **Sensitivity**: more squash (threshold down, ratio up). Dyna: threshold -6 to -40 dB, ratio 3:1 to 20:1. Opto: -4 to -34 dB,
  2.5:1 to 8.5:1 (our reading, see docs/DESIGN.md).
- **Output**: volume after the compressor, -24 to +12 dB. **Level**: ours, a trim after everything (parameter 0).
- **Blend**: parallel mix, 100 % = the pedal.
- **Attack**: 0.3 to 18 ms (Opto stretches it, at least 10 ms). **Release**: Dyna 60 ms to 1.2 s; Opto sets the slow stage, 0.5 to 5 s.
- **Knee**: 0 to 24 dB (Opto adds 10 dB). **Mode**: Dyna is the OTA squash; Opto has a two-stage, program-dependent release.
- **Auto**: makeup gain from the gain computer, so Init lands near the level of bypass. **Bright**: 0 to +9 dB shelf at 3 kHz on the
  compressed signal (the Dyna path rolls the treble off a little on its own). **SC HPF**: 20 to 300 Hz in the detector. **Link**: stereo link.
- **BENT** (all inert while BEND is down; Bend Off is bit-identical): Pump (attack and release stretch, it breathes), Starve (the
  ceiling sags), Ripple (growl), Gasp (quiet notes shut out), Crush (fewer bits), Hiss (noise rising with the squash),
  Chip: Stock / Swap (loud gets louder) / Dice (the gain jitters).

## Programs

Init (the pedal at classic settings, engaged), Country Chicken, Funk Squeeze, Sustain Singer, Drum Room Smash, Parallel Lift,
Bass Anchor, Opto Glue, Vocal Leveller, Slow Opto Bloom, Soft Touch, Pump Bus, Wide Stereo Hold, Brickwall Shine, and four
"Bent: ..." programs.

## MPC Sample (Knob FX)

Short name SQUASHZ. Program 0 (Init) is engaged and audible with only these six knobs.

| Knob | Parameter | What it does |
|---|---|---|
| 1 | Sensitivity ("Squash") | how hard it squashes |
| 2 | Output | volume |
| 3 | Blend | parallel mix |
| SHIFT 1 | Mode ("Opto") | Dyna / Opto (flips at half turn) |
| SHIFT 2 | Release | release time |
| SHIFT 3 | Bright | treble shelf |

Init: Sensitivity 50 %, Output 0 dB, Blend 100 %, Dyna, Release ~270 ms, Bright +2.3 dB, Auto on, Effect On.

## Measured (PC, offline; tests/dsp_test.cpp)

- Dyna, 1 kHz sine, between -24 and -8 dB in: Sensitivity 25 % gives about 1.4:1, 50 % about 4.6:1, full about 20:1 at the knee and
  past (the slope between those levels reads higher because of the peak follower's ripple).
- Dyna attack (63 %) 1.3 ms, release (to 37 %) 540 ms at Release 64; Opto attack 18 ms, release about 1.1 s at the same setting.
- The pick click: the first 2 ms of a tone burst pass about 17 dB over the settled level at Sensitivity 87 %.
- Init level: within -2 .. +2.5 dB of bypass and every program within -5 .. +4 dB on the level_check tool's pluck and pad.
- CPU: the heaviest path (Opto with bends) renders 20 s of audio in 0.1 s on this PC (about 0.5 % of one core); on the MPC's ARM
  expect low single digits of a percent. No allocation, locks or I/O in process(); fast log2 / exp2 approximations, no per-sample
  transcendentals. No lookahead, so no latency.

## Not implemented / our reading

The real pedal's exact curve, timing and ratio are not published; every number above is our reading (docs/DESIGN.md). The
transfer curve picture ignores makeup.

## Build

```
python tools/build_all.py
```

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT licence. Copyright (c) 2026 GreasyCratez. No third-party DSP code; Barlow Semi Condensed, Montserrat, Jura and Sedgwick Ave
(OFL) are used for the skin art (licences in tools/fonts). Modelled on a classic compressor pedal; no brand name, logo or art of the real
pedal is used in the plugin.

## Changes

* **0.2.1** (2026-12-31): skin only. The pedal and the deck now lie on a butcher-block desk, with wood showing all round. Sound, parameters and Q-Link layout unchanged. Tested on the MPC Key 61.
* **0.2.0** (2026-12-14): new look, skin only. The pedal is a 3D render of the box (satin red enamel, two glossy black knobs with live white pointers, lit LED, chrome footswitch) and the deck beside it is a black plate with a silver frame, like Howlz. Sound, parameters and Q-Link layout unchanged.
* **0.1.2** (2026-12-12): picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
* **0.1.1** (2026-12-10): First release. Tested on the MPC Key 61 (MPC OS 3.10.1.12) on 2026-12-10.
