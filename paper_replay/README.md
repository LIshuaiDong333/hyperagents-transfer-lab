# Replaying the Hyperagents transfer ablation

In the authors' target-domain experiment, a fixed meta agent proposes up to 50 changes to the task agent for grading Olympiad proofs. Each source run contributes one transfer lineage. The target loop selects its best candidate using validation data and evaluates that candidate on 100 held-out items. Its test imp@50 is the difference between the selected candidate's accuracy and the reported starting accuracy of zero. [Paper §§5.2, D.3–D.5](https://arxiv.org/pdf/2603.19461v2#page=38) · [Author results at the pinned revision](https://github.com/facebookresearch/HyperAgents/blob/1fc0eca630418512d47e6d25fda6e3fa63166354/outputs/exps_transfer_isolation/RESULTS_transfer_isolation.md)

## Recompute Table 4

From the repository root, run the following Python standard-library command. It loads the extracted run-level inputs, calculates the means and medians of five source runs for each condition, and enumerates all 3,125 ordered bootstrap resamples to form percentile intervals. The output includes training, validation and test splits.

```sh
python paper_replay/replay.py --check
```

| Transfer condition | Test mean | Test median | 95% bootstrap CI of the median |
| --- | ---: | ---: | ---: |
| Neither | 0.028 | 0.000 | 0.000–0.130 |
| Task agent | 0.170 | 0.100 | 0.000–0.560 |
| Meta agent | 0.606 | 0.620 | 0.550–0.660 |
| Both | 0.606 | 0.630 | 0.540–0.630 |

The official branch gives five imp@50 values per condition on each of three splits. The CSV records these 60 published outcomes in their original order. Since the same five source-run indices occur across conditions, the seed-level view shows how much the effect varies by source. The statistical unit is one source run. The task agent and meta agent reset at the code-file level, and shared helpers and memory can survive both partial transfers. [Author reset description](https://github.com/facebookresearch/HyperAgents/blob/1fc0eca630418512d47e6d25fda6e3fa63166354/outputs/exps_transfer_isolation/RESULTS_transfer_isolation.md#how-the-components-are-separated--reset)

The paper's Table 4 shows median intervals. The earlier GitHub report lists intervals around means, which answer a different question. The viewer exposes both statistics. With five runs, endpoint differences between conditions should be interpreted with the individual observations in view. [Table 4](https://arxiv.org/pdf/2603.19461v2#page=39) · [Machine-readable output](../docs/paper-replay/data.json)

## Cross-check against the upstream release

The optional audit reads three Git objects with fixed IDs. It extracts and compares all 60 Markdown values, checks ten held-out values against the separate plotting file for the neither/both conditions, and runs the authors' bootstrap routine on the four held-out conditions. The authors' routine uses 1,000 draws with seed 42 by default. In this dataset its four median intervals agree with exhaustive enumeration. The original routine was checked using NumPy 1.26.4 and SciPy 1.13.1.

```sh
git clone --depth 1 --branch transfer-isolation-results https://github.com/facebookresearch/HyperAgents.git upstream-hyperagents
git -C upstream-hyperagents fetch --depth 1 origin 1fc0eca630418512d47e6d25fda6e3fa63166354
python -m pip install numpy==1.26.4 scipy==1.13.1
python paper_replay/check_release.py upstream-hyperagents
```

Use `--extract` on the final command to rebuild the numerical CSV from the pinned branch. The checked-in inputs start at the authors' per-run outcomes. This replay covers the aggregation and its uncertainty; generating the 50 modifications, grading individual proofs and choosing candidates in the original archives are outside this run. The local mechanism experiment in the parent project generates its own candidate history.

The numerical extract was normalized from Zhang et al.'s HyperAgents release. The upstream project publishes its material under CC BY-NC-SA 4.0. Attribution, provenance and the source license are linked here for the extract. [Authors’ result artifact](https://github.com/facebookresearch/HyperAgents/blob/1fc0eca630418512d47e6d25fda6e3fa63166354/outputs/exps_transfer_isolation/RESULTS_transfer_isolation.md) · [License](https://github.com/facebookresearch/HyperAgents/blob/1fc0eca630418512d47e6d25fda6e3fa63166354/LICENSE.md) · [Plotting data](https://github.com/facebookresearch/HyperAgents/blob/1fc0eca630418512d47e6d25fda6e3fa63166354/analysis/plot_testevals.py#L332-L358)
