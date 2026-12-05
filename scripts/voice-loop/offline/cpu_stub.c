// SPDX-License-Identifier: BSD-3-Clause
// The WebRTC CPU feature query lives in C++ system_wrappers (a function pointer); the x86-64 host has SSE2.
#include <stdint.h>
static uint32_t has_cpu_feature(const int feature)
{
	(void)feature;
#ifdef OFFLINE_C_ONLY	/* run the plain C paths, as the DSP does */
	return 0;
#else
	return 1;
#endif
}
uint32_t (*WebRtc_GetCPUInfo)(const int feature) = has_cpu_feature;
uint32_t (*WebRtc_GetCPUInfoNoASM)(const int feature) = has_cpu_feature;
