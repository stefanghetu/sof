// SPDX-License-Identifier: BSD-3-Clause
//
// Run the WebRTC AEC and NS that the SOF webrtc modules wrap on 16 kHz mono files, on the host.
// Same calls and parameters as src/audio/webrtc_aec/webrtc_aec-{aec,aecm}.c and webrtc_ns-{webrtc,nsx}.c:
// 10 ms frames, far-end buffered before each mic frame, AEC first then NS.
//
// env DELAY_AGNOSTIC=1: signal-based delay estimation and extended filter (float AEC)
// usage: webrtc_offline AEC NS DELAY_MS AEC_SUPP NS_LEVEL MIC.raw FAR.raw OUT.raw
//   AEC: float | aecm | none        NS: float | nsx | none
//   AEC_SUPP: 0 conservative, 1 moderate (SOF default), 2 aggressive    NS_LEVEL: 0..3 (SOF default 1)
// .raw files are headerless S16_LE mono 16 kHz.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "webrtc/modules/audio_processing/aec/include/echo_cancellation.h"
#include "webrtc/modules/audio_processing/aec/aec_core.h"
#include "webrtc/modules/audio_processing/aecm/include/echo_control_mobile.h"
#include "webrtc/modules/audio_processing/ns/include/noise_suppression.h"
#include "webrtc/modules/audio_processing/ns/include/noise_suppression_x.h"

#define FRAME 160

static int16_t *load(const char *path, size_t *n)
{
	FILE *f = fopen(path, "rb");
	int16_t *d;

	if (!f) {
		perror(path);
		exit(2);
	}
	fseek(f, 0, SEEK_END);
	*n = ftell(f) / sizeof(int16_t);
	fseek(f, 0, SEEK_SET);
	d = malloc(*n * sizeof(int16_t));
	if (fread(d, sizeof(int16_t), *n, f) != *n)
		exit(2);
	fclose(f);
	return d;
}

static int16_t sat(float v)
{
	return v > 32767.f ? 32767 : v < -32768.f ? -32768 : (int16_t)(v + (v >= 0 ? .5f : -.5f));
}

int main(int argc, char **argv)
{
	if (argc != 9) {
		fprintf(stderr, "usage: %s AEC NS DELAY_MS AEC_SUPP NS_LEVEL MIC.raw FAR.raw OUT.raw\n", argv[0]);
		return 2;
	}
	const char *aec = argv[1], *ns = argv[2];
	int delay = atoi(argv[3]), supp = atoi(argv[4]), level = atoi(argv[5]);
	size_t nm, nf, i, n;
	int16_t *mic = load(argv[6], &nm), *far = load(argv[7], &nf);
	n = nm < nf ? nm : nf;
	n -= n % FRAME;
	int16_t *out = calloc(n, sizeof(int16_t));
	void *a = NULL, *an = NULL, *nsh = NULL, *nsx = NULL;

	if (!strcmp(aec, "float")) {
		AecConfig c = { .nlpMode = supp > 1 ? kAecNlpAggressive : supp == 0 ? kAecNlpConservative :
				kAecNlpModerate, .skewMode = kAecFalse, .metricsMode = kAecTrue, .delay_logging = kAecFalse };
		a = WebRtcAec_Create();
		if (WebRtcAec_Init(a, 16000, 16000) || WebRtcAec_set_config(a, c))
			return 3;
		if (getenv("DELAY_AGNOSTIC")) {	// CONFIG_WEBRTC_AEC_DELAY_AGNOSTIC in the SOF module
			WebRtcAec_enable_delay_agnostic(WebRtcAec_aec_core(a), 1);
			WebRtcAec_enable_extended_filter(WebRtcAec_aec_core(a), 1);
		}
	} else if (!strcmp(aec, "aecm")) {
		AecmConfig c = { .cngMode = supp > 0 ? AecmTrue : AecmFalse, .echoMode = 3 };
		an = WebRtcAecm_Create();
		if (WebRtcAecm_Init(an, 16000) || WebRtcAecm_set_config(an, c))
			return 3;
	}
	if (!strcmp(ns, "float")) {
		nsh = WebRtcNs_Create();
		if (WebRtcNs_Init(nsh, 16000) || WebRtcNs_set_policy(nsh, level))
			return 3;
	} else if (!strcmp(ns, "nsx")) {
		nsx = WebRtcNsx_Create();
		if (WebRtcNsx_Init(nsx, 16000) || WebRtcNsx_set_policy(nsx, level))
			return 3;
	}

	int errs = 0;

	for (i = 0; i < n; i += FRAME) {
		int16_t stage[FRAME];
		float fmic[FRAME], ffar[FRAME], fout[FRAME];
		int k;

		memcpy(stage, mic + i, sizeof(stage));
		if (a) {
			const float *nearend[1] = { fmic };
			float *const outp[1] = { fout };

			for (k = 0; k < FRAME; k++) {
				fmic[k] = mic[i + k];
				ffar[k] = far[i + k];
			}
			errs += WebRtcAec_BufferFarend(a, ffar, FRAME) != 0;
			errs += WebRtcAec_Process(a, nearend, 1, outp, FRAME, (int16_t)delay, 0) != 0;
			for (k = 0; k < FRAME; k++)
				stage[k] = sat(fout[k]);
		} else if (an) {
			WebRtcAecm_BufferFarend(an, far + i, FRAME);
			WebRtcAecm_Process(an, mic + i, NULL, stage, FRAME, (int16_t)delay);
		}
		if (nsh) {
			const float *inp[1] = { fmic };
			float *outp[1] = { fout };

			for (k = 0; k < FRAME; k++)
				fmic[k] = stage[k];
			WebRtcNs_Analyze(nsh, fmic);
			WebRtcNs_Process(nsh, inp, 1, outp);
			for (k = 0; k < FRAME; k++)
				stage[k] = sat(fout[k]);
		} else if (nsx) {
			const short *inp[1] = { stage };
			int16_t o[FRAME];
			short *outp[1] = { o };

			WebRtcNsx_Process(nsx, inp, 1, outp);
			memcpy(stage, o, sizeof(stage));
		}
		memcpy(out + i, stage, sizeof(stage));
	}

	if (errs)
		fprintf(stderr, "webrtc_offline: %d AEC calls returned an error\n", errs);
	FILE *f = fopen(argv[8], "wb");
	fwrite(out, sizeof(int16_t), n, f);
	fclose(f);
	return 0;
}
