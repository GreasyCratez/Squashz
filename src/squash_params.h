// squash_params.h - Squashz parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// The real pedal's face: OUTPUT, SENSITIVITY, the footswitch (with its LED). Everything else is ours and lives on the
// deck. Knobs are 0..127 like the rest of the family.

#pragma once

namespace sqp {

enum P
{
    kLevel,                                     // ours: output trim, +-12 dB. Parameter 0 is nudged by the host on load.
    // --- the pedal face, left to right ------------------------------------------------------------------------------
    kOutput,                                    // OUTPUT: the volume after the compressor
    kSens,                                      // SENSITIVITY: how much squash (threshold down, ratio up)
    kEngage,                                    // the footswitch (its LED shows it)
    // --- ours, on the deck ----------------------------------------------------------------------------------------------
    kBlend,                                     // parallel mix: 100 % = the pedal, less = New York style
    kAttack,                                    // how long the OTA takes to grab (the pick "click" comes through)
    kRelease,                                   // Dyna: the release; Opto: the slow stage's time
    kKnee,                                      // hard .. soft knee
    kMode,                                      // Dyna (OTA) / Opto (LA-style, program-dependent release)
    kAuto,                                      // automatic makeup gain
    kBright,                                    // treble shelf on the compressed signal (the OTA path dulls it)
    kScHpf,                                     // high-pass in the detector: bass stops triggering the squash
    kLink,                                      // stereo link of the detectors
    // --- BENT page: circuit bends, all inert while Bend is down ----------------------------------------------------------
    kBPump, kBStarve, kBRipple, kBGasp, kBCrush, kBHiss, kBChip, kBend,
    kNumParams
};

}  // namespace sqp
