#!/usr/bin/env python3
"""Score the AEC/NS configurations on the AEC Challenge clips (fetch_aec_challenge.sh) with AECMOS, PESQ and STOI.

AECMOS (Microsoft) rates echo leakage and other degradation (voice damage) separately, 1 to 5. PESQ and STOI are
against the clean near-end speech. Needs numpy soundfile pesq pystoi librosa onnxruntime. The webrtc_offline binaries
come from build.sh; build one with -DOFFLINE_C_ONLY to run the DSP's C code instead of the SSE2 paths.
usage: aec_challenge_eval.py DATA_DIR [--linear BIN] [--nlp BIN] [--clips N]
"""
import argparse, os, subprocess, sys, tempfile
import numpy as np, soundfile as sf
from pesq import pesq
from pystoi import stoi

ap = argparse.ArgumentParser()
ap.add_argument("data")
ap.add_argument("--linear", default="webrtc_offline_linear")   # built without WEBRTC_AEC_LINEAR_ONLY=0
ap.add_argument("--nlp", default="webrtc_offline_nlp")         # built with -DWEBRTC_AEC_LINEAR_ONLY=0
ap.add_argument("--clips", type=int, default=24)
a = ap.parse_args()
sys.path.insert(0, os.path.join(a.data, "aecmos"))
from aecmos import AECMOSEstimator
est = AECMOSEstimator(os.path.join(a.data, "aecmos", "Run_1663915512_Stage_0.onnx"))
tmp = tempfile.mkdtemp()


def rd(p):
    return sf.read(p, dtype="float64")[0]


def proc(binary, ns, supp, mic, far):
    for n, x in (("m", mic), ("f", far)):
        np.clip(x * 32768, -32768, 32767).astype("<i2").tofile(f"{tmp}/{n}.raw")
    subprocess.run([binary, "float", ns, "0", str(supp), "1", f"{tmp}/m.raw", f"{tmp}/f.raw", f"{tmp}/o.raw"],
                   check=True, capture_output=True)
    o = np.fromfile(f"{tmp}/o.raw", "<i2").astype(float) / 32768
    return np.pad(o, (0, max(0, len(mic) - len(o))))[:len(mic)]


CFG = [("mic, no processing", None), ("linear AEC only", (a.linear, "none", 0)),
       ("AEC + suppressor, level 0 (board)", (a.nlp, "none", 0)), ("AEC + suppressor, level 1", (a.nlp, "none", 1)),
       ("AEC + suppressor + NS", (a.nlp, "float", 0))]
res = {k: [] for k, _ in CFG}
for n in range(a.clips):
    d = f"{a.data}/syn"
    mic, far, ref = (rd(f"{d}/{k}_{n}.wav") for k in ("nearend_mic", "farend_speech", "nearend_speech"))
    L = min(len(mic), len(far), len(ref))
    mic, far, ref = mic[:L], far[:L], ref[:L]
    for k, c in CFG:
        out = mic if c is None else proc(*c, mic, far)
        e, g = est.run("dt", far.astype("float32"), mic.astype("float32"), out.astype("float32"))
        res[k].append((e, g, pesq(16000, ref, out, "wb"), stoi(ref, out, 16000)))
print(f"{a.clips} clips (echo, nonlinear echo, noise, double talk), mean")
print(f"{'config':36}{'echo MOS':>9}{'degr MOS':>9}{'avg':>6}{'PESQ':>6}{'STOI':>7}")
for k, _ in CFG:
    m = np.array(res[k]).mean(0)
    print(f"{k:36}{m[0]:9.2f}{m[1]:9.2f}{(m[0] + m[1]) / 2:6.2f}{m[2]:6.2f}{m[3]:7.3f}")
