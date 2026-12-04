# Linux reproduction record

The release uses Python 3.12.3 on Linux, NumPy 1.26.4 and SciPy 1.13.1. The experiment code and input data come from [0461521](https://github.com/LIshuaiDong333/hyperagents-transfer-lab/tree/0461521b75bc0946be49f4fec1d6addb877c5235). Logs and raw outputs for a new run can be saved by redirecting each command below.

| Check | Result |
| --- | --- |
| Unit tests | 11 passed |
| Paired transfer experiment | Five source archives, four target arms and 16 proposals per arm per seed. The regenerated report matched the published bytes. |
| Source selection | In the joint-transfer arm, the held-out counts were 427/480 from the root, 431/480 under the reference growth policy and 471/480 under the source-validation winner. The five-policy report matched the published bytes. |
| Paper Table 4 | All 60 transcribed inputs matched the authors' pinned results. The independent plotting data matched 10 held-out values. Both exhaustive enumeration and the authors' bootstrap code gave test medians 0.000, 0.100, 0.620 and 0.630, with identical reported intervals. |
| Component and lineage checks | The component patch replay matched the published record. All 51 eligible node scores and all five selected nodes agreed with the authors' growth function. |

The transfer experiment generates small retrieval tasks. The paper-table replay starts from released Olympiad-grading scores. These two evaluations have different tasks and budgets.

## Repeat on Linux

Use Python 3.12 in a virtual environment. The first suite runs offline with the standard library. The second fetches two fixed Git revisions and checks the original component, growth and statistical routines.

```sh
bash ci/verify.sh experiments
python -m pip install numpy==1.26.4 scipy==1.13.1
bash ci/verify.sh upstream
```

[Paired data](data/report.json) · [Source selection](data/source-selection.json) · [Paper intervals](paper-replay/data.json) · [Component replay](paper-replay/components.json)
