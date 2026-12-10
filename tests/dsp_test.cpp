// dsp_test.cpp - Squashz engine tests. Built and run by tools/run_tests.py (exit code = number of failures).
//
// SPDX-License-Identifier: MIT

#include "squash_engine.h"
#include "squash_map.h"
#include "squash_params.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <memory>
#include <random>
#include <vector>

using namespace sqp;

static int gFail = 0;
static void check(bool ok, const char* what)
{
    std::printf("%s  %s\n", ok ? "PASS" : "FAIL", what);
    if (!ok) ++gFail;
}

constexpr float FS = 48000.0f;

static std::vector<float> defaults()
{
    std::vector<float> v(kNumParams);
    for (int i = 0; i < kNumParams; ++i) v[(size_t)i] = kDef[i];
    return v;
}

static void sawIn(std::vector<float>& L, std::vector<float>& R, int n, float amp = 0.5f)
{
    L.resize((size_t)n); R.resize((size_t)n);
    for (int i = 0; i < n; ++i)
    {
        const double t = i / (double)FS;
        double s = 0.0;
        for (double f : { 110.0, 138.6, 164.8 }) s += 2.0 * std::fmod(t * f, 1.0) - 1.0;
        // a plucked feel: every second the envelope restarts and decays
        const double env = std::exp(-std::fmod(t, 1.0) * 2.5);
        L[(size_t)i] = (float)(amp * s / 3.0 * (0.25 + 0.75 * env));
        R[(size_t)i] = (float)(amp * s / 3.0 * 0.9 * (0.25 + 0.75 * env));
    }
}

static void sineIn(std::vector<float>& L, std::vector<float>& R, int n, float f, float amp = 0.5f)
{
    L.resize((size_t)n); R.resize((size_t)n);
    for (int i = 0; i < n; ++i) L[(size_t)i] = R[(size_t)i] = amp * (float)std::sin(2.0 * 3.14159265358979 * f * i / FS);
}

static void render(const std::vector<float>& v, const std::vector<float>& inL, const std::vector<float>& inR,
                   std::vector<float>& oL, std::vector<float>& oR, int block = 128)
{
    auto e = std::make_unique<sqz::Engine>();
    e->prepare(FS);
    const int n = (int)inL.size();
    oL.assign((size_t)n, 0.0f); oR.assign((size_t)n, 0.0f);
    const sqz::Settings s = toSettings(v.data());
    for (int i = 0; i < n; i += block)
    {
        const int m = std::min(block, n - i);
        e->set(s);
        e->process(inL.data() + i, inR.data() + i, oL.data() + i, oR.data() + i, m);
    }
}

static double rms(const std::vector<float>& x, size_t a, size_t b)
{
    double s = 0.0;
    for (size_t i = a; i < b && i < x.size(); ++i) s += (double)x[i] * x[i];
    return std::sqrt(s / std::max<size_t>(1, b - a));
}
static double peak(const std::vector<float>& x)
{
    double p = 0.0;
    for (float s : x) p = std::max(p, (double)std::fabs(s));
    return p;
}
static bool finite(const std::vector<float>& x)
{
    for (float s : x) if (!std::isfinite(s)) return false;
    return true;
}
static double dB(double x) { return 20.0 * std::log10(x + 1e-12); }

static void testBypass()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 48000);
    auto v = defaults();
    v[kEngage] = 0;
    render(v, L, R, oL, oR);
    bool same = true;
    for (size_t i = 0; i < L.size(); ++i) same = same && oL[i] == L[i] && oR[i] == R[i];
    check(same, "bypass (Effect On off) is bit-exact dry");
}

