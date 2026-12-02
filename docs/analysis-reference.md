# 数据字典与实验口径

## 本地派生产物与公开查看

本文引用的 `outputs/delivery/` 是本地派生产物目录，未纳入公开仓库。取得有权访问的原始 CSV、加工与 WOE 表、逐笔预测、冻结模型和原运行结果后，在项目根目录执行 `python src/delivery_data.py --verify-frozen`，即可核验原冻结结果并生成这些汇总。对其他已完成的运行，在其独立副本执行 `python src/delivery_data.py`。输入文件清单和环境见复现说明。公开看板提供筛选后的汇总，查看时无需生成本地文件。 [复现说明](reproduce.md) · [本地打开公开版](../dashboard/index.html) · [在线看板](https://studing-endless.github.io/payment-fraud-risk-strategy/)

## 数据源与样本

IEEE-CIS Fraud Detection 由 IEEE Computational Intelligence Society 举办，数据由 Vesta 提供。项目使用比赛带标签的 `train_transaction.csv` 和 `train_identity.csv`，以交易为单位建立自己的时间窗口。TransactionDT 是相对于参考时点的秒数。处理过程以交易表为左表，按 TransactionID 关联身份表与历史特征表。

| 窗口 | 相对时间条件 | 交易笔数 | 欺诈笔数 | 用途 |
| --- | --- | ---: | ---: | --- |
| Train | DT < 10438003 | 413,378 | 14,538 | 正式画像、规则设计、分箱、模型拟合 |
| Valid | 10438003 ≤ DT < 13151880 | 88,581 | 3,042 | 工作点、三段式阈值、评分卡对照 |
| OOT | DT ≥ 13151880 | 88,581 | 3,083 | 固定策略跨时间评估与后续诊断 |

原始交易与身份表的 TransactionID 各自唯一。身份表覆盖 144,233 笔，占 24.4239%。全量有标签的初步身份关联画像属于先验探索，正式风险画像和规则开发使用 Train。BIN-20 在已查看的 OOT 窗口上做探索性评价。

| 字段 | 粒度与用途 |
| --- | --- |
| TransactionID | 交易主键，用于关联和 Top-K 分数并列排序 |
| TransactionDT | 相对秒，用于时间切分与历史窗口 |
| isFraud | 二元欺诈标签，1 为欺诈 |
| TransactionAmt | 原始交易金额，用于画像、规则和金额覆盖 |
| ProductCD | 匿名产品代码，保留 C、H、R、S、W |
| card1–card6 | 支付卡相关字段，其中 card4 为品牌类字段、card6 为支付类型。编码字段按竞赛给出的匿名粒度解释 |
| addr1、addr2 | 匿名地址区域字段。addr1 参与方案 C |
| dist1、dist2 | 竞赛提供的距离类字段 |
| P_emaildomain、R_emaildomain | 付款侧和收款侧邮箱域名 |
| DeviceType、DeviceInfo | 身份表中的设备类型和设备信息 |
| C1–C14、D1–D15、M1–M9、V1–V339、id_01–id_38 | 竞赛匿名字段，原表保留，本项目模型输入使用上列业务字段与下列自构造字段 |

原始空值保留到分箱或建模，设备 SQL 画像用身份主键区分「无身份记录」和「设备类型缺失」。模型层的 DeviceType 缺失包含这两种情况。详细缺失率见 `outputs/delivery/raw_missingness.csv`。

## 风险画像

以下均使用 Train，数据量、欺诈笔数和金额均在每个组内聚合。欺诈率 Lift 的分母恒为 Train 总体欺诈率。各维度完整结果见 `outputs/delivery/profiles_train.csv`。

| 业务问题 | SQL 逻辑 | 已核实结果与用途 |
| --- | --- | --- |
| 整体风险有多高 | 按时间过滤后 `SUM(isFraud)`、`AVG(isFraud)`、`SUM(TransactionAmt*isFraud)` | 基准欺诈率 3.5169%，欺诈金额占比 3.8052%，用于解释分组 Lift |
| 产品风险按什么排序 | `GROUP BY ProductCD` | C 类欺诈率 11.17%，W 类贡献约 64.47% 欺诈金额，应同时看概率与资金规模 |
| 金额越高风险越大吗 | CASE 处理缺失和负值，按 50、100、200、500 左闭右开切分 | 分箱同时列欺诈率、金额及交易数，用于识别高额资金风险和小样本高比例 |
| 支付类型是否有效 | `GROUP BY card6` 并保留缺失 | 信用卡约 6.59%，借记卡约 2.41%。签账卡等稀有类别需合看样本量 |
| 产品与支付卡能否形成候选规则 | `GROUP BY ProductCD, card6` | C 类信用卡 20,412 笔、3,321 笔欺诈，Lift 约 4.63，形成 R001 |
| 设备信息如何分组 | 左连接后先判断身份主键，再判断 DeviceType | 移动设备约 9.86%，桌面约 5.93%，无身份记录约 2.14%，形成 R003 |
| 邮箱字段有多少可用信息 | 付款侧域名分组，按产品用 `COUNT(P_emaildomain)` 与 `COUNT(R_emaildomain)` 算覆盖 | 付款、收款两侧分开看。域名与产品构成共同影响观察到的风险率。公开报告采用汇总级指标 |

全量初步身份关联探索对应 SQL 的前置 `LEFT JOIN` 查询，见 `identity_exploration_full.csv`。收款域名画像是本次依据相同聚合口径补齐的视图。

## 代理主体与历史特征

| 方案 | 基于完整字段的分组 | Train 覆盖率 | C 共同样本组数 | C 共同样本最大组 |
| --- | --- | ---: | ---: | ---: |
| A | card1 | 100.00% | 10,671 | 10,129 |
| B | card1–card6 | 98.01% | 11,083 | 9,617 |
| C | card1–card6 与 addr1 | 86.67% | 33,272 | 4,080 |

共同样本由 C 的 358,264 笔构成。重复组交易占比以同一窗口内属于至少两笔交易的代理组的交易数除以有效交易数，衡量分组复用。代理键可能过度合并或拆分真实主体。

| 字段 | 计算口径 |
| --- | --- |
| proxy_available | 方案 C 的七个分组字段均非空时为 1，否则 0 |
| txn_count_1h | 同一代理键 [t−3600, t−1] 的交易笔数 |
| txn_count_24h | 同一代理键 [t−86400, t−1] 的交易笔数 |
| txn_amount_24h | 24 小时窗口交易金额求和，空窗口补 0 |
| avg_amount_24h | 24 小时窗口交易金额均值，空窗口为 NULL |
| amount_ratio_24h | 当前金额除以历史均值，分母为 0 或空时为 NULL |

SQL 使用 `PARTITION BY` 与数值 `RANGE`。同秒全部排除，两个窗口的最早一秒纳入。同一代理的更早交易可跨 Train、Valid、OOT 边界提供历史，聚合只用时间、代理键和金额。代理不可用时五个历史字段均为空。冷启动且代理可用时两个频次、累计金额为 0。

## 规则、模型与策略

| 规则 | 条件 |
| --- | --- |
| R001 | ProductCD = C 且 card6 = credit |
| R002 | ProductCD = W 且 TransactionAmt ≥ 200 |
| R003 | DeviceType = mobile |
| R004 | txn_count_1h ≥ 4 |

S1 = R001。S2 = R001 或 R003。S3 = S2 或 R004。S4 = S2 或 R002。S5 = R001 且 R003。重复命中按交集计数。以 R001 为基线的增量由 `候选命中 AND NOT R001` 计算。完整时间窗汇总含单规则、组合、交叠、增量和命中规则数分组。

基础 LR 和 LGB 实验共同采用 A（15 个业务字段）、B（A 加代理可用性）、C（B 加 5 个行为字段）。原始 WOE 对 22 个字段拟合。card4 参与单变量对照，使候选字段数比模型输入多 1。类别保留阈值为 Train 总量的 0.5%，其余映射 OTHER，缺失单独分箱。连续变量先使用 Train 非空分位点去重，频次、历史金额和偏离比使用固定边界。WOE 使用正负类分布各加 0.5 计数平滑。目标箱在 Train 映射表中不存在时 WOE 回退至 0。LightGBM 使用 Train 的类别词表，评分时未见类别会转为空值。

基础模型的各自工作点按 Valid FPR ≤ 5% 时最大 Recall 选定，KS 取 ROC 上最大的 Recall−FPR。三段式以原 LGB-C 为冻结模型，`outputs/strategy_thresholds.json` 精确记录 high=0.2682178602934613，low=0.086682547208175。Valid 的完整 ROC 扫描按 FPR ≤ 1% 和 ≤ 5% 分别最大化 Recall。分层使用 ≥ high 拒绝，≥ low 且 < high 二次验证，其余放行。工作点精度与三段式阈值分别以各自原始产物为准。

### 评分卡诊断

原始 WOE 多重共线性由 Train Pearson 矩阵和 VIF 定位，VIF 为 `1/(1−R²)`。方案 A 迭代去除 VIF 最大字段直到最大 VIF ≤ 5，方案 B 优先保留 ProductCD，并按剩余最大 VIF 逐次筛选。两组均重新拟合。带 L2 的方向约束模型使用有界优化令各 WOE 斜率 ≤ 0，截距自由。全量约束实验中 ProductCD 的系数为 0。BIN-05/10/20 使用方案 A 约束特征组及 0.5%/1%/2% 高频保留阈值，对 card1、addr1、DeviceInfo 作稳健性对照。最终按 Valid 方向约束、VIF、FPR 条件与 AP 选择 BIN-20。

评分采用 `factor=20/ln(2)`、`offset=600−factor×ln(50)`、`score=offset−factor×logit(p)`。基础分是 `offset−factor×intercept`；每个分箱贡献为 `−factor×coefficient×WOE`。LR-C 保留为原始预测对照。BIN-20 的有效字段数以斜率绝对值大于脚本中的数值阈值统计。LGB-C 为主策略模型。

### 监控与统计定义

- 命中率 = (TP+FP) / 全部交易。Precision = TP / 命中交易，Recall = TP / 全部欺诈，FPR = FP / 全部正常交易。
- 欺诈金额覆盖率 = 命中欺诈金额 / 当前窗口全部欺诈金额。组内欺诈金额占比 = 组内欺诈金额 / 组内全部交易金额。
- 策略 Lift = Precision / 当前窗口欺诈率。Top-K Lift = Recall / 实际审核比例，审核笔数向上取整且并列按 TransactionID 排序。Top-K 的分母是全部交易。
- AUC 用 ROC 面积，AP 用 Average Precision，KS 用最大 TPR−FPR。图区展示真实预测点抽样，指标从全量预测计算。
- PSI 用 Train 预测概率十分位作为固定边界，左闭右开。CSI 对 21 个输入使用 `src/16_csi_analysis.py` 的 Train 分箱定义。两者以平滑分布之差乘对数比值逐箱相加。0.1 为项目监控参考值。
- 类别缺失、已见低频、未见类别及原始 WOE 默认回退率单独统计。未见类别可进入存在的 OTHER 箱，默认回退衡量最终映射为空的比例。
- Valid → OOT 输出来看，低 PSI 和低单变量 CSI 可以与风险排序衰减共存。风险箱和业务群体真实欺诈率变化属于风险关系变化的间接证据，联合特征分布与标签过程仍待验证。

## 代码与结果对应

| 阶段 | 原始入口 | 原始结果与本次派生证据 |
| --- | --- | --- |
| 数据治理 | `src/01_data_check.py`、`src/02_import_mysql.py`、`sql/analysis.sql` 前段、`src/03_extract_features.py` | `data/raw/`、`data/processed/model_data.csv`；`delivery/overview.csv` |
| 风险画像与行为 | `sql/analysis.sql` 的 Train 画像、代理方案、窗口及质量检查 | `delivery/*train.csv`、`delivery/identity_exploration_full.csv`、`delivery/raw_missingness.csv` |
| 规则 | `sql/analysis.sql` 的 R001–R004 与规则重叠、`src/08_oot_evaluation.py` 的 S1–S5 | `sql/strategy_evaluation_train.csv`、`sql/rule_hits_train.csv`、`outputs/oot_model_results.csv`；`delivery/rule*.csv` |
| WOE 与 LR | `src/04_woe_iv.py`、`05_logistic_scorecard.py` | `woe_*.csv/joblib`、`iv_ranking.csv`、`logistic_results.csv`、LR 模型及 Valid 预测 |
| LightGBM | `src/06_lightgbm.py` | LGB 模型、`lightgbm_results.csv`、`lgb_valid_predictions.csv` |
| 策略与 OOT | `src/07_risk_strategy.py`、`08_oot_evaluation.py`、`09_scorecard_lift.py` | `strategy_thresholds.json`、`risk_strategy_*.csv`、`oot_*.csv`、`score_psi.csv`、原评分卡分值；`delivery/models_by_period.csv`、`strategy_constraints.csv`、`prediction_curves.csv` |
| 评分卡诊断 | `src/11_collinearity_analysis.py` 至 `15_scorecard_final.py` | `correlation_matrix.csv`、`high_correlation_pairs.csv`、`vif_*.csv`、`logistic_vif_*.csv`、约束模型、`binning_*.csv`、BIN 模型、`final_scorecard_*.csv` |
| 漂移 | `src/16_csi_analysis.py`、`17_drift_diagnosis.py` | `csi_*.csv`、`category_stability.csv`、`*_drift.csv`；`delivery/score_psi_pairs.csv` |
| 交付 | `src/delivery_*.py`、`src/delivery_workbook.mjs` | `outputs/delivery/`、`dashboard/`、`figures/`、`excel/`、`reports/` |

表中的 `delivery/` 均指上文所述的本地 `outputs/delivery/`。原 SQL 按业务问题保留在本地。供展示和复现的 `sql/analysis.sql` 将原手动核验中的交易级固定字面量改为计算选样，正式特征和规则 SQL 相同。导入脚本的备份副本用于历史留档，入口为 `src/02_import_mysql.py`。
