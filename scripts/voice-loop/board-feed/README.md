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
