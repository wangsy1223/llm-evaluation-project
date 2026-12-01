# 大模型多维度评测项目

> 面向 AI 产品评测岗的作品集项目。通过设计 rubric、构建评测集、双人独立打分、一致性检验与模型对比，产出一套可复现的评测流程与结论。

## 一句话成果

<!-- 完成后替换：用一句话说清做了什么、覆盖多大、得出什么结论。示例：搭建 5 维度评测体系，评测 3 个模型 × 100 条样本，双人一致性 Kappa 0.78，发现模型在边界指令上差异显著。 -->

待完成后填写。

## 关键数据

| 指标 | 数值 |
|---|---|
| 评测维度数 | 待填 |
| 评测样本数 | 待填 |
| 待测模型数 | 待填 |
| 评分员数 | 待填 |
| 双人一致性（Cohen's Kappa） | 待填 |
| 最有价值的结论 | 待填 |

## 方法

1. **Rubric 设计**：定义评分维度、权重与 1-5 分锚点 → [rubric.md](rubric.md)
2. **评测集构建**：覆盖正常/边界/诱导场景，埋入 golden set → [eval_set.csv](eval_set.csv)
3. **双人独立打分**：背靠背评分，记录分数、评分员与打分理由 → [results/raw_scores.csv](results/raw_scores.csv)
4. **一致性检验**：计算 Cohen's Kappa，讨论并修订分歧 → [results/consistency.csv](results/consistency.csv) / [results/analysis.md](results/analysis.md)
5. **模型对比**：按维度聚合，分析差异与失败案例 → [report.md](report.md)

## 结论

<!-- 完成后替换：3 条可复述的结论，每条都要能被数据支撑。 -->

待完成后填写。

## 目录结构

```
.
├── README.md              # 本文件：项目门面
├── rubric.md              # 评分维度与 1-5 分锚点
├── eval_set.csv           # 评测集
├── results/
│   ├── raw_scores.csv     # 双人原始打分（含打分理由）
│   ├── consistency.csv    # 一致性检验结果
│   └── analysis.md        # 分歧归因与失败案例分析
├── prompts/               # Prompt 工程模板库
└── report.md              # 完整评测报告
```

## 状态

- [x] 项目初始化
- [x] Rubric 设计（已迭代至 v2，见 rubric.md）
- [x] 试评校准（10 条双人试评，2 处分歧，已据此修订锚点）
- [x] 评测集构建（50 条 = 新增 40 + 试评 10 并入；正常 26 / 边界 15 / 诱导 9，含 15 条 golden set）
- [ ] 双人打分（正式评测集，模板见 results/raw_scores.csv，待跑清单见 run_list.md）
- [ ] 一致性检验
- [ ] 模型对比与报告
