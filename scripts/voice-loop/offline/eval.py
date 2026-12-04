#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
"""Score the WebRTC AEC and NS backends on real speech, with PESQ and STOI as well as the voice-loop gates.

Scenarios are built from two read-sentence recordings (fetch_speech.sh): echo, echo through a distorting speaker,
several noise types, and echo plus noise. Each AEC/NS config runs through webrtc_offline (build.sh) and is scored:

  ERLE      echo power in / out in the far-end-only window (noise-free scenarios)
  NR        noise power in / out in the noise-only lead window
  PESQ      wideband PESQ of the output against the clean near-end voice, double talk and near-only windows
  STOI      short-time objective intelligibility, same windows

Needs numpy, scipy, pesq and pystoi (pip install numpy scipy pesq pystoi in a venv).
  eval.py [--speech DIR] [--out DIR] [--scenarios a,b,...] [--configs aec:ns:delay:supp:level,...]
"""
import argparse
import os
import subprocess
import sys
import wave

import numpy as np
from pesq import pesq
from pystoi import stoi

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import voice_metrics as vm  # noqa: E402

R = 16000
LEAD, FAR_ONLY, DT, NEAR_ONLY = 2.0, 10.0, 10.0, 8.0
T_END = LEAD + FAR_ONLY + DT + NEAR_ONLY
W = {"lead": (0, LEAD), "far_only": (LEAD, LEAD + FAR_ONLY), "dt": (LEAD + FAR_ONLY, LEAD + FAR_ONLY + DT),
     "near": (LEAD + FAR_ONLY + DT, T_END)}
SCEN = {  # name: (echo, nonlinear, noise type, noise SNR dB vs near voice)
    "echo": (True, False, None, 0),
    "echo-nonlinear": (True, True, None, 0),
    "noise-fan": (False, False, "fan", 6.7),
    "noise-babble": (False, False, "babble", 6.7),
    "noise-clicks": (False, False, "clicks", 6.7),
    "noise-music": (False, False, "music", 6.7),
    "echo+fan": (True, False, "fan", 10.0),
}
DEFAULT_CONFIGS = ["none:none:0:1:1", "aecm:none:10:1:1", "float:none:0:1:1", "none:float:0:1:1", "float:float:0:1:1"]


def read_speech(path):
    w = wave.open(path)
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
    return vm.resample(x, w.getframerate(), R)


def hpf16(x):  # the chain's WebRTC high-pass, 16 kHz coefficients (webrtc_hpf-filter.c)
    b0, b1, b2, a1, a2 = (c / 4096 for c in (4012, -8024, 4012, 8002, -3913))
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.0
    for i, v in enumerate(x):
        o = b0 * v + b1 * x1 + b2 * x2 + a1 * y1 + a2 * y2
        y[i] = o
        x2, x1, y2, y1 = x1, v, y1, o
    return y


def device_ir(rng, delay_ms=4.0, rt60=0.10, tail_db=-12.0):
    d = int(delay_ms * R / 1000)
    ir = np.zeros(int(0.3 * R))
    ir[d] = 1.0
    for ms, g in ((1.3, .35), (2.9, .25), (5.2, .15)):
        ir[d + int(ms * R / 1000)] += g * rng.choice([-1, 1])
    m = int(rt60 * R)
    tail = rng.standard_normal(m) * np.exp(-6.9 * np.arange(m) / m)
    tail *= np.sqrt(10 ** (tail_db / 10) * np.sum(ir ** 2) / np.sum(tail ** 2))
    ir[d + int(.008 * R):d + int(.008 * R) + m] += tail
    return ir


def noise_signal(kind, n, rng, other):
    if kind == "fan":
        f = np.fft.rfftfreq(n, 1 / R)
        x = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) / np.maximum(f, 80.) ** .8, n)
        return x + .3 * x.std() * np.sin(2 * np.pi * 120 * np.arange(n) / R)
    if kind == "babble":
        x = np.zeros(n)
        for k, sh in enumerate([0, 3, 6, 10, 14]):
            s = np.pad(other[sh * R:sh * R + n], (0, max(0, n - len(other[sh * R:sh * R + n]))))
            x += s[::-1] if k % 2 else s
        return x
    if kind == "clicks":
        x = np.zeros(n)
        for t in rng.uniform(0, n - 200, int(14 * n / R)).astype(int):
            L = int(rng.uniform(40, 140))
            x[t:t + L] += rng.standard_normal(L) * np.exp(-np.arange(L) / 25.) * rng.uniform(.3, 1)
        return x
    if kind == "music":
        t = np.arange(n) / R
        return sum(a * np.sin(2 * np.pi * f0 * t + rng.uniform(0, 6.28)) * (.6 + .4 * np.sin(2 * np.pi * .7 * t + f0))
                   for f0, a in ((220, 1), (277, .8), (330, .9), (440, .6), (660, .4), (880, .25)))
    return np.zeros(n)


def build(name, near_sp, far_sp, seed=3):
    echo, nonlin, noise, snr = SCEN[name]
    rng = np.random.default_rng(seed)
    n = int(T_END * R)
    near = np.zeros(n)
    t0 = int(W["dt"][0] * R)
    seg = near_sp[:n - t0]
    near[t0:t0 + len(seg)] = seg * (0.1 / vm_rms(near_sp))
    far = np.zeros(n)
    f0, f1 = int(W["far_only"][0] * R), int(W["dt"][1] * R)
    far[f0:f1] = far_sp[:f1 - f0] * (0.1 / vm_rms(far_sp))
    echo_sig = np.zeros(n)
    if echo:
        fd = far.copy()
        if nonlin:  # speaker overdrive: soft clipping adds harmonics the linear AEC cannot model
            g = 4.0 / max(np.abs(far).max(), 1e-3)
            fd = np.tanh(g * far) / g
        echo_sig = np.convolve(fd, device_ir(rng))[:n] * 0.7
    nz = np.zeros(n)
    if noise:
        nz = noise_signal(noise, n, rng, far_sp)
        nz *= vm_rms(near[t0:]) / (10 ** (snr / 20)) / max(vm_rms(nz), 1e-9)
    mic = np.clip(echo_sig + near + nz, -1, 1)
    return dict(mic=hpf16(mic), far=far, near=hpf16(near), echo=hpf16(echo_sig), noise=hpf16(nz))