static void testBendOff()
{
    std::vector<float> L, R;
    sawIn(L, R, 96000);
    std::mt19937 rng(7);
    bool allSame = true, onZeroSame = true;
    for (int mode = 0; mode < 2; ++mode)
        for (int k = 0; k < 3; ++k)
        {
            auto a = defaults();
            a[kMode] = (float)mode; a[kSens] = 60.0f + 25.0f * k;
            auto b = a;
            for (int q = kBPump; q <= kBHiss; ++q) b[(size_t)q] = (float)(rng() % 128);
            b[kBChip] = (float)(rng() % 3);
            b[kBend] = 0;
            auto c = a;
            c[kBend] = 1;
            std::vector<float> aL, aR, bL, bR, cL, cR;
            render(a, L, R, aL, aR);
            render(b, L, R, bL, bR);
            render(c, L, R, cL, cR);
            for (size_t i = 0; i < L.size(); ++i)
            {
                allSame = allSame && aL[i] == bL[i] && aR[i] == bR[i];
                onZeroSame = onZeroSame && aL[i] == cL[i] && aR[i] == cR[i];
            }
        }
    check(allSame, "Bend Off: bit-identical whatever the bend knobs say (both modes)");
    check(onZeroSame, "Bend On with every bend at zero: bit-identical to stock");
}

// steady-state output level of a 1 kHz sine at a given input level, makeup off, no bright, no blend
static double steadyOut(float sens, int mode, double inDb)
{
    std::vector<float> L, R, oL, oR;
    sineIn(L, R, 3 * 48000, 1000.0f, (float)std::pow(10.0, inDb / 20.0));
    auto v = defaults();
    v[kSens] = sens; v[kMode] = (float)mode; v[kAuto] = 0; v[kBright] = 0; v[kOutput] = 64;
    render(v, L, R, oL, oR);
    return dB(rms(oL, 2 * 48000, 3 * 48000) * std::sqrt(2.0));
}

static void testRatio()
{
    for (int mode = 0; mode < 2; ++mode)
    {
        for (float sens : { 32.0f, 64.0f, 127.0f })
        {
            const double a = steadyOut(sens, mode, -24.0), b = steadyOut(sens, mode, -8.0);
            const double ratio = 16.0 / std::max(0.05, b - a);
            std::printf("      %s sens %3.0f: -24 dB -> %.1f, -8 dB -> %.1f : slope ratio %.1f : 1\n", mode ? "Opto" : "Dyna", (double)sens, a, b, ratio);
            if (!mode && sens == 127.0f) check(ratio > 8.0, "Dyna at full SENSITIVITY squashes hard (> 8:1 between -24 and -8 dB)");
            if (!mode && sens == 32.0f) check(ratio < 3.0, "Dyna at low SENSITIVITY is gentle (< 3:1)");
        }
    }
}

// gain-reduction trace of a level step, 16-sample resolution
static void stepTrace(int mode, bool down, std::vector<float>& tr)
{
    auto e = std::make_unique<sqz::Engine>();
    e->prepare(FS);
    auto v = defaults();
    v[kMode] = (float)mode; v[kSens] = 100; v[kAuto] = 0;
    e->set(toSettings(v.data()));
    std::vector<float> loud(16), quiet(16), out(16);
    for (int i = 0; i < 16; ++i) { loud[(size_t)i] = 0.5f * (float)std::sin(2.0 * 3.14159265 * 1000.0 * i / FS); quiet[(size_t)i] = 0.0f; }
    float ph = 0.0f;
    auto blk = [&](bool isLoud)
    {
        std::vector<float> in(16);
        for (int i = 0; i < 16; ++i) { in[(size_t)i] = isLoud ? 0.5f * (float)std::sin(ph) : 0.0016f * (float)std::sin(ph); ph += 2.0f * 3.14159265f * 1000.0f / FS; }
        e->process(in.data(), in.data(), out.data(), out.data(), 16);
        return e->lastGrDb();
    };
    tr.clear();
    if (!down) { for (int k = 0; k < 400; ++k) blk(false); for (int k = 0; k < 3000; ++k) tr.push_back(blk(true)); }
    else { for (int k = 0; k < 6000; ++k) blk(true); for (int k = 0; k < 6000; ++k) tr.push_back(blk(false)); }
}

