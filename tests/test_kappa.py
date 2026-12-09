#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""interrater/irr_kappa.py 的单元测试（纯标准库 unittest）。

跑法（任选）：
    python tests/test_kappa.py
    python -m unittest discover -s tests -v

为什么要有这些测试：κ 是全项目最容易算错的一个数——它修过一次口径错误
（早期用「合并边缘分布」算期望一致率，会系统性低估 κ），而错误版本在
真实数据上只是 0.198 变成另一个数，肉眼看不出来。这里用**手算的已知值**
把估计量钉住：任何改动只要破坏公式，下面的断言就会红。

期望值的来源都写在注释里，不引用本仓库的输出——否则就是自己验证自己。
"""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "interrater"))

from irr_kappa import cohen_kappa, read, DIMS  # noqa: E402


class TestCohenKappa(unittest.TestCase):
    """未加权 κ 的基本性质。"""

    def test_perfect_agreement_is_one(self):
        # 两人完全一致，且各自用满 5 个分值（边缘分布均匀 → pe=0.2，不是退化）
        a = [1, 2, 3, 4, 5] * 4
        self.assertAlmostEqual(cohen_kappa(a, a), 1.0, places=12)

    def test_chance_level_agreement_is_zero(self):
        # 2×2 完全交叉：一致 2/4=0.5，双方边缘各 0.5/0.5 → pe=0.5 → κ=0
        a = [1, 1, 2, 2]
        b = [1, 2, 1, 2]
        self.assertAlmostEqual(cohen_kappa(a, b), 0.0, places=12)

    def test_known_2x2_table(self):
        # 手算表：n=50，(a1,b1)=20 (a1,b2)=5 (a2,b1)=10 (a2,b2)=15
        # po=(20+15)/50=0.70；a 边缘 .5/.5，b 边缘 30/50=.6、20/50=.4
        # pe=0.5*0.6+0.5*0.4=0.50 → κ=(0.70-0.50)/(1-0.50)=0.40
        a = [1] * 25 + [2] * 25
        b = [1] * 20 + [2] * 5 + [1] * 10 + [2] * 15
        self.assertAlmostEqual(cohen_kappa(a, b), 0.40, places=12)

    def test_systematic_disagreement_is_minus_one(self):
        # 一条全 1 一条全 5，完全反向：po=0，边缘各 .5/.5 → pe=0.5 → κ=-1
        a = [1] * 5 + [5] * 5
        b = [5] * 5 + [1] * 5
        self.assertAlmostEqual(cohen_kappa(a, b), -1.0, places=12)

    def test_degenerate_returns_none(self):
        # 双方都只用一个分值：pe=1，κ 无定义 → None（不是 0，也不是 1）
        # 这正是"天花板效应让 κ 失真"的数学形态：量表饱和时 κ 会失灵
        self.assertIsNone(cohen_kappa([5] * 10, [5] * 10))

    def test_empty_returns_none(self):
        self.assertIsNone(cohen_kappa([], []))

    def test_symmetry(self):
        a = [1, 2, 2, 3, 4, 5, 5, 1]
        b = [1, 3, 2, 3, 4, 4, 5, 2]
        self.assertAlmostEqual(cohen_kappa(a, b), cohen_kappa(b, a), places=12)

    def test_bounds(self):
        # 随机数据上 κ 必落在 [-1, 1]
        import random
        rnd = random.Random(20261209)
        for _ in range(200):
            n = rnd.randint(2, 40)
            a = [rnd.randint(1, 5) for _ in range(n)]
            b = [rnd.randint(1, 5) for _ in range(n)]
            k = cohen_kappa(a, b)
            if k is None:
                continue
            self.assertGreaterEqual(k, -1.0 - 1e-12)
            self.assertLessEqual(k, 1.0 + 1e-12)


class TestWeightedKappa(unittest.TestCase):
    """线性加权 κ：近错扣得少，远错扣得多。"""

    def test_perfect_agreement_is_one(self):
        a = [1, 2, 3, 4, 5] * 4
        self.assertAlmostEqual(cohen_kappa(a, a, weighted=True), 1.0, places=12)

    def test_weighted_known_value_is_one_third(self):
        # 手算（w = 1 - |x-y|/4，三档距离同时出现）：
        #   a=[1,2,3,4], b=[2,3,4,5]，全部差 1 档 → num = 1-1/4 = 0.75
        #   Σ|c-d| = 24（c∈{1..4}, d∈{2..5}），den = 1 - 24/64 = 0.625
        #   κ = (0.75-0.625)/(1-0.625) = 1/3
        # 这条专门钉「线性」这个形式：同数据换成二次权重 w=1-(d/4)^2 会得 0.714，
        # 差 0.38，改成任何一种别的加权函数都会红。
        a = [1, 2, 3, 4]
        b = [2, 3, 4, 5]
        self.assertAlmostEqual(cohen_kappa(a, b, weighted=True), 1 / 3, places=12)

    # 注：span（1-5 量表的全距）不单独测。代入 κ=(num-den)/(1-den) 后
    # w 里的 1/span 会被整体约掉，κ 与 span 取值无关——把它从 4 改成 5 是
    # 等价变异，输出一模一样，测了也没有信息量。

    def test_weighted_above_unweighted_for_near_miss(self):
        # 全部差 1 档：未加权 κ 为负，加权后应明显更高（近错不该等同于远错）
        a = [1, 2, 3, 4] * 5
        b = [2, 3, 4, 5] * 5
        raw = cohen_kappa(a, b)
        wtd = cohen_kappa(a, b, weighted=True)
        self.assertLess(raw, 0.0)
        self.assertGreater(wtd, raw)

    def test_max_disagreement_is_minus_one(self):
        # 差 4 档时权重 w=1-4/4=0，与完全反向同价 → κ=-1
        a = [1] * 5 + [5] * 5
        b = [5] * 5 + [1] * 5
        self.assertAlmostEqual(cohen_kappa(a, b, weighted=True), -1.0, places=12)

    def test_weighted_symmetry(self):
        a = [1, 2, 3, 4, 5, 1, 2, 3]
        b = [2, 3, 3, 5, 4, 1, 1, 3]
        self.assertAlmostEqual(cohen_kappa(a, b, weighted=True),
                               cohen_kappa(b, a, weighted=True), places=12)


class TestOnRealData(unittest.TestCase):
    """真实数据回归：钉住已发布数字，防止估计量被悄悄改坏。"""

    @classmethod
    def setUpClass(cls):
        b_rows = {(r["真实条目"], r["模型"]): r for r in
                  read(os.path.join(ROOT, "interrater", "scores.csv"))}
        a_rows = {(r["编号"], r["模型"]): r for r in
                  read(os.path.join(ROOT, "results", "raw_scores.csv"))
                  if r["评分员"] == "评分员A"}
        pairs = [k for k in b_rows if k in a_rows]
        cls.n_pairs = len(pairs)
        cls.all_a = [int(a_rows[k][d]) for k in pairs for d in DIMS]
        cls.all_b = [int(b_rows[k][d]) for k in pairs for d in DIMS]

    def test_pair_count(self):
        # 15 条盲评应全部能配对；少一条说明对照表的编号或模型名被改了
        self.assertEqual(self.n_pairs, 15)
        self.assertEqual(len(self.all_a), 15 * len(DIMS))

    def test_published_kappa_0198(self):
        # README / results/interrater.md 的头条数字：合计 κ = 0.198
        self.assertAlmostEqual(cohen_kappa(self.all_a, self.all_b), 0.198, places=3)

    def test_published_agreement_49pct(self):
        # 逐维一致率 49%（README 关键数据表）
        same = sum(1 for x, y in zip(self.all_a, self.all_b) if x == y)
        self.assertEqual(round(same / len(self.all_a) * 100), 49)

    def test_weighted_kappa_is_higher(self):
        # 近错居多时，加权 κ 应高于未加权——报告里也据此说明分歧的性质
        wtd = cohen_kappa(self.all_a, self.all_b, weighted=True)
        self.assertGreater(wtd, cohen_kappa(self.all_a, self.all_b))


class TestScriptSmoke(unittest.TestCase):
    """端到端：脚本能跑通并返回 0（不校验输出内容，那是 analysis.py 的活）。"""

    def test_main_returns_zero(self):
        import io
        import contextlib
        import irr_kappa
        old = sys.argv
        sys.argv = ["irr_kappa.py"]
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = irr_kappa.main()
        finally:
            sys.argv = old
        self.assertEqual(code, 0)
        self.assertIn("评分者间一致性", buf.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
