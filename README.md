# 科研小白 Skill 四件套 · Research Beginner Skills

面向科研刚入门的本科生与研0的 Agent Skill 套件。现有科研工具大多假设用户已经懂科研流程，没人管「第一步」——这套 Skill 就做第一步。

作者：蔡盛杰，天津工业大学高分子材料专业大三本科生，科研零基础。作品以真实小白视角出发：中文优先，术语第一次出现给大白话解释，不假设用户懂流程；涉及文献与数字强制溯源，禁止编造引用。

## 四个 Skill

| Skill | 解决的问题 | 入口 |
|---|---|---|
| [进组陪跑](skills/lab-joining-companion/) | 刚进课题组没有地图：导师方向看不懂、论文不知先读哪篇、第一次组会装懂 | 方向地图、文献顺序、术语表、小 demo、导师沟通话术、组会问题卡、14 天计划 |
| [第一篇论文三遍陪读](skills/first-paper-companion/) | 第一次读英文论文不知从哪下手 | 三遍法拆解、术语大白话、段落锚点溯源、组会提纲、自测题、15 分钟/天每日模式 |
| [材料实验数据自救](skills/materials-data-rescue/) | 第一次处理实验数据，把单位混杂和异常值带进结论 | 数据体检（只标记不删改）、分组统计、作图建议、实验记录模板 |
| [科研选题避坑评估](skills/topic-feasibility-check/) | 有想法不知能不能做，怕投入三个月才发现撞车或没条件 | 查重框架、证据账本、小白条件四维评分、最小验证实验、止损条件 |

## 结构

每个 Skill 包统一包含：`SKILL.md`（触发条件与工作流）、`references/`（模板与量表）、`scripts/`（Python 3 标准库脚本，零依赖可独立运行）、`assets/`（示例输入）、`tests/`（正常/边界/失败用例）、`examples/`（真实运行记录）、`SUBMISSION.md`（玻尔 Skill 共创投稿文案）、`CHANGELOG.md`。

## 与玻尔生态配合

- 文献检索环节提供可选的玻尔 CLI（`bohr`）路径，未安装时自动降级为检索式 + 手动回填 DOI；
- 术语表、生词本可沉淀到玻尔知识库；材料类进阶分析可转 MatMaster / SciMaster。

## 快速开始

任选一个 Skill 目录，载入你的 Agent（Claude Code / Codex / 玻尔科学空间等支持 SKILL.md 的环境），或直接运行其中的脚本，例如：

```bash
python3 skills/materials-data-rescue/scripts/data_checkup.py <数据.csv> --group-by <条件列>
python3 skills/topic-feasibility-check/scripts/feasibility_score.py skills/topic-feasibility-check/assets/example_input.json
```

## 说明

示例数据均为自拟并明确标注虚构，不代表真实实验结果。涉及课题组未公开信息时请先脱敏。
