#!/usr/bin/env python3
"""论文文本预处理器 — 第一篇论文三遍陪读 Skill 配套脚本。

读入论文纯文本（从可复制文本的 PDF 提取，或直接粘贴保存为 .txt），输出一份
陪读工作表 Markdown：文本统计、章节切分（带行号锚点）、图表标题清单、
缩略语候选表、高频术语候选，以及三遍阅读的填写框架。

只用 Python 3 标准库。脚本输出的是“候选清单”，不是结论：
缩略语全称、术语含义、关键数字必须回原文确认后才能写进陪读报告。

用法示例：
    python3 paper_preprocess.py paper.txt
    python3 paper_preprocess.py paper.txt -o worksheet.md
    python3 paper_preprocess.py paper.txt --paragraphs -o worksheet.md
    python3 paper_preprocess.py ../assets/sample_paper_photoresist.txt -o worksheet.md

--paragraphs 会在工作表中额外输出段落级锚点清单：每段编号为
[章节标题-P段号]（如 [Abstract-P1]、[3. Results-P2]），陪读报告的
结论、关键数字与自测题答案可引用该锚点定位到具体段落。
不加该选项时输出与旧版完全一致。

退出码：0 成功；2 文件不存在/无法读取；3 文本为空或过短（疑似扫描件/提取失败）。
"""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

# 常见英文章节标题（小写匹配，去掉编号后比较）
EN_HEADINGS = {
    "abstract", "keywords", "introduction", "background", "related work",
    "materials and methods", "methods", "methodology", "experimental",
    "experimental section", "results", "results and discussion", "discussion",
    "conclusion", "conclusions", "acknowledgments", "acknowledgements",
    "references", "supporting information", "supplementary information",
}
# 常见中文单节标题
ZH_HEADINGS = {
    "摘要", "关键词", "引言", "前言", "绪论", "材料与方法", "实验部分",
    "实验方法", "结果", "结果与讨论", "讨论", "结论", "致谢", "参考文献",
}
# 高频词统计时排除的英文停用词（节选）
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "were", "was",
    "are", "been", "has", "have", "had", "not", "but", "can", "all",
    "each", "than", "then", "when", "which", "while", "into", "also",
    "such", "only", "over", "under", "between", "after", "before",
    "during", "per", "using", "used", "use", "show", "shows", "shown",
    "one", "two", "three", "first", "second", "however", "therefore",
    "thus", "may", "might", "could", "would", "should", "their", "they",
    "these", "those", "there", "here", "more", "most", "other", "some",
    "any", "both", "same", "different", "figure", "table", "fig",
    "fictional", "sample", "small", "large", "required", "increased",
    "reduced", "without", "within", "about", "above", "below",
}
MIN_CHARS = 200          # 少于此字符数视为提取失败/扫描件
SHORT_CHARS = 3000       # 少于此字符数提醒可能只有摘要


def normalize_heading(line):
    """去掉编号与标点，返回可比较的标题文本；不是标题行返回 None。"""
    text = line.strip().strip("#").strip()
    if not text or len(text) > 80:
        return None
    # 去掉行首编号，如 "1." "2.1" "一、" "（1）"
    core = re.sub(r"^(\d+(\.\d+)*\.?|[一二三四五六七八九十]+、|（\d+）)\s*", "", text)
    core = core.strip(" :：.。")
    if core.lower() in EN_HEADINGS:
        return text
    if core in ZH_HEADINGS:
        return text
    # 带编号的短标题，如 "2.1 Resist formulation"（编号 + 不超过 6 个词）
    if re.match(r"^\d+(\.\d+)*\.?\s+\S", text) and len(text.split()) <= 7 \
            and not text.endswith((".", "。", ",", "，", ";", "；")):
        return text
    return None


def find_sections(lines):
    """返回 [(行号(1起), 标题)]，并计算每节行数。"""
    sections = []
    for idx, line in enumerate(lines, start=1):
        heading = normalize_heading(line)
        if heading:
            sections.append((idx, heading))
    result = []
    for i, (lineno, title) in enumerate(sections):
        end = sections[i + 1][0] - 1 if i + 1 < len(sections) else len(lines)
        result.append((lineno, title, end - lineno + 1))
    return result


