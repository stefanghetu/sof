# webrtc-apm patch for the float AEC

`0001-*.patch` applies on the webrtc-apm revision pinned in `west.yml` (07232bb). It adds
`AEC_CONSTRAIN_PER_BLOCK`: only that many of the 12 filter partitions are constrained per 64-sample block
(two 128-point FFTs each, the biggest part of the AEC), the others take the plain gradient step. The default,
12, is the original behaviour, so the patch changes nothing until `CONFIG_WEBRTC_AEC_CONSTRAIN_PARTITIONS` is set.

Offline on real speech, with the plain C paths (the DSP's), constraining 2 per block: ERLE 54.8 dB against 54.5 dB,
double-talk PESQ 2.15 against 2.18. On the EVK it takes the AEC from 104.7k to 89.1k cycles per 1 ms tick.

`0002-*.patch` adds `AEC_NLP_STRENGTH_PCT` (set from `CONFIG_WEBRTC_AEC_NLP_STRENGTH`): every suppression gain g of the
residual suppressor becomes 1 - w * (1 - g). Unset, or 100, is the original behaviour. Apply it after 0001 (independent
hunks, no overlap).
