#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""materials-data-rescue 自动测试：正常 / 边界 / 失败用例。

运行：python3 tests/run_tests.py
全部通过时退出码为 0，任一失败退出码为 1。
"""

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "data_checkup.py"

CASES = []


def case(name):
    def deco(fn):
        CASES.append((name, fn))
        return fn
    return deco


def run(csv_text, context="测试数据", extra_args=()):
    tmp = Path(tempfile.mkdtemp())
    src = tmp / "input.csv"
    if csv_text is not None:
        src.write_text(csv_text, encoding="utf-8")
    report, cleaned = tmp / "report.md", tmp / "cleaned.csv"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), str(src), "--context", context,
         "--out", str(report), "--cleaned", str(cleaned), *extra_args],
        capture_output=True, text=True)
    report_text = report.read_text(encoding="utf-8") if report.exists() else ""
    cleaned_text = cleaned.read_text(encoding="utf-8-sig") if cleaned.exists() else ""
    return proc, report_text, cleaned_text


@case("正常：干净数据无问题、统计正确")
def _():
    proc, report, cleaned = run(
        "样品编号,接触角_°\nA1,62\nA2,64\nA3,63\nA4,65\nA5,64\nA6,63\n")
    assert proc.returncode == 0, proc.stderr
    assert "未发现" in report
    assert "| 接触角_° | 6 | 63.5 |" in report  # 均值 (62+64+63+65+64+63)/6=63.5
    assert "数据标记" in cleaned


@case("正常：示例数据埋的 7 类问题全部抓出")
def _():
    proc, report, cleaned = run(
        (ROOT / "assets" / "example_membrane_data.csv").read_text(encoding="utf-8"),
        context="功能膜示例数据")
    assert proc.returncode == 0, proc.stderr
    for keyword in ["整行重复", "重复编号", "缺失值", "非数值", "单位后缀",
                    "IQR 异常值", "数量级跳变"]:
        assert keyword in report, f"报告缺少：{keyword}"
    assert cleaned.count("\n") >= 13  # 13 行数据全部保留，不删行


@case("边界：有效数值 <4 不做 IQR 判定")
def _():
    proc, report, _ = run("样品编号,Tg_℃\nB1,80\nB2,82\nB3,200\n")
    assert proc.returncode == 0, proc.stderr
    assert "不做 IQR 异常值判定" in report
    assert "IQR 异常值：" not in report


@case("边界：只有一行数据也能出报告")
def _():
    proc, report, _ = run("样品编号,产率_%\nC1,73.5\n")
    assert proc.returncode == 0, proc.stderr
    assert "描述统计" in report


@case("边界：合并单元格式导出（空列名+列数不一致）被标记而非崩溃")
def _():
    proc, report, _ = run("样品编号,,通量\nD1,x,120\nD2,130\nD3,y,125,多余\n")
    assert proc.returncode == 0, proc.stderr
    assert "空列名" in report
    assert "列数与表头不一致" in report


@case("失败：无表头（第一行全是数字）报错并指导补表头")
def _():
    proc, _, _ = run("25,52,128\n35,50,152\n")
    assert proc.returncode == 2
    assert "表头" in proc.stderr


@case("失败：空文件报错")
def _():
    proc, _, _ = run("")
    assert proc.returncode == 2
    assert "空" in proc.stderr


@case("正常：--group-by 按温度分组统计正确")
def _():
    proc, report, _ = run(
        (ROOT / "assets" / "example_membrane_data.csv").read_text(encoding="utf-8"),
        context="功能膜示例数据", extra_args=("--group-by", "制膜温度_℃"))
    assert proc.returncode == 0, proc.stderr
    assert "按「制膜温度_℃」分组的描述统计" in report
    # 25℃ 通量 (128+135)/2=131.5；45℃ 通量含异常值 980，均值 (171+980)/2=575.5 且须提醒含标记值
    assert "| 25 | 纯水通量_L·m-2·h-1 | 2 | 131.5 |" in report
    assert "| 45 | 纯水通量_L·m-2·h-1 | 2 | 575.5 |" in report
    # 55℃ 拉伸强度含 kPa 混入值 2100，均值 (2100+1.8)/2≈1051，只标记不删改
    assert "| 55 | 拉伸强度_MPa | 2 | 1051 |" in report
    assert "包含被标记的异常值与单位嫌疑值" in report
    assert "平行样不足 3 个" in report
    # 分组列本身不再出现在分组统计的「列」里
    assert "| 制膜温度_℃ | 13 |" in report  # 全表统计仍保留


@case("失败：--group-by 列名不存在报错并列出表头")
def _():
    proc, _, _ = run("样品编号,接触角_°\nA1,62\n",
                     extra_args=("--group-by", "温度"))
    assert proc.returncode == 2
    assert "不在表头里" in proc.stderr
    assert "接触角_°" in proc.stderr


@case("失败：文件不存在报错")
def _():
    proc = subprocess.run([sys.executable, str(SCRIPT), "/nonexistent/x.csv"],
                          capture_output=True, text=True)
    assert proc.returncode == 2
    assert "找不到文件" in proc.stderr


def main():
    failed = 0
    for name, fn in CASES:
        try:
            fn()
            print(f"PASS  {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL  {name}: {e}")
    print(f"\n{len(CASES) - failed}/{len(CASES)} 通过")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
