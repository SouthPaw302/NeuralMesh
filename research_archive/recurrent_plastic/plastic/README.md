# Plastic CTM CPU qualification
This is a bounded independent experiment, not a reproduction of the original study.
The source is the actual recurrent-cell implementation in https://github.com/SakanaAI/plastic-rnns at bbd20a0cefab40398e27b8118ecd2ed92d5729c0 (the public paper repository). The checked commit has no LICENSE/COPYING file; do not redistribute its source. Clone the original separately, then checkout the exact commit. Our harness bypasses Hydra's unrelated dependency imports but does not modify any cell source.

See protocol.json and prereg.sha256 for frozen protocol. The two disjoint train/test sets are random permutations of class-to-label assignments, not repeated labels for fixed categories. Every episode includes A support, A test, B support, A retention test, and B test. Query inputs contain zero label features. This measures supervised meta-learning (quick state adaptation in unseen episodes) and within-episode retention; **not** continual permanent weight training at inference, online general reasoning, or any replication of benchmark scores. The independent opt-trained checkpoints contain outer weights; CTM plastic feedback uses task-dependent synchronization states generated within each test episode. Those fast states reset each episode.

Parameter budgets match plastic/nonplastic architecture pairs approximately, not exact CPU/FLOP budgets. All receive the same training episode counts and fresh test examples by seed. Four arms use widths 24/32/32/43, trainable params 3101/3173/2725/2756 as confirmed at smoke. Runtime was Torch 2.7.1 CPU, versus upstream locked Torch >=2.9; direct cell forward/backward smoke passed before training. No additional model weights, hosted API, or GPU required.

Run:
```
git clone https://github.com/SakanaAI/plastic-rnns.git upstream
git -C upstream checkout bbd20a0cefab40398e27b8118ecd2ed92d5729c0
PYTHONPATH=../deps OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python -u run.py
python audit.py
```
Test ablations keep same checkpoint, data, and recurrent dynamics but disable fast-weight feedback on every time step (PlasticCTM retains synchrony readout and synchrony state updates). PlasticRNN's historical Hebb matrix is zeroed before each forward call. Ablation is not equivalent to a separately trained nonplastic baseline. The metrics are descriptive only (2 seeds, modest duration).
