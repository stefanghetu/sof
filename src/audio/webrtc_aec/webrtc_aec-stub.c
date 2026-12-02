// SPDX-License-Identifier: BSD-3-Clause
//
// Copyright(c) 2026 Intel Corporation.
//
// Stub backend for webrtc_aec: passes mic audio through unchanged.
// Reference audio is consumed and discarded.

#include <sof/audio/module_adapter/module/generic.h>
#include <rtos/string.h>
#include <errno.h>
#include "webrtc_aec.h"

LOG_MODULE_DECLARE(webrtc_aec, CONFIG_SOF_LOG_LEVEL);

#if CONFIG_WEBRTC_AEC_STUB_TEST_LFO
/* shortcut: one shared phase, fine for a single mono instance; per-instance state if ever needed */
static uint32_t lfo_pos, lfo_period;

/* Triangle 0 -> 1 -> 0 over lfo_period samples, Q15 */
static int32_t lfo_gain_q15(void)
{
	uint32_t half = lfo_period / 2;
	uint32_t up;

	if (!half)
		return 1 << 15;
	up = lfo_pos < half ? lfo_pos : lfo_period - lfo_pos;
	return (int32_t)(((uint64_t)up << 15) / half);
}
#endif

static int webrtc_aec_stub_init(struct processing_module *mod)
{
	comp_info(mod->dev, "webrtc_aec stub: no AECm library linked");
	return 0;
}

static int webrtc_aec_stub_configure(struct processing_module *mod, int sample_rate_hz,
				     int filter_len_ms, int suppression,
				     int num_mic_channels, int num_ref_channels)
{
	comp_info(mod->dev, "webrtc_aec stub: rate=%d filter=%dms sup=%d mic_ch=%d ref_ch=%d (ignored)",
		  sample_rate_hz, filter_len_ms, suppression, num_mic_channels, num_ref_channels);
#if CONFIG_WEBRTC_AEC_STUB_TEST_LFO
	lfo_period = 4 * sample_rate_hz;
	lfo_pos = 0;
	comp_info(mod->dev, "webrtc_aec stub: test LFO on, period 4 s");
#endif
	return 0;
}

static int webrtc_aec_stub_process_ch(struct processing_module *mod,
				      const int16_t *mic, const int16_t *ref, int16_t *out,
				      int frame_samples, int ch)
{
	/* Pass mic straight to output; ref is silently discarded. */
#if CONFIG_WEBRTC_AEC_STUB_TEST_LFO
	int32_t g = lfo_gain_q15();
	int i;

	for (i = 0; i < frame_samples; i++)
		out[i] = (int16_t)(((int32_t)mic[i] * g) >> 15);
	if (ch == 0 && lfo_period)
		lfo_pos = (lfo_pos + frame_samples) % lfo_period;
#else
	memcpy(out, mic, (size_t)frame_samples * sizeof(int16_t));
#endif
	(void)ref;
	(void)ch;
	return 0;
}

static int webrtc_aec_stub_set_suppression(struct processing_module *mod, bool high_suppression)
{
	(void)mod;
	(void)high_suppression;
	return 0;
}

static int webrtc_aec_stub_set_delay(struct processing_module *mod, int delay_ms)
{
	(void)mod;
	(void)delay_ms;
	return 0;
}

static int webrtc_aec_stub_reset(struct processing_module *mod)
{
	(void)mod;
	return 0;
}

static int webrtc_aec_stub_free(struct processing_module *mod)
{
	(void)mod;
	return 0;
}

const struct webrtc_aec_backend webrtc_aec_backend = {
	.name            = "stub",
	.init            = webrtc_aec_stub_init,
	.configure       = webrtc_aec_stub_configure,
	.set_suppression = webrtc_aec_stub_set_suppression,
	.set_delay       = webrtc_aec_stub_set_delay,
	.process_ch      = webrtc_aec_stub_process_ch,
	.reset           = webrtc_aec_stub_reset,
	.free            = webrtc_aec_stub_free,
};
