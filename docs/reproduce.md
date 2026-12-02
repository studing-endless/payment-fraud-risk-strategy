# 从原始数据到展示的复现步骤

## 选择复现路径

| 目标 | 所需环境 | 所需文件与入口 |
| --- | --- | --- |
| 查看公开成果 | 浏览器。查看下载文件可用 PDF 或 Excel 阅读工具 | [在线 Pages](https://studing-endless.github.io/payment-fraud-risk-strategy/)、[PDF](../reports/支付反欺诈与风控策略分析报告.pdf)、[Excel](../excel/支付反欺诈综合风控分析-公开版.xlsx)。下载公开仓库后可直接打开 [dashboard/index.html](../dashboard/index.html) |
| 从原始数据重训 | Python 3.10 x64、MySQL 8.0 | 从 Kaggle 获取的交易、身份 CSV，以及本仓库的 SQL 和训练脚本 |
| 核验已发布的冻结模型 | Python 3.10 x64、受信本地归档 | 原始 CSV、加工与 WOE 表、本地逐笔预测、冻结模型和原运行结果。加工表已存在时可直接核验 |
| 重新生成完整报告和展示 | Python 3.10 x64 与中文字体；导出 PDF 用 Microsoft Word；生成 Excel 另需指定 Node.js 工具 | 同一运行的本地完整结果、`outputs/delivery/` 汇总和图表。完整工作簿与看板还需各自的本地数据包 |

## Python 环境

以下 PowerShell 命令以仓库根目录为当前目录。固定版本优先使用 Windows x64 的 Python 3.10。

```powershell
py -3.10 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
& $py -m pip check
```

冻结归档的 scikit-learn 保存版本为 1.3.0，树模型为 LightGBM 4.x 格式，依赖清单固定为 LightGBM 4.6.0。历史验收在 MySQL 8.0.46 跑完导入、SQL 和导出。历史冻结验收使用过 scikit-learn 1.6.1 和 LightGBM 3.3.5，后者通过保存的 Booster 文本读取原树。实际验证范围见 [交付与验收清单](delivery-checklist.md)。

## 从原始数据重训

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

   如果 MySQL 认证需要 RSA 支持，在同一环境执行 `& $py -m pip install "PyMySQL[rsa]==1.2.3"`。 [PyMySQL 安装说明](https://pymysql.readthedocs.io/en/latest/user/installation.html)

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

在独立工作副本按下表顺序运行，因为训练脚本会写入固定的 `outputs/` 文件名。先创建 `outputs/` 目录并按上述步骤生成 `data/processed/model_data.csv`。

| 顺序 | 脚本 | 前置与输出 |
| --- | --- | --- |
| 1 | `04_woe_iv.py` | 加工特征 → Train 分箱、IV、WOE 编码 CSV |
| 2 | `05_logistic_scorecard.py` 与 `06_lightgbm.py` | 前者读 WOE，后者读加工特征 → 六个模型和 Valid 预测 |
| 3 | `07_risk_strategy.py`、`08_oot_evaluation.py`、`09_scorecard_lift.py` | Valid 预测选阈值 → OOT 固定工作点、评分一致性与 Lift |
| 4 | `11_collinearity_analysis.py`、`12_logistic_vif.py`、`13_binning_diagnosis.py` | Train WOE 与基础 LR → 共线性、方向、分箱诊断 |
| 5 | `14_binning_experiment.py`、`15_scorecard_final.py` | VIF 与分箱对照 → BIN-20 及探索性 OOT |
| 6 | `16_csi_analysis.py`、`17_drift_diagnosis.py` | 加工特征、冻结 LGB-C、WOE 与阈值 → CSI 与业务群体复盘 |

完成上述阶段后，运行 `& $py src/delivery_data.py` 从这一次运行的完整产物生成 `outputs/delivery/`。它核对预测、阈值和各项实验结果是否与当前产物一致，OOT 总打扰率达标或超限均可生成报告。后续生成材料也应在同一独立副本执行。

## 核验已发布的冻结结果

将有权访问的完整原始归档放回项目原路径。使用前确认模型文件来自可信来源。

- `data/raw/train_transaction.csv`、`data/raw/train_identity.csv`。
- `data/processed/model_data.csv` 和 `data/processed/woe_data.csv`。
- 原 `outputs/` 的模型（LR-A/B/C、LGB-A/B/C、BIN-20）、`lr_valid_predictions.csv`、`lgb_valid_predictions.csv`、原阈值 JSON、策略、模型、评分卡、Lift 及漂移结果。
- 原 `sql/strategy_evaluation_train.csv`。如本地有原 `sql/rule_hits_train.csv`，脚本会一并核对。

```powershell
& $py src/delivery_data.py --verify-frozen
```

该模式在当前产物一致性检查之外，额外核对已发布的两条阈值、OOT 直接拒绝率 0.9603% 和总打扰率 5.0995%。公开汇总文件可以查阅这些指标。逐笔复核需要上述本地归档。

## 完整报告与看板生成

先按对应路径生成 `outputs/delivery/`，并保留同一次运行的完整 `outputs/`。图表需 Microsoft YaHei、SimHei、Noto Sans CJK SC 或 PingFang SC。

```powershell
& $py src/delivery_figures.py
& $py src/delivery_dashboard.py
& $py src/delivery_dashboard.py --public
& $py src/delivery_report.py
Start-Process .\dashboard\local.html
pwsh -NoProfile -File src/export_report_pdf.ps1
```

报告脚本生成 DOCX，本机 Word 与 PowerShell 用于导出 PDF。根据运行结果审核报告叙述后再使用。生成脚本会写入对应的报告、图表和看板路径。

## Excel 生成限制

生成器 `src/delivery_workbook.mjs` 使用 Node.js 和 Codex 工作区提供的 `@oai/artifact-tool`。Python 依赖和 Playwright 都不提供这个包。需要在能够解析该包的环境中运行，把脚本放在其 `node_modules` 可解析的目录，保持当前目录为项目根目录。

```powershell
$workbookScript = Read-Host '输入临时目录中 delivery_workbook.mjs 的完整路径'
node $workbookScript --public
```

`--public` 读取 `dashboard/data-public.js`，生成公开工作簿。省略该参数则读取本地 `dashboard/data.js`，生成包含更完整汇总的本地工作簿。查看现成的两个版本只需 Excel 兼容阅读工具。

## Playwright 浏览器测试

使用 Node.js 22 或 24，从项目根目录安装 Playwright 库和 Chromium，再运行独立测试脚本。

```powershell
npm install --no-save --package-lock=false playwright@1.62.1
npx playwright install chromium
node tests/check_dashboard.mjs
```

默认测试本地公开页面。可用 `$env:RISK_TEST_URL = 'https://studing-endless.github.io/payment-fraud-risk-strategy/'` 切换到线上。已安装 Microsoft Edge 时，可用 `RISK_BROWSER_PATH` 指定可执行文件替代 Playwright 管理的 Chromium。脚本覆盖六个模块在 1440、1280 和 390 像素下的交互、滚动、图表提示、下载和浏览器错误，并对照公开冻结阈值文件验证展示精度。截图默认自动写入 `.qa/browser-test/`，可用 `RISK_TEST_OUTPUT` 更改目录。 [Playwright 库文档](https://playwright.dev/docs/library)
