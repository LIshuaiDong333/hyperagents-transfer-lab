# Hyperagents Transfer Lab

[![复算状态](https://github.com/LIshuaiDong333/hyperagents-transfer-lab/actions/workflows/reproduce.yml/badge.svg?branch=main)](https://github.com/LIshuaiDong333/hyperagents-transfer-lab/actions/workflows/reproduce.yml) · [Linux 实测与复算](docs/linux-reproduction.md) · [软件引用](CITATION.cff)

一种智能体解题，另一种智能体为它提出修改。换到新任务后，带走解题器、带走改进器，还是两者都带，哪一种更有用？

**[打开交互实验](https://lishuaidong333.github.io/hyperagents-transfer-lab/)**　·　[复算原论文表 4](https://lishuaidong333.github.io/hyperagents-transfer-lab/paper-replay/)　·　[实验协议与数据](docs/method.md)

[![四种迁移条件和等预算对照的交互展厅](docs/preview.png)](https://lishuaidong333.github.io/hyperagents-transfer-lab/)

## 原创扩展 · 选择哪一代去迁移？

在同一棵源归档树中，分别选择初始根、源验证分最高的个体，以及按折扣 0.2、0.6、1.0 计算后代增长的个体。三个增长策略使用相同的“至少三个后代”条件；最高验证分允许选叶节点。每个选择都重做解题器、改进器的四组目标域迁移，各组有 16 次提案。所有目标域候选先用验证集选定，再一次性打开测试集；同一种子选到同一节点时复用其确定性运行。[比较五种选源策略](https://lishuaidong333.github.io/hyperagents-transfer-lab/#source-selection)

两组件均迁移时，原折扣 0.6 在五个种子的 480 次检索中最终答对 431 次，最高源验证分策略答对 471 次，初始根答对 427 次。选择不同源节点也可能改变迁入时的正确数，页面并列给出起点和终点。这里是共享文本操作的近域实验，结果不能直接外推到作者的奥数评分任务。运行 `python -m hyperlab.source_selection --check` 可重新生成并核对完整结果。[选中的节点与测试计数](docs/data/source-selection.json)

## 先看作者的奥数评分实验

Hyperagents（NeurIPS 2026）的附录 D.5 有一个可以独立核对的对照。作者从五次源运行中选出智能体，拆分解题器和改进器，分别转入奥数证明评分任务。在目标域，每组有 50 次机会修改解题器，改进器始终固定为该组迁入时的版本。候选按验证集选择，最后在 100 道留出题上评分。[论文第 5.2 节与附录 D.5](https://arxiv.org/pdf/2603.19461v2#page=39) · [作者代码](https://github.com/facebookresearch/HyperAgents)

我们从作者发布的训练、验证与测试共 60 个运行级数值出发，枚举五个运行的全部 3,125 种有放回重采样，重现了表 4 的四个测试中位数及其区间。下表中的数值是 0–1 尺度的准确率增量。这个复算以已发布的运行结果为输入，没有重新调用模型评分。[输入数据与核验步骤](paper_replay/README.md)

| 迁移到目标域的组件 | 测试 imp@50 中位数 | 中位数的 95% 区间 |
| --- | ---: | ---: |
| 均不迁移 | 0.000 | 0.000–0.130 |
| 仅解题器 | 0.100 | 0.000–0.560 |
| 仅改进器 | 0.620 | 0.550–0.660 |
| 两者均迁移 | 0.630 | 0.540–0.630 |

## 再跑一次能逐步检查的迁移

本机实验从清洗馆藏编号开始。解题器是一组可执行的字符串规则，改进器决定优先尝试哪些改动、每次尝试几项，并能在源域改写自己的提案策略。每个种子产生 32 个源域候选，再按后代的折扣增长分数选择迁移节点。我们在这五棵归档树上运行了作者的节点选择函数，全部 51 个合格节点的分数与五次最终选择均与本地实现相符。

迁移后的任务是从六条相近的书目中检索目标。四组共享随机种子、数据和每组 16 次的提案预算，每个种子有 96 条留出查询。展厅可以点开每一个候选，看到它从哪个父节点继承了哪条规则，再检查某次查询的四个实际预测。[逐种子归档与配对数据](docs/data/report.json)

| 固定的解题器起点 | 改用迁入改进器的平均影响 | 五个配对差值的中位数 |
| --- | ---: | ---: |
| 初始解题器 | +0.625 个百分点 | 0.00 个百分点 |
| 随源域迁移的解题器 | −1.250 个百分点 | 0.00 个百分点 |

一个具体的退步来自种子 17。查询 `ÍNDÉX SÁÍL 204` 指向 `index Sail 204`，仅迁移改进器这组最终选中了 `The Sail 204`，其余三组都找对了。同一个改进器在别的种子上也有收益。这个小型近域检索实验没有观察到稳定的迁移优势，任务、候选空间和预算都与论文的奥数评分实验不同。[检查候选谱系](https://lishuaidong333.github.io/hyperagents-transfer-lab/#archive)

## 在本机重跑

从仓库根目录运行，主实验、表格复算和单元测试均使用 Python 标准库。实验使用 Python 3.12 验证。

```sh
python -m hyperlab --check
python -m hyperlab.source_selection --check
python paper_replay/replay.py --check
python -m unittest discover -s tests -v
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

三个 `--check` 命令都重新计算数据，再与仓库中的 JSON 逐字节比较。最后一条命令会在 `http://127.0.0.1:8000/` 启动本地展厅。要尝试新种子，可以运行 `python -m hyperlab --seeds 101 103 --output replays/fresh.json`。

## 核验上游实现

下面两条命令各下载一个固定版本的上游 Python 源文件，核对 SHA-256 后单独运行其中的纯函数。第一条需要 Git，将同一份四文件补丁应用到四个临时工作目录，检查作者重置组件时哪些改动随之迁移。第二条将作者的谱系增长选择器用于本机实际生成的五棵源归档树。已有上游源文件时可通过 `--upstream-file` 离线检查。

```sh
python component_probe/check.py --check
python component_probe/growth.py
```

文件实测显示，作者的单组件重置会过滤指定的智能体代码，改进日志与辅助解析器仍可随补丁迁移。本机有限规则实验对解题规则与提案策略做严格的组件拆分。两套设置的区别可在交互页中逐文件查看。[文件实验](https://lishuaidong333.github.io/hyperagents-transfer-lab/paper-replay/) · [上游实验说明](https://github.com/facebookresearch/HyperAgents/blob/1fc0eca630418512d47e6d25fda6e3fa63166354/outputs/exps_transfer_isolation/RESULTS_transfer_isolation.md)
