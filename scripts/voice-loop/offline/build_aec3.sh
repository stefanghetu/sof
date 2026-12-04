#!/bin/sh
# Build aec3_offline for the host (g++, C++17) from the webrtc-apm west module and the SOF AEC3 wrapper.
# usage: build_aec3.sh [WEBRTC_APM_DIR]   (first build takes a few minutes)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
APM=${1:-$HERE/../../../../modules/audio/webrtc-apm}
W=$APM/webrtc
SRCS=$(ls "$W"/modules/audio_processing/aec3/*.cc | grep -vE '_(neon|mips)\.cc$')   # x86 host: keep the sse2 and avx2 files
g++ -std=c++17 -O2 -mavx2 -mfma -msse2 -fno-exceptions -fno-rtti -o "${OUT:-$HERE/aec3_offline}" \
	-DWEBRTC_POSIX -DWEBRTC_APM_DEBUG_DUMP=0 -DRTC_DISABLE_METRICS -DNDEBUG -Wno-deprecated-declarations \
	-I"$APM" -I"$W" -I"$HERE/../../../src/audio/webrtc_aec" -I"$HERE/../../../src/audio/webrtc_aec" \
	"$HERE/aec3_offline.cpp" "$HERE/../../../src/audio/webrtc_aec/webrtc_aec3_wrapper.cpp" $SRCS \
	"$W"/api/audio/echo_canceller3_config.cc "$W"/common_audio/third_party/ooura/fft_size_128/ooura_fft.cc "$W"/common_audio/third_party/ooura/fft_size_128/ooura_fft_sse2.cc \
	"$W"/modules/audio_processing/high_pass_filter.cc "$W"/modules/audio_processing/utility/cascaded_biquad_filter.cc \
	"$W"/modules/audio_processing/aec3_buffer/audio_buffer.cc "$HERE/host_stubs.cc" "$W"/modules/audio_processing/logging/apm_data_dumper.cc
