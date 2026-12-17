# 更新日志

## v1.1（2026-12-17）

借鉴同类开源科研 Skill 的机制思路（只借机制，未复制任何竞品文本），做三处升级：

- **可选玻尔 CLI 检索路径**：新增 `references/bohrium-retrieval-path.md`——安装（`npm install -g @dptech-corp/bohr-cli`）、登录（`bohr auth login`）、用 `bohr paper search` 检索导师论文与入门文献的流程，含费用/额度与 AccessKey 安全提醒；未安装、未登录或不想消耗额度时自动降级为检索式 + 手动回填 DOI。SKILL.md 工作流第 2、4 步与失败边界表同步加入该路径与降级规则，并要求明说当前走哪条路径、不假装检索过。
- **组会问题卡交付物**：新增 `references/group-meeting-question-card.md` 一页纸模板（我读了什么 / 我的理解 / 3 个问题 / 想请导师确认的下一步）；SKILL.md 输出由六件套扩为「六件套 + 问题卡」，问题卡在 14 天计划第 13 天产出；`examples/full_walkthrough.md` 补一份填好的问题卡示例与检索路径说明。
- **差异化说明**：README.md 与 SUBMISSION.md 新增「与同类作品的区别」——只做入组前两周、含导师沟通话术与问题卡、面向零基础本科生，区别于全流程科研方法套件。

脚本 `scripts/plan_generator.py` 未改动；正常/边界/失败用例已重跑验证（见 tests/test_cases.md）。

## v1.0（2026-12-17）

首版：方向地图、3 篇入门文献顺序、术语大白话表、2 周小 demo、导师沟通话术、组会问题清单与 14 天计划六件套；计划生成脚本（Python 标准库）与正常/边界/失败测试用例；化名场景完整走查。
