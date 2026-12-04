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
