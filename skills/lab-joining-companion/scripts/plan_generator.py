#!/usr/bin/env python3
"""进组陪跑 · 14 天行动计划生成器

读入一份 JSON 个人档案（专业/年级/导师方向/每周可用时间/已有技能），
输出结构化的 14 天行动计划 Markdown 与检查清单。

只用 Python 3 标准库，无第三方依赖，不联网，不收集隐私。

用法：
    python3 plan_generator.py assets/sample_profile.json
    python3 plan_generator.py assets/sample_profile.json -o plan.md
    python3 plan_generator.py --help
"""

import argparse
import json
import sys
from pathlib import Path

REQUIRED_FIELDS = ["major", "grade", "mentor_direction", "weekly_hours", "skills"]

# 方向太宽泛时触发收窄追问的关键词（单独出现且无子方向时判定为过宽）
BROAD_DIRECTIONS = {"材料", "化学", "生物", "物理", "医学", "计算机", "科研", "工科"}


class ProfileError(ValueError):
    """档案不合法时抛出，message 直接给用户看（大白话）。"""


def load_profile(path: str) -> dict:
    p = Path(path)
    if not p.exists():
        raise ProfileError(f"找不到档案文件：{path}。检查一下路径，或者先复制 assets/sample_profile.json 改成你的。")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ProfileError(f"档案不是合法的 JSON（第 {e.lineno} 行附近出错）。常见原因：少了逗号、用了中文引号。")
    if not isinstance(data, dict):
        raise ProfileError("档案最外层应该是一个 JSON 对象（用 { } 包起来），请对照 assets/sample_profile.json。")
    return data


def validate(profile: dict) -> list:
    """返回警告列表；硬错误抛 ProfileError。"""
    warnings = []
    missing = [f for f in REQUIRED_FIELDS if f not in profile or profile[f] in ("", None)]
    if missing:
        raise ProfileError(
            "档案缺少必填字段：" + "、".join(missing) +
            "。必填：major（专业）、grade（年级）、mentor_direction（导师方向）、"
            "weekly_hours（每周可用小时数）、skills（已有技能列表，可以是空列表 []）。"
        )
    hours = profile["weekly_hours"]
    if not isinstance(hours, (int, float)) or isinstance(hours, bool):
        raise ProfileError("weekly_hours 必须是数字，比如 6 表示每周能投入 6 小时。")
    if hours <= 0:
        raise ProfileError("weekly_hours 必须大于 0。哪怕每周只有 2 小时也能做计划，但不能是 0。")
    if hours > 40:
        warnings.append(f"每周 {hours} 小时超过了全职强度，计划按 40 小时封顶排。注意休息，科研是长跑。")
    if not isinstance(profile["skills"], list):
        raise ProfileError("skills 必须是列表，比如 [\"Python 基础\", \"Excel\"]；什么都不会就写 []。")
    subs = profile.get("sub_directions", [])
    if subs and not isinstance(subs, list):
        raise ProfileError("sub_directions 必须是列表，比如 [\"传感膜\", \"智能膜\"]。")
    direction = str(profile["mentor_direction"]).strip()
    if direction in BROAD_DIRECTIONS and not subs:
        warnings.append(
            f"导师方向「{direction}」太宽泛，没法直接排计划。先收窄：去导师主页看近三年论文标题，"
            "把出现最多的 2-3 个关键词填进 sub_directions，再重新运行。"
        )
    if not subs:
        warnings.append("还没填 sub_directions（子方向）。计划里先用导师方向占位，填上后计划会具体很多。")
    return warnings


def session_minutes(weekly_hours: float) -> tuple:
    """把每周小时数拆成 (每周次数, 每次分钟数)，单次控制在 45-120 分钟。"""
    total_min = min(weekly_hours, 40) * 60
    for sessions in (3, 4, 5, 6):
        per = total_min / sessions
        if 45 <= per <= 120:
            return sessions, int(round(per / 5) * 5)
    if total_min < 135:
        return 2, max(30, int(total_min / 2))
    return 6, 120


def pick_demo(profile: dict) -> dict:
    """按已有技能和方向关键词推荐一个 2 周内能动手的小 demo。"""
    skills_text = " ".join(str(s) for s in profile["skills"]).lower()
    direction_text = str(profile["mentor_direction"]) + " " + " ".join(profile.get("sub_directions", []))
    if "python" in skills_text or "编程" in skills_text or "代码" in skills_text:
        return {
            "title": "文献数据小表：从 5 篇论文里提取性能数据做成表",
            "why": "你会一点 Python，这是最快能拿出实物的路子：不用进实验室，不用等设备，做完就是一张能给导师看的表。",
            "steps": [
                "用玻尔文献检索找导师方向近 3 年的 5 篇论文（记下 DOI，禁止编造）",
                "每篇提取 3-5 个关键性能数字（如响应时间、灵敏度、分离效率），标注出处页码/表格号",
                "用 Python（csv 模块即可）把数据整理成一张表，画一张简单对比图",
                "写 200 字小结：哪篇最好、好在哪、你还有什么不懂",
            ],
            "acceptance": [
                "表格里每个数字都能指回原文出处（DOI + 页码/表号）",
                "有一张对比图，坐标轴有单位",
                "小结里至少有 1 个你自己的问题（不是复述摘要）",
            ],
        }
    if "excel" in skills_text or "origin" in skills_text:
        return {
            "title": "文献性能对比表（Excel 版）",
            "why": "先用你顺手的工具把数据整理能力练出来，编程可以后面补。",
            "steps": [
                "找导师方向近 3 年 5 篇论文，提取关键性能数据并标出处",
                "用 Excel 做对比表 + 一张柱状图",
                "写 200 字小结和 1 个自己的问题",
            ],
            "acceptance": ["每个数字有出处", "图表有单位", "小结含 1 个自己的问题"],
        }
    return {
        "title": "术语与方法卡片集：把方向里最常见的 20 个词讲成人话",
        "why": "零基础先补地图再赶路。卡片做完，你读论文和听组会的速度会明显变快。",
        "steps": [
            "从 3 篇入门文献里圈出反复出现的术语，凑满 20 个",
            "每个术语写三行：大白话解释 / 一个生活类比 / 在论文里出现的位置",
            "挑 5 个最不懂的，组会上向师兄师姐请教并补全卡片",
        ],
        "acceptance": ["20 张卡片齐全", "每张有出处位置", "至少 5 张经过真人校正"],
    }


