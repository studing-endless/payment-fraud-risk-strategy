# 支付反欺诈与风控策略分析

**Payment Fraud Detection & Risk Strategy Analytics**

基于 IEEE-CIS 的 590,540 笔带标签支付交易，评估策略能识别多少欺诈笔数和金额、会打扰多少正常交易，以及这些结果能否跨时间维持。项目覆盖 SQL 风险画像、历史行为特征、规则对照、评分卡、LightGBM 和冻结策略复盘。

[**打开在线风控分析看板**](https://studing-endless.github.io/payment-fraud-risk-strategy/)

[项目报告 PDF](reports/支付反欺诈与风控策略分析报告.pdf) · [综合分析 Excel](excel/支付反欺诈综合风控分析-公开版.xlsx) · [看板截图](figures/dashboard-overview.png) · [复现说明](docs/reproduce.md) · [GitHub 发布指南](docs/github-release.md)

## 核心成果

- **相近召回率下减少 47.15% 正常误报。** 同一 OOT 窗口的既定工作点上，冻结 LGB-C 和规则 S2 的召回率分别为 39.51% 和 40.12%。正常误报从 8,250 笔降至 4,360 笔，欺诈金额覆盖由 20.34% 升至 33.37%。 [OOT 模型与规则](outputs/oot_model_results.csv)
- **Top 5% 累计 Lift 达到 7.1538。** 4,430 笔审核容量捕获 1,103 笔欺诈，覆盖 30.57% 的欺诈金额。 [OOT Lift](outputs/oot_lift_results.csv)
- **诊断评分卡共线性与方向一致性。** 原始 LR-C 到 BIN-20，最大 VIF 从 42.53 降至 4.40，正向 WOE 系数从 3 个减至 0 个。探索性 OOT 的欺诈金额覆盖从 14.25% 降至 10.55%，体现了可解释性与覆盖能力的取舍。 [VIF](outputs/vif_ranking.csv) · [BIN-20 对照](outputs/final_scorecard_oot.csv)

## 从样本到决策

```mermaid
flowchart LR
  A["IEEE-CIS 交易与身份表"] --> B["MySQL 关联、画像与历史窗口"]
  B --> C["Train 开发规则、拟合 WOE 与模型"]
  C --> D["Valid 选择工作点和阈值"]
  D --> E["OOT 冻结验证与 Top-K"]
  C --> F["评分卡 VIF 与方向约束"]
  E --> G["PSI、CSI 与风险分组"]
  F --> H["报告、工作簿与看板"]
  G --> H
```

| 时间窗口 | 交易笔数 | 相对秒条件 | 用途 |
| --- | ---: | --- | --- |
| Train | 413,378 | `TransactionDT < 10438003` | 正式画像、规则、分箱与拟合 |
| Valid | 88,581 | `10438003 ≤ TransactionDT < 13151880` | 选择阈值与工作点 |
| OOT | 88,581 | `TransactionDT ≥ 13151880` | 固定策略跨时间评估 |

两张原表分别检查 TransactionID 唯一性，以交易表为左表关联设备。全量关联 144,233 笔（24.42%），有 20,663 笔欺诈。早期全量画像使用了已知标签，正式开发阶段使用 Train 标签，阈值只使用 Valid 结果。

工具包括 MySQL 8、Python、pandas、scikit-learn、LightGBM、Matplotlib 和静态 HTML/JS。 [IEEE-CIS 数据页](https://www.kaggle.com/competitions/ieee-fraud-detection/data) · [字段与分析口径](docs/analysis-reference.md)

## SQL 画像与历史特征

Train 中 C 类产品欺诈率最高，为 11.17%。W 类欺诈率为 2.08%，却集中 64.47% 的欺诈金额。产品、金额、卡类型、设备和邮箱覆盖从不同角度解释交易频率与资金风险。

代理主体比较 card1、card1–card6、card1–card6 加 addr1 三种键。在 358,264 笔 C 共同样本上，C 方案最大组为 4,080 笔，A 为 10,129 笔。C 覆盖 Train 的 86.67%。窗口严格排除同秒和未来交易，以过去 1 小时和 24 小时的交易笔数、24 小时累计金额、均值和金额比值加代理可用性，共形成六项特征。代理键可能合并不同主体或拆分同一主体。 [分析 SQL](sql/analysis.sql) · [代理方案对照图](figures/05_proxy.png)

![Train 产品欺诈率与欺诈金额集中度](figures/02_product_risk.png)

## 规则、模型与工作点

R001 为 C 类信用卡交易。R002 为 W 类且金额至少 200。R003 为移动设备。R004 为 1 小时内历史至少 4 笔。S1 使用 R001，S2 合并 R001、R003，S3 和 S4 分别在 S2 增加 R004 和 R002，S5 取 R001 与 R003 的交集。OOT 的 S4 覆盖 73.90% 欺诈金额，同时触发 24.52% 的正常误伤。 [Train 组合规则](sql/strategy_evaluation_train.csv) · [跨时间规则权衡图](figures/08_rule_tradeoff.png)

| 模型 | Valid AUC | OOT AUC | OOT AP | OOT Recall | OOT FPR | OOT 欺诈金额覆盖 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LR-A | 0.7366 | 0.7410 | 0.1402 | 31.04% | 4.91% | 13.78% |
| LR-B | 0.7365 | 0.7415 | 0.1402 | 30.88% | 4.83% | 13.86% |
| LR-C | 0.7562 | 0.7546 | 0.1355 | 30.59% | 5.45% | 14.25% |
| LGB-A | 0.8350 | 0.7994 | 0.2410 | 38.66% | 5.04% | 31.87% |
| LGB-B | 0.8323 | 0.7988 | 0.2423 | 39.28% | 4.98% | 33.25% |
| LGB-C | 0.8382 | 0.8042 | 0.2422 | 39.51% | 5.10% | 33.37% |

A 使用 15 个业务字段，B 加代理可用性，C 加五项历史行为。LGB-C 相比 LGB-A 在 OOT 的 AUC 增加 0.0048，欺诈金额覆盖增加 1.50 个百分点。LGB-C 的 OOT AP 略低于 LGB-B，LR-C 的 OOT AP 和召回也低于 LR-A，增量随模型与工作点变化。 [Valid LR](outputs/logistic_results.csv) · [Valid LGB](outputs/lightgbm_results.csv) · [OOT 汇总](outputs/oot_model_results.csv) · [特征增量图](figures/11_feature_increment.png)

### 三段式冻结策略与审核容量

在 Valid 的 ROC 工作点中，按正常直接拒绝率 1%、正常总打扰率 5% 两条模拟上限分别最大化 Recall。LGB-C 的预测概率低于 `0.086682547208175` 放行，达到 `0.2682178602934613` 模拟拒绝，中间进入二次验证。OOT 使用原冻结阈值，直接拒绝率 **0.9603%**，满足 1% 上限；总打扰率 **5.0995%**，超过 5% 上限。

Top-K 以全部交易计审核量，FPR 以全部正常交易计影响。OOT Top 1%、5%、10%、20% 的累计 Lift 分别为 13.6202、7.1538、4.8422、3.2337。 [冻结阈值](outputs/strategy_thresholds.json) · [Valid 策略](outputs/risk_strategy_valid.csv) · [OOT 策略](outputs/risk_strategy_oot.csv) · [Top-K 汇总](outputs/oot_lift_results.csv)

![Valid 与 OOT 的正常交易约束](figures/15_strategy_constraints.png)

### 评分卡与风险监控

22 个候选字段在 Train 拟合 WOE 和 IV，Logistic 使用 PDO 转分。原 LR-C 的 WOE 输入存在共线性和正向系数。对比两种迭代 VIF 筛选、非正斜率约束和 0.5%、1%、2% 低频合并，BIN-20 获得 12 个有效字段和更一致的风险方向。其 OOT 属于探索性跨时间评价，预测表现有取舍。 [IV](outputs/iv_ranking.csv) · [VIF](outputs/vif_ranking.csv) · [分箱实验](outputs/binning_experiment_results.csv)

LGB-C 分数 PSI 在 Train→Valid、Train→OOT、Valid→OOT 分别为 **0.004419、0.004362、0.004233**。在这三组比较中，仅 Valid→OOT 的 21 项单变量 CSI 均低于 0.1，最大值为 0.078408。相对于 Train，card1 的 Valid 和 OOT CSI 分别为 0.106746 和 0.134361，card5 分别为 0.161330 和 0.156289，显示这两个变量相对训练期存在分布变化。 [公开监控看板](https://studing-endless.github.io/payment-fraud-risk-strategy/dashboard/#5) · [CSI 汇总](outputs/csi_ranking.csv)

Valid→OOT 的 AUC 从 0.8382 降至 0.8042。固定风险箱 6 的实际欺诈率从 1.55% 升至 2.18%，最高风险箱从 20.68% 降至 18.11%。业务群体风险变化为可能的概念漂移提供间接证据，联合特征分布与标签机制仍有待进一步核查。 [风险箱汇总](outputs/risk_bin_drift.csv) · [监控复盘](reports/风险监控复盘.md)

## 查看与运行

<img src="figures/dashboard-overview.png" alt="支付风控工作台总览，展示正常误报与金额覆盖、OOT 策略散点图、风险分流和跨期风险表现" width="1100">

[查看三段式策略页截图](figures/dashboard-strategy.png)

首页可直接比较 OOT 既定工作点、Train 产品风险集中度及策略分流。进入各模块可切换评估窗口、规则、模型与审核指标，查看跨期对照及评分卡诊断明细。

克隆或下载仓库后，直接打开 [dashboard/index.html](dashboard/index.html) 即可离线交互查看六个模块。主要图表读取已公开的汇总结果，模型曲线可在模型页展开查看。在 PowerShell 中可用以下命令打开。

```powershell
Start-Process .\dashboard\index.html
```

项目已公开发布。查看、重训、冻结核验和完整报告生成各有所需的环境与文件。 [部署记录](https://github.com/studing-endless/payment-fraud-risk-strategy/actions/workflows/pages.yml) · [复现说明](docs/reproduce.md) · [发布指南](docs/github-release.md)

## 目录

```text
payment-fraud-risk-strategy/
├─ .github/workflows/  GitHub Pages 手动发布
├─ config/             模拟约束、数据库配置示例与公开清单
├─ dashboard/          公开汇总与六模块页面
├─ docs/               源文件映射、复现、核对与发布说明
├─ excel/              公开汇总工作簿
├─ figures/            结果图表和看板截图
├─ outputs/            允许发布的汇总结果
├─ reports/            正式 PDF 与风险监控复盘
├─ sql/                MySQL 画像、窗口、规则与质量检查
├─ src/                分析、冻结核验、制表制图与发布脚本
└─ tests/              历史窗口与浏览器检查
```

## 局限与数据条款

项目使用相对交易时间和单个竞赛样本。模拟阈值不能外推为生产拒绝标准，欺诈金额覆盖也不能直接推算挽损。早期已知标签探索、已查看 OOT 的评分卡修订和小样本波动限制了结论。竞赛文件从 Kaggle 获取，公开仓库只包含代码、聚合指标和经筛选的展示材料。数据限制和竞赛代码分享条件见相关条款。 [Kaggle 竞赛规则](https://www.kaggle.com/competitions/ieee-fraud-detection/rules) · [项目公开范围](docs/github-release.md#数据与代码分享条款)
