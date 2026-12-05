#!/bin/sh
# Fetch N clips (default 24) of the AEC Challenge synthetic set (far end, echo, near-end speech and mic, 16 kHz
# mono, near-end speech is the clean target) and the AECMOS scorer with its model. Public, no login.
# usage: fetch_aec_challenge.sh [N] [DEST]   then: python3 aec_challenge_eval.py DEST
set -e
N=${1:-24}; DEST=${2:-aec_challenge}
B=https://media.githubusercontent.com/media/microsoft/AEC-Challenge/main/datasets/synthetic
mkdir -p "$DEST/syn" "$DEST/aecmos"
i=0
while [ "$i" -lt "$N" ]; do
	for p in farend_speech/farend_speech nearend_mic_signal/nearend_mic nearend_speech/nearend_speech; do
		f="$DEST/syn/$(basename "$p")_$i.wav"
		[ -s "$f" ] || curl -sfL -o "$f" "$B/${p%/*}/$(basename "$p")_fileid_$i.wav"
	done
	i=$((i + 1))
done
for f in aecmos.py Run_1663915512_Stage_0.onnx; do
	[ -s "$DEST/aecmos/$f" ] || curl -sfL -o "$DEST/aecmos/$f" \
		"https://raw.githubusercontent.com/microsoft/AEC-Challenge/main/AECMOS/AECMOS_local/$f"
done
# the scorer imports torch only to make an array of zeros
python3 - "$DEST/aecmos/aecmos.py" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read().replace("import torch\n", "", 1)
s = s.replace("        with torch.no_grad():\n            h0 = torch.zeros(self.hidden_size, dtype=torch.float32).detach().numpy()",
              "        h0 = np.zeros(self.hidden_size, dtype=np.float32)", 1)
open(p, "w").write(s)
PY
