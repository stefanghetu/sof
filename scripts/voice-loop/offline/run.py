#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
"""Score the WebRTC AEC and NS backends offline with the voice-loop gates.

Generates the voice-loop test signals (gen_stimulus.py), downsamples far-end and mic to 16 kHz like
the chain's SRC does, runs webrtc_offline (build.sh) for each AEC/NS combination, and scores the
result with voice_metrics.py bench mode. No board needed. Pass real recordings with
--stim-args "--far-wav a.wav --near-wav b.wav --ir-wav c.wav" for meaningful numbers.

  run.py [--out DIR] [--stim-args "..."] [--configs aec:ns,...] [--delay-ms N] [--aec-supp 0|1|2] [--ns-level 0..3]
         [--mic-dc FRACTION] [--no-hpf] [--require aec:ns,...]

The mic goes through the same high-pass filter as the chain (WebRTC 2nd order biquad, 48 kHz, before the SRC);
--mic-dc adds a DC offset (fraction of full scale) to show what the filter protects the AEC and NS from.
--require makes the exit status non-zero when any of the named configs fails a gate, so it can run as a check.
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import voice_metrics as vm  # noqa: E402

DEFAULT = "none:none,aecm:none,float:none,none:float,none:nsx,aecm:nsx,aecm:float,float:float,float:nsx"


def small_device_ir(path, rate=48000, delay_ms=4.0, rt60=0.10, tail_db=-12.0, seed=1):
    """Speaker to mic response of a small device: strong direct path, a few early reflections, weak short tail."""
    import wave
    rng = np.random.default_rng(seed)
    n = int(0.5 * rate)  # gen_stimulus tiles the file to 0.5 s, so write exactly 0.5 s
    ir = np.zeros(n)
    d = int(delay_ms * rate / 1000)
    ir[d] = 1.0
    for ms, g in ((1.3, 0.35), (2.9, 0.25), (5.2, 0.15)):  # early reflections
        ir[d + int(ms * rate / 1000)] += g * rng.choice([-1, 1])
    m = int(rt60 * rate)
    tail = rng.standard_normal(m) * np.exp(-6.9 * np.arange(m) / m)
    tail *= np.sqrt(10 ** (tail_db / 10) * np.sum(ir ** 2) / np.sum(tail ** 2))
    ir[d + int(0.008 * rate):d + int(0.008 * rate) + m] += tail
    ir *= 0.7 / np.max(np.abs(ir))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((ir * 32767).astype(np.int16).tobytes())


# src/audio/webrtc_hpf/webrtc_hpf-filter.c, 48 kHz coefficients in Q12: b0, b1, b2, a1 and a2 as the code stores them
HPF48 = (4058, -8116, 4058, 8116, -4021)


def hpf48(x):
    b0, b1, b2, a1, a2 = (c / 4096.0 for c in HPF48)
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.0
    for i, v in enumerate(x):
        o = b0 * v + b1 * x1 + b2 * x2 + a1 * y1 + a2 * y2
        y[i] = o
        x2, x1, y2, y1 = x1, v, y1, o
    return y


def front_end(path, dc, hpf):
    """The mic path of the chain before the SRC: DC offset (a fault of the mic) then the high-pass filter."""
    x, r = vm.load(path)
    x = x + dc
    return (hpf48(x) if hpf else x), r


def write_wav48(path, x, rate):
    import wave
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def to16k_raw(path, dst, dc=0.0, hpf=False):
    x, r = front_end(path, dc, hpf)
    y = vm.resample(x, r, 16000)
    (np.clip(y * 32768, -32768, 32767).astype(np.int16)).tofile(dst)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--stim-args", default="")
    ap.add_argument("--ir", choices=["device", "harsh"], default="device",
                    help="device: strong direct path, weak 100 ms tail (default); harsh: the 250 ms reverb of gen_stimulus.py")
    ap.add_argument("--configs", default=DEFAULT)
    ap.add_argument("--delay-ms", type=int, default=0,
                    help="msInSndCardBuf given to the AEC; too large and the float AEC cancels nothing, see README")
    ap.add_argument("--mic-dc", type=float, default=0.0, help="DC offset added to the mic, fraction of full scale")
    ap.add_argument("--no-hpf", action="store_true", help="skip the high-pass filter the chain has before the SRC")
    ap.add_argument("--require", default="", help="aec:ns,... exit 1 when one of these configs fails a gate")
    ap.add_argument("--ir-delay-ms", type=float, default=4.0, help="direct path delay of the device echo path")
    ap.add_argument("--aec-supp", type=int, default=1)
    ap.add_argument("--ns-level", type=int, default=1)
    a = ap.parse_args()

    exe = os.path.join(HERE, "webrtc_offline")
    if not os.path.exists(exe):
        sys.exit(f"{exe} missing: run build.sh [webrtc-apm dir]")
    os.makedirs(a.out, exist_ok=True)
    stim = a.stim_args.split()
    if a.ir == "device" and "--ir-wav" not in stim:
        small_device_ir(os.path.join(a.out, "ir.wav"), delay_ms=a.ir_delay_ms)
        stim += ["--ir-wav", os.path.join(a.out, "ir.wav")]
    subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "gen_stimulus.py"), a.out] + stim,
                   check=True, stdout=subprocess.DEVNULL)
    to16k_raw(os.path.join(a.out, "far.wav"), os.path.join(a.out, "far16.raw"))
    to16k_raw(os.path.join(a.out, "mic_bench.wav"), os.path.join(a.out, "mic16.raw"), a.mic_dc, not a.no_hpf)
    # The chain's HPF also removes low frequencies from the echo, the noise and the talker. Score against the
    # references seen through the same filter, so ERLE, NR and double talk measure the AEC and NS, not the HPF.
    ref_mic, ref_near = os.path.join(a.out, "mic_ref.wav"), os.path.join(a.out, "near_ref.wav")
    x, r = front_end(os.path.join(a.out, "mic_bench.wav"), a.mic_dc, not a.no_hpf)
    write_wav48(ref_mic, x, r)
    x, r = front_end(os.path.join(a.out, "near_clean.wav"), 0.0, not a.no_hpf)
    write_wav48(ref_near, x, r)

    rows = []
    for cfg in a.configs.split(","):
        aec, ns = cfg.split(":")
        out = os.path.join(a.out, f"out_{aec}_{ns}.raw")
        subprocess.run([exe, aec, ns, str(a.delay_ms), str(a.aec_supp), str(a.ns_level),
                        os.path.join(a.out, "mic16.raw"), os.path.join(a.out, "far16.raw"), out], check=True)
        p = subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "voice_metrics.py"), "bench",
                            ref_mic, out, os.path.join(a.out, "layout.json"),
                            "--near-clean", ref_near,
                            "--gates", "erle,nr,near,dt,dtsdr"], capture_output=True, text=True)
        lines = p.stdout.strip().splitlines()
        if not lines:
            sys.exit(f"voice_metrics.py failed for {aec}:{ns}:\n{p.stderr}")
        rows.append((aec, ns, json.loads(lines[-1])))

    print(f"{'AEC':6} {'NS':6} {'ERLE dB':>8} {'NR dB':>7} {'near loss':>10} {'DT gain':>8} {'DT SDR':>7}  gates")
    print(f"{'':6} {'':6} {'>=25':>8} {'>=10':>7} {'<=3':>10} {'>=-6':>8} {'>=12':>7}")
    for aec, ns, r in rows:
        print(f"{aec:6} {ns:6} {r['erle']:8.1f} {r['nr']:7.1f} {r['near_loss']:10.1f} "
              f"{r['dt_gain']:8.1f} {r['dt_sdr']:7.1f}  {r['verdict']}" + (f" ({'; '.join(r['fails'])})" if r["fails"] else ""))

    failed = [f"{aec}:{ns}" for aec, ns, r in rows if f"{aec}:{ns}" in a.require.split(",") and r["verdict"] != "PASS"]
    missing = [c for c in a.require.split(",") if c and c not in [f"{x}:{y}" for x, y, _ in rows]]
    if failed or missing:
        sys.exit(f"required configs failed a gate: {failed} not run: {missing}")


if __name__ == "__main__":
    main()
