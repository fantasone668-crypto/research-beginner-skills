# 测试用例

脚本：`scripts/paper_preprocess.py`（Python 3 标准库）。
在包根目录执行。预期结果已于 2026-12-17 实测，记录见文末。

## 用例 1：正常用例 — 完整示例论文

- 输入：`assets/sample_paper_photoresist.txt`（虚构示例论文，含摘要、方法、结果、讨论、结论、3 图 1 表）
- 命令：

  ```bash
  python3 scripts/paper_preprocess.py assets/sample_paper_photoresist.txt -o examples/sample-run/worksheet.md
  ```

- 预期：
  - 退出码 0，生成工作表；
  - 章节切分检出 Abstract、1. Introduction、2. Materials and Methods（含 2.1–2.3）、3. Results、4. Discussion、5. Conclusion、References；
  - 图表清单检出 Figure 1–3 与 Table 1；
  - 缩略语候选含 LER、CAR、PVA、EUV、PAG、PEB、TMAH、SEM 等，并给出原文定义的全称候选；
  - 无文本质量警告（文本长度与结构完整）。

## 用例 2：边界用例 — 只有摘要的短文本

- 输入：`tests/input_abstract_only.txt`（约 350 字符，只有摘要，无图表）
- 命令：

  ```bash
  python3 scripts/paper_preprocess.py tests/input_abstract_only.txt
  ```

- 预期：
  - 退出码 0（文本非空，仍生成工作表）；
  - 出现警告：文本较短、未检出图表标题；
  - Agent 侧行为：只做第一遍陪读，明确说明缺方法与图表，不能编造第二、三遍内容。

## 用例 3：失败用例 — 空文件（模拟扫描版 PDF 提取失败）

- 输入：`tests/input_empty.txt`（空文件）
- 命令：

  ```bash
  python3 scripts/paper_preprocess.py tests/input_empty.txt; echo "exit=$?"
  ```

- 预期：
  - 退出码 3；
  - stderr 报错说明疑似扫描版 PDF 无文本层，给出换文本版/OCR/粘贴文本的兜底；
  - 不生成工作表，不编造任何陪读内容。

## 用例 4：失败用例 — 文件不存在

- 命令：

  ```bash
  python3 scripts/paper_preprocess.py not_exist.txt; echo "exit=$?"
  ```

- 预期：退出码 2，stderr 提示文件不存在。

## 用例 5：段落级锚点（v1.1 新增）

- 输入：`assets/sample_paper_photoresist.txt`
- 命令：

  ```bash
  python3 scripts/paper_preprocess.py assets/sample_paper_photoresist.txt --paragraphs -o examples/sample-run/worksheet.md
  ```

- 预期：
  - 退出码 0，工作表新增「段落级锚点清单」一节；
  - 检出 18 个段落锚点，如 `[Abstract-P1]`、`[1. Introduction-P2]`、
    `[2.2 Exposure and development-P1]`、`[3. Results-P1]`、
    `[4. Discussion-P3]`，每条含行号与段落预览；
  - 章节标题不计为段落，段号在每节内从 1 起；
  - 不加 `--paragraphs` 时输出与 v1.0 一致（无锚点清单一节）。
  - 边界：只有摘要的短文本加 `--paragraphs` 仍退出码 0，
    锚点清单含 `[Abstract-P1]`；空文件加 `--paragraphs` 仍退出码 3。

## 实测记录（2026-12-17，v1.1 重跑）

见 `examples/sample-run/run_log.txt`：用例 1（带 `--paragraphs`）退出码 0，
检出 10 个章节、4 个图表标题、8 个缩略语候选、18 个段落锚点；
用例 2 退出码 0 且两条警告齐全（带 `--paragraphs` 时锚点 `[Abstract-P1]` 正常）；
用例 3 退出码 3；用例 4 退出码 2；`--help` 含 `--paragraphs` 说明；
默认（不带 `--paragraphs`）输出与 v1.0 工作表 diff 无差异
（仅终端打印的尾随空行）。
