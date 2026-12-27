# Recurrent & plastic learning — independent CPU experiments
Research only; no deployment or production promotion. Source baseline main 61edf760961e39e3d02787f24cbd0deec22d71af, native Nexus checkpoint GS20 restored and verified before experimental inference. Three independent architecture pilots, not reproduction of paper-scale results. All official components pinned; no redistribution of upstream code without confirmed license. Separate held-out tasks, frozen protocols, paired seeds and matched controls. Timing on shared CPU host is descriptive; use per-arm runs rather than treating latency as universal.
- TRM: exact upstream inner model, fixed deep supervision vs reset-state control.
- Plastic CTM: upstream cells, small associative sequence switching, fast-weight ablation vs CTM and plastic/nonplastic RNN.
- Attractor: original TRM-DEQ inner solver vs fixed-depth variants on fully enumerated 4x4 Sudoku.
No tuning after holdout opening; preserve negative results. CMM not claimed tested by Plastic CTM qualification. The experiments measure different tasks, not a head-to-head leaderboard.
