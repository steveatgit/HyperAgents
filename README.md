<div align="center">

<!-- Logo/Banner placeholder - uncomment and add your image -->
<!-- <img src="assets/banner.png" alt="HyperAgents Banner" width="800"> -->

<h1>HyperAgents</h1>

<p>Self-referential self-improving agents that can optimize for any computable task</p>

<p>
<a href="LICENSE.md"><img src="https://img.shields.io/badge/License-CC%20BY--NC--SA%204.0-lightgrey.svg?style=for-the-badge" alt="License: CC BY-NC-SA 4.0"></a>
<a href="https://arxiv.org/abs/2603.19461"><img src="https://img.shields.io/badge/arXiv-2603.19461-b31b1b.svg?style=for-the-badge&logo=arxiv" alt="arXiv"></a>
<a href="https://ai.meta.com/research/publications/hyperagents/"><img src="https://img.shields.io/badge/-Blog-%238D6748?style=for-the-badge&logo=Website&logoColor=white"></a>
<a href="https://x.com/jennyzhangzt/status/2036099935083618487"><img src="https://img.shields.io/badge/twitter-%230077B5.svg?&style=for-the-badge&logo=twitter&logoColor=white&color=00acee"></a>
</p>

---

</div>

## 目录

- [一句话理解](#一句话理解)
- [复现现状](#复现现状)
- [快速开始](#快速开始)
- [工作原理](#工作原理)
- [查看实验结果](#查看实验结果)
- [进阶：手动运行与参数](#进阶手动运行与参数)
- [常见误区](#常见误区)
- [使用原始 API 后端](#使用原始-api-后端)
- [File Structure](#file-structure) · [Safety](#safety-consideration) · [Citing](#citing)

## 一句话理解

**让大模型反复改写一个 Agent 的代码，每改一次就用程序打分，把所有版本存进归档，再从归档里挑一个版本继续改。**

- 被“进化”的是 Agent 的**代码和提示词**，不是模型权重（本次没有训练 `gpt-6.1-sol`）。
- 分数由评估程序**客观计算**（例如预测标签是否等于真实标签），不是模型自评。
- 负责“改代码”的 Meta Agent 自身的代码也可以被改——这就是“自指式（self-referential）改进”。

## 复现现状

> [!NOTE]
> 结论：**流程已跑通，但尚未证明性能提升，也不等同于论文完整实验。**

| 项目 | 情况 |
| --- | --- |
| 任务 | `paper_review`：读论文正文，输出 `accept` / `reject` |
| 模型 | 通过本机 Codex CLI 调用 `gpt-6.1-sol`（无需 API key） |
| 规模 | 1 代；训练、验证各 2 条；无测试集；无重复实验 |
| 结果 | Meta Agent 生成了 1.8 KB 的 `task_agent.py` 补丁（加入评审标准、防论文内指令注入）；改后训练/验证均 2/2 |
| 局限 | 初始分数同样是 2/2，且 4 条样本全是拒稿，因此**看不出提升** |
| 产物 | `outputs/generate_codex_evolution_20261202_v2/`（2026-12-02） |

## 快速开始

环境：macOS / Linux，Python 3.12，Docker（无需 GPU）。

### 1. 安装依赖并准备数据

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-paper-review.txt   # 或用 .lock.txt 精确复现本机环境
python -m domains.paper_review.curate_subsets  # 生成 train/val/test 各 100 条
python scripts/smoke_paper_review.py           # 离线自检（模拟模型，不花钱）
```

离线自检会检查数据划分（每类 50 条、ID 不重叠），并用假模型响应跑通 TaskAgent → harness → report。
输出在 `outputs/offline_smoke/`，其中的分数**没有意义**。

### 2. 配置模型

```bash
cp .env.example .env
```

二选一：

- **用本机 Codex 登录（本次复现采用）**：在 `.env` 中取消注释
  ```bash
  HYPERAGENTS_BACKEND=codex
  HYPERAGENTS_MODEL=gpt-6.1-sol
  ```
  并确认 `codex login status` 显示已登录。
- **用原始 API**：填写 `OPENAI_API_KEY`、`ANTHROPIC_API_KEY`，见[使用原始 API 后端](#使用原始-api-后端)。

先用 1 条数据确认模型能调通：

```bash
python -m domains.harness --domain paper_review \
  --subset _filtered_100_train --num_samples 1 --num_workers 1 \
  --run_id model_check
python -m domains.report --domain paper_review --dname outputs/model_check
```

### 3. 构建镜像并运行一代自进化

```bash
docker build -f Dockerfile.paper-review -t hyperagents .
bash scripts/run_codex_evolution.sh my_first_evolution
```

脚本会自动完成：

1. 启动宿主机模型桥接进程 `scripts/codex_bridge.py`
2. 对训练、验证集各前 2 条做初始评估（基线）
3. 运行 1 代自进化 `generate_loop.py`
4. 校验：补丁非空、节点有效、两组评估各 2 条
5. 退出时关闭桥接进程

结果在 `outputs/generate_my_first_evolution/`。成功时最后输出
`Verified one generation: ...`。

> [!IMPORTANT]
> 这个脚本**只接受一个参数（实验名）**，配置是写死的（1 代、各 2 条）。
> 在后面追加 `--max_generation 3` 之类的参数**不会生效**——需要更大规模请看[进阶](#进阶手动运行与参数)。

## 工作原理

### 两个 Agent

| 角色 | 做什么 | 源码 |
| --- | --- | --- |
| **Task Agent** | 解题：输入一篇论文，输出 `<json>{"response":"accept"}</json>` | [`task_agent.py`](task_agent.py) |
| **Meta Agent** | 改代码：读代码和历史评估结果，用 Bash / 编辑器工具修改 Agent | [`meta_agent.py`](meta_agent.py) |

其他支撑模块：

| 模块 | 作用 | 源码 |
| --- | --- | --- |
| 工具调用循环 | 解析模型输出的工具 JSON，执行后把结果回传模型 | [`agent/llm_withtools.py`](agent/llm_withtools.py)、[`agent/tools/`](agent/tools/) |
| 评估 | 跑 Task Agent、保存预测、计算准确率 | [`domains/harness.py`](domains/harness.py)、[`domains/report.py`](domains/report.py) |
| 进化调度 | 选父版本 → 改 → 评估 → 归档 | [`generate_loop.py`](generate_loop.py)、[`utils/gl_utils.py`](utils/gl_utils.py) |

### 一代是怎么跑的

```mermaid
flowchart LR
    A[归档] --> B[选父版本]
    B --> C[Docker 中还原父版本代码]
    C --> D[Meta Agent 改代码]
    D --> E[导出补丁 + 编译检查]
    E --> F[评估新版本]
    F --> G[写入归档]
    G --> A
```

1. **选父版本**：从归档中按分数和“被探索次数”抽一个版本（见下文）。
2. **还原**：在 Docker 容器里，从初始代码依次打上该版本所有祖先的补丁。
3. **改代码**：Meta Agent 读代码和训练集评估记录，发出工具调用（如编辑文件），直到结束或达到调用上限。它**看不到**验证/测试集的结果。
4. **保存补丁**：把改动导出为 `agent_output/model_patch.diff`，检查非空、可编译。
5. **评估**：用修改后的 Task Agent 跑训练集和验证集。
6. **归档**：记录父子关系、补丁、分数。**失败的版本也会保留**——这不是“只留更好的”贪心策略。

补丁只存在于输出目录里，**不会覆盖**工作区中的 `task_agent.py`。

### 怎么选父版本

默认策略 `score_child_prop`：分数越高越容易被选中，但已经有很多子代的版本会被降权，给探索留余地。

```text
m   = 分数最高的至多 3 个节点的平均分
w_i = sigmoid(10 × (s_i − m)) × exp(−(c_i / 8)^3)
P(i) = w_i / Σ w_j
```

- `s_i`：候选分数（优先用验证集，否则用训练集；多任务取平均；会经过 `get_saved_score()` 的折扣处理，所以不一定等于 `report.json` 里的原始准确率）
- `c_i`：该候选已有的子代数

其他策略：`random`、`latest`、`best`、`score_prop`。

### “自指”体现在哪

Task Agent 决定**怎么解题**；Meta Agent 决定**怎么改程序**。
如果某次修改改动了 `meta_agent.py`，并被后代继承，那么“提出修改的方法”本身也在进化。

当前情况：Meta Agent 的提示词要求主要改 `task_agent.py`、必要时可改 `meta_agent.py`，
不得改数据、评分代码或模型后端（这是提示约束，不是权限隔离；`run_meta_agent.py` 会额外还原 `domains/` 的改动）。
本次唯一一代只改了任务提示，所以**递归改进尚未被验证**。

### 本地 Codex 后端是怎么接入的

```text
容器内 Agent ──写请求──▶ outputs/codex_queue/ ◀──轮询── 宿主机 codex_bridge.py ──▶ codex exec (gpt-6.1-sol)
             ◀──读响应──                     ──写响应──▶
```

- `HYPERAGENTS_BACKEND=codex` 时，[`agent/llm.py`](agent/llm.py) 改走 [`agent/codex_backend.py`](agent/codex_backend.py)。
- 只用文件队列通信：不开网络端口，Codex 登录凭据不进容器。
- Codex CLI 只返回文本；工具调用仍由容器内的原始框架执行。
- 每次调用在临时目录、只读沙箱中运行，不加载用户 CLI 配置。
- 不传 temperature / max_tokens，**与论文的 API 调用条件不同**。
- 队列串行处理请求，所以调大并发数不会更快。

## 查看实验结果

以 `outputs/generate_<实验名>/` 为根目录：

| 文件 | 回答什么问题 |
| --- | --- |
| `gen_1/agent_output/meta_agent_chat_history.md` | Meta Agent 看了什么、做了哪些工具调用？ |
| `gen_1/agent_output/model_patch.diff` | 实际改了哪些代码？ |
| `gen_1/paper_review_eval/predictions.csv` | 改后每条训练样本预测了什么？ |
| `gen_1/paper_review_eval_val/report.json` | 验证集准确率、样本数、类别分布 |
| `gen_1/metadata.json` | 父节点是谁？各阶段是否成功？ |
| `archive.jsonl` | 每一代后归档里有哪些节点 |

`metadata.json` 中的字段提醒：

- `valid_parent=true`：可以作为后续父版本，**不代表**比父代更好。
- `run_full_eval=true`：完成了**所配置的**评估，不代表跑完了全部 100 条。

## 进阶：手动运行与参数

以下命令在项目根目录执行，且假设已完成[快速开始](#快速开始)的 1、2 步并构建了镜像。

### 第一步：生成基线（初始评估）

每个数据划分单独跑一次。下面是训练集，验证集把 3 处 `train` 换成 `val`：

```bash
.venv/bin/python -m domains.harness --domain paper_review \
  --subset _filtered_100_train --num_samples 2 --num_workers 1 \
  --run_id initial_paper_review_filtered_100_train_0

.venv/bin/python -m domains.report --domain paper_review \
  --dname outputs/initial_paper_review_filtered_100_train_0
```

> 目录名 `initial_paper_review_filtered_100_{train,val}_0` 是 `generate_loop.py` 约定读取的，不要改。

| 参数 | 含义 | 默认 |
| --- | --- | --- |
| `--domain` | 任务域（**单数**） | 必填 |
| `--subset` | 数据文件后缀，`_filtered_100_train` → `dataset_filtered_100_train.csv` | `""` |
| `--num_samples` | 取**前** N 条（不是随机） | `-1`（全部） |
| `--num_workers` | 并行线程数 | 5 |
| `--run_id` | 输出子目录名 | 时间戳 |
| `--output_dir` | 输出父目录 | `./outputs` |
| `--agent_path` | Task Agent 文件 | `./task_agent.py` |
| `--resume_from` | 复用某个预测目录中已完成的记录 | — |
| `--dname`（report） | 要打分的预测目录 | 必填 |

### 第二步：运行自进化

如果不用一键脚本，需要**先在另一个终端启动桥接进程**（仅 Codex 后端需要）：

```bash
export DOCKER_HOST="$(docker context inspect --format '{{.Endpoints.docker.Host}}')"
.venv/bin/python -u scripts/codex_bridge.py
```

然后：

```bash
export DOCKER_HOST="$(docker context inspect --format '{{.Endpoints.docker.Host}}')"
export MPLCONFIGDIR="${TMPDIR:-/tmp}/hyperagents-matplotlib"   # 仅放 Matplotlib 缓存

.venv/bin/python -u generate_loop.py \
  --domains paper_review \
  --max_generation 3 \
  --eval_samples 10 \
  --eval_workers 1 \
  --skip_staged_eval \
  --run_id my_experiment
```

常用参数：

| 参数 | 含义 | 默认 |
| --- | --- | --- |
| `--domains` | 任务域（**复数**，可多个） | 必填 |
| `--max_generation` | 跑到第几代为止（从 initial 开始，填 3 即跑第 1–3 代） | 10 |
| `--eval_samples` | 每个域、每个划分最多评估几条；多域时按顺序一一对应，如 `--domains a b --eval_samples 10 20` | `-1`（全部） |
| `--eval_workers` | 每个域的评估线程数（不是并行子代数） | 10 |
| `--skip_staged_eval` | 跳过“先用 10 条小样本预筛”的阶段，直接按 `--eval_samples` 评估 | 关闭 |
| `--run_id` | 实验名，输出到 `outputs/generate_<run_id>/` | 时间戳 |
| `--parent_selection` | `random` / `latest` / `best` / `score_prop` / `score_child_prop` | `score_child_prop` |
| `--eval_test` | 额外评估测试集（需先生成 test 基线） | 关闭 |
| `--resume_from` | 从已有实验目录继续 | — |
| `--output_dir_parent` | 实验目录的父目录 | `outputs/` |

高级参数（本次复现未使用）：

| 参数 | 用途 |
| --- | --- |
| `--optimize_option` | `only_agent`（默认）/ `both_agent_ensemble`（同时优化集成逻辑）/ `only_ensemble`（只优化集成，需 `--agent_archive_path`） |
| `--edit_select_parent` | 允许 Meta Agent 修改父版本选择逻辑 [`select_next_parent.py`](select_next_parent.py) |
| `--meta_patch_files` | 初始补丁文件 |
| `--reset_task_agent` / `--reset_meta_agent` | 迁移实验中重置对应代码 |
| `--copy_root_dir` | 从其他代码目录准备初始副本 |
| `--run_baseline` | 对照实验：`no_archive`、`no_selfimprove`、DGM 变体等 |

完整参数：`.venv/bin/python generate_loop.py --help`。

### 继续一个已完成的实验

例：已完成第 1 代，继续跑到第 3 代（新增第 2、3 代）。桥接进程需已在运行。

```bash
.venv/bin/python -u generate_loop.py \
  --domains paper_review \
  --resume_from outputs/generate_codex_evolution_20261202_v2 \
  --max_generation 3 \
  --eval_samples 2 \
  --eval_workers 1 \
  --skip_staged_eval
```

- `--max_generation` 是**目标代号**，不是“再跑几代”。
- 其他参数（域、样本数、模型等）需与原实验**手动保持一致**，程序不会自动恢复。
- 只能在“某代已完成”的边界继续；中断的实验先查 `archive.jsonl` 和 `metadata.json`。
- 不需要再传 `--run_id`。

## 常见误区

| 误区 | 实际情况 |
| --- | --- |
| 给 `run_codex_evolution.sh` 加参数就能改规模 | 脚本只认实验名，其他参数被忽略 |
| 换了实验名就会重新算基线 | 基线目录是固定的，且 harness 会**复用**已有预测。换模型/提示词/样本量/数据后，先把 `outputs/initial_paper_review_filtered_100_*` 移走再重建 |
| `--eval_samples 2` 就最多评估 2 条 | 不加 `--skip_staged_eval` 时，预筛阶段固定用 10 条，且训练分数需 >0 才进入正式评估 |
| `setup_initial.sh` 评估了 100 条 | 默认每个划分只评估 10 条；`100` 指数据文件的规模 |
| `generate_loop.py` 能用 `--model` 指定模型 | 没有这个参数。模型由 `.env` 决定；修改后要**重启桥接进程** |
| 编译通过 / `valid_parent=true` 就说明变好了 | 只说明可运行、可作为父版本 |
| 跑完后工作区的 `task_agent.py` 会被更新 | 不会，改动只存在于各代的 `model_patch.diff` |

## 使用原始 API 后端

删除 `.env` 中的 `HYPERAGENTS_BACKEND=codex`，并填写密钥：

```bash
OPENAI_API_KEY=...      # Task Agent，默认 gpt-4o（domains/paper_review/utils.py）
ANTHROPIC_API_KEY=...   # Meta Agent，默认见 agent/llm.py 的 CLAUDE_MODEL
GEMINI_API_KEY=...
```

```bash
docker build -f Dockerfile.paper-review -t hyperagents .
bash setup_initial.sh          # 生成 train/val/test 基线，各前 10 条（会产生费用）
python generate_loop.py --domains paper_review --max_generation 1 \
  --eval_samples 10 --eval_workers 1 --run_id paper_review_reproduction
```

以上模型名来自源码，未验证账户权限。扩展到论文规模前，请对照论文核对代数、样本量、重复次数和模型版本。

### 原版完整环境（全部任务域，需 GPU）

```bash
sudo dnf install -y python3.12-devel
sudo dnf install -y graphviz graphviz-devel cmake ninja-build bzip2-devel zlib-devel ncurses-devel libffi-devel

python3.12 -m venv venv_nat
source venv_nat/bin/activate
pip install -r requirements.txt
pip install -r requirements_dev.txt
docker build --network=host -t hyperagents .

bash ./setup_initial.sh
python generate_loop.py --domains <domain>
```

归档绘图优先使用 Graphviz + `pygraphviz==1.14`；缺失时自动回退到 NetworkX 布局。

## File Structure

- `agent/` 模型调用与工具（`codex_backend.py` 为本地 Codex 后端）
- `analysis/` 绘图与分析脚本
- `domains/` 各任务域的数据、评估代码
- `utils/` 公共代码
- `scripts/` 本地复现脚本：`run_codex_evolution.sh`（一键运行）、`codex_bridge.py`（宿主机桥接）、`smoke_paper_review.py`（离线自检）
- `tests/` 单元测试
- `run_meta_agent.py` 运行 Meta Agent 并导出补丁
- `meta_agent.py` Meta Agent 实现
- `task_agent.py` Task Agent 实现
- `generate_loop.py` 自进化主入口

## Logs from Experiments

The experiment logs can be downloaded here: https://drive.google.com/drive/folders/164fKQWgLM18foOzSnpv0F_I3TNpX8u8-?usp=sharing

## Safety Consideration
> [!WARNING]  
> This repository involves executing untrusted, model-generated code. We strongly advise users to be aware of the associated safety risks. While it is highly unlikely that such code will perform overtly malicious actions under our current settings and with the models we use, it may still behave destructively due to limitations in model capability or alignment. By using this repository, you acknowledge and accept these risks.

## Citing
If you find this project useful, please consider citing:
```bibtex
@misc{zhang2026hyperagents,
      title={Hyperagents}, 
      author={Jenny Zhang and Bingchen Zhao and Wannan Yang and Jakob Foerster and Jeff Clune and Minqi Jiang and Sam Devlin and Tatiana Shavrina},
      year={2026},
      eprint={2603.19461},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2603.19461}, 
}
```
