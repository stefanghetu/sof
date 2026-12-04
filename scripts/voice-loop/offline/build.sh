#!/bin/sh
# Build webrtc_offline with the host compiler from the webrtc-apm west module.
# usage: build.sh [WEBRTC_APM_DIR]   (default: ../../../../modules/audio/webrtc-apm next to the sof tree)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
APM=${1:-$HERE/../../../../modules/audio/webrtc-apm}
W=$APM/webrtc
SPL=$W/common_audio/signal_processing
cc -O2 -msse2 $EXTRA_CFLAGS -o "${OUT:-$HERE/webrtc_offline}" \
	-DWEBRTC_POSIX -DWEBRTC_ARCH_LITTLE_ENDIAN -I"$APM" -I"$W" \
	"$HERE/webrtc_offline.c" "$HERE/cpu_stub.c" \
	"$W"/modules/audio_processing/aec/aec_core.c "$W"/modules/audio_processing/aec/aec_core_sse2.c \
	"$W"/modules/audio_processing/aec/aec_rdft.c "$W"/modules/audio_processing/aec/aec_rdft_sse2.c \
	"$W"/modules/audio_processing/aec/aec_resampler.c "$W"/modules/audio_processing/aec/echo_cancellation.c \
	"$W"/modules/audio_processing/aecm/aecm_core.c "$W"/modules/audio_processing/aecm/aecm_core_c.c \
	"$W"/modules/audio_processing/aecm/echo_control_mobile.c \
	"$W"/modules/audio_processing/ns/noise_suppression.c "$W"/modules/audio_processing/ns/ns_core.c \
	"$W"/modules/audio_processing/ns/noise_suppression_x.c "$W"/modules/audio_processing/ns/nsx_core.c \
	"$W"/modules/audio_processing/ns/nsx_core_c.c "$W"/common_audio/fft4g.c "$W"/common_audio/ring_buffer.c \
	"$W"/modules/audio_processing/utility/delay_estimator.c "$W"/modules/audio_processing/utility/delay_estimator_wrapper.c \
	"$SPL"/complex_bit_reverse.c "$SPL"/complex_fft.c "$SPL"/cross_correlation.c "$SPL"/copy_set_operations.c \
	"$SPL"/division_operations.c "$SPL"/downsample_fast.c "$SPL"/energy.c "$SPL"/get_scaling_square.c \
	"$SPL"/min_max_operations.c "$SPL"/randomization_functions.c "$SPL"/real_fft.c "$SPL"/spl_init.c \
	"$SPL"/spl_sqrt.c "$SPL"/spl_sqrt_floor.c "$SPL"/sqrt_of_one_minus_x_squared.c \
	"$SPL"/vector_scaling_operations.c "$SPL"/resample_by_2.c "$SPL"/resample_by_2_internal.c \
	"$SPL"/resample_48khz.c "$SPL"/resample_fractional.c \
	-lm
