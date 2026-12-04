// SPDX-License-Identifier: BSD-3-Clause
//
// Run WebRTC AEC3 (through the SOF webrtc_aec3_wrapper, as the webrtc_aec module does) on 16 kHz mono files.
// 10 ms frames, floats in the S16 range, far-end buffered before each mic frame.
// usage: aec3_offline DELAY_MS HIGH_SUPPRESSION(0|1) FILTER_BLOCKS MIC.raw FAR.raw OUT.raw
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

#include "webrtc_aec3_wrapper.h"

static std::vector<int16_t> load(const char *path)
{
	FILE *f = fopen(path, "rb");
	std::vector<int16_t> v;
	if (!f) {
		perror(path);
		exit(2);
	}
	int16_t x;
	while (fread(&x, sizeof(x), 1, f) == 1)
		v.push_back(x);
	fclose(f);
	return v;
}

int main(int argc, char **argv)
{
	if (argc != 7) {
		fprintf(stderr, "usage: %s DELAY_MS HIGH_SUPP FILTER_BLOCKS MIC.raw FAR.raw OUT.raw\n", argv[0]);
		return 2;
	}
	webrtc_aec3_cfg cfg = {};
	cfg.sample_rate_hz = 16000;
	cfg.num_render_channels = 1;
	cfg.num_capture_channels = 1;
	cfg.delay_ms = atoi(argv[1]);
	cfg.filter_length_blocks = atoi(argv[3]);
	cfg.use_external_delay_estimator = false;
	cfg.enable_coarse_filter = true;
	cfg.detect_stereo_content = false;
	cfg.high_suppression = atoi(argv[2]) != 0;
	std::vector<int16_t> mic = load(argv[4]), far = load(argv[5]);
	size_t n = (mic.size() < far.size() ? mic.size() : far.size()) / 160 * 160;
	std::vector<int16_t> out(n);
	webrtc_aec3_inst_t *a = webrtc_aec3_create_cfg(&cfg);
	if (!a)
		return 3;
	int errs = 0;
	for (size_t i = 0; i < n; i += 160) {
		float fm[160], ff[160], fo[160];
		const float *m[1] = {fm}, *r[1] = {ff};
		float *o[1] = {fo};

		for (int k = 0; k < 160; k++) {
			fm[k] = mic[i + k];
			ff[k] = far[i + k];
		}
		errs += webrtc_aec3_buffer_farend(a, r, 1, 160) != 0;
		errs += webrtc_aec3_process(a, m, 1, o, 160) != 0;
		for (int k = 0; k < 160; k++) {
			float v = fo[k];
			out[i + k] = v > 32767.f ? 32767 : v < -32768.f ? -32768 : (int16_t)(v + (v >= 0 ? .5f : -.5f));
		}
	}
	if (errs)
		fprintf(stderr, "aec3_offline: %d calls returned an error\n", errs);
	webrtc_aec3_free(a);
	FILE *f = fopen(argv[6], "wb");
	fwrite(out.data(), sizeof(int16_t), n, f);
	fclose(f);
	return 0;
}
