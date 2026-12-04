/* SPDX-License-Identifier: BSD-3-Clause */
/*
 * DNM: cycles spent in a WebRTC module's process() callback, printed every
 * WEBRTC_PERF_WINDOW calls. The callback is what the LL scheduler budgets, so
 * the max includes the 10 ms frame spike, not only the average.
 */
#ifndef __WEBRTC_PERF_H__
#define __WEBRTC_PERF_H__

#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>
#include <stdint.h>

#define WEBRTC_PERF_WINDOW	1000

struct webrtc_perf {
	uint64_t sum;
	uint32_t n, min, max, over;
};

static inline void webrtc_perf_record(struct webrtc_perf *p, const char *name, uint32_t cycles)
{
	/* budget: 0.5 ms per call */
	uint32_t budget = sys_clock_hw_cycles_per_sec() / 2000;

	if (!p->n || cycles < p->min)
		p->min = cycles;
	if (cycles > p->max)
		p->max = cycles;
	if (cycles > budget)
		p->over++;
	p->sum += cycles;

	if (++p->n == WEBRTC_PERF_WINDOW) {
		size_t stack_free = 0;

		k_thread_stack_space_get(k_current_get(), &stack_free);
		printk("[perf] %s: calls=%u avg=%u min=%u max=%u over_budget=%u budget=%u cycles stack_free=%zu\n",
		       name, p->n, (uint32_t)(p->sum / p->n), p->min, p->max, p->over, budget,
		       stack_free);
		*p = (struct webrtc_perf){0};
	}
}

#ifdef CONFIG_WEBRTC_PERF_CYCLES
/* Define NAME##_timed(), a process() wrapper around FN, and use WEBRTC_PERF_PROCESS(NAME, FN) */
#define WEBRTC_PERF_WRAP(name, fn)						\
static int name##_timed(struct processing_module *mod, struct sof_source **src,	\
			int num_src, struct sof_sink **snk, int num_snk)	\
{										\
	static struct webrtc_perf perf;						\
	uint32_t t0 = k_cycle_get_32();						\
	int ret = fn(mod, src, num_src, snk, num_snk);				\
										\
	webrtc_perf_record(&perf, #name, k_cycle_get_32() - t0);		\
	return ret;								\
}
#define WEBRTC_PERF_PROCESS(name, fn) name##_timed
#else
#define WEBRTC_PERF_WRAP(name, fn)
#define WEBRTC_PERF_PROCESS(name, fn) fn
#endif

#endif /* __WEBRTC_PERF_H__ */
