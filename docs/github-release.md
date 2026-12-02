# GitHub 公开发布指南

建议仓库名称为 **payment-fraud-risk-strategy**。

建议简介为 **基于 IEEE-CIS 的支付反欺诈与风控策略分析，涵盖 SQL 历史特征、LightGBM 与评分卡、冻结策略 OOT 验证及交互式监控看板。**

## 发布范围

使用 [发布白名单](../config/release-files.txt) 暂存。范围包括 README、复现与研究口径、代码、MySQL 配置示例、模型和策略汇总、公开看板数据、正式 PDF 和公开 Excel、图表及 GitHub Pages 配置。

原始与加工数据、逐笔预测和规则命中、模型文件、完整分箱映射、完整看板包与工作簿、原 Word 学习记录、环境密码、日志和中间文件留在本地。公开看板和工作簿共享同一份公开汇总数据。公开版展示产品、金额、卡类型、设备等总体或筛选后的群体结果，评分卡保留基础分与 1 小时笔数分箱示例。

竞赛规则 §7 限制竞赛数据的用途和再分发，§8 规定公开竞赛代码时的分享条件。发布者应结合竞赛条款与代码权属确认公开范围。选择公开代码时，依据 §8 在关联的 Kaggle 讨论或 Notebook 提供代码，并按该条款确认许可。 [Kaggle 规则](https://www.kaggle.com/competitions/ieee-fraud-detection/rules)

## 上传操作

在 GitHub 网站创建空的公开仓库 `payment-fraud-risk-strategy`，保留空仓库设置。提交前在 GitHub 账户的邮箱设置中确认是否使用 GitHub 提供的 noreply 地址。以下从本项目根目录运行：

```powershell
python src/check_release.py
if ($LASTEXITCODE -ne 0) { throw '发布文件检查未通过' }
git init -b main
if ($LASTEXITCODE -ne 0) { throw 'Git 初始化失败' }
git config user.name (Read-Host 'GitHub 显示名称')
git config user.email (Read-Host 'GitHub 提供的 noreply 提交地址')
git add --pathspec-from-file=config/release-files.txt
if ($LASTEXITCODE -ne 0) { throw '文件暂存失败' }
python src/check_release.py --staged --history
if ($LASTEXITCODE -ne 0) { throw '暂存区或历史检查未通过' }
git diff --cached --stat
git diff --cached --check
if ($LASTEXITCODE -ne 0) { throw '暂存内容检查未通过' }
git commit -m "Publish payment fraud risk strategy portfolio"
if ($LASTEXITCODE -ne 0) { throw '提交失败' }
$owner = Read-Host 'GitHub 用户名或组织名称'
git remote add origin "https://github.com/$owner/payment-fraud-risk-strategy.git"
if ($LASTEXITCODE -ne 0) { throw '远程地址设置失败' }
git push -u origin main
```

如果目录后续接入已有仓库，先检查分支及远程配置，运行 `python src/check_release.py --staged --history` 并检查已有提交的作者信息。发布校验发现清单外的历史内容时会报错，历史处置须在推送前完成。

## GitHub Pages

1. 推送后进入仓库的 **Settings → Pages → Build and deployment**，Source 选择 **GitHub Actions**。
2. 进入 **Actions → Publish risk dashboard → Run workflow**，选择 main 后手动运行。工作流先检查暂存内容，再按白名单构建页面与两个下载文件。
3. 成功后，从 workflow 的 `github-pages` 环境链接打开。标准项目站点地址为 `https://YOUR-USERNAME.github.io/payment-fraud-risk-strategy/`。

页面以相对路径支持项目子路径。首批推送和 Pages 发布分开确认。 [GitHub Pages 发布源](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

在本地预览同一静态构建：

```powershell
python src/build_pages.py
python -m http.server 8765 --bind 127.0.0.1 --directory dist
```

然后打开 [本地 Pages 构建](http://127.0.0.1:8765/)。直接打开 `dashboard/index.html` 可免启动服务；已有授权本地详细汇总时，生成并打开 `dashboard/local.html`。
