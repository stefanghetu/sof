// SPDX-License-Identifier: BSD-3-Clause
//
// Run RNNoise (the engine of the SOF webrtc_ns2 module) on a 48 kHz mono S16 file on the host.
// Same call as src/audio/webrtc_ns2/webrtc_ns2-rnn.c: 480-sample frames, float in S16 scale.
// usage: rnnoise_offline IN.raw OUT.raw
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "rnnoise.h"

#define FRAME 480

int main(int argc, char **argv)
{
	if (argc != 3) {
		fprintf(stderr, "usage: %s IN.raw OUT.raw\n", argv[0]);
		return 2;
	}
	FILE *fi = fopen(argv[1], "rb"), *fo = fopen(argv[2], "wb");
	DenoiseState *st = rnnoise_create(NULL);
	int16_t pcm[FRAME];
	float f[FRAME];
	size_t n;

	if (!fi || !fo || !st)
		return 2;
	while ((n = fread(pcm, sizeof(int16_t), FRAME, fi)) == FRAME) {
		int i;

		for (i = 0; i < FRAME; i++)
			f[i] = pcm[i];
		rnnoise_process_frame(st, f, f);
		for (i = 0; i < FRAME; i++)
			pcm[i] = f[i] > 32767.f ? 32767 : f[i] < -32768.f ? -32768 : (int16_t)f[i];
		fwrite(pcm, sizeof(int16_t), FRAME, fo);
	}
	rnnoise_destroy(st);
	fclose(fi);
	fclose(fo);
	return 0;
}