def find_paragraphs(lines):
    """切分段落，返回 [(锚点, 章节, 起始行, 结束行, 预览)]。

    锚点格式 [章节标题-P段号]，段号在每节内从 1 起；
    第一个章节标题之前的内容归入「前置信息」（标题、作者等）。
    切分规则：先按空行分块，块内标题行切换章节且不计段落；
    块内若每行都超过 200 字符（粘贴文本常见的一行一段排版），
    则每行计为一段，否则整块计为一段（PDF 提取的折行文本）。
    """
    paragraphs = []
    counters = {}
    section = "前置信息"
    block = []          # [(行号, 文本)]

    def emit(seg):
        if not seg:
            return
        if len(seg) > 1 and all(len(t.strip()) > 200 for _, t in seg):
            for item in seg:
                emit([item])
            return
        counters[section] = counters.get(section, 0) + 1
        anchor = f"[{section}-P{counters[section]}]"
        preview = " ".join(t.strip() for _, t in seg)
        preview = re.sub(r"\s+", " ", preview).replace("|", "\\|")
        if len(preview) > 120:
            preview = preview[:120] + "…"
        paragraphs.append((anchor, section, seg[0][0], seg[-1][0], preview))

    def flush(block):
        nonlocal section
        seg = []
        for lineno, text in block:
            heading = normalize_heading(text)
            if heading:
                emit(seg)
                seg = []
                section = heading
            else:
                seg.append((lineno, text))
        emit(seg)

    for idx, line in enumerate(lines, start=1):
        if line.strip():
            block.append((idx, line))
        else:
            flush(block)
            block = []
    flush(block)
    return paragraphs


def find_captions(lines):
    """提取图表标题行：Figure 1. / Table 1: / 图1：式标题。

    要求编号后有标点，以排除正文引用句（如 "Figure 1 shows ..."）。
    """
    pattern = re.compile(
        r"^\s*(Figure|Fig\.?|Table|图|表)\s*([0-9]+[a-zA-Z]?)\s*[.．:：、]\s*(.*)$"
    )
    captions = []
    for idx, line in enumerate(lines, start=1):
        m = pattern.match(line)
        if m and 8 <= len(line.strip()) <= 300:
            kind = "图" if m.group(1).lower().startswith(("fig", "图")) else "表"
            captions.append((idx, kind, m.group(2), line.strip()))
    return captions


def find_abbreviations(text):
    """缩略语候选：优先 '全称 (ABBR)' 形式，其次高频全大写词。"""
    defined = {}
    # 嵌套括号形式，如 poly(vinyl alcohol) (PVA)
    for m in re.finditer(r"([A-Za-z]+\([^)]+\))\s*\(([A-Z][A-Z0-9\-]{1,9})\)", text):
        defined.setdefault(m.group(2), m.group(1))
    # 全称 (ABBR)：只取括号前紧邻的名词短语（首词可大写，其余小写/连字符）
    pattern = re.compile(
        r"([A-Za-z][a-z\-]+(?: [a-z\-]+){0,3})\s*\(([A-Z][A-Z0-9\-]{1,9})\)")
    filler = {"the", "a", "an", "to", "of", "by", "or", "and", "after",
              "with", "in", "on", "as", "at", "from"}
    for m in pattern.finditer(text):
        words = m.group(1).split()
        # 去掉句中动词短语残留，如 "changing the photoacid generator"；
        # 但保留术语本身的 -ing 首词，如 "scanning electron microscopy"
        while words and (words[0].lower() in filler
                         or (words[0].lower().endswith("ing")
                             and len(words) > 1
                             and words[1].lower() in filler)):
            words.pop(0)
        if not words:
            continue
        defined.setdefault(m.group(2), " ".join(words))
    counts = Counter(re.findall(r"\b[A-Z][A-Z0-9\-]{1,9}\b", text))
    rows = []
    for abbr, count in counts.most_common():
        if count < 2 and abbr not in defined:
            continue
        rows.append((abbr, defined.get(abbr, "（原文未检出定义，待核实）"), count))
    return rows[:30]


