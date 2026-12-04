# RNNoise patch for the i.MX8MP HiFi4

`0001-*.patch` applies on the pinned rnnoise commit (`west.yml`, 5bd733d). It is the change to send to
thesofproject/rnnoise; until that module revision carries it, apply it in `modules/audio/rnnoise`
(`git apply`). The HiFi4 has a single-precision FPU only, and the unmodified code computed in double.

* single-precision literals, no `(double)` casts, `sqrtf`/`log10f` in the frame path
* GRU and dense layers walk the int8 weights row by row (the original read a column, one cache line per weight)
* the two forward FFTs per frame (input and pitch window) share one complex FFT

On the EVK, per 10 ms frame: 2.43M cycles before (30% of the 800 MHz HiFi4), 0.84M after (10%), worst frame
3.1M before, 0.78M after. Output against the unmodified code on the host: 52.6 dB SNR (voice plus white noise).
Without the patch, the `-O3 -ffast-math` flags in `CMakeLists.txt` only bring 2.43M to 2.19M.
