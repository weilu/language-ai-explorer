# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.
"""Language resource levels (high/mid/low/very_low/zero).

Levels come from thresholds on primary parallel-sentence counts, as described
in the OMT paper (section "Resource levels"). Used to group meta-evaluation
scores by source/target resource level.
"""

# Lower bound on the number of primary parallel sentences -> resource level.
RESOURCE_THRESHOLDS = {
    0: "4_zero",
    1_000: "3_very_low",
    40_000: "2_low",
    1_000_000: "1_mid",
    50_000_000: "0_high",
}

# A non-exhaustive list of languages and their resource levels.
# Covers FLORES+ and BOUQuET (as of end 2025) and a few other interesting languages.
# All languages not in this list have the resource level of `3_very_low` or `4_zero`.
# Note that the macrolanguage codes in this list are not fully disambiguated, e.g. we have both `cmn` and `zho` languages.
LANG2RESOURCELEVEL = {
    "afr_Latn": "1_mid",
    "amh_Ethi": "1_mid",
    "cja_Arab": "4_zero",
    "eng_Latn": "0_high",
    "fin_Latn": "0_high",
    "hau_Latn": "1_mid",
    "ibo_Latn": "1_mid",
    "khm_Khmr": "2_low",
    "kin_Latn": "1_mid",
    "kri_Latn": "2_low",
    "lao_Laoo": "2_low",
    "mtq_Latn": "4_zero",
    "nya_Latn": "1_mid",
    "pcm_Latn": "2_low",
    "spa_Latn": "0_high",
    "swh_Latn": "1_mid",
    "tha_Thai": "1_mid",
    "vie_Latn": "1_mid",
    "yor_Latn": "1_mid",
    "zul_Latn": "1_mid",
}