def find_terms(text, top_n=25):
    """高频英文词候选（长度>=4、非停用词），供人工筛选术语。"""
    words = re.findall(r"[A-Za-z][a-zA-Z\-]{3,}", text)
    counter = Counter(w.lower() for w in words)
    terms = [(w, c) for w, c in counter.most_common(200)
             if w not in STOPWORDS and c >= 3]
    return terms[:top_n]


def quality_warnings(text, sections, captions):
    warnings = []
    n = len(text)
    if n < SHORT_CHARS:
        warnings.append("文本较短（<3000 字符），可能只有摘要：只能做第一遍，"
                        "第二、三遍需要全文。")
    titles = " ".join(t.lower() for _, t, _ in sections)
    if "abstract" not in titles and "摘要" not in titles:
        warnings.append("未检出摘要章节：请确认文本是否完整，或标题格式特殊需手动标注。")
    if not captions:
        warnings.append("未检出图表标题：可能是纯文本节选、图表为图片未提取，"
                        "或论文本身无图表。图表讲解需看到原图。")
    # 乱码启发式：替换字符或控制字符占比过高
    bad = sum(1 for ch in text if ch == "\ufffd" or (ord(ch) < 32 and ch not in "\n\t\r"))
    if n and bad / n > 0.02:
        warnings.append("文本含较多乱码字符：疑似扫描版 PDF 或编码问题，"
                        "建议换可复制文本版或先 OCR，不要基于乱码陪读。")
    return warnings


