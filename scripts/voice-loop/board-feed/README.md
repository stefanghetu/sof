# Running recorded clips through the chain on the board

Plays the AEC Challenge clips (`../offline/fetch_aec_challenge.sh`) through the DSP and scores the voice output,
instead of using a microphone. The clips are made into 48 kHz stereo files, mic on the left and the far end it
echoes on the right, played to the headset PCM; `feedrun.sh` plays them and records the voice PCM, `board_score.py`
aligns the recordings and scores them next to the host simulation.

Needs `CONFIG_WEBRTC_AEC_TEST_FEED=y` (the AEC takes its mic from the left and its reference from the right channel
of its reference input) and the topology `imx8-wm8960-aec-feed`, installed as the board's usual topology name.

## Result (24 clips, AECMOS mean, higher is better)

| | echo MOS | degradation MOS | average | PESQ | STOI |
| --- | --- | --- | --- | --- | --- |
| mic, no processing | 2.16 | 4.08 | 3.12 | 1.19 | 0.765 |
| host simulation, C paths | 3.85 | 2.94 | 3.40 | 1.26 | 0.579 |
| the DSP | 3.75 | 2.95 | 3.35 | 1.31 | 0.574 |

The chain on the board does what the host simulation says. Getting there found three firmware bugs, all fixed
(see the commits): the float NS gave NaN on every non-silent frame, the suppressor of the float AEC ran with an
overdrive stuck at 1.0, and the echo reference never reached the AEC.

## Why the topology routes a capture DAI into siggen

On the original topology the AEC never got a reference (`webrtc_aec: mic_src=0 ref_src=-1`). `siggen.5.1` is a DAPM
widget of type `effect`, not an endpoint. The kernel sets up the widgets on the DAPM walk of the started PCMs, from each
PCM to the backend DAIs. The reference chain starts at the playback host copier (a frontend) and ends at the Voice PCM
(also a frontend), so neither walk reaches a backend DAI along it and its widgets are left out. Intel's
`sdw-amp-aec.conf` has the same chain and also routes a backend DAI (`alh-copier.Loopback_Virtual`) into `siggen`,
which gives the walk an endpoint. The feed topology does the same with `dai-copier.SAI.sai3.capture`, and the tone
module (tone-ipc4.c) passes through the source fed by playback and drains the other one.

The normal topology `imx8-wm8960-aec` has the same route and the two-pin siggen. Checked on the EVK with the Voice capture
running through six playback start/stop cycles for 90 s, a capture that joins a running playback, a capture with no
playback, and 120 s with five playbacks: every byte arrives, no xruns, no DSP faults. This feed test skips the HPF and the
mic sample-rate converter, which the normal topology has.

## Real device recordings (AEC Challenge test set, interspeech2021)

8 clips per scenario (the first 20 s of each), recorded on real devices in real rooms, so the echo paths are real. Played to the
board the same way (mic left, far end right) and scored with AECMOS using the matching talk type: far-end alone counts the echo
MOS, near-end alone the degradation MOS, double talk both. Host simulation, C paths, suppression level 0.

| config | far-end alone, echo | near-end alone, degradation | double talk echo / degradation / average |
| --- | --- | --- | --- |
| mic, nothing | 2.61 | 3.85 | 2.76 / 3.92 / 3.34 |
| linear AEC, no NS | 3.28 | 3.85 | 3.12 / 3.58 / 3.35 |
| linear AEC + NS | 2.34 | 3.98 | 3.05 / 3.53 / 3.29 |
| AEC with suppressor, no NS | 3.62 | 3.83 | 3.99 / 3.02 / 3.50 |
| AEC with suppressor + NS (the board config) | 3.29 | 3.96 | 4.02 / 3.07 / 3.55 |

On the board (same clips): far-end alone 3.27, near-end alone 3.93, double talk 3.86 / 2.81 / 3.34. Far-end and near-end alone
match the host. Double talk is about 0.2 below it (3.34 against 3.55, mean over 8 clips with a per-clip spread of 0.3): the
host's own spread over the AEC frame phase is 0.08, the DSP's math shims, and a 16 kHz to 48 kHz to 16 kHz resample do not explain
it, and the cause is not found.

Two things the real recordings show that the synthetic clips did not:
* with the suppressor the chain gains as much echo suppression in double talk as it loses in voice quality: the average is 3.34
  for the unprocessed mic and for the board, 3.55 for the host;
* the NS after the AEC lowers the far-end-alone echo score (3.62 to 3.29 with the suppressor, 3.28 to 2.34 on the linear AEC) and
  raises the near-end-alone one (3.83 to 3.96).
