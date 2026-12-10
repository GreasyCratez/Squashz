// squash_engine.h - Squashz DSP: an OTA "squash" compressor (Dyna mode) and an opto-style compressor (Opto mode).
//
// SPDX-License-Identifier: MIT
//
// Signal flow, per channel (stereo, detectors linkable):
//
//   in --+--------------------------------------------------------+
//        |                                                        |
//        +-> SC high-pass -> |.| -> link -> peak follower          |
//                                              (attack / release)  |
//        level in dB -> gain computer (threshold, ratio, knee from SENSITIVITY)
//        Dyna : gain reduction straight from the follower
//        Opto : two-stage release (fast ~60 ms half, slow half that stretches the longer it was held)
//        gain = 2^(-GR/6.02) -> x gain -> Dyna treble loss (one pole, Dyna only) -> Bright shelf
//        -> blend with the dry -> auto makeup * OUTPUT * Level -> soft ceiling -> crossfade with the bypass
//
// The "click" of the real thing: the follower's attack is a few milliseconds, so the first part of a pluck passes
// before the gain comes down. The compressor never allocates or logs; everything is plain arrays and floats.
// Bypass is bit-exact; Bend Off is bit-identical (the bends run only while BEND is up, with their own RNG).
// Fast log2 / exp2 approximations keep the per-sample cost to a handful of multiplies (the MPC is a slow ARM).

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace sqz {

constexpr float kPi = 3.14159265358979f;

inline float clamp127(float v) { return v < 0.0f ? 0.0f : (v > 127.0f ? 127.0f : v); }

// --- parameter maps (shared by the plugin's value text and the tests) ---------------------------------------------------
inline float levelDb(float v) { v = clamp127(v); return v <= 64.0f ? (v - 64.0f) / 64.0f * 12.0f : (v - 64.0f) / 63.0f * 12.0f; }
inline float outputDb(float v) { v = clamp127(v); return v <= 64.0f ? (v - 64.0f) / 64.0f * 24.0f : (v - 64.0f) / 63.0f * 12.0f; }
inline float attackMs(float v) { return 0.3f * std::pow(60.0f, clamp127(v) / 127.0f); }              // 0.3 .. 18 ms
inline float releaseMs(float v) { return 60.0f * std::pow(20.0f, clamp127(v) / 127.0f); }            // 60 ms .. 1.2 s
inline float optoSlowS(float v) { return 0.5f * std::pow(10.0f, clamp127(v) / 127.0f); }             // 0.5 .. 5 s
inline float kneeDb(float v) { return clamp127(v) / 127.0f * 24.0f; }
inline float brightDb(float v) { return clamp127(v) / 127.0f * 9.0f; }
inline float scHpfHz(float v) { return 20.0f * std::pow(15.0f, clamp127(v) / 127.0f); }              // 20 .. 300 Hz
inline float thresholdDb(float s, bool opto) { return opto ? -4.0f - 30.0f * s : -6.0f - 34.0f * s; }
inline float ratioOf(float s, bool opto) { return opto ? 2.5f + 6.0f * s : 3.0f + 17.0f * s; }

// --- fast log2 / exp2 (error well under 0.01 dB / 0.001 %) -------------------------------------------------------------
inline float fastLog2(float x)
{
    union { float f; uint32_t u; } v = { x };
    const float e = (float)((int)(v.u >> 23) - 127);
    v.u = (v.u & 0x007FFFFFu) | 0x3F800000u;               // mantissa in [1, 2)
    const float m = v.f;
    // minimax-ish cubic for log2(m), m in [1,2)
    return e + (-1.7417939f + (2.8212026f + (-1.4699568f + (0.44717955f - 0.056570851f * m) * m) * m) * m);
}

inline float fastExp2(float x)
{
    x = x < -126.0f ? -126.0f : (x > 100.0f ? 100.0f : x);
    const float fl = std::floor(x);
    const float f = x - fl;
    // 2^f for f in [0,1)
    const float p = 1.0f + f * (0.6931472f + f * (0.2402265f + f * (0.0555041f + f * (0.0096181f + f * 0.0013333f))));
    union { float f; uint32_t u; } v;
    v.u = (uint32_t)((int)fl + 127) << 23;
    return p * v.f;
}

inline float dbToGain(float db) { return fastExp2(db * 0.16609640f); }

struct Settings
{
    float level = 64, output = 64, sens = 64, blend = 127, attack = 64, release = 64, knee = 40, bright = 32;
    float scHpf = 0, link = 127;
    bool engage = true, opto = false, autoMakeup = true;
    bool bend = false;
    float bPump = 0, bStarve = 0, bRipple = 0, bGasp = 0, bCrush = 0, bHiss = 0;
    int bChip = 0;
};

// the gain computer: level in dB -> gain reduction in dB (>= 0), soft knee
inline float gainReductionDb(float lvl, float thr, float ratio, float knee)
{
    const float over = lvl - thr;
    const float slope = 1.0f - 1.0f / ratio;
    if (knee > 0.01f)
    {
        if (2.0f * over < -knee) return 0.0f;
        if (2.0f * over <= knee) { const float t = over + knee * 0.5f; return slope * t * t / (2.0f * knee); }
    }
    else if (over <= 0.0f) return 0.0f;
    return slope * over;
}

class Engine
{
public:
    void prepare(float fs)
    {
        fs_ = fs > 8000.0f ? fs : 48000.0f;
        shelfInit_ = false;
        reset();
    }

    void reset()
    {
        for (int c = 0; c < 2; ++c)
        {
            env_[c] = 0.0f; grFast_[c] = 0.0f; grSlow_[c] = 0.0f; hpState_[c] = 0.0f; lpState_[c] = 0.0f;
            hold_[c] = 0.0f; rip_[c] = 0.0f;
            for (int k = 0; k < 4; ++k) bq_[c][k] = 0.0f;
        }
        mixRamp_ = s_.engage ? 1.0f : 0.0f;
        blendS_ = s_.blend / 127.0f;
        started_ = false;
        outS_ = 1.0f;
        outInit_ = false;
        lastGr_ = 0.0f;
        diceT_ = 0; diceTarget_ = 0.0f; diceG_ = 0.0f; hissLp_ = 0.0f;
    }

    void set(const Settings& s)
    {
        s_ = s;
        if (!started_) { mixRamp_ = s.engage ? 1.0f : 0.0f; started_ = true; }
        const bool opto = s.opto;
        const float sn = clamp127(s.sens) / 127.0f;
        thr_ = thresholdDb(sn, opto);
        ratio_ = ratioOf(sn, opto);
        float kn = kneeDb(s.knee) + (opto ? 10.0f : 0.0f);
        knee_ = kn;
        // timing
        float att = attackMs(s.attack);
        float rel = releaseMs(s.release);
        const bool bend = s.bend;
        const float pump = bend ? clamp127(s.bPump) / 127.0f : 0.0f;
        if (opto) att = std::max(att * 4.0f, 10.0f);
        att *= 1.0f + 5.0f * pump;
        rel *= 1.0f + 7.0f * pump;
        aAtt_ = coef(att * 0.001f);
        aRel_ = coef(rel * 0.001f);
        aFastAtt_ = coef(0.0005f);
        aFastRel_ = coef(0.010f);
        aGrFastRel_ = coef(0.060f);
        slowBase_ = optoSlowS(s.release) * (1.0f + 4.0f * pump);
        aGrAtt_ = coef(att * 0.001f);
        aGrSlowAtt_ = coef(att * 0.003f);
        aHoldUp_ = coef(1.5f);
        aHoldDn_ = coef(3.0f);
        hpA_ = std::exp(-2.0f * kPi * scHpfHz(s.scHpf) / fs_);
        aOut_ = coef(0.008f);
        // makeup from the gain computer at a reference level, so Init lands near unity whatever SENSITIVITY says
        float mk = 0.0f;
        if (s.autoMakeup) mk = std::clamp(1.3f * gainReductionDb(-14.0f, thr_, ratio_, knee_), 0.0f, 28.0f);
        if (s.bend && s.bChip == 1) mk = 0.0f;                          // Swap expands instead: nothing to make up
        mk *= clamp127(s.blend) / 127.0f;                                // parallel: the dry part needs none
        makeupDb_ = mk;
        targetOut_ = dbToGain(outputDb(s.output) + levelDb(s.level));
        makeupT_ = dbToGain(mk);
        if (!outInit_) makeupG_ = makeupT_;
        if (!outInit_) { outS_ = targetOut_; outInit_ = true; }
        blendT_ = clamp127(s.blend) / 127.0f;
        const float bd = brightDb(s.bright);
        if (bd != brightDbSet_ || !shelfInit_) { shelf(bd); brightDbSet_ = bd; shelfInit_ = true; }
        const float lpHz = 9500.0f;
        lpA_ = std::exp(-2.0f * kPi * lpHz / fs_);
        linkA_ = clamp127(s.link) / 127.0f;
        // bends
        starve_ = bend ? clamp127(s.bStarve) / 127.0f : 0.0f;
        ripple_ = bend ? clamp127(s.bRipple) / 127.0f : 0.0f;
        gasp_ = bend ? clamp127(s.bGasp) / 127.0f : 0.0f;
        crush_ = bend ? clamp127(s.bCrush) / 127.0f : 0.0f;
        hiss_ = bend ? clamp127(s.bHiss) / 127.0f : 0.0f;
        chip_ = bend ? s.bChip : 0;
    }

    // stereo block; in / out may alias
    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        const float* in[2] = { inL, inR };
        float* out[2] = { outL, outR };
        const float mixTarget = s_.engage ? 1.0f : 0.0f;
        if (!s_.engage && mixRamp_ <= 0.0f)
        {
            if (outL != inL) std::memcpy(outL, inL, sizeof(float) * (size_t)n);
            if (outR != inR) std::memcpy(outR, inR, sizeof(float) * (size_t)n);
            return;
        }
        const float rampStep = 1.0f / (0.010f * fs_);
        const bool opto = s_.opto;
        const bool bend = s_.bend;
        for (int i = 0; i < n; ++i)
        {
            const float x0 = in[0][i], x1 = in[1][i];
            // --- detector
            float d[2];
            for (int c = 0; c < 2; ++c)
            {
                const float x = c ? x1 : x0;
                const float hp = x - hpState_[c];                     // one-pole high-pass: x - lowpass(x)
                hpState_[c] = hpState_[c] * hpA_ + x * (1.0f - hpA_);
                d[c] = std::fabs(hp);
            }
            const float mx = std::max(d[0], d[1]);
            float gain[2];
            for (int c = 0; c < 2; ++c)
            {
                const float det = d[c] + (mx - d[c]) * linkA_;
                float& e = env_[c];
                if (opto)
                {
                    // fast peak follower; the opto stages below do the slow part
                    e += (det > e ? (1.0f - aFastAtt_) : (1.0f - aFastRel_)) * (det - e);
                }
                else
                {
                    e += (det > e ? (1.0f - aAtt_) : (1.0f - aRel_)) * (det - e);
                }
                if (e < 1e-20f) e = 0.0f;
                const float lvl = 6.0206f * fastLog2(e + 1e-9f);
                float gr = gainReductionDb(lvl, thr_, ratio_, knee_);
                if (opto)
                {
                    // two-stage release: the fast stage lets go in ~60 ms, the slow one stretches with the hold
                    const float holdTarget = gr > 3.0f ? 1.0f : 0.0f;
                    hold_[c] += (1.0f - (holdTarget > hold_[c] ? aHoldUp_ : aHoldDn_)) * (holdTarget - hold_[c]);
                    const float aSlowRel = coef(slowBase_ * (1.0f + 2.0f * hold_[c]));
                    grFast_[c] += (gr > grFast_[c] ? (1.0f - aGrAtt_) : (1.0f - aGrFastRel_)) * (gr - grFast_[c]);
                    grSlow_[c] += (gr > grSlow_[c] ? (1.0f - aGrSlowAtt_) : (1.0f - aSlowRel)) * (gr - grSlow_[c]);
                    gr = 0.5f * (grFast_[c] + grSlow_[c]);
                }
                if (bend)
                {
                    if (chip_ == 1) gr = -0.33f * std::min(gr, 18.0f);                       // Swap: control reversed, loud gets louder
                    if (chip_ == 2) gr += diceG_;                                           // Dice: the gain jitters
                    if (gasp_ > 0.0f)
                    {
                        // a starved detector: below -50 dB the OTA shuts (a downward expander)
                        const float under = std::max(0.0f, (-50.0f + 18.0f * gasp_ * 2.0f) - lvl);
                        gr += std::min(under * (0.4f + 1.2f * gasp_), 40.0f);
                    }
                }
                lastGr_ = gr;
                float g = fastExp2(-gr * 0.16609640f);
                if (bend && ripple_ > 0.0f)
                {
                    // the rectifier's ripple leaks into the control current: a fast gain wobble, growl
                    const float x = c ? x1 : x0;
                    rip_[c] += 0.25f * (std::fabs(x) - rip_[c]);
                    g *= 1.0f / (1.0f + ripple_ * 6.0f * rip_[c]);
                }
                gain[c] = g;
            }
            if (bend && chip_ == 2)
            {
                if (--diceT_ <= 0)
                {
                    diceT_ = (int)(fs_ * 0.125f);
                    rng_ = rng_ * 1664525u + 1013904223u;
                    diceTarget_ = ((rng_ >> 9) * (1.0f / 8388608.0f)) * 10.0f - 3.0f;
                }
                diceG_ += 0.0004f * (diceTarget_ - diceG_);
            }
            // --- apply
            if (mixRamp_ < mixTarget) mixRamp_ = std::min(mixTarget, mixRamp_ + rampStep);
            else if (mixRamp_ > mixTarget) mixRamp_ = std::max(mixTarget, mixRamp_ - rampStep);
            blendS_ += 0.002f * (blendT_ - blendS_);
            outS_ += (1.0f - aOut_) * (targetOut_ - outS_);
            makeupG_ += (1.0f - aOut_) * (makeupT_ - makeupG_);
            for (int c = 0; c < 2; ++c)
            {
                const float x = c ? x1 : x0;
                float w = x * gain[c] * makeupG_;
                if (!opto)
                {
                    lpState_[c] = lpState_[c] * lpA_ + w * (1.0f - lpA_);     // the OTA path's slight treble loss
                    w = lpState_[c];
                }
                w = shelfTick(c, w);
                if (bend)
                {
                    if (crush_ > 0.0f)
                    {
                        const float q = 1.0f / (float)(1 << (int)(14.0f - 11.0f * crush_));
                        w = std::floor(w / q + 0.5f) * q;
                    }
                    if (hiss_ > 0.0f)
                    {
                        rng_ = rng_ * 1664525u + 1013904223u;
                        const float nz = ((rng_ >> 8) * (1.0f / 8388608.0f)) - 1.0f;
                        hissLp_ += 0.35f * (nz - hissLp_);
                        const float grn = std::min(lastGr_, 30.0f) / 30.0f;
                        w += hissLp_ * hiss_ * (0.0015f + 0.03f * grn);
                    }
                    if (starve_ > 0.0f)
                    {
                        // the supply sags: the ceiling drops and rounds off, asymmetrically
                        const float lim = 1.0f - 0.7f * starve_;
                        const float a = w > 0.0f ? lim : lim * 0.8f;
                        const float t = w / a;
                        w = a * (t / (1.0f + std::fabs(t)) * 1.5f);
                    }
                }
                float y = x + (w - x) * blendS_;
                y *= outS_;
                y = softCeiling(y);
                float dry = c ? x1 : x0;
                out[c][i] = (mixRamp_ >= 1.0f) ? y : dry + (y - dry) * mixRamp_;
            }
        }
        // (n == 0 is harmless)
        for (int c = 0; c < 2; ++c) { if (!std::isfinite(env_[c])) env_[c] = 0.0f; }
    }

    float lastGrDb() const { return lastGr_; }
    float makeupDb() const { return makeupDb_; }

private:
    float coef(float seconds) const { return std::exp(-1.0f / (std::max(seconds, 1e-5f) * fs_)); }

    static float softCeiling(float x)
    {
        const float a = std::fabs(x);
        if (a < 0.6f) return x;
        const float t = (a - 0.6f) * (1.0f / 0.3f);
        const float y = 0.6f + 0.3f * t / (1.0f + t);
        return x < 0.0f ? -y : y;
    }

    // high shelf, RBJ, 3 kHz, slope 0.7
    void shelf(float gainDb)
    {
        const float A = std::pow(10.0f, gainDb / 40.0f);
        const float w0 = 2.0f * kPi * 3000.0f / fs_;
        const float cw = std::cos(w0), sw = std::sin(w0);
        const float S = 0.7f;
        const float alpha = sw / 2.0f * std::sqrt((A + 1.0f / A) * (1.0f / S - 1.0f) + 2.0f);
        const float b0 = A * ((A + 1) + (A - 1) * cw + 2 * std::sqrt(A) * alpha);
        const float b1 = -2 * A * ((A - 1) + (A + 1) * cw);
        const float b2 = A * ((A + 1) + (A - 1) * cw - 2 * std::sqrt(A) * alpha);
        const float a0 = (A + 1) - (A - 1) * cw + 2 * std::sqrt(A) * alpha;
        const float a1 = 2 * ((A - 1) - (A + 1) * cw);
        const float a2 = (A + 1) - (A - 1) * cw - 2 * std::sqrt(A) * alpha;
        sb0_ = b0 / a0; sb1_ = b1 / a0; sb2_ = b2 / a0; sa1_ = a1 / a0; sa2_ = a2 / a0;
    }

    float shelfTick(int c, float x)
    {
        float* z = bq_[c];   // transposed direct form II: z[0], z[1]
        const float y = sb0_ * x + z[0];
        z[0] = sb1_ * x - sa1_ * y + z[1];
        z[1] = sb2_ * x - sa2_ * y;
        return y;
    }

    float fs_ = 48000.0f;
    Settings s_;
    float thr_ = -20.0f, ratio_ = 8.0f, knee_ = 6.0f;
    float aAtt_ = 0.99f, aRel_ = 0.999f, aFastAtt_ = 0.9f, aFastRel_ = 0.99f, aGrFastRel_ = 0.999f, aGrAtt_ = 0.99f,
          aGrSlowAtt_ = 0.999f, aHoldUp_ = 0.9999f, aHoldDn_ = 0.9999f, aOut_ = 0.99f, slowBase_ = 1.0f;
    float hpA_ = 0.99f, lpA_ = 0.5f, linkA_ = 1.0f;
    float env_[2] = {}, grFast_[2] = {}, grSlow_[2] = {}, hold_[2] = {}, hpState_[2] = {}, lpState_[2] = {}, rip_[2] = {};
    float bq_[2][4] = {};
    float sb0_ = 1.0f, sb1_ = 0.0f, sb2_ = 0.0f, sa1_ = 0.0f, sa2_ = 0.0f, brightDbSet_ = -1.0f;
    bool shelfInit_ = false;
    float makeupG_ = 1.0f, makeupT_ = 1.0f;
    float mixRamp_ = 1.0f, blendS_ = 1.0f, blendT_ = 1.0f, outS_ = 1.0f, targetOut_ = 1.0f, makeupDb_ = 0.0f, lastGr_ = 0.0f;
    bool outInit_ = false, started_ = false;
    float starve_ = 0, ripple_ = 0, gasp_ = 0, crush_ = 0, hiss_ = 0, hissLp_ = 0;
    int chip_ = 0, diceT_ = 0;
    float diceTarget_ = 0.0f, diceG_ = 0.0f;
    uint32_t rng_ = 22222u;
};

}  // namespace sqz