def build_worksheet(path, text, include_paragraphs=False):
    lines = text.splitlines()
    sections = find_sections(lines)
    captions = find_captions(lines)
    abbreviations = find_abbreviations(text)
    terms = find_terms(text)
    warnings = quality_warnings(text, sections, captions)
    words = len(re.findall(r"\S+", text))

    out = []
    out.append(f"# 陪读工作表：{path.name}")
    out.append("")
    out.append("> 本工作表由 paper_preprocess.py 自动生成，是候选清单而非结论。"
               "缩略语全称、术语含义、关键数字必须回原文确认后才能写进陪读报告。")
    out.append("")
    out.append("## 文本统计")
    out.append("")
    out.append(f"- 字符数：{len(text)}")
    out.append(f"- 行数：{len(lines)}")
    out.append(f"- 词数（按空白切分粗估）：{words}")
    out.append(f"- 检出章节：{len(sections)}；图表标题：{len(captions)}；"
               f"缩略语候选：{len(abbreviations)}")
    out.append("")
    if warnings:
        out.append("## ⚠️ 文本质量警告")
        out.append("")
        for w in warnings:
            out.append(f"- {w}")
        out.append("")
    out.append("## 章节切分（行号为原文锚点）")
    out.append("")
    if sections:
        out.append("| 起始行 | 章节标题 | 行数 |")
        out.append("|---|---|---|")
        for lineno, title, count in sections:
            out.append(f"| {lineno} | {title} | {count} |")
    else:
        out.append("未检出标准章节标题，请手动标注摘要/方法/结果/讨论/结论的位置。")
    out.append("")
    if include_paragraphs:
        paragraphs = find_paragraphs(lines)
        out.append("## 段落级锚点清单（陪读引用定位到段）")
        out.append("")
        out.append("引用格式：结论/数字后标注锚点，如 `[Abstract-P1]`、"
                   "`[3. Results-P2]`；锚点只定位段落，内容仍须回原文核对。")
        out.append("")
        if paragraphs:
            out.append("| 锚点 | 行号 | 段落预览（前 120 字符） |")
            out.append("|---|---|---|")
            for anchor, _section, start, end, preview in paragraphs:
                span = str(start) if start == end else f"{start}–{end}"
                out.append(f"| {anchor} | {span} | {preview} |")
        else:
            out.append("未检出段落（文本可能无空行分段），请手动分段后重试。")
        out.append("")
    out.append("## 图表标题清单")
    out.append("")
    if captions:
        out.append("| 行号 | 类型 | 编号 | 标题原文 |")
        out.append("|---|---|---|---|")
        for lineno, kind, num, title in captions:
            out.append(f"| {lineno} | {kind} | {num} | {title} |")
    else:
        out.append("未检出图表标题（见上方警告）。")
    out.append("")
    out.append("## 缩略语候选表（全称待回原文核实）")
    out.append("")
    if abbreviations:
        out.append("| 缩略语 | 全称候选 | 出现次数 | 大白话解释（陪读时填） |")
        out.append("|---|---|---|---|")
        for abbr, full, count in abbreviations:
            out.append(f"| {abbr} | {full} | {count} |  |")
    else:
        out.append("未检出缩略语候选。")
    out.append("")
    out.append("## 高频术语候选（人工筛选，≥3 次）")
    out.append("")
    if terms:
        out.append("| 候选词 | 出现次数 | 是否术语 | 大白话解释（陪读时填） |")
        out.append("|---|---|---|---|")
        for word, count in terms:
            out.append(f"| {word} | {count} |  |  |")
    else:
        out.append("未检出高频候选词（文本可能过短）。")
    out.append("")
    out.append("## 三遍阅读填写框架")
    out.append("")
    out.append("### 第一遍（10 分钟）：标题 + 摘要 + 图表标题")
    out.append("- 一句话结论：")
    out.append("- 值不值得读（精读 / 只读摘要+图表 / 先放一放）：")
    out.append("- 理由：")
    out.append("")
    out.append("### 第二遍：方法与图表")
    out.append("- 方法流程（3–6 步大白话）：")
    out.append("- 图表逐个讲解（在比什么 / 看哪里 / 数据显示 / 作者声称 / 我的疑问）：")
    out.append("- 关键数字表（数字 + 单位 + 含义 + 原文位置）：")
    out.append("")
    out.append("### 第三遍：批判性问题")
    out.append("- 假设：")
    out.append("- 局限：")
    out.append("- 与已有工作的关系：")
    out.append("- 我能追问的问题：")
    out.append("")
    out.append("### 产出")
    out.append("- 组会 5 分钟汇报提纲：")
    out.append("- 5 道自测题（附答案要点与原文位置）：")
    out.append("- 生词本：")
    out.append("")
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="论文文本预处理器：章节切分、图表清单、缩略语与术语候选，"
                    "生成三遍陪读工作表 Markdown。")
    parser.add_argument("input", help="论文纯文本文件路径（.txt）")
    parser.add_argument("-o", "--output", help="输出工作表路径；省略则打印到终端")
    parser.add_argument("--paragraphs", action="store_true",
                        help="额外输出段落级锚点清单（[章节-P段号] 编号），"
                             "供陪读报告引用定位到具体段落")
    args = parser.parse_args(argv)

    path = Path(args.input)
    if not path.is_file():
        print(f"错误：文件不存在：{path}", file=sys.stderr)
        return 2
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"错误：无法读取文件：{exc}", file=sys.stderr)
        return 2

    if len(text.strip()) < MIN_CHARS:
        print(f"错误：文本为空或过短（{len(text.strip())} 字符 < {MIN_CHARS}）。"
              "疑似扫描版 PDF 无文本层或提取失败：请换可复制文本版、"
              "先 OCR，或粘贴论文文本后重试。不要基于空文本编造陪读内容。",
              file=sys.stderr)
        return 3

    worksheet = build_worksheet(path, text, include_paragraphs=args.paragraphs)
    if args.output:
        Path(args.output).write_text(worksheet, encoding="utf-8")
        print(f"已生成陪读工作表：{args.output}")
    else:
        print(worksheet)
    return 0


if __name__ == "__main__":
    sys.exit(main())