# 14 天骨架：(阶段, 任务, 产出)
PLAN_SKELETON = [
    ("第 1-2 天 · 摸地图", "看导师主页和近三年论文标题，圈出高频关键词；用本 Skill 生成方向地图", "方向地图一页纸"),
    ("第 3-4 天 · 读综述", "读第 1 篇入门文献（综述类），只回答预设的 3 个问题，术语随时查大白话表", "综述阅读笔记"),
    ("第 5-6 天 · 读方法", "读第 2 篇（经典方法类），重点看实验/计算流程图，画一遍流程", "方法流程图"),
    ("第 7 天 · 中途校准", "把前 6 天的问题清单整理出来，判断要不要给导师发探路版消息", "问题清单 v1"),
    ("第 8-9 天 · 读前沿", "读第 3 篇（近两年应用类），对比它和综述里说的空白对不对得上", "三篇文献对照表"),
    ("第 10-12 天 · 做 demo", "按 demo 选题动手，每天留运行记录（做了什么、卡在哪、怎么解决）", "demo 初版 + 运行记录"),
    ("第 13 天 · 备组会", "用组会问题清单自问自答一遍，准备 1 分钟自我介绍和 2 个能问出口的问题", "组会备忘"),
    ("第 14 天 · 复盘汇报", "整理两周产出，发汇报版消息给导师（或当面约时间），定下一个两周目标", "复盘一页纸"),
]


def render(profile: dict, warnings: list) -> str:
    sessions, minutes = session_minutes(float(profile["weekly_hours"]))
    demo = pick_demo(profile)
    subs = profile.get("sub_directions") or []
    lines = []
    lines.append("# 进组陪跑 · 14 天行动计划")
    lines.append("")
    lines.append(f"- 档案：{profile['major']} {profile['grade']}，导师方向「{profile['mentor_direction']}」"
                 + (f"（子方向：{'、'.join(subs)}）" if subs else ""))
    lines.append(f"- 每周投入：{profile['weekly_hours']} 小时 → 建议每周 {sessions} 次、每次约 {minutes} 分钟")
    skills = profile["skills"]
    lines.append(f"- 已有技能：{'、'.join(skills) if skills else '暂无（没关系，计划按零基础排）'}")
    if warnings:
        lines.append("")
        lines.append("> ⚠️ 先处理这些问题，计划才靠谱：")
        for w in warnings:
            lines.append(f"> - {w}")
    lines.append("")
    lines.append("## 14 天计划")
    lines.append("")
    lines.append("| 阶段 | 做什么 | 产出 |")
    lines.append("|---|---|---|")
    for stage, task, output in PLAN_SKELETON:
        lines.append(f"| {stage} | {task} | {output} |")
    lines.append("")
    lines.append("## 小 demo 选题（2 周内能动手）")
    lines.append("")
    lines.append(f"**{demo['title']}**")
    lines.append("")
    lines.append(f"为什么适合你：{demo['why']}")
    lines.append("")
    lines.append("步骤：")
    for i, s in enumerate(demo["steps"], 1):
        lines.append(f"{i}. {s}")
    lines.append("")
    lines.append("验收标准（全打勾才算做完）：")
    for a in demo["acceptance"]:
        lines.append(f"- [ ] {a}")
    lines.append("")
    lines.append("## 检查清单")
    lines.append("")
    checks = [
        "方向地图一页纸完成，能用自己的话说出 2-3 个子方向",
        "3 篇入门文献读完，每篇预设问题都有答案（答不上来也标注「待核实」）",
        "术语大白话表至少 15 个词",
        "demo 达到验收标准，留有运行记录",
        "给导师的消息草稿备好（探路版/汇报版二选一发出）",
        "第一次组会问题清单备好，至少能问出 2 个问题",
        "复盘一页纸：做了什么、卡在哪、下一步想做什么",
    ]
    for c in checks:
        lines.append(f"- [ ] {c}")
    lines.append("")
    lines.append("## 提醒")
    lines.append("")
    lines.append("- 文献推荐必须溯源：每篇都要有 DOI 或可查的出处，查不到就标注「待核实」，不要编造标题和作者。")
    lines.append("- 导师和课题组未公开的信息（未发表数据、内部课题）不要写进公开投稿或发到网上，先脱敏。")
    lines.append("- 计划是陪跑不是军令：某天没做完就顺延，不要因为完美主义整盘放弃。")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="进组陪跑 14 天计划生成器：读 JSON 档案，输出 Markdown 计划与检查清单。",
        epilog="示例：python3 plan_generator.py assets/sample_profile.json -o plan.md",
    )
    parser.add_argument("profile", help="JSON 档案路径，格式见 assets/sample_profile.json")
    parser.add_argument("-o", "--output", help="输出 Markdown 文件路径（不填则打印到终端）")
    args = parser.parse_args(argv)
    try:
        profile = load_profile(args.profile)
        warnings = validate(profile)
    except ProfileError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 2
    text = render(profile, warnings)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"✅ 计划已写入 {args.output}（{len(text)} 字符）")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
