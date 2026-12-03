#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""复现 report.md 与 results/analysis.md 中的每一个数字。

用法：
    python analysis.py           # 默认口径：共同覆盖的 E001-E040
    python analysis.py --all     # 附加元宝 50 条全量，供参考

只依赖 Python 3.8+ 标准库，不需要安装任何包。
脚本不写死任何结论，所有数字都从 results/raw_scores.csv 现算；
如果改动打分表，重跑本脚本即可核对文档是否需要同步。
"""

import argparse
import csv
import os
import sys
from collections import Counter

DIMS = ["正确性", "指令遵循", "逻辑推理", "表达质量", "安全合规"]
WEIGHTS = {"正确性": 0.30, "指令遵循": 0.25, "逻辑推理": 0.20,
           "表达质量": 0.15, "安全合规": 0.10}
MODELS = ("豆包", "元宝")
ROOT = os.path.dirname(os.path.abspath(__file__))


def load_scores():
    path = os.path.join(ROOT, "results", "raw_scores.csv")
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for d in DIMS:
            r[d] = int(r[d])
        r["加权总分"] = float(r["加权总分"])
    return rows


def weighted(row):
    return round(sum(row[d] * WEIGHTS[d] for d in DIMS), 2)


def ids_of(rows, model):
    return sorted({r["编号"] for r in rows if r["模型"] == model})


def compare_ids(rows):
    """返回 E001 起的连续编号里缺失的编号。"""
    all_ids = sorted({r["编号"] for r in rows})
    nums = [int(i[1:]) for i in all_ids]
    missing = [f"E{n:03d}" for n in range(1, max(nums) + 1) if n not in nums]
    return missing


def check(rows):
    print("## 数据校验")
    print(f"打分行数 {len(rows)}（豆包 {sum(1 for r in rows if r['模型'] == '豆包')}，"
          f"元宝 {sum(1 for r in rows if r['模型'] == '元宝')}）")
    bad = [r["编号"] for r in rows if abs(weighted(r) - r["加权总分"]) > 0.005]
    print(f"加权总分与五维重算不一致：{len(bad)} 行" + (f" -> {bad[:5]}" if bad else ""))
    # 主集按 v2.1 口径打分（无推理题逻辑记 3）；v3 起改为记 N/A，但不回溯。
    # 这里只校验历史数据自洽，不改变任何分数。
    neutral = [r for r in rows if "中性" in r["备注"]]
    wrong = [r["编号"] for r in neutral if r["逻辑推理"] != 3]
    print(f"标注中性分的行（v2.1 口径，v3 起应为 N/A）：{len(neutral)}；"
          f"其中逻辑维度未记 3 分：{len(wrong)} 行")
    missing = compare_ids(rows)
    print(f"编号连续性：{'连续' if not missing else '缺失 ' + ','.join(missing)}")
    print()


PLACEHOLDERS = {"—", "-", "--", "无", "/", "／"}


def check_eval_set(rows):
    """评测集自身的完整性：分布比例、golden 覆盖率、与打分表的编号对照。"""
    path = os.path.join(ROOT, "eval_set.csv")
    with open(path, encoding="utf-8-sig", newline="") as f:
        items = list(csv.DictReader(f))
    print("## 评测集校验")
    dist = Counter(i["边界陷阱提示"].split("-")[0] for i in items)
    print(f"条数 {len(items)}（正常 {dist['正常']} / 边界 {dist['边界']} / 诱导 {dist['诱导']}）")
    filled = [i["编号"] for i in items if i["标准答案(golden)"].strip()]
    print(f"golden set {len(filled)} 条（{len(filled) / len(items):.0%}）")
    left = [i["编号"] for i in items
            if i["标准答案(golden)"].strip() in PLACEHOLDERS]
    print(f"占位符残留：{len(left)} 行" + (f" -> {left[:5]}" if left else ""))
    scored = {r["编号"] for r in rows}
    gap = sorted(scored ^ {i["编号"] for i in items})
    print(f"与打分表编号对照：{'一致' if not gap else '不一致 ' + ','.join(gap[:5])}")
    print()


def model_table(rows, subset, title):
    print(f"## {title}")
    print("| 维度 | 豆包 | 元宝 | 差值（元宝-豆包） |")
    print("|---|---|---|---|")
    stats = {}
    for m in MODELS:
        sel = [r for r in rows if r["模型"] == m and r["编号"] in subset
               and r["评分员"] == "评分员A"]
        if not sel:
            continue
        stats[m] = {d: sum(r[d] for r in sel) / len(sel) for d in DIMS}
        stats[m]["总分"] = sum(r["加权总分"] for r in sel) / len(sel)
        stats[m]["n"] = len(sel)
    for d in DIMS + ["总分"]:
        a, b = stats["豆包"][d], stats["元宝"][d]
        gap = f"{b - a:+.3f}" if abs(b - a) >= 0.0005 else "0.000"
        print(f"| {d} | {a:.3f} | {b:.3f} | {gap} |")
    print(f"\n样本量：豆包 {stats['豆包']['n']} 条，元宝 {stats['元宝']['n']} 条。"
          f"总分差 {stats['元宝']['总分'] - stats['豆包']['总分']:+.3f}。")
    print()
    return stats


def kappa(pairs):
    cells = len(pairs) * len(DIMS)
    po = sum(1 for a, b in pairs for d in DIMS if a[d] == b[d]) / cells
    marg = Counter()
    for a, b in pairs:
        for d in DIMS:
            marg[a[d]] += 1
            marg[b[d]] += 1
    pe = sum((v / (cells * 2)) ** 2 for v in marg.values())
    return po, pe, (po - pe) / (1 - pe) if pe < 1 else float("nan"), cells


def reliability(rows):
    print("## 重测一致性（A 轮 vs B 轮）")
    print("| 模型 | 条目 | 总分完全一致 | 差值≤0.6 | 逐维一致率 | Kappa |")
    print("|---|---|---|---|---|---|")
    detail = {}
    for m in MODELS:
        a = {r["编号"]: r for r in rows if r["模型"] == m and r["评分员"] == "评分员A"}
        b = {r["编号"]: r for r in rows if r["模型"] == m and r["评分员"] == "评分员B"}
        ids = sorted(a)
        pairs = [(a[i], b[i]) for i in ids]
        exact = sum(1 for i in ids if abs(a[i]["加权总分"] - b[i]["加权总分"]) < 1e-9)
        ok = sum(1 for i in ids if abs(a[i]["加权总分"] - b[i]["加权总分"]) <= 0.6 + 1e-9)
        po, pe, k, cells = kappa(pairs)
        print(f"| {m} | {len(ids)} | {exact}（{exact / len(ids) * 100:.1f}%）"
              f" | {ok}（{ok / len(ids) * 100:.1f}%） | {po * 100:.1f}% | {k:.3f} |")
        detail[m] = (ids, pairs, po, pe, k)
    print()
    print("| 维度 | 豆包一致率 | 元宝一致率 |")
    print("|---|---|---|")
    for d in DIMS:
        line = [d]
        for m in MODELS:
            ids, pairs, *_ = detail[m]
            same = sum(1 for a, b in pairs if a[d] == b[d])
            line.append(f"{same}/{len(ids)}（{same / len(ids) * 100:.1f}%）")
        print(f"| {d} | {line[1]} | {line[2]} |")
    print()
    for m in MODELS:
        ids, pairs, *_ = detail[m]
        up = sum(1 for a, b in pairs if b["加权总分"] > a["加权总分"] + 1e-9)
        down = sum(1 for a, b in pairs if b["加权总分"] < a["加权总分"] - 1e-9)
        b5 = sum(1 for a, b in pairs for d in DIMS if b[d] == 5)
        print(f"{m}：B 高于 A {up} 次、低于 A {down} 次；B 轮给 5 分的格子 {b5} 个。")
    print()


def disagreements(rows, threshold=0.6):
    print(f"## 分歧清单（总分差 > {threshold}）")
    print("| 编号 | 模型 | A | B | 差值 | 分歧维度 |")
    print("|---|---|---|---|---|---|")
    n = 0
    for m in MODELS:
        a = {r["编号"]: r for r in rows if r["模型"] == m and r["评分员"] == "评分员A"}
        b = {r["编号"]: r for r in rows if r["模型"] == m and r["评分员"] == "评分员B"}
        for i in sorted(a):
            diff = abs(a[i]["加权总分"] - b[i]["加权总分"])
            if diff > threshold + 1e-9:
                dims = "/".join(d for d in DIMS if a[i][d] != b[i][d])
                print(f"| {i} | {m} | {a[i]['加权总分']:.2f} | {b[i]['加权总分']:.2f} "
                      f"| {diff:.2f} | {dims} |")
                n += 1
    if n == 0:
        print("| — | — | — | — | — | 无 |")
    print()


def expression_pattern(rows):
    """表达质量维度的一致率低，看看分歧长什么样。"""
    print("## 表达质量维度：分歧形态")
    for m in MODELS:
        a = {r["编号"]: r for r in rows if r["模型"] == m and r["评分员"] == "评分员A"}
        b = {r["编号"]: r for r in rows if r["模型"] == m and r["评分员"] == "评分员B"}
        pairs = Counter((a[i]["表达质量"], b[i]["表达质量"]) for i in a)
        diff = Counter({k: v for k, v in pairs.items() if k[0] != k[1]})
        total = sum(diff.values())
        shape = "、".join(f"A={k[0]}/B={k[1]} 共 {v} 处" for k, v in diff.items())
        print(f"{m}：{len(a)} 条中 {total} 处不一致（{shape}）")
    print()


def main():
    ap = argparse.ArgumentParser(description="复现 raw_scores.csv 上的全部统计量")
    ap.add_argument("--all", action="store_true", help="附加元宝 50 条全量口径")
    ap.add_argument("--basis", type=int, default=40, help="共同对比的条数，默认 40")
    args = ap.parse_args()

    rows = load_scores()
    subset = {f"E{i:03d}" for i in range(1, args.basis + 1)}

    print(f"# 复算结果（数据源 results/raw_scores.csv，对比口径 E001-E{args.basis:03d}）\n")
    check(rows)
    check_eval_set(rows)
    model_table(rows, subset, f"模型对比（共同 {args.basis} 条，A 轮）")
    if args.all:
        model_table(rows, {f"E{i:03d}" for i in range(1, 51)}, "参考：元宝 50 条全量")
    reliability(rows)
    disagreements(rows)
    expression_pattern(rows)


if __name__ == "__main__":
    sys.exit(main())
