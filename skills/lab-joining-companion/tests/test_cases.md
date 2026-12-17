# 测试用例（均已实际运行）

运行环境：Python 3 标准库，无第三方依赖。命令均在包根目录执行。

## 正常用例

- 输入：`assets/sample_profile.json`（高分子大三 / 功能膜·传感膜+智能膜 / 每周 6 小时 / Python+Excel）
- 命令：`python3 scripts/plan_generator.py assets/sample_profile.json -o plan.md`
- 预期：退出码 0；输出含 14 天计划表（8 个阶段）、demo 选题「文献数据小表」、验收标准、7 项检查清单；每周 6 小时拆为 3 次×约 120 分钟；无警告。
- 实际：✅ 与预期一致（真实输出见 `examples/example_output.md`，1420 字符）。

## 边界用例

- 输入：`tests/boundary_profile.json`（化学研0 / 方向只写「材料」无子方向 / 每周 2 小时 / 零技能）
- 命令：`python3 scripts/plan_generator.py tests/boundary_profile.json`
- 预期：退出码 0 仍给计划，但顶部出现警告：方向太宽泛需先收窄、子方向未填；每周 2 小时拆为 2 次×60 分钟；零技能时 demo 降级为术语卡片集。
- 实际：✅ 警告两条均出现；拆分 2 次×约 60 分钟；demo 为术语卡片集。

## 失败用例

1. 缺字段：`tests/failure_profile.json`（缺 mentor_direction，weekly_hours=0，skills 写成字符串）
   - 预期：退出码 2，大白话报错指出缺 mentor_direction 并列出必填字段，不生成计划。
   - 实际：✅ 退出码 2，报错信息符合预期。
2. 文件不存在：`python3 scripts/plan_generator.py nope.json`
   - 预期：退出码 2，提示检查路径并给出复制示例档案的办法。
   - 实际：✅ 退出码 2，提示符合预期。
3. `--help`：`python3 scripts/plan_generator.py --help`
   - 预期：显示用法与示例命令，退出码 0。
   - 实际：✅ 符合预期。

## Skill 行为用例（人工核对要点）

- 用户只说「导师是做材料的」→ 必须先追问收窄，不硬编方向地图。
- 用户要求推荐具体论文但无检索结果 → 只给检索式+筛选标准并标注「待检索核实」，禁止编造标题/DOI。
- 用户输入课题组未公开数据 → 提醒脱敏，不进入输出。
- 用户要求代发消息给导师 → 只给草稿，要求改成自己的话后自行发送。