def vm_rms(x):
    return float(np.sqrt(np.mean(np.asarray(x) ** 2) + 1e-12))


def win(x, w, margin=0.5):
    return x[int((w[0] + margin) * R):int((w[1] - margin) * R)]


def align(out, ref, maxlag=1600):
    n = min(len(out), len(ref))
    spec = np.fft.rfft(out[:n], 2 * n) * np.conj(np.fft.rfft(ref[:n], 2 * n))
    c = np.fft.irfft(spec)
    lag = int(np.argmax(c[:maxlag]))
    return lag


def db(a, b):
    return 10 * np.log10((a + 1e-20) / (b + 1e-20))


def score(sig, out, noise_free):
    res = {}
    lag = align(out[int(W["dt"][0] * R):], sig["near"][int(W["dt"][0] * R):])
    o = np.concatenate([out[lag:], np.zeros(lag)])
    if noise_free and sig["echo"].any():
        w = (W["far_only"][0] + 2.0, W["far_only"][1] - 0.5)
        res["erle"] = db(np.mean(win(sig["mic"], w, 0) ** 2), np.mean(win(o, w, 0) ** 2))
    if sig["noise"].any():
        res["nr"] = db(np.mean(win(sig["mic"], W["lead"], .3) ** 2), np.mean(win(o, W["lead"], .3) ** 2))
    span = (W["dt"][0], W["near"][1])
    ref, deg = win(sig["near"], span, 0), win(o, span, 0)
    g = np.dot(ref, deg) / max(np.dot(deg, deg), 1e-12)  # PESQ and STOI are level sensitive: compare at equal gain
    res["pesq"] = float(pesq(R, ref.astype(np.float32), np.clip(g * deg, -1, 1).astype(np.float32), "wb"))
    res["stoi"] = float(stoi(ref, g * deg, R, extended=False))
    return res


def run(cfg, sig, d):
    aec, ns, delay, supp, level = cfg.split(":")
    i16 = lambda x: np.clip(x * 32768, -32768, 32767).astype(np.int16)
    i16(sig["mic"]).tofile(f"{d}/mic.raw")
    i16(sig["far"]).tofile(f"{d}/far.raw")
    rnn = ns == "rnn"   # RNNoise runs at 48 kHz after the AEC (rnnoise_offline, see rnnoise_offline.c)
    wo = os.environ.get("WEBRTC_OFFLINE", os.path.join(HERE, "webrtc_offline"))
    if aec == "aec3":   # AEC3 through the SOF wrapper (aec3_offline, build_aec3.sh); supp>1 is its high suppression
        subprocess.run([os.path.join(HERE, "aec3_offline"), delay, "1" if int(supp) > 1 else "0", "12",
                        f"{d}/mic.raw", f"{d}/far.raw", f"{d}/out.raw"], check=True)
        if ns not in ("none", "rnn"):
            os.replace(f"{d}/out.raw", f"{d}/mid.raw")
            subprocess.run([wo, "none", ns, "0", "1", level, f"{d}/mid.raw", f"{d}/far.raw", f"{d}/out.raw"], check=True)
    else:
        subprocess.run([wo, aec, "none" if rnn else ns, delay, supp, level, f"{d}/mic.raw", f"{d}/far.raw",
                        f"{d}/out.raw"], check=True)
    out = np.fromfile(f"{d}/out.raw", np.int16).astype(float) / 32768
    if rnn:
        i16(vm.resample(out, R, 48000)).tofile(f"{d}/o48.raw")
        subprocess.run([os.environ.get("RNNOISE_OFFLINE", os.path.join(HERE, "rnnoise_offline")), f"{d}/o48.raw",
                        f"{d}/r48.raw"], check=True)
        r = vm.resample(np.fromfile(f"{d}/r48.raw", np.int16).astype(float) / 32768, 48000, R)
        out = np.pad(r, (0, max(0, len(out) - len(r))))[:len(out)]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--speech", default=os.path.join(HERE, "speech"))
    ap.add_argument("--out", default=os.path.join(HERE, "out", "eval"))
    ap.add_argument("--scenarios", default=",".join(SCEN))
    ap.add_argument("--configs", default=",".join(DEFAULT_CONFIGS))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    near_sp = read_speech(os.path.join(a.speech, "OSR_us_000_0010_8k.wav"))
    far_sp = read_speech(os.path.join(a.speech, "OSR_us_000_0030_8k.wav"))
    print(f"{'scenario':15} {'aec:ns:delay:supp:level':26} {'ERLE':>6} {'NR':>6} {'PESQ':>6} {'STOI':>6}")
    for name in a.scenarios.split(","):
        sig = build(name, near_sp, far_sp)
        for cfg in a.configs.split(","):
            r = score(sig, run(cfg, sig, a.out), SCEN[name][2] is None)
            print(f"{name:15} {cfg:26} {r.get('erle', float('nan')):6.1f} {r.get('nr', float('nan')):6.1f} "
                  f"{r['pesq']:6.2f} {r['stoi']:6.3f}", flush=True)


if __name__ == "__main__":
    main()
