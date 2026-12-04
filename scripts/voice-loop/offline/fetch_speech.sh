#!/bin/sh
# Download two read-sentence recordings from the Open Speech Repository (free to use for testing, 8 kHz).
# Not stored in git. usage: fetch_speech.sh [DIR]   (default ./speech)
set -e
D=${1:-$(dirname "$0")/speech}
mkdir -p "$D"
for n in 0010 0030; do
	[ -f "$D/OSR_us_000_${n}_8k.wav" ] || curl -fsSL -o "$D/OSR_us_000_${n}_8k.wav" \
		"https://www.voiptroubleshooter.com/open_speech/american/OSR_us_000_${n}_8k.wav"
done
echo "$D"
