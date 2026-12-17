#!/usr/bin/env python3
"""科研选题可行性四维评分计算器（topic-feasibility-check）。

读入 JSON 评分与条件，输出加权总分、雷达数据表（Markdown 表格 + 文本条形图）、
红黄绿结论与改进建议。仅使用 Python 3 标准库。

用法：
    python3 feasibility_score.py <输入.json> [--out 输出.md]

输入格式见 assets/example_input.json 与 assets/blank_input_template.json。
评分锚点见 references/feasibility-rubric.md。
"""

import argparse
import json
import sys

DIMENSIONS = {
    "data": {"label": "数据可得性", "weight": 0.30},
    "equipment": {"label": "设备条件", "weight": 0.25},
    "time": {"label": "时间成本", "weight": 0.25},
    "skill": {"label": "技能匹配", "weight": 0.20},
}

SUGGESTIONS = {
    "data": {
        1: "数据是硬伤：先找到任何可用的数据来源（公开数据集、文献提取、导师已有数据），找不到就换题，不要先写代码/做实验再等数据。",
        2: "数据来源不确定：把「拿到数据」设为最小验证实验的第一步，并准备一个公开数据备选方案，拿不到就切换。",
        3: "数据需要自己挖：先小规模试挖 10 篇文献/一小批样本，计时估算总量成本，再决定是否扩大。",
    },
    "equipment": {
        1: "关键设备接触不到：考虑换成计算/数据分析路线，或缩小到现有设备能测的指标；两条都不行就换题。",
        2: "设备成本/周期不可控：提前确认送测价格与排队时间，把等待期排进计划，或找替代表征方法。",
        3: "设备受限：提前预约、批量攒样品集中测，并把设备等待时间写进时间计划。",
    },
    "time": {
        1: "时间上不可能完成：大幅缩小题目范围（一个体系、一个变量），或换一个周期匹配的题目。",
        2: "周期与可用时间不匹配：砍掉一半工作量，先做能独立展示的最小版本，其余列为后续扩展。",
        3: "周期偏长且前期无产出：把最小验证实验提前到前两周，先拿到一个可见结果再继续投入。",
    },
    "skill": {
        1: "核心技能空白：先评估学习路径是否存在（教程、课程、能请教的人）；没有路径就换题，有路径就把学习期计入时间维度重打分。",
        2: "要新学多项技能：一次只补一项，其余用现成工具/基线方法绕开；或找队友分工。",
        3: "要新学一项核心技能：边学边做最小验证实验，用真实任务驱动学习，不要先把教程刷完再动手。",
    },
}


