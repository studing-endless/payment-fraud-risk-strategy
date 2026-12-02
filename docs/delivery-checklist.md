# 工程化交付与验收清单

## 交付文件

| 交付物 | 项目相对路径 | 内容 |
| --- | --- | --- |
| 正式报告 | `reports/支付反欺诈与风控策略分析报告.pdf`、同名 `.docx` | 十二章中文报告，可编辑 Word 源文件 |
| 风险监控复盘 | `reports/风险监控复盘.md` | 约束命中、分布稳定性与群体风险关系变化 |
| Excel | `excel/支付反欺诈综合风控分析-公开版.xlsx`、`excel/支付反欺诈综合风控分析.xlsx` | 公开汇总版与本地完整版。公开版有 14 个主题表、筛选、条件格式及两个原生图表 |
| 交互看板 | `dashboard/index.html` 与 `data-public.js`；`dashboard/local.html` 与 `data.js` | 公开版和本地完整版均可离线访问六个模块 |
| 可视化 | `figures/01_data_split.png` 到 `22_segment_drift.png` | 22 项分析主题、23 个 PNG，Valid 与 OOT ROC、PR、KS 分页，另有两张看板截图 |
| 扩展证据 | `outputs/delivery/` | 15 份派生 CSV，包含补齐画像、全量规则汇总、固定策略复核、推理曲线与三组 PSI |
| 展示与复现 | `README.md`、`requirements.txt`、`config/mysql.env.example`、`docs/reproduce.md` | 求职展示、依赖、数据库配置和各阶段运行步骤 |
| 口径与差异 | `docs/analysis-reference.md`、`docs/reconciliation.md` | 原始文件和各实验阶段映射、字段字典、指标定义、差异记录 |
| 脚本与验收 | `sql/analysis.sql`、`src/delivery_*`、`src/export_report_pdf.ps1`、`tests/` | 数据汇总、材料生成、历史窗口和看板验收 |
| 发布准备 | `config/release-files.txt`、`.gitignore`、`.gitattributes`、`.github/workflows/pages.yml`、`docs/github-release.md` | 精确发布范围、暂存检查和手动 Pages 工作流 |

## 实际验收

| 检查 | 结果 |
| --- | --- |
| 原始文件完整性 | 最新核对的 58 个基线文件中有 57 个 SHA-256 一致。本地草稿 `sql/ooo.sql` 与基线不同，保留当前版本。公开验证使用独立的 `sql/analysis.sql` |
| 交易粒度与时间 | 原始交易、身份、加工交易的 TransactionID 唯一；关联 144,233 笔；Train 413,378、Valid 88,581、OOT 88,581；切点 10,438,003 和 13,151,880 |
| MySQL 8.0.46 端到端 | 独立本机实例导入 590,540 笔交易及 144,233 条身份，运行完整 SQL，导出 590,540 笔、25 个字段。按 TransactionID 对照原归档通过，数值按容差比较。五项特征质量检查均为零 |
| 同秒与历史窗口 | 用 SQLite 执行原特征表 SQL。夹具验证纳入一小时、一天端点，以及距当前 1 秒的历史，排除同秒及未来交易。全量 590,540 笔代理标记、两档频次精确匹配；三个金额类特征最大绝对差均低于 4×10⁻¹¹ |
| 规则 | 120,271 行原导出标志逐笔相符，命中条数缺失 1 行；全量 Train 的 S1–S5 及 OOT 已存结果复算相符；Valid 按同一规则条件重算 |
| 模型与策略 | 保存的 Valid 预测、六组冻结 OOT 推理与原 AUC、AP、KS、工作点结果相符。Top 1%、5%、10%、20% 的 OOT Lift 与覆盖校验通过。阈值完整精度和 Valid ROC 选点一致 |
| OOT 约束 | 直接拒绝 0.9603%，满足 1%；总打扰 5.0995%，超过 5%；传递至图表、看板、Excel、报告和 README |
| 评分卡 | 原始 LR-C 与 BIN-20 各 88,581 笔分值逐笔核对，最大绝对误差均约 1.14×10⁻¹³ 分；BIN-20 斜率均非正 |
| 看板 | 在项目子路径通过本机 HTTP 测试公开版及两个下载链接。Edge 实测桌面 1440px、手机 390px、六个模块和 16 个下拉控件。本地完整版也通过文件地址测试 |
| Excel | Microsoft Excel 只读打开公开版，确认 14 个工作表，策略页 4 个原生筛选表，C8 显示 0.9603%，C9 显示 5.0995% 并有条件格式。确认所有工作表冻结在 A6、两个原生图表及汇总页预览 |
| 报告 | Microsoft Word 生成最终七页 PDF。对 Poppler 渲染逐页核对标题、表格、图表和页码，并检查 S2 对照与两项 OOT 影响率 |
| 发布准备 | 88 个显式文件。核对文字、文档元数据、48 个相对链接、干净的暂存区及提交历史，验证从清单构建 17 文件的 Pages 站点。原始数据、逐笔衍生产物、模型、学习记录、完整版看板和工作簿均留在本地 |

## 未验证的环节与局限

- 本轮基于冻结结果，完整重训与新建 Python 环境属于复现路径。当前机器 LightGBM 3.x 通过已保存的 Booster 文本读取原 4.x 决策树，scikit-learn 版本警告和处理见差异记录。
- GitHub 远程仓库、推送和在线 Pages 部署留待发布者审核后操作。项目根目录尚未初始化 Git。
- 展示数据来自单份竞赛样本与模拟业务约束。全量初步画像接触过标签，后续评分卡诊断使用已查看的 OOT。漂移结论限于间接证据，无法由这些数据推导生产收益、验证通过率或真实挽损。
- Kaggle 第 7 节限制竞赛数据再分发，第 8 节说明公开代码条件。发布候选仍以本项目所有人最终审查为准。 [竞赛规则](https://www.kaggle.com/competitions/ieee-fraud-detection/rules)

## 本地运行

直接打开 `dashboard/index.html` 查看公开版，已有本地明细时打开 `dashboard/local.html`。工作簿与报告已生成。

```powershell
Start-Process .\dashboard\index.html
python src/check_release.py
python src/build_pages.py
```

完整实验步骤见 [复现说明](reproduce.md)。公开文件、仓库设置、推送命令及在线部署见 [GitHub 发布指南](github-release.md)。
