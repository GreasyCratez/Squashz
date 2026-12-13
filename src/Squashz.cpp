// Squashz.cpp - Squashz: an OTA "squash" compressor with an optional opto mode, an insert effect for standalone MPCs,
// modelled on the MXR Dyna Comp (see README).
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/squash_engine.h (signal flow in its header), the parameter list in src/squash_params.h, the
// defaults / settings map / factory programs in src/squash_map.h (shared with the tests). This file feeds the engine
// and formats the values for the screen.
//
// Threads (the MoodRing 0.1.3 way): Squashz never calls the host, never writes its own parameters and starts no
// threads. prepare() / reset() can arrive on the UI thread while process() runs (host contract), so they only raise a
// flag and the engine is reset at the start of the next block, on the audio thread. The footswitch LED is drawn by
// the skin straight from the Effect On parameter.
//
// Parameters (0..127 unless noted): 0 Level (ours, output trim), the pedal's OUTPUT and SENSITIVITY, the footswitch,
// then ours: Blend, Attack, Release, Knee, Mode (Dyna / Opto), Auto makeup, Bright, SC HPF, Link, and the BENT page.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "squash_engine.h"
#include "squash_map.h"
#include "squash_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace sqp;

class Squashz : public mpc::Plugin
{
public:
    Squashz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, kDef[idx], "", 0)); };
        auto sw = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, kDef[idx] >= 0.5f)); };
        knob("level", "Level", kLevel);
        // the pedal face
        knob("output", "Output", kOutput);
        knob("sens", "Sensitivity", kSens);
        sw("engage", "Effect On", kEngage);
        // ours, on the deck
        knob("blend", "Blend", kBlend);
        knob("attack", "Attack", kAttack);
        knob("release", "Release", kRelease);
        knob("knee", "Knee", kKnee);
        sw("mode", "Mode", kMode);                 // off = Dyna (OTA), on = Opto
        sw("auto", "Auto", kAuto);
        knob("bright", "Bright", kBright);
        knob("schpf", "SC HPF", kScHpf);
        knob("link", "Link", kLink);
        // BENT page: circuit bends on the compressor's board. Plugin-only; inert while Bend is down.
        knob("b_pump", "Pump", kBPump);        // a fat cap on the timing network: attack and release stretch, it breathes
        knob("b_starve", "Starve", kBStarve);  // a pot on the supply: the ceiling sags and rounds off
        knob("b_ripple", "Ripple", kBRipple);  // rectifier ripple leaks into the control current: growl
        knob("b_gasp", "Gasp", kBGasp);        // a lifted pin on the detector: quiet notes are shut out
        knob("b_crush", "Crush", kBCrush);     // kapton over the converter's low bits
        knob("b_hiss", "Hiss", kBHiss);        // the OTA's noise floor, rising with the squash
        addParam(choiceParam("b_chip", "Chip", { "Stock", "Swap", "Dice" }, 0));   // the OTA's control pins
        addParam(boolParam("b_bend", "Bend", false));                              // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Squashz: parameter count mismatch");
        addPrograms();
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { engine_.prepare((float)newFs); resetPending_.store(false); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = param(i).toPlain(getNormalised(i));
        engine_.set(toSettings(v));

        const int n = ctx.numFrames;
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[40];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        switch (index)
        {
            case kLevel:
                std::snprintf(buf, sizeof buf, "%+.1f dB", (double)sqz::levelDb(v)); out = buf; return true;
            case kOutput:
                std::snprintf(buf, sizeof buf, "%+.1f dB", (double)sqz::outputDb(v)); out = buf; return true;
            case kMode:
                out = v >= 0.5f ? "Opto" : "Dyna"; return true;
            case kSens: case kBlend: case kLink:
                out = pct(v); return true;
            case kBPump: case kBStarve: case kBRipple: case kBGasp: case kBCrush: case kBHiss:
                if (iv <= 0) { out = "Off"; return true; }
                out = pct(v); return true;
            case kAttack:
            {
                const float ms = sqz::attackMs(v);
                if (ms < 10.0f) std::snprintf(buf, sizeof buf, "%.1f ms", (double)ms); else std::snprintf(buf, sizeof buf, "%.0f ms", (double)ms);
                out = buf; return true;
            }
            case kRelease:
            {
                const bool opto = getNormalised(kMode) >= 0.5f;
                if (opto) std::snprintf(buf, sizeof buf, "%.1f s", (double)sqz::optoSlowS(v));
                else
                {
                    const float ms = sqz::releaseMs(v);
                    if (ms < 1000.0f) std::snprintf(buf, sizeof buf, "%.0f ms", (double)ms); else std::snprintf(buf, sizeof buf, "%.2f s", (double)ms / 1000.0);
                }
                out = buf; return true;
            }
            case kKnee:
                std::snprintf(buf, sizeof buf, "%.0f dB", (double)sqz::kneeDb(v)); out = buf; return true;
            case kBright:
                std::snprintf(buf, sizeof buf, "+%.1f dB", (double)sqz::brightDb(v)); out = buf; return true;
            case kScHpf:
                std::snprintf(buf, sizeof buf, "%.0f Hz", (double)sqz::scHpfHz(v)); out = buf; return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Squashz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('S', 'q', 's', 'z');   // == "uid" in plugin.json
        i.version = 1020;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    void addPrograms()
    {
        for (const ProgDef& pd : programs())
        {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            addProgram(pd.name, v);
        }
    }

    sqz::Engine engine_;
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Squashz)
