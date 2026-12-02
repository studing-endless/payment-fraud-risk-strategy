# 从原始数据到展示的复现步骤

## 快速查看

公开仓库包含静态汇总、[PDF](../reports/支付反欺诈与风控策略分析报告.pdf) 和 [Excel](../excel/支付反欺诈综合风控分析-公开版.xlsx)。本地打开 [dashboard/index.html](../dashboard/index.html) 即可查看，既不需要数据库连接，也不需要 Python。

## 环境

建议 Windows 64 位、Python 3.10、MySQL 8.0。以下命令在项目根目录运行。

```powershell
py -3.10 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
```

本轮实测使用 MySQL 8.0.46。数据与冻结验收运行在本机已有的 Python 3.9.0rc2，使用 NumPy 1.24.1、pandas 1.5.3、SciPy 1.10.0、scikit-learn 1.6.1、LightGBM 3.3.5、joblib 1.5.3、PyMySQL 1.2.3 和 Matplotlib 3.6.3。冻结归档的 scikit-learn 保存版本为 1.3.0，树模型为 4.x 格式。建议安装文件按 scikit-learn 1.3.0、LightGBM 4.6.0 配置复现环境。本机冻结复核通过保存的 Booster 文本加载原树。Word 源文件用 Python 3.12.14、python-docx 1.2.0 生成。

## 获取与导入

1. 登录 Kaggle，在 IEEE-CIS Fraud Detection 比赛数据页接受条款。将带标签的 `train_transaction.csv`、`train_identity.csv` 放到本地 `data/raw/`。 [竞赛数据页](https://www.kaggle.com/competitions/ieee-fraud-detection/data)
2. 在本机 MySQL 创建一个空的专用库，并准备用于导入、建表、查询的本地账号。默认库为 `payment_fraud`。在 MySQL 客户端执行：

   ```sql
   CREATE DATABASE payment_fraud CHARACTER SET utf8mb4;
   ```

3. 如使用其他账号、主机、端口或库名，在当前 PowerShell 会话设置 [配置示例](../config/mysql.env.example) 内的对应变量。导入、导出脚本会交互读取密码。

   ```powershell
   & $py src/01_data_check.py
   & $py src/02_import_mysql.py
   ```

4. 用同一账号连接到目标库，将用户名及端口换成自己的配置。客户端会提示输入密码：

   ```powershell
   mysql --host=127.0.0.1 --port=3306 --user=root --password --database=payment_fraud --default-character-set=utf8mb4
   ```

   在 MySQL 提示符执行一次 `source sql/analysis.sql`，然后 `exit`。SQL 添加主键、运行画像和历史窗口、检查特征质量并生成 Train 规则命中表。配置自定义库时，选择该库即可。导入只读取正式 SQL 使用的字段，原 CSV 继续保留其余匿名变量。导入出错后用一个新的空库重试。

5. 导出加工交易表。默认路径已有归档时，改用显式的 `--output` 路径。

   ```powershell
   & $py src/03_extract_features.py
   & $py tests/check_history.py --full
   ```

本轮已在独立 MySQL 8.0.46 跑完这条导入、SQL、导出路径。SQLite 窗口测试额外核验时间边界与历史字段，不承担 MySQL 连接验证。

## 重训与冻结复核

原分析脚本按下面顺序运行。在独立工作副本执行重训，因为这些脚本会写入固定的 `outputs/` 文件名。先创建 `outputs/` 目录并按上一节生成 `data/processed/model_data.csv`。

| 顺序 | 脚本 | 前置与输出 |
| --- | --- | --- |
| 1 | `04_woe_iv.py` | 加工特征 → Train 分箱、IV、WOE 编码 CSV |
| 2 | `05_logistic_scorecard.py` 与 `06_lightgbm.py` | 前者读 WOE，后者读加工特征 → 六个模型和 Valid 预测 |
| 3 | `07_risk_strategy.py`、`08_oot_evaluation.py`、`09_scorecard_lift.py` | Valid 预测选阈值 → OOT 固定工作点、评分一致性与 Lift |
| 4 | `11_collinearity_analysis.py`、`12_logistic_vif.py`、`13_binning_diagnosis.py` | Train WOE 与基础 LR → 共线性、方向、分箱诊断 |
| 5 | `14_binning_experiment.py`、`15_scorecard_final.py` | VIF 与分箱对照 → BIN-20 及探索性 OOT |
| 6 | `16_csi_analysis.py`、`17_drift_diagnosis.py` | 加工特征、冻结 LGB-C、WOE 与阈值 → CSI 与业务群体复盘 |

若使用授权的原冻结归档，把对应原始 CSV、加工特征、WOE、模型、预测和结果放回原路径，再直接运行以下命令。重训工作副本中的结果也能按相同顺序生成展示，个别浮点数和模型结果可能随运行环境变化。

```powershell
& $py src/delivery_data.py
& $py src/delivery_figures.py
& $py src/delivery_dashboard.py
& $py src/delivery_dashboard.py --public
Start-Process .\dashboard\local.html
```

交付验收脚本读取原实验并写出 `outputs/delivery/`，复核冻结阈值、OOT、Lift 和评分卡。图表需要 Microsoft YaHei、SimHei、Noto Sans CJK SC 或 PingFang SC。完整重训和从零安装依赖环境本轮未执行。

## 报告与工作簿

```powershell
& $py src/delivery_report.py
pwsh -NoProfile -File src/export_report_pdf.ps1
```

PDF 导出使用本机 Word。Excel 生成脚本 `src/delivery_workbook.mjs` 需 Node.js 和 Codex 工作区的 `@oai/artifact-tool`。将脚本复制到可解析该依赖的临时目录，保持当前目录为项目根目录，再运行：

```powershell
$workbookScript = Read-Host '输入临时目录中 delivery_workbook.mjs 的完整路径'
node $workbookScript --public
```

省略 `--public` 会读取本地汇总并生成完整版工作簿。公开版本保留可审查的聚合结果和代表性分箱。两个版本均可直接用 Excel 查看。
