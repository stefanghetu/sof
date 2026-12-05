# Offline quality test of the WebRTC AEC and NS backends

Runs the same WebRTC code the SOF `webrtc_aec` and `webrtc_ns` modules wrap (float AEC, AECm, float NS,
NSx) on the host, on the voice-loop test signals, and scores the result with the voice-loop gates
(ERLE, noise reduction, near-end loss, double talk). No board and no DSP toolchain needed.

    ./build.sh [webrtc-apm dir]        # host build, default ../../../../modules/audio/webrtc-apm
    ./run.py [--ir device|harsh] [--ir-delay-ms N] [--delay-ms N] [--configs aec:ns,...] [--require aec:ns,...]
             [--mic-dc FRACTION] [--no-hpf]

`--ir device` (default) is a small-device echo path: strong direct path, early reflections, weak 100 ms tail.
`--ir harsh` is the 250 ms diffuse reverb of `gen_stimulus.py`, which no 48 ms adaptive filter can cancel.
The mic goes through the chain's high-pass filter (WebRTC biquad, 48 kHz) before the SRC, and the references are filtered
the same way, so the numbers measure the AEC and NS. `--require float:float` makes the exit status 1 when that config
fails a gate, so the run can serve as a regression check. Pass real recordings through `--stim-args "--far-wav a.wav --near-wav b.wav --ir-wav c.wav"` for real numbers.
The host build uses SSE2 for the float AEC, so its floating point rounding differs from the DSP's.

## Results (synthetic signals, device echo path 4 ms, 4 Dec 2026)

| AEC + NS | ERLE dB (>=25) | NR dB (>=10) | near loss dB (<=3) | double talk gain dB (>=-6) | double talk SDR dB (>=12) | gates |
| --- | --- | --- | --- | --- | --- | --- |
| float AEC + float NS, delay 0 | 37.6 | 11.4 | 0.3 | -0.1 | 15.0 | all pass |
| AECm + float NS, delay 0..20 | 23 to 28 | 11.7 | 0.2 | -12 | -4 | fails double talk |
| none + float NS | 0.1 | 11.7 | 1.4 | -0.4 | 2.6 | fails ERLE, double talk SDR |
| none + NSx | 0.1 | 11.9 | 2.1 | -1.5 | 2.3 | fails ERLE, double talk SDR |

## The delay setting of the float AEC

`CONFIG_WEBRTC_AEC_DELAY_MS` is the `msInSndCardBuf` argument of `WebRtcAec_Process()`. It aligns the far-end
reference. If it is larger than the real delay between the reference and the echo, the echo arrives before the
aligned window and the AEC cancels nothing (ERLE 0 dB). A smaller value is fine down to about 20 ms below the real
delay (the filter is 48 ms long). ERLE in dB by true echo delay and setting:

| true delay | setting 0 | 10 | 20 |
| --- | --- | --- | --- |
| 4 ms | 37.6 | 0.2 | 0.1 |
| 15 ms | 32.4 | 35.2 | 0.3 |
| 30 ms | 21.1 | 28.6 | 32.9 |
| 60 ms (beyond the filter) | 0.1 | 2.2 | 12.2 |

The SOF default of 20 ms is wrong for the i.MX8MP chain, so the board configuration sets 0. Measure the real
delay on the EVK (voice-loop `measure`) and set it a few ms below the result for the best ERLE.
Delay-agnostic mode (`CONFIG_WEBRTC_AEC_DELAY_AGNOSTIC`) did not converge on these signals.

## Why the HPF is on

`--mic-dc 0.03` adds a 3% DC offset to the mic, a typical codec fault. Float AEC + float NS, ERLE and double talk SDR:
with the HPF 39.8 dB and 15.3 dB, without it 14.1 dB and 6.6 dB (fails). The board configuration uses the real HPF.

## Real speech evaluation (eval.py)

`fetch_speech.sh` downloads two read-sentence recordings (not stored in git). `eval.py` builds scenarios from them
(echo, echo through a clipping speaker, fan, crowd murmur, clicks, music-like tones, echo plus fan), runs each AEC and
NS config and prints ERLE, noise reduction, PESQ and STOI. It needs numpy, scipy, pesq and pystoi in a venv.

Baseline, 4 Dec 2026 (narrowband speech, device echo path 4 ms, float AEC delay 0, HPF in front):

| scenario | none | AECm | float AEC | float AEC + float NS |
| --- | --- | --- | --- | --- |
| echo, ERLE dB / PESQ | 0 / 1.48 | 20.7 / 1.66 | 15.4 / 2.73 | 15.5 / 2.58 |
| echo through a clipping speaker | 0 / 1.60 | 26.0 / 1.53 | 10.7 / 2.39 | 10.7 / 2.22 |

With real speech the float AEC reaches 15 dB, not the 39 dB the synthetic bursts suggested. The suppression mode
(`AEC_SUPPRESSION_LEVEL`) changes nothing in these tests: the output is bit-identical for modes 0, 1 and 2, so the
residual echo suppressor is not engaging. The adaptation step size trades echo removal against double talk
(float AEC + NS, echo scenario: step 0.3 gives 15.5 dB and PESQ 2.58, step 1.2 gives 22.3 dB and PESQ 1.93).
The classic NS barely changes PESQ and STOI at 6.7 dB SNR; it removes noise but does not improve intelligibility.
`rnnoise_offline.c` runs RNNoise (webrtc_ns2) for comparison: strong on steady noise, no gain on babble or tones.

### Tuned settings (real speech, each backend swept, 4 Dec 2026)

