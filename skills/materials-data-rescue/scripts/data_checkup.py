#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""材料/高分子实验数据体检脚本（仅 Python 标准库）。

读入一份 CSV（仪器导出或手记），输出：
  1. Markdown 数据体检报告（缺失/重复/非数值/单位混杂嫌疑/IQR 异常值 + 描述统计 + 作图建议）
  2. 整理后 CSV（数值列转为纯数字、每行附「数据标记」列；不删除、不改写任何原始数值）

铁律：只标记，不删改。异常值、单位混杂都只是「嫌疑」，是否修正由实验者本人核对原始记录后决定。

用法示例：
  python3 data_checkup.py assets/example_membrane_data.csv \
      --context "功能膜纯水通量与截留率，不同制膜温度" \
      --group-by "制膜温度_℃" \
      --out examples/checkup_report.md --cleaned examples/cleaned_data.csv

--group-by <列名>（可选）：按条件列（如制膜温度、配方、批次）分组，
在报告中增加每个数值列的分组描述统计（每组 n/均值/标准差/中位数/最小/最大值）。
不加此选项时行为与旧版完全一致（只有全表统计）。
"""

import argparse
import csv
import io
import math
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

# 形如 "2.4 MPa"、"1200kPa"、"98 %" 的「数字+单位后缀」
NUMBER_WITH_UNIT = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*([^\d\s].*)?$"
)
ID_HINTS = ("编号", "id", "样品", "sample", "序号", "名称", "name", "备注", "note", "remark")
GROUP_HINTS = ("组", "group", "条件", "类别", "类型", "配方", "批次")
X_HINTS = ("温度", "时间", "浓度", "含量", "压力", "ph", "转速", "厚度", "配比", "用量")


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("文件编码无法识别（试过 UTF-8 与 GB18030）。请在 Excel 里另存为 CSV UTF-8 后重试。")


def parse_number(cell: str):
    """返回 (数值或 None, 单位后缀或 '')。空字符串返回 (None, '') 并由调用方区分缺失。"""
    text = cell.strip().replace(",", "") if re.fullmatch(r"[+-]?[\d,]+(?:\.\d+)?", cell.strip()) else cell.strip()
    m = NUMBER_WITH_UNIT.match(text)
    if not m:
        return None, ""
    try:
        value = float(m.group(1))
    except ValueError:
        return None, ""
    unit = (m.group(2) or "").strip()
    # 后缀若是纯标点/括号残留，不算单位
    if unit and not re.search(r"[A-Za-zµμΩ℃°%·/]", unit):
        return None, ""
    return value, unit


def quantile(sorted_vals, q):
    """线性插值分位数（与 numpy 默认 linear 方法一致）。"""
    if not sorted_vals:
        return float("nan")
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = (len(sorted_vals) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return sorted_vals[int(pos)]
    return sorted_vals[lo] * (hi - pos) + sorted_vals[hi] * (pos - lo)


def fmt(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    if abs(x) >= 10000 or (0 < abs(x) < 0.001):
        return f"{x:.4g}"
    return f"{x:.4g}"


def load_csv(path: Path):
    text = read_text(path)
    if not text.strip():
        raise ValueError("文件是空的。先确认导出的 CSV 里真的有数据。")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise ValueError("只读到一行内容。需要「表头行 + 至少一行数据」，请检查导出是否完整。")

    header = [h.strip() for h in rows[0]]
    # 无表头检测：第一行几乎全是数字 → 大概率没有表头
    numeric_first = sum(1 for c in header if parse_number(c)[0] is not None)
    if header and numeric_first / len(header) >= 0.6:
        raise ValueError(
            "第一行看起来全是数字，像是没有表头。请给每列加上表头（列名里最好带单位，如「拉伸强度_MPa」），"
            "或在 Excel 里补一行表头后重新导出。本脚本不会猜列名——猜错了比报错更危险。"
        )
    issues = []
    if any(not h for h in header):
        issues.append(("表头有空列名", "常见于 Excel 合并单元格导出。请把合并区域拆开、每列补上列名后重新导出；"
                                      "空列名已临时记为「未命名列N」，但请勿直接拿去作图。"))
        header = [h or f"未命名列{i + 1}" for i, h in enumerate(header)]
    dup_headers = [h for h, c in Counter(header).items() if c > 1]
    if dup_headers:
        issues.append((f"表头重名：{'、'.join(dup_headers)}",
                       "同名列会让作图和统计分不清谁是谁。建议改成能区分的名字（如「通量_测1」「通量_测2」）。"))
    data, ragged = [], 0
    for r in rows[1:]:
        if len(r) != len(header):
            ragged += 1
            r = (r + [""] * len(header))[: len(header)]
        data.append(r)
    if ragged:
        issues.append((f"{ragged} 行的列数与表头不一致",
                       "常见于单元格里含未加引号的逗号、或合并单元格导出。已按表头列数补齐/截断并在此标记，"
                       "请回原始文件核对这些行。"))
    return header, data, issues


def analyze(header, data):
    n_rows, n_cols = len(data), len(header)
    row_flags = [[] for _ in range(n_rows)]
    issues = []

    # 整行重复
    seen = {}
    for i, row in enumerate(data):
        key = tuple(c.strip() for c in row)
        if key in seen:
            issues.append((f"第 {i + 2} 行与第 {seen[key] + 2} 行整行重复",
                           "可能是复制粘贴时多粘了一行，也可能是两次测量恰好相同。只标记，不删除——请核对实验记录。"))
            row_flags[i].append("整行重复嫌疑")
        else:
            seen[key] = i

    columns = []
    for j, name in enumerate(header):
        cells = [data[i][j] for i in range(n_rows)]
        missing = [i for i, c in enumerate(cells) if not c.strip()]
        parsed = [parse_number(c) for c in cells]
        numeric = [(i, v, u) for i, (v, u) in enumerate(parsed) if v is not None]
        non_numeric = [(i, cells[i].strip()) for i in range(n_rows)
                       if cells[i].strip() and parsed[i][0] is None]
        non_missing = n_rows - len(missing)
        is_id_like = any(h in name.lower() for h in ID_HINTS)
        is_numeric_col = (not is_id_like and non_missing > 0
                          and len(numeric) / non_missing >= 0.6)
        col = {"name": name, "missing": missing, "numeric": numeric,
               "non_numeric": non_numeric, "is_numeric": is_numeric_col,
               "is_id_like": is_id_like, "outliers": [], "units": Counter()}

        # 备注类文本列为空是正常的，不算缺失；数值列与编号列的缺失才标记
        missing_matters = is_numeric_col or any(h in name.lower() for h in ("编号", "id", "序号"))
        if missing and missing_matters:
            for i in missing:
                row_flags[i].append(f"缺失:{name}")
            issues.append((f"「{name}」有 {len(missing)} 个缺失值（第 "
                           + "、".join(str(i + 2) for i in missing) + " 行）",
                           "缺失就是没测到/没记上。不要用 0 填充（0 是真实测量值），也不要随手删行；"
                           "统计时按实际个数算，并在记录里注明缺失原因。"))

        if is_numeric_col:
            for i, v, u in numeric:
                if u:
                    col["units"][u] += 1
                    row_flags[i].append(f"带单位后缀:{name}({u})")
            if col["units"]:
                issues.append((f"「{name}」有 {sum(col['units'].values())} 个值带单位后缀"
                               f"（{'、'.join(col['units'])}）",
                               "数值和单位混在一格里，软件会把它当文字。整理后 CSV 已剥离后缀只留数字并逐行标记，"
                               "但请确认这些值的单位与列名单位一致。"))
            if non_numeric:
                issues.append((f"「{name}」有 {len(non_numeric)} 个非数值内容："
                               + "、".join(f"第{i + 2}行「{t}」" for i, t in non_numeric),
                               "如「未测」「破裂」这类记录本身有价值，但不能参与数值统计。"
                               "建议把这类说明挪到备注列，数值列留空（记为缺失）。"))
                for i, _ in non_numeric:
                    row_flags[i].append(f"非数值:{name}")

            values = sorted(v for _, v, _ in numeric)
            col["values"] = values
            if values:
                q1, q3 = quantile(values, 0.25), quantile(values, 0.75)
                iqr = q3 - q1
                col.update(n=len(values), mean=statistics.fmean(values),
                           median=statistics.median(values),
                           stdev=statistics.stdev(values) if len(values) > 1 else None,
                           vmin=values[0], vmax=values[-1], q1=q1, q3=q3, iqr=iqr)
                # IQR 异常值：样本太少时不判定
                if len(values) >= 4 and iqr > 0:
                    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
                    col["fence"] = (lo, hi)
                    for i, v, _ in numeric:
                        if v < lo or v > hi:
                            col["outliers"].append((i, v))
                            row_flags[i].append(f"IQR异常值:{name}")
                    if col["outliers"]:
                        issues.append((f"「{name}」有 {len(col['outliers'])} 个 IQR 异常值："
                                       + "、".join(f"第{i + 2}行={fmt(v)}" for i, v in col["outliers"]),
                                       f"判定方法：四分位距 IQR 法，正常范围 [{fmt(lo)}, {fmt(hi)}]"
                                       f"（Q1={fmt(q1)}，Q3={fmt(q3)}，IQR={fmt(iqr)}，上下限为 Q1−1.5·IQR 与 Q3+1.5·IQR）。"
                                       "异常≠错误：先查是不是单位记错、小数点错位、仪器量程切换；"
                                       "确认是真实测量就保留并在报告中说明，绝不直接删。"))
                elif len(values) < 4:
                    col["too_few_for_outlier"] = True
                # 数量级跳变 → 单位混杂嫌疑（如 MPa 与 kPa 混记，差 1000 倍）
                positives = sorted(v for v in values if v > 0)
                for a, b in zip(positives, positives[1:]):
                    if a > 0 and b / a >= 50:
                        issues.append((f"「{name}」存在数量级跳变：{fmt(a)} → {fmt(b)}（相差约 {b / a:.0f} 倍）",
                                       "这是单位混杂的典型信号（如 MPa/kPa、mm/μm、g/mg 混记，或小数点错位）。"
                                       "本脚本不会自动换算——请回原始记录确认每个值的真实单位，统一后再作图，"
                                       "否则图和统计都会被这几个值带偏。"))
                        break
        columns.append(col)

    # 编号列重复
    for j, col in enumerate(columns):
        if col["is_id_like"] and any(h in col["name"] for h in ("编号", "id", "序号")):
            ids = [data[i][j].strip() for i in range(n_rows) if data[i][j].strip()]
            dups = [k for k, c in Counter(ids).items() if c > 1]
            if dups:
                issues.append((f"编号列「{col['name']}」有重复编号：{'、'.join(dups)}",
                               "编号重复会让数据对不上样品。核对是同一样品测了两次，还是编号写重了。"))
    return columns, issues, row_flags


def plotting_advice(header, columns):
    numeric_cols = [c for c in columns if c["is_numeric"]]
    group_cols = [c for c in columns if not c["is_numeric"]
                  and any(h in c["name"].lower() for h in GROUP_HINTS)]
    x_cols = [c for c in numeric_cols if any(h in c["name"].lower() for h in X_HINTS)]
    lines = []
    if x_cols and len(numeric_cols) >= 2:
        x = x_cols[0]["name"]
        ys = [c["name"] for c in numeric_cols if c["name"] != x]
        lines.append(f"- 推荐图型：**散点图**（横轴「{x}」，纵轴「{' / '.join(ys)}」）。"
                     "理由：横轴是连续变化的条件量，散点能看清趋势和离群点；"
                     "只有当横轴是等间隔梯度且每组有平行样时，才考虑折线连均值点。")
    elif group_cols and numeric_cols:
        lines.append(f"- 推荐图型：**分组散点图**（横轴「{group_cols[0]['name']}」分组，"
                     f"纵轴「{numeric_cols[0]['name']}」），每组把每个平行样都画成一个点，再叠加均值横线。"
                     "理由：样本量小时，柱状图会藏起数据分布；散点+均值最诚实。")
    elif numeric_cols:
        lines.append(f"- 推荐图型：**单列散点图**（纵轴「{numeric_cols[0]['name']}」，每个点是一个平行样），"
                     "叠加均值与标准差。理由：先看清这组数本身散不散，再谈和谁比较。")
    else:
        lines.append("- 未识别到数值列，暂无法给作图建议。先确认数值列没有被存成文字。")
    lines += [
        "- 坐标轴规范：轴名 = 物理量 + 单位，写成「拉伸强度 (MPa)」这种格式；单位用国际单位制符号，"
        "全文统一（不要一处 MPa、一处 kPa）。刻度从合理范围开始，柱状图纵轴必须从 0 开始。",
        "- 误差棒说明：误差棒表示「这组数有多散」。样本量 n≥3 时常用均值±标准差（SD）；"
        "n<3 时不要画误差棒，直接把每个点画出来，并在图注写明 n。图注里必须写清误差棒是 SD 还是标准误（SEM），两者差很多，不能混用。",
        "- 作图前先处理标记行：整理后 CSV 的「数据标记」列标出了缺失/异常/单位嫌疑行，"
        "核对完原始记录再决定是否纳入作图，并在图注或记录中说明。",
    ]
    return lines


def group_stats_lines(header, data, columns, group_by):
    """按条件列分组的描述统计。被标记的异常/单位嫌疑值仍计入（只标记不删改），并在表后提醒。"""
    g_idx = header.index(group_by)
    # 收集分组键：保留原始写法；全部可解析为数字时按数值排序，否则按文字排序；空值单列一组
    keys = []
    for row in data:
        key = row[g_idx].strip() or "（缺失）"
        if key not in keys:
            keys.append(key)
    numeric_keys = [parse_number(k)[0] for k in keys]
    if all(v is not None for v in numeric_keys):
        keys = [k for _, k in sorted(zip(numeric_keys, keys))]
    else:
        keys = sorted(keys, key=lambda k: (k == "（缺失）", k))
    row_group = [(row[g_idx].strip() or "（缺失）") for row in data]

    lines = [f"### 按「{group_by}」分组的描述统计", ""]
    lines.append("正式比较条件之间差异时看这张表，不要看上面的全表统计。"
                 "每组先看 n（平行样个数）：n=1 时标准差算不出来（显示 —），"
                 "n<3 时只能描述趋势，不能谈显著性。")
    lines.append("")
    lines.append(f"| {group_by} | 列 | n | 均值 | 标准差 | 中位数 | 最小值 | 最大值 |")
    lines.append("|---|---|---|---|---|---|---|---|")
    small_groups = []
    for key in keys:
        for c in columns:
            if not c["is_numeric"] or c["name"] == group_by or not c.get("values"):
                continue
            vals = sorted(v for i, v, _u in c["numeric"] if row_group[i] == key)
            if not vals:
                lines.append(f"| {key} | {c['name']} | 0 | — | — | — | — | — |")
                continue
            if len(vals) < 3:
                small_groups.append(f"「{group_by}={key}」的「{c['name']}」(n={len(vals)})")
            lines.append(
                f"| {key} | {c['name']} | {len(vals)} | {fmt(statistics.fmean(vals))} | "
                f"{fmt(statistics.stdev(vals) if len(vals) > 1 else None)} | "
                f"{fmt(statistics.median(vals))} | {fmt(vals[0])} | {fmt(vals[-1])} |")
    lines.append("")
    lines.append("- ⚠️ 分组统计**包含被标记的异常值与单位嫌疑值**（本脚本只标记、不删改）。"
                 "某一组均值离谱、或均值与中位数差很多时，先回问题清单核对那一组的标记行，"
                 "核对完之前不要把该组均值写进汇报。")
    if small_groups:
        lines.append("- ⚠️ 以下分组平行样不足 3 个，只能看趋势、不能下显著性结论："
                     + "；".join(small_groups) + "。")
    lines.append("")
    return lines


def build_report(path, context, header, data, load_issues, columns, issues, row_flags, group_by=""):
    out = []
    out.append("# 数据体检报告")
    out.append("")
    out.append(f"- 文件：`{path.name}`，共 {len(data)} 行数据、{len(header)} 列")
    if context:
        out.append(f"- 你的一句话说明：{context}")
    out.append("- 原则：本报告只标记问题，不删除、不改写任何原始数值。所有「嫌疑」都要回原始记录核对后由你决定。")
    out.append("")
    all_issues = load_issues + issues
    out.append(f"## 一、发现的问题（{len(all_issues)} 项）")
    out.append("")
    if not all_issues:
        out.append("未发现缺失、重复、非数值、单位混杂或 IQR 异常值。数据表面干净——但仍建议抽查 2–3 个值与原始记录对一遍。")
    for idx, (title, explain) in enumerate(all_issues, 1):
        out.append(f"{idx}. **{title}**")
        out.append(f"   {explain}")
    out.append("")
    out.append("## 二、描述统计（每个数值列）")
    out.append("")
    out.append("| 列 | n（有效个数） | 均值 | 标准差 | 中位数 | 最小值 | 最大值 | 极差 |")
    out.append("|---|---|---|---|---|---|---|---|")
    for c in columns:
        if c["is_numeric"] and c.get("values"):
            out.append(f"| {c['name']} | {c['n']} | {fmt(c['mean'])} | {fmt(c['stdev'])} | "
                       f"{fmt(c['median'])} | {fmt(c['vmin'])} | {fmt(c['vmax'])} | "
                       f"{fmt(c['vmax'] - c['vmin'])} |")
    out.append("")
    out.append("大白话解释：")
    out.append("- **均值**：把所有数加起来除以个数，代表「平均水平」；但它怕异常值，一个离谱的数就能把它拉偏。")
    out.append("- **标准差**：这组数散得有多开。标准差越大，平行样之间越不一致；它和数据本身同单位，可以直接比大小。")
    out.append("- **中位数**：排好队站在正中间的数。它不怕异常值，均值和中位数差很多时，往往说明有异常值在拉均值。")
    out.append("- **极差**：最大值减最小值，最粗略的「散布范围」，只由两个极端值决定，参考价值有限。")
    cond_cols = [c["name"] for c in columns if c["is_numeric"]
                 and any(h in c["name"].lower() for h in X_HINTS)]
    if cond_cols and not group_by:
        out.append(f"- ⚠️ 数据里含条件列「{'、'.join(cond_cols)}」：上表是把所有条件混在一起算的，"
                   "只用于体检（看有没有离谱值），**不能当作实验结论**。正式分析要按条件分组，"
                   "每个条件单独算均值±标准差，并注明每组平行样个数 n。")
    elif group_by:
        out.append(f"- 上表是全表统计，只用于体检；正式比较请看下面按「{group_by}」分组的统计表。")
    small = [c["name"] for c in columns if c["is_numeric"] and c.get("n", 99) < 10]
    if small:
        out.append(f"- ⚠️ 「{'、'.join(small)}」有效样本量较小（n<10）：上面的统计只能描述这批数据本身，"
                   "**不能谈显著性、不能下「明显高于/优于」的结论**。想比较组间差异，先把每组平行样补到至少 3 个（越多越好），"
                   "再考虑统计检验。")
    for c in columns:
        if c.get("too_few_for_outlier"):
            out.append(f"- 「{c['name']}」有效数值少于 4 个，不做 IQR 异常值判定（样本太少，判定没有意义）。")
    out.append("")
    if group_by:
        out.extend(group_stats_lines(header, data, columns, group_by))
    out.append("## 三、作图建议")
    out.append("")
    out.extend(plotting_advice(header, columns))
    out.append("")
    out.append("## 四、结果解释框架（填空式，禁止跳步下结论）")
    out.append("")
    out.append("1. **趋势**：随着____变化，____呈现____（上升/下降/先升后降/无明显规律），数据点是____。")
    out.append("2. **可能原因**（至少写两个）：①____；②____。每个原因后面标注：这是文献支持的（附 DOI/页码）还是我的猜测。")
    out.append("3. **不能下的结论**：样本量/平行样不足时，不能说「显著」；只测了一个变量时，不能排除其他因素；"
               "异常值未核对前，不能用均值代表整体。")
    out.append("4. **下一步验证**：为区分上面两个原因，下一组实验只改____，其余条件保持不变。")
    out.append("")
    out.append("## 五、下一组实验变量建议（单变量原则）")
    out.append("")
    out.append("- 一次只改一个变量（温度、浓度、配比、时间里选一个），其余条件全部固定并记录，否则结果变了也不知道是谁的功劳。")
    out.append("- 每个条件至少 3 个平行样；条件梯度建议 4–5 个点，覆盖你关心的范围，两端别超出仪器/安全边界。")
    out.append("- 实验前把预期写下来：我预计____会随____升高而____，因为____。测完对照预期，猜错也是有价值的结果。")
    out.append("- 涉及高温、强酸强碱、有机溶剂等操作时，先确认实验室安全规范与导师/师兄师姐的许可，本报告不替代安全培训。")
    out.append("")
    flagged = sum(1 for f in row_flags if f)
    out.append(f"## 六、整理后 CSV 说明")
    out.append("")
    out.append(f"- 共 {len(data)} 行全部保留（不删行），其中 {flagged} 行带标记，见整理后 CSV 的「数据标记」列。")
    out.append("- 数值列已转为纯数字（单位后缀剥离并逐行标记）；缺失保持为空；非数值内容原样保留并标记。")
    out.append("- 标记行核对完原始记录之前，不要直接拿去作图或算均值。")
    out.append("")
    return "\n".join(out)


def write_cleaned(path, header, data, columns, row_flags):
    numeric_idx = {j for j, c in enumerate(columns) if c["is_numeric"]}
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(header + ["数据标记"])
        for i, row in enumerate(data):
            cells = []
            for j, cell in enumerate(row):
                if j in numeric_idx:
                    value, _unit = parse_number(cell)
                    cells.append(fmt(value) if value is not None else cell.strip())
                else:
                    cells.append(cell.strip())
            writer.writerow(cells + ["; ".join(row_flags[i])])


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="材料/高分子实验数据体检：读 CSV，输出 Markdown 体检报告 + 整理后 CSV（只标记，不删改）。",
        epilog="示例：python3 data_checkup.py assets/example_membrane_data.csv "
               "--context '功能膜通量与截留率' --group-by '制膜温度_℃' "
               "--out report.md --cleaned cleaned.csv")
    parser.add_argument("input", help="输入 CSV 文件路径（需带表头，列名建议含单位）")
    parser.add_argument("--context", default="", help="一句话说明测了什么，如「不同制膜温度下膜的纯水通量」")
    parser.add_argument("--group-by", default="", metavar="列名",
                        help="按条件列分组输出描述统计，如 --group-by '制膜温度_℃'（列名须与表头完全一致）；"
                             "不加则只有全表统计")
    parser.add_argument("--out", default="checkup_report.md", help="体检报告输出路径（默认 checkup_report.md）")
    parser.add_argument("--cleaned", default="cleaned_data.csv", help="整理后 CSV 输出路径（默认 cleaned_data.csv）")
    args = parser.parse_args(argv)

    in_path = Path(args.input)
    if not in_path.exists():
        print(f"错误：找不到文件 {in_path}。请检查路径。", file=sys.stderr)
        return 2
    try:
        header, data, load_issues = load_csv(in_path)
    except ValueError as e:
        print(f"错误：{e}", file=sys.stderr)
        return 2

    if args.group_by and args.group_by not in header:
        print(f"错误：--group-by 指定的列「{args.group_by}」不在表头里。"
              f"表头有这些列：{'、'.join(header)}。请把列名抄准确（包括单位后缀）。",
              file=sys.stderr)
        return 2

    columns, issues, row_flags = analyze(header, data)
    report = build_report(in_path, args.context, header, data, load_issues, columns, issues,
                          row_flags, group_by=args.group_by)
    Path(args.out).write_text(report, encoding="utf-8")
    write_cleaned(Path(args.cleaned), header, data, columns, row_flags)
    total = len(load_issues) + len(issues)
    print(f"体检完成：{len(data)} 行数据，发现 {total} 项问题（只标记，未删改）。")
    print(f"报告：{args.out}\n整理后 CSV：{args.cleaned}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
