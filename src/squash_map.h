// squash_map.h - parameter defaults, the plain-value -> engine Settings map and the factory programs.
//
// SPDX-License-Identifier: MIT
//
// Shared by the plugin and tests/dsp_test.cpp, so the tests render exactly the programs the user gets.

#pragma once

#include "squash_engine.h"
#include "squash_params.h"

#include <cmath>
#include <initializer_list>

namespace sqp {

// Plain defaults, in parameter order (knobs 0..127, choices = index, switches 0/1).
constexpr float kDef[kNumParams] = {
    64,                       // Level: 0 dB
    64, 64,                   // Output (0 dB), Sensitivity (half way)
    1,                        // Effect On
    127, 64, 64, 40,          // Blend 100 %, Attack ~2 ms, Release ~270 ms, Knee ~7.5 dB
    0, 1, 32, 0, 127,         // Mode Dyna, Auto makeup on, Bright +2.3 dB, SC HPF 20 Hz, Link 100 %
    0, 0, 0, 0, 0, 0, 0, 0,   // BENT
};

inline sqz::Settings toSettings(const float* v)
{
    auto b = [&](int k) { return v[k] >= 0.5f; };
    sqz::Settings s;
    s.level = v[kLevel]; s.output = v[kOutput]; s.sens = v[kSens]; s.engage = b(kEngage);
    s.blend = v[kBlend]; s.attack = v[kAttack]; s.release = v[kRelease]; s.knee = v[kKnee];
    s.opto = b(kMode); s.autoMakeup = b(kAuto);
    s.bright = v[kBright]; s.scHpf = v[kScHpf]; s.link = v[kLink];
    s.bend = b(kBend);
    s.bPump = v[kBPump]; s.bStarve = v[kBStarve]; s.bRipple = v[kBRipple]; s.bGasp = v[kBGasp];
    s.bCrush = v[kBCrush]; s.bHiss = v[kBHiss];
    s.bChip = std::clamp((int)std::lround(v[kBChip]), 0, 2);
    return s;
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::initializer_list<KV> kv; };

// Factory programs, each built around a different part of the pedal. The last four carry bends.
inline const std::initializer_list<ProgDef>& programs()
{
    static const std::initializer_list<ProgDef> p = {
        { "Init", {} },
        { "Country Chicken", { { kSens, 84 }, { kAttack, 92 }, { kRelease, 40 }, { kBright, 70 }, { kOutput, 58 } } },
        { "Funk Squeeze", { { kSens, 104 }, { kAttack, 70 }, { kRelease, 30 }, { kBright, 64 }, { kKnee, 20 }, { kOutput, 54 } } },
        { "Sustain Singer", { { kSens, 116 }, { kAttack, 50 }, { kRelease, 96 }, { kBright, 50 } } },
        { "Drum Room Smash", { { kSens, 120 }, { kAttack, 96 }, { kRelease, 44 }, { kBlend, 72 }, { kOutput, 74 } } },
        { "Parallel Lift", { { kSens, 127 }, { kAttack, 70 }, { kRelease, 64 }, { kBlend, 56 }, { kBright, 60 }, { kOutput, 74 } } },
        { "Bass Anchor", { { kSens, 90 }, { kAttack, 60 }, { kRelease, 70 }, { kScHpf, 100 }, { kBright, 12 } } },
        { "Opto Glue", { { kMode, 1 }, { kSens, 70 }, { kRelease, 64 }, { kKnee, 80 } } },
        { "Vocal Leveller", { { kMode, 1 }, { kSens, 92 }, { kRelease, 60 }, { kBright, 50 }, { kScHpf, 60 } } },
        { "Slow Opto Bloom", { { kMode, 1 }, { kSens, 108 }, { kRelease, 110 }, { kKnee, 100 }, { kBright, 36 }, { kOutput, 58 } } },
        { "Soft Touch", { { kMode, 1 }, { kSens, 40 }, { kRelease, 40 }, { kKnee, 110 } } },
        { "Pump Bus", { { kSens, 110 }, { kAttack, 30 }, { kRelease, 100 }, { kKnee, 10 }, { kLink, 127 } } },
        { "Wide Stereo Hold", { { kSens, 96 }, { kAttack, 64 }, { kRelease, 70 }, { kLink, 20 } } },
        { "Brickwall Shine", { { kSens, 127 }, { kAttack, 10 }, { kRelease, 50 }, { kBright, 90 }, { kKnee, 0 } } },
        { "Bent: Hissy Gate", { { kBend, 1 }, { kBHiss, 80 }, { kBGasp, 70 }, { kSens, 100 } } },
        { "Bent: Breathing Cap", { { kBend, 1 }, { kBPump, 90 }, { kSens, 104 } } },
        { "Bent: Starved Growl", { { kBend, 1 }, { kBStarve, 70 }, { kBRipple, 60 }, { kSens, 90 }, { kOutput, 74 } } },
        { "Bent: Upside Down", { { kBend, 1 }, { kBChip, 1 }, { kBCrush, 30 }, { kSens, 80 }, { kOutput, 52 } } },
    };
    return p;
}

}  // namespace sqp