static void testTiming()
{
    for (int mode = 0; mode < 2; ++mode)
    {
        std::vector<float> up, dn;
        stepTrace(mode, false, up);
        stepTrace(mode, true, dn);
        const float fin = up.back();
        size_t ia = 0;
        while (ia < up.size() && up[ia] < 0.632f * fin) ++ia;
        const float start = dn.front();
        size_t ir = 0;
        while (ir < dn.size() && dn[ir] > 0.368f * start) ++ir;
        const double attMs = ia * 16 / FS * 1000.0, relMs = ir * 16 / FS * 1000.0;
        std::printf("      %s: gain reduction %.1f dB; attack (63 %%) %.1f ms; release (to 37 %%) %.0f ms\n", mode ? "Opto" : "Dyna", (double)fin, attMs, relMs);
        if (!mode) check(attMs < 12.0 && relMs > 80.0 && relMs < 900.0, "Dyna: fast attack (< 12 ms), release 80-900 ms");
        else check(attMs >= 5.0 && attMs < 120.0 && relMs > 100.0, "Opto: slower attack, a longer program-dependent release");
    }
}

static void testPickClick()
{
    // a burst of 1 kHz sine: the first cycles must pass bigger than the settled level (the OTA's click)
    std::vector<float> L(48000, 0.0f), R, oL, oR;
    for (int i = 0; i < 48000; ++i) L[(size_t)i] = i < 4800 ? 0.0f : 0.5f * (float)std::sin(2.0 * 3.14159265 * 1000.0 * i / FS);
    R = L;
    auto v = defaults();
    v[kSens] = 110; v[kAuto] = 0;
    render(v, L, R, oL, oR);
    const double first = rms(oL, 4800, 4800 + 96), settled = rms(oL, 40000, 47000);
    std::printf("      click: first 2 ms %.3f, settled %.3f (%.1f dB over)\n", first, settled, dB(first / settled));
    check(first > settled * 1.5, "the pick-attack click comes through before the gain comes down");
}

static void testInitLevel()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 4 * 48000);
    auto v = defaults();
    render(v, L, R, oL, oR);
    const double d = dB(rms(oL, 0, oL.size()) / rms(L, 0, L.size()));
    std::printf("      Init vs input: %+.2f dB, peak %.2f\n", d, std::max(peak(oL), peak(oR)));
    check(d > -2.0 && d < 4.5, "Init lands within -2 .. +4.5 dB of bypass on this decaying saw (level_check.exe on its own pluck is the arbiter)");
}

static void testBlend()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 48000);
    auto v = defaults();
    v[kBlend] = 0; v[kAuto] = 0; v[kOutput] = 64; v[kBright] = 0;
    render(v, L, R, oL, oR);
    double worst = 0.0;
    for (size_t i = 24000; i < L.size(); ++i) worst = std::max(worst, (double)std::fabs(oL[i] - L[i]));
    check(worst < 2e-3, "Blend 0 passes the dry signal (parallel mix)");
}

static void testClicks()
{
    std::vector<float> L, R, oL, oR;
    sineIn(L, R, 96000, 440.0f);
    for (int mode = 0; mode < 2; ++mode)
    {
        auto v = defaults();
        v[kMode] = (float)mode; v[kSens] = 120;
        render(v, L, R, oL, oR);
        double dy = 0, dx = 0;
        for (size_t i = 4801; i < L.size(); ++i) { dy = std::max(dy, (double)std::fabs(oL[i] - oL[i - 1])); dx = std::max(dx, (double)std::fabs(L[i] - L[i - 1])); }
        char msg[120];
        std::snprintf(msg, sizeof msg, "no clicks: %s sine, worst step %.2f x the sine's own (< 4)", mode ? "Opto" : "Dyna", dy / dx);
        check(dy / dx < 4.0, msg);
    }
    // the footswitch: toggling mid-signal must not step
    auto e = std::make_unique<sqz::Engine>();
    e->prepare(FS);
    auto v = defaults();
    std::vector<float> out(96000);
    double worst = 0.0;
    for (int i = 0; i < 96000; i += 128)
    {
        v[kEngage] = (i / 12800) % 2 ? 0.0f : 1.0f;
        e->set(toSettings(v.data()));
        e->process(L.data() + i, R.data() + i, out.data() + i, out.data() + i, 128);
    }
    for (size_t i = 1; i < out.size(); ++i) worst = std::max(worst, (double)std::fabs(out[i] - out[i - 1]));
    check(worst < 0.2, "the footswitch crossfades without a step");
}

