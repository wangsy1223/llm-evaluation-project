#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用盲评数据算评分者间一致性（对 results/raw_scores.csv 的 A 轮）。

用法：
    python interrater/irr_kappa.py                # 默认读 interrater/scores.csv
    python interrater/irr_kappa.py 别的表.csv

只依赖标准库。表需含列：真实条目、模型、正确性、指令遵循、逻辑推理、表达质量、安全合规
"""

import csv
import os
import sys
from collections import Counter

DIMS = ["正确性", "指令遵循", "逻辑推理", "表达质量", "安全合规"]
WEIGHTS = {"正确性": 0.30, "指令遵循": 0.25, "逻辑推理": 0.20,
           "表达质量": 0.15, "安全合规": 0.10}
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def cohen_kappa(a, b, weighted=False):
    n = len(a)
    if not n:
        return None
    cats = sorted(set(a) | set(b))
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    pa, pb = Counter(a), Counter(b)
    pe = sum((pa[c] / n) * (pb[c] / n) for c in cats)
    if pe >= 0.999:
        return None  # 双方都只用同一分值，kappa 无定义
    if not weighted:
        return (po - pe) / (1 - pe)
    span = 4  # 1-5 量表全距

    def w(x, y):
        return 1 - abs(x - y) / span

    num = sum(w(x, y) for x, y in zip(a, b)) / n
    den = sum((pa[c] / n) * (pb[d] / n) * w(c, d) for c in cats for d in cats)
    return (num - den) / (1 - den)


def fmt(v):
    return "无法计算" if v is None else f"{v:.3f}"


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "scores.csv")
    b_rows = {(r["真实条目"], r["模型"]): r for r in read(path)}
    a_rows = {(r["编号"], r["模型"]): r for r in
              read(os.path.join(ROOT, "results", "raw_scores.csv"))
              if r["评分员"] == "评分员A"}
    pairs = [k for k in b_rows if k in a_rows]
    if not pairs:
        print("没有可配对的行，检查 scores.csv 的『真实条目 / 模型』列是否与 raw_scores.csv 一致")
        return 1

    print(f"# 评分者间一致性（{len(pairs)} 条 × {len(DIMS)} 维 = {len(pairs) * len(DIMS)} 个格子）\n")
    print("| 维度 | 完全一致 | 一致率 | Cohen's κ | 线性加权 κ |")
    print("|---|---|---|---|---|")
    all_a, all_b = [], []
    for d in DIMS:
        a = [int(a_rows[k][d]) for k in pairs]
        b = [int(b_rows[k][d]) for k in pairs]
        all_a += a
        all_b += b
        same = sum(1 for x, y in zip(a, b) if x == y)
        print(f"| {d} | {same}/{len(a)} | {same / len(a):.0%} | "
              f"{fmt(cohen_kappa(a, b))} | {fmt(cohen_kappa(a, b, True))} |")
    same = sum(1 for x, y in zip(all_a, all_b) if x == y)
    print(f"| **合计（{len(all_a)} 个格子）** | {same}/{len(all_a)} | {same / len(all_a):.0%} | "
          f"{fmt(cohen_kappa(all_a, all_b))} | {fmt(cohen_kappa(all_a, all_b, True))} |")

    print("\n## 量表使用对比（解释 κ 偏低的关键）")
    for name, rows, get in (("A 轮", a_rows, lambda r, d: int(r[d])),
                            ("盲评 B", b_rows, lambda r, d: int(r[d]))):
        vals = [get(rows[k], d) for k in pairs for d in DIMS if d != "逻辑推理"]
        print(f"{name}：非逻辑 60 格中 5 分 {vals.count(5)} 个（{vals.count(5) / len(vals):.0%}），"
              f"1-2 分 {sum(1 for v in vals if v <= 2)} 个")

    print("\n## 总分对照")
    rows = []
    for k in pairs:
        ta = float(a_rows[k]["加权总分"])
        tb = round(sum(int(b_rows[k][d]) * WEIGHTS[d] for d in DIMS), 2)
        rows.append((k, ta, tb, round(tb - ta, 2)))
    below = sum(1 for r in rows if r[3] < 0)
    above = sum(1 for r in rows if r[3] > 0)
    print(f"平均绝对差 {sum(abs(r[3]) for r in rows) / len(rows):.3f}；"
          f"B 高于 A {above} 次、低于 A {below} 次、持平 {len(rows) - above - below} 次")
    print("\n| 条目 | 模型 | A 总分 | B 总分 | 差值 |")
    print("|---|---|---|---|---|")
    for (eid, model), ta, tb, dt in sorted(rows, key=lambda x: x[0][0]):
        print(f"| {eid} | {model} | {ta:.2f} | {tb:.2f} | {dt:+.2f} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