Float AEC: delay 0 to 1 ms (2 ms or more collapses to ERLE 2 dB on the 4 ms path). Step size 0.3 gives ERLE 15.5 dB
and PESQ 2.58; 0.5 gives 18.8 dB and 2.30; 0.8 gives 21.3 dB and 2.13. A real trade-off between echo and double talk.
AECm: delay 0 and comfort noise on give ERLE 44.4 dB, PESQ 1.70 (10 ms: 20.8 dB, 1.56); its double talk stays poor.

Noise suppression, NR dB / PESQ / STOI (input STOI in brackets):

| noise | classic level 1 | classic level 3 | RNNoise |
| --- | --- | --- | --- |
| steady fan (0.576) | 11.2 / 1.19 / 0.591 | 18.5 / 1.30 / 0.574 | 49.2 / 1.35 / 0.649 |
| crowd murmur (0.561) | 8.2 / 1.22 / 0.557 | 11.0 / 1.19 / 0.546 | 0.4 / 1.23 / 0.569 |
| clicks (0.538) | 3.4 / 1.07 / 0.543 | 3.2 / 1.07 / 0.541 | 0.1 / 1.07 / 0.557 |
| music-like tones (0.798) | 12.0 / 1.54 / 0.787 | 20.8 / 1.48 / 0.764 | 0.0 / 1.50 / 0.760 |

Level 1 is the best compromise for the classic NS: higher levels remove more noise and lower the intelligibility (STOI).
NSx matches the float NS within 0.1 dB. RNNoise (after the AEC, via 48 kHz) is the only one that raises STOI on steady
noise, and it also edges the classic NS on murmur and clicks; it loses on sustained tones, which look like a voice to it.

### AEC3 against the tuned float AEC (host, real speech)

`build_aec3.sh` builds AEC3 with the SOF wrapper on the host (g++, SSE2/AVX2); `eval.py` takes `aec3` as the AEC.
ERLE dB / PESQ in double talk / PESQ near-end only (the near-only window is clean for both: 4.4 to 4.5):

| scenario | no AEC | float AEC (delay 0) | AEC3 | AEC3 high suppression |
| --- | --- | --- | --- | --- |
| echo | 0 / 1.15 | 15.4 / 1.93 | 15.9 / 1.32 | 17.4 / 1.30 |
| echo through a clipping speaker | 0 / 1.18 | 10.7 / 1.60 | 30.9 / 1.28 | 34.2 / 1.29 |

AEC3 finds the delay itself (0 and 4 ms give identical output), so it has no delay cliff. It removes far more of a
distorted echo, but in double talk it keeps less of the talker than the float AEC. It does not beat the tuned float AEC
on the linear echo. A port to the firmware needs a C library for libc++ that Zephyr's minimal libc does not provide.

### The residual echo suppressor of the float AEC

The webrtc-apm tree builds the float AEC with `WEBRTC_AEC_LINEAR_ONLY=1`, so the suppression mode never changed the
output. Built with `-DWEBRTC_AEC_LINEAR_ONLY=0` (`WEBRTC_AEC_NLP` in SOF), ERLE dB / PESQ (double talk) on real speech:

| scenario | linear only | suppressor mode 0 | mode 1 | mode 2 |
| --- | --- | --- | --- | --- |
| echo | 15.5 / 2.58 | 54.4 / 2.18 | 70.1 / 1.90 | 92.7 / 1.73 |
| echo through a clipping speaker | 10.7 / 2.22 | 30.9 / 2.05 | 35.9 / 1.88 | 43.0 / 1.74 |

Without echo the scores do not change. With echo plus a fan the double-talk STOI falls from 0.623 to 0.562.
A double-talk-aware step size (large with far-end only, small in double talk) was tried first and did nothing: the AEC's own
near-end flag never fires on these signals. At 16 kHz the AEC only processes 160-sample frames (80 samples compute to zero
blocks), so its frame cannot be split into 5 ms halves to shorten the tick. `build.sh` takes `EXTRA_CFLAGS` for such builds.

### Real-style data: the AEC Challenge synthetic set

`fetch_aec_challenge.sh` downloads 24 clips (far end, mic with nonlinear echo, noise and double talk, clean near-end
speech as the target) and Microsoft's AECMOS scorer; `aec_challenge_eval.py` scores the configurations. The plain C paths
(`-DOFFLINE_C_ONLY`) are used, as on the DSP, with 2 filter partitions constrained per block.

| config | echo MOS | degradation MOS | average | PESQ | STOI |
| --- | --- | --- | --- | --- | --- |
| mic, no processing | 2.16 | 4.08 | 3.12 | 1.19 | 0.765 |
| linear AEC only | 2.71 | 3.73 | 3.22 | 1.24 | 0.799 |
| AEC + suppressor, level 0 (board) | 3.89 | 2.93 | 3.41 | 1.35 | 0.689 |
| AEC + suppressor, level 1 | 4.01 | 2.60 | 3.30 | 1.37 | 0.658 |
| AEC + suppressor + NS | 3.85 | 2.94 | 3.40 | 1.26 | 0.579 |

The suppressor removes most of the echo the filter leaves (echo MOS 2.71 to 3.89) and costs voice quality (degradation
3.73 to 2.93); level 0 is the best average. A blend of the linear and suppressed outputs is worse than either end
(0.5: 3.31, 0.75: 3.29, against 3.22 and 3.41). The AEC delay setting hardly matters between 0 and 20 ms (PESQ 1.31 to
1.43, STOI 0.68), and 40 ms is worse. The NS adds nothing here and costs STOI. This set has more nonlinear echo and noise than
the earlier scenarios, so ERLE is lower than the 54 dB measured there.
