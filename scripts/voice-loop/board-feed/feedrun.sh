#!/bin/sh
# on the board: play clips $1..$2 through the headset PCM (left mic, right far end) and record the voice PCM
cd /tmp/feeds || exit 1
mkdir -p out
n=$1
while [ "$n" -le "$2" ]; do
	arecord -D hw:2,1 -f S16_LE -r 16000 -c 1 -d 14 out/out_$n.wav 2> out/ar_$n.log &
	sleep 1
	aplay -D hw:2,0 feed_$n.wav 2> out/ap_$n.log
	wait
	n=$((n + 1))
done
echo FEED_DONE
