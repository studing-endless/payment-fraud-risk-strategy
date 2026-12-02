# GitHub 公开发布指南

**payment-fraud-risk-strategy** 已公开发布。首次提交为 `7586bdc`，GitHub Pages 通过手动工作流部署。 [公开仓库](https://github.com/studing-endless/payment-fraud-risk-strategy) · [在线看板](https://studing-endless.github.io/payment-fraud-risk-strategy/) · [部署记录](https://github.com/studing-endless/payment-fraud-risk-strategy/actions/workflows/pages.yml)

## 发布范围

使用 [发布白名单](../config/release-files.txt) 暂存。范围包括 README、复现与研究口径、代码、MySQL 配置示例、模型和策略汇总、公开看板数据、正式 PDF 和公开 Excel、图表及 GitHub Pages 配置。

原始与加工数据、逐笔预测和规则命中、模型文件、完整分箱映射、完整看板包与工作簿、原 Word 学习记录、环境密码、依赖和测试截图留在本地。公开看板和工作簿共享公开汇总数据，包括筛选后的群体结果及评分卡分箱示例。

## 数据与代码分享条款

- **竞赛数据**。通用规则 §7.A 限制用途为非商业用途，§7.B 限制向未参加竞赛的第三方提供竞赛数据。复现者自行在 Kaggle 接受规则并下载数据。公开版本仅发布经过筛选的汇总与展示材料。 [Kaggle 竞赛规则](https://www.kaggle.com/competitions/ieee-fraud-detection/rules)
- **竞赛代码**。§8.A 将与竞赛数据相关、基于竞赛数据开发或与竞赛相关的代码纳入 Competition Code 的定义。本项目使用竞赛数据的 SQL 与建模代码应按该定义核对。对适用代码，§8.B 允许在尊重第三方知识产权的前提下公开分享，同时要求在该竞赛的 Kaggle 讨论区或 Notebook 分享，并规定视为按 OSI 认可且允许商业使用的许可证授权。该条款的公开分享要求与 §7 的数据再分发限制分别适用。 [Kaggle 竞赛规则](https://www.kaggle.com/competitions/ieee-fraud-detection/rules)

仓库所有者需确认有权公开授权的代码范围及第三方代码的许可，核对该竞赛下是否已有对应的 Kaggle 分享记录，并确认拟采用的兼容许可证。仓库当前未单独声明代码许可证，Kaggle 同步情况尚待确认。

## 更新已发布的仓库

在连接现有远程的 Git 副本中同步 `main`，将本次变更的白名单文件复制进去。提交时使用仓库拥有者确认的 GitHub 身份和提交邮箱。以下命令在该副本根目录运行。

```powershell
python src/check_release.py
if ($LASTEXITCODE -ne 0) { throw '发布文件检查未通过' }
git remote -v
git status --short --branch
git add --pathspec-from-file=config/release-files.txt
if ($LASTEXITCODE -ne 0) { throw '文件暂存失败' }
python src/check_release.py --staged --history
if ($LASTEXITCODE -ne 0) { throw '暂存区或历史检查未通过' }
git diff --cached --stat
git diff --cached --check
if ($LASTEXITCODE -ne 0) { throw '暂存内容检查未通过' }
git commit -m "Update payment fraud risk strategy portfolio"
if ($LASTEXITCODE -ne 0) { throw '提交失败' }
git push origin main
```

检查远程地址指向上面的仓库，并确保提交分支是 `main`。发布校验会拒绝清单外的历史文件。提交前同时复核暂存差异与已有提交作者信息。

## GitHub Pages

现有 Pages 来源为 **GitHub Actions**。推送后进入 **Actions → Publish risk dashboard → Run workflow**，选择 `main` 手动运行。工作流核对发布清单，再按 `src/build_pages.py` 的白名单复制页面、原生 SVG 图表脚本、公开汇总、ROC／PR／KS 曲线图片和两个下载文件。成功后用顶部的在线看板链接检查最新部署。 [GitHub Pages 发布源](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

在本地预览同一静态构建：

```powershell
python src/build_pages.py
python -m http.server 8765 --bind 127.0.0.1 --directory dist
```

然后打开 [本地 Pages 构建](http://127.0.0.1:8765/)。直接打开 `dashboard/index.html` 可免启动服务；已有授权本地详细汇总时，生成并打开 `dashboard/local.html`。