static void testPrograms()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 4 * 48000);
    const double inRms = rms(L, 0, L.size());
    int n = 0;
    for (const ProgDef& pd : programs())
    {
        auto v = defaults();
        for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
        render(v, L, R, oL, oR);
        const double p = std::max(peak(oL), peak(oR));
        const double r = std::sqrt(0.5 * (rms(oL, 0, oL.size()) * rms(oL, 0, oL.size()) + rms(oR, 0, oR.size()) * rms(oR, 0, oR.size())));
        const double db = dB(r / inRms);
        char msg[160];
        std::snprintf(msg, sizeof msg, "program %-22s finite, peak %.2f < 1, rms %+.1f dB vs input (-6 .. +7; level_check.exe judges the real range)", pd.name, p, db);
        check(finite(oL) && finite(oR) && p < 1.0 && db > -6.0 && db < 7.0, msg);
        ++n;
    }
    std::printf("      %d programs\n", n);
}

static void testFuzz()
{
    std::mt19937 rng(1234);
    auto e = std::make_unique<sqz::Engine>();
    e->prepare(FS);
    std::vector<float> L, R;
    sawIn(L, R, 30 * 48000, 0.9f);
    std::vector<float> oL(L.size()), oR(R.size());
    auto v = defaults();
    size_t i = 0;
    double pk = 0.0;
    bool fin = true;
    while (i < L.size())
    {
        const int m = std::min<int>(32 + (int)(rng() % 481), (int)(L.size() - i));
        for (int k = 0; k < kNumParams; ++k)
        {
            if (rng() % 6 != 0) continue;
            if (k == kBChip) v[(size_t)k] = (float)(rng() % 3);
            else if (k == kEngage || k == kMode || k == kAuto || k == kBend) v[(size_t)k] = (float)(rng() % 2);
            else v[(size_t)k] = (float)(rng() % 128);
        }
        e->set(toSettings(v.data()));
        e->process(L.data() + i, R.data() + i, oL.data() + i, oR.data() + i, m);
        for (int k = 0; k < m; ++k)
        {
            fin = fin && std::isfinite(oL[i + k]) && std::isfinite(oR[i + k]);
            pk = std::max(pk, (double)std::max(std::fabs(oL[i + k]), std::fabs(oR[i + k])));
        }
        i += (size_t)m;
    }
    char msg[120];
    std::snprintf(msg, sizeof msg, "fuzz: 30 s of random settings and block sizes: finite, peak %.2f < 1.5", pk);
    check(fin && pk < 1.5, msg);
}

static void testCpu()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 20 * 48000);
    auto v = defaults();
    v[kMode] = 1; v[kBend] = 1; v[kBRipple] = 40; v[kBHiss] = 40; v[kBStarve] = 30;     // the heaviest path
    const auto t0 = std::chrono::steady_clock::now();
    render(v, L, R, oL, oR);
    const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("      CPU: 20 s of audio in %.3f s (%.0f x real time on this PC, opto + bends)\n", sec, 20.0 / sec);
    check(sec < 2.0, "CPU: comfortably faster than real time");
}

int main()
{
    testBypass();
    testBendOff();
    testRatio();
    testTiming();
    testPickClick();
    testInitLevel();
    testBlend();
    testClicks();
    testPrograms();
    testFuzz();
    testCpu();
    std::printf("\n%s: %d failure(s)\n", gFail ? "FAILED" : "ALL PASS", gFail);
    return gFail;
}