def load_input(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise ValueError(f"找不到输入文件：{path}")
    except json.JSONDecodeError as e:
        raise ValueError(f"输入不是合法 JSON（{e}）。请对照 assets/blank_input_template.json 检查格式。")


def validate(data):
    if not isinstance(data, dict):
        raise ValueError("输入顶层必须是 JSON 对象。")
    topic = data.get("topic")
    if not topic or not isinstance(topic, str) or not topic.strip():
        raise ValueError("缺少 topic（一句话选题想法），或为空。先把想法收窄成一句话再评估。")
    scores = data.get("scores")
    if not isinstance(scores, dict):
        raise ValueError("缺少 scores 对象，需包含 data/equipment/time/skill 四个维度评分。")
    for key, meta in DIMENSIONS.items():
        if key not in scores:
            raise ValueError(f"scores 缺少维度 {key}（{meta['label']}）。四个维度都要打分，不确定时按保守值打并在 notes 里标注。")
        v = scores[key]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or int(v) != v:
            raise ValueError(f"维度 {key}（{meta['label']}）的分数必须是 1–5 的整数，收到：{v!r}")
        if not 1 <= v <= 5:
            raise ValueError(f"维度 {key}（{meta['label']}）的分数必须在 1–5 之间，收到：{v}")
    weights = data.get("weights")
    if weights is not None:
        if not isinstance(weights, dict) or set(weights) != set(DIMENSIONS):
            raise ValueError("weights 如提供，必须恰好包含 data/equipment/time/skill 四个键。")
        total = sum(weights.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"weights 之和必须为 1.0，当前为 {total}。")
        for k, w in weights.items():
            if not isinstance(w, (int, float)) or w < 0:
                raise ValueError(f"weights.{k} 必须是非负数，收到：{w!r}")
    return data


def evaluate(data):
    scores = {k: int(data["scores"][k]) for k in DIMENSIONS}
    weights = data.get("weights") or {k: m["weight"] for k, m in DIMENSIONS.items()}
    weighted = {k: scores[k] * weights[k] for k in DIMENSIONS}
    total = sum(weighted.values())
    min_score = min(scores.values())
    if min_score == 1 or total < 3.0:
        level, verdict = "🔴 红", "换题（或先解决硬伤再评估）"
    elif total >= 4.0 and min_score > 2:
        level, verdict = "🟢 绿", "做"
    else:
        level, verdict = "🟡 黄", "改小了做"
    return scores, weights, weighted, total, level, verdict


def bar(score):
    return "█" * score + "░" * (5 - score)


def render(data, scores, weights, weighted, total, level, verdict):
    notes = data.get("notes") or {}
    conditions = data.get("conditions") or {}
    lines = []
    lines.append(f"# 可行性评分：{data['topic'].strip()}")
    lines.append("")
    if conditions:
        lines.append("## 已有条件")
        labels = {"hours_per_week": "每周可投入（小时）", "equipment": "设备",
                  "data": "数据", "skills": "技能"}
        ordered = [k for k in labels if k in conditions] + \
                  [k for k in conditions if k not in labels]
        for k in ordered:
            lines.append(f"- {labels.get(k, k)}：{conditions[k]}")
        lines.append("")
    lines.append("## 四维评分（雷达数据表）")
    lines.append("")
    lines.append("| 维度 | 分数（1–5） | 权重 | 加权分 | 评分依据 |")
    lines.append("|---|---|---|---|---|")
    for k, meta in DIMENSIONS.items():
        lines.append(f"| {meta['label']} | {scores[k]} | {weights[k]:.0%} | "
                     f"{weighted[k]:.2f} | {notes.get(k, '（未填写依据，建议补上）')} |")
    lines.append("")
    lines.append("```text")
    for k, meta in DIMENSIONS.items():
        lines.append(f"{meta['label']}  {bar(scores[k])}  {scores[k]}/5")
    lines.append("```")
    lines.append("")
    lines.append(f"**加权总分：{total:.2f} / 5.00**")
    lines.append("")
    lines.append(f"## 结论：{level} —— {verdict}")
    lines.append("")
    hard = [DIMENSIONS[k]["label"] for k in DIMENSIONS if scores[k] == 1]
    weak = [DIMENSIONS[k]["label"] for k in DIMENSIONS if scores[k] == 2]
    if hard:
        lines.append(f"- 硬伤维度（1 分）：{'、'.join(hard)}。硬伤不解决，总分再高也不能硬上。")
    if weak:
        lines.append(f"- 短板维度（2 分）：{'、'.join(weak)}。结论上限为「改小了做」，先补短板或缩小范围。")
    if verdict == "做":
        lines.append("- 条件匹配度高：直接进入最小验证实验，2 周内验证核心假设，并提前写好止损条件。")
    elif verdict.startswith("改小"):
        lines.append("- 把题目缩小到一个体系/一个变量/一个数据集，先跑通最小版本；改小后的题目要写成一句话。")
    else:
        lines.append("- 先解决硬伤或换题；换题时用同一把尺子评估备选题目，不要凭感觉选。")
    lines.append("")
    lines.append("## 改进建议（针对 ≤3 分的维度）")
    lines.append("")
    any_suggestion = False
    for k, meta in DIMENSIONS.items():
        s = scores[k]
        if s <= 3 and s in SUGGESTIONS[k]:
            any_suggestion = True
            lines.append(f"- **{meta['label']}（{s} 分）**：{SUGGESTIONS[k][s]}")
    if not any_suggestion:
        lines.append("- 四个维度均在 4 分以上，无短板建议；把精力放在最小验证实验和止损条件上。")
    lines.append("")
    lines.append("> 提醒：评分反映「以你现在的条件做起来的难易程度」，是决策辅助，不是成功保证，"
                 "也不评价课题的学术价值。查重结论必须基于实际检索，禁止凭空断言「没人做过」。")
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="科研选题可行性四维评分计算器：读入 JSON 评分与条件，输出加权总分、雷达数据表、红黄绿结论与改进建议（Markdown）。",
        epilog="示例：python3 feasibility_score.py ../assets/example_input.json")
    parser.add_argument("input", help="输入 JSON 文件路径（格式见 assets/example_input.json）")
    parser.add_argument("--out", help="可选：同时把报告写入该 Markdown 文件")
    args = parser.parse_args(argv)
    try:
        data = validate(load_input(args.input))
    except ValueError as e:
        print(f"输入错误：{e}", file=sys.stderr)
        return 2
    report = render(data, *evaluate(data))
    print(report)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"（报告已写入 {args.out}）", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
