# RNNoise patch for the i.MX8MP HiFi4

`0001-*.patch` applies on thesofproject/rnnoise `sof-hifi` at 613cd1f (the single-precision commit, one
after the revision pinned in `west.yml`). It is pull request 2 on thesofproject/rnnoise. Until the pin carries
it, apply it in `modules/audio/rnnoise` with `git apply`.

* the GRU and dense layers walk the int8 weights row by row (the original read a column, one cache line per weight)
* `tansig_approx` truncates instead of calling `floorf`
* the two forward FFTs per frame (input and pitch window) share one complex FFT

On the EVK, per 10 ms frame: 2.43M cycles with the original double code (30% of the 800 MHz HiFi4), 0.84M with the
single-precision changes plus this patch (10%); worst frame 3.1M before, 0.78M after. Output against the original code
on the host: 52.6 dB SNR (voice plus white noise). Without the patch the `-O3 -ffast-math` flags in `CMakeLists.txt`
only bring 2.43M to 2.19M.
