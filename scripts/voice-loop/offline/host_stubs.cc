// SPDX-License-Identifier: BSD-3-Clause
// Host stubs for the WebRTC field trial hooks, copied from webrtc_aec3_shims.cpp (firmware).
#include <initializer_list>
#include <string>
#include "absl/strings/string_view.h"
#include "rtc_base/experiments/field_trial_parser.h"

namespace webrtc {
namespace field_trial {
std::string FindFullName(absl::string_view name) {
    (void)name;
    return std::string();
}
bool IsEnabled(absl::string_view name) {
    (void)name;
    return false;
}
bool IsDisabled(absl::string_view name) {
    (void)name;
    return false;
}
void InitFieldTrialsFromString(const char* trials_string) { (void)trials_string; }
const char* GetFieldTrialString() { return ""; }
bool FieldTrialsStringIsValid(absl::string_view trials_string) { (void)trials_string; return true; }
std::string MergeFieldTrialsStrings(absl::string_view first, absl::string_view second) {
    (void)first; (void)second;
    return std::string();
}
} // namespace field_trial

FieldTrialParameterInterface::FieldTrialParameterInterface(absl::string_view key) {
    (void)key;
}
FieldTrialParameterInterface::~FieldTrialParameterInterface() = default;

void ParseFieldTrial(
    std::initializer_list<FieldTrialParameterInterface*> fields,
    absl::string_view trial_string) {
    (void)fields;
    (void)trial_string;
}

template <>
std::optional<double> ParseTypedParameter<double>(absl::string_view) { return std::nullopt; }
template <>
std::optional<int> ParseTypedParameter<int>(absl::string_view) { return std::nullopt; }

template class FieldTrialParameter<double>;
template class FieldTrialParameter<int>;

} // namespace webrtc

// The x86-64 host has SSE2 and AVX2 (see build_aec3.sh); the AEC3 in SOF's fork reads a Zephyr cycle counter.
#include <cstdint>
#include "system_wrappers/include/cpu_features_wrapper.h"
static int has_cpu_feature(webrtc::CPUFeature) { return 1; }
WebRtc_CPUInfo WebRtc_GetCPUInfo = has_cpu_feature;
WebRtc_CPUInfo WebRtc_GetCPUInfoNoASM = has_cpu_feature;
extern "C" uint32_t sys_clock_cycle_get_32(void) { return 0; }
