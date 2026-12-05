# Running recorded clips through the chain on the board (not working yet)

Goal: play the AEC Challenge clips (`../offline/fetch_aec_challenge.sh`) through the DSP and score the voice output
with `board_score.py`, instead of through a microphone. The clips are made into 48 kHz stereo files, mic on the left and
the far end it echoes on the right, played to the headset PCM; `feedrun.sh` plays them and records the voice PCM.

`CONFIG_WEBRTC_AEC_TEST_FEED` and the topology `imx8-wm8960-aec-feed` make the AEC take its mic from the left and its
reference from the right channel of its reference input.

## The finding that stops it: the AEC never gets a reference on the board

With the normal topology (`imx8-wm8960-aec`) the DSP log always says `webrtc_aec: mic_src=0 ref_src=-1`: the AEC has one
source, the mic. The echo reference chain (`siggen.5.1 -> micsel.5.1 -> src.5.1 -> webrtc-aec.7.1`) is never set up, so on
the EVK the AEC has run without a reference, and its cycle count and the ERLE measured offline say nothing about the
board's echo cancellation.

Cause, from `/sys/kernel/debug/asoc/sof-wm8960-audio/3b6e8000.dsp/dapm/`: `siggen.5.1` is a DAPM widget of type
`effect`, not a DAPM endpoint. The kernel sets up the widgets on the DAPM walk of the PCMs that are started, from each
PCM to the backend DAIs. The reference chain starts at the playback host copier (a frontend, not an endpoint) and ends at the
Voice PCM (also a frontend), so neither walk reaches a backend DAI along it and its widgets are left out. Intel's
`sdw-amp-aec.conf` has the same chain and also routes a backend DAI (`alh-copier.Loopback_Virtual`) into `siggen`,
which gives the walk an endpoint.

Tried: routing `dai-copier.SAI.sai3.capture` into `siggen.5.1` the same way (this is the `feed` topology as committed). The
chain is then set up (`mic_src=1 ref_src=0`) but the Voice capture stops with an I/O error within a second. Unconsumed
data on the extra DAI output is the likely reason (the tone module does not read its input). Not resolved.

Ways forward: a kernel change that adds the widgets of a dynamic pipeline's reference chain to the list when the AEC's
other input is set up; or a reference taken from a backend DAI that really carries the playback signal (a loopback DAI),
as on Intel.
