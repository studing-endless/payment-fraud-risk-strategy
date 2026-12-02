"""Build the editable Chinese client report from the verified aggregates."""

from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
DERIVED = OUT / "delivery"
NAME = "支付反欺诈与风控策略分析报告"
BLUE, MUTED = "203D62", "52637B"


def read(file, derived=False):
    return pd.read_csv((DERIVED if derived else OUT) / f"{file}.csv")


def xml(tag, **attrs):
    element = OxmlElement(f"w:{tag}")
    for key, value in attrs.items():
        element.set(qn(f"w:{key}"), str(value))
    return element


def font(style, size, color="000000"):
    style.font.name = "Microsoft YaHei"
    style.font.size = Pt(size)
    style.font.color.rgb = RGBColor.from_string(color)
    style.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")


def template():
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin, section.bottom_margin = Cm(1.75), Cm(1.55)
    section.left_margin = section.right_margin = Cm(1.85)
    section.header_distance = section.footer_distance = Cm(.75)
    for name, size, color in [("Normal", 10.5, "233246"), ("Title", 26, "000000"),
                              ("Heading 1", 16, "000000"), ("Heading 2", 12, "000000"),
                              ("Caption", 8, MUTED), ("Header", 8, "000000"), ("Footer", 8, MUTED)]:
        font(doc.styles[name], size, color)
    normal = doc.styles["Normal"].paragraph_format
    normal.space_after = Pt(6)
    normal.line_spacing = 1.18
    for border in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr"):
        border.getparent().remove(border)
    for name in ["Heading 1", "Heading 2"]:
        fmt = doc.styles[name].paragraph_format
        fmt.space_before, fmt.space_after = Pt(11), Pt(5)
    doc.styles["Caption"].font.italic = False
    p = section.header.paragraphs[0]
    p.text = "支付反欺诈与风控策略分析"
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.add_run("IEEE-CIS 离线评估  /  ")
    p._p.append(xml("fldSimple", instr="PAGE"))
    doc.core_properties.title = NAME
    doc.core_properties.subject = "IEEE-CIS 支付反欺诈离线评估"
    doc.core_properties.author = ""
    return doc


def grid(doc, headers, rows, widths, source):
    table = doc.add_table(rows=0, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for col, width in zip(table.columns, widths):
        col.width = Cm(width)
    properties = table._tbl.tblPr
    borders = xml("tblBorders")
    for edge in ["top", "left", "bottom", "right", "insideH", "insideV"]:
        borders.append(xml(edge, val="single", sz=5, color="D9D9D9"))
    properties.append(borders)
    margins = xml("tblCellMar")
    for edge in ["top", "left", "bottom", "right"]:
        margins.append(xml(edge, w=64, type="dxa"))
    properties.append(margins)
    for index, values in enumerate([headers, *rows]):
        row = table.add_row()
        row._tr.get_or_add_trPr().append(xml("cantSplit"))
        if index == 0:
            row._tr.get_or_add_trPr().append(xml("tblHeader"))
        for i, (cell, value, width) in enumerate(zip(row.cells, values, widths)):
            cell.width = Cm(width)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cell._tc.get_or_add_tcPr().append(xml("shd", fill=BLUE if index == 0 else "F1F6FA" if index % 2 == 0 else "FFFFFF"))
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.14
            run = p.add_run(str(value))
            run.bold = index == 0
            run.font.size = Pt(9)
            if index == 0:
                run.font.color.rgb = RGBColor.from_string("FFFFFF")
    caption(doc, source)


def caption(doc, text):
    p = doc.add_paragraph(text, "Caption")
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)


def figure(doc, name, source, width=16.8):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(0)
    p.add_run().add_picture(str(ROOT / "figures" / f"{name}.png"), width=Cm(width))
    caption(doc, source)


def start_page(doc, title):
    doc.add_heading(title, level=1).paragraph_format.page_break_before = True


def percent(value, digits=2):
    return f"{value:.{digits}%}"


def main():
    overview = read("overview", True).set_index("period")
    profiles = read("profiles_train", True)
    prod = profiles[profiles.dimension.eq("产品")].set_index("group")
    proxy = read("proxy_train", True)
    rules = read("rules_by_period", True)
    models = read("models_by_period", True).set_index(["period","model"])
    constraints = read("strategy_constraints", True).set_index(["period","metric"])
    oot_affected = constraints.loc[("OOT", "总打扰")]
    affected_status = "超过" if oot_affected.FPR > oot_affected.cap else "满足"
    lift = read("oot_lift_results").query("model == 'LGB-C'")
    binning = read("binning_experiment_results").set_index("model")
    final = read("final_scorecard_oot").iloc[0]
    psi = read("score_psi_pairs", True)
    csi = read("csi_ranking")
    risk = read("risk_bin_drift").pivot(index="risk_bin",columns="period",values="fraud_rate")
    vc, oc = models.loc[("Valid","LGB-C")], models.loc[("OOT","LGB-C")]
    s2 = rules.query("period == 'OOT' and strategy == 'S2'").iloc[0]
    lower_fp = 1 - oc.FP / s2.FP
    import json
    thresholds = json.loads((OUT / "strategy_thresholds.json").read_text(encoding="utf-8"))

    doc = template()
    doc.add_paragraph(NAME, "Title")
    doc.add_paragraph("Payment Fraud Detection & Risk Strategy Analytics")
    doc.add_heading("1  执行摘要", level=1)
    doc.add_paragraph(
        f"以 IEEE-CIS 的 {overview.loc['全量','transaction_count']:,.0f} 笔带标签交易模拟支付平台的风险识别、二次验证和拒绝。"
        f"冻结的 LGB-C 三段式策略在 Valid 覆盖 {percent(vc.Recall)} 的欺诈笔数和 {percent(vc.amount_coverage)} 的欺诈金额，"
        f"在 OOT 为 {percent(oc.Recall)} 和 {percent(oc.amount_coverage)}。"
        f"OOT 正常交易总打扰率为 {percent(oot_affected.FPR,4)}，"
        f"{affected_status} {percent(oot_affected.cap,0)} 的模拟约束。"
    )
    doc.add_paragraph(
        f"Train 的 C 类产品欺诈率最高（{percent(prod.loc['C','fraud_rate'])}），W 类贡献了 {percent(prod.loc['W','train_fraud_amount_share'])} 的欺诈金额。"
        "规则开发需同时看欺诈笔数、金额和误伤。BIN-20 提升了评分解释的一致性，承担可解释对照角色。"
    )
    doc.add_heading("2  业务背景与问题定义", level=1)
    doc.add_paragraph("支付风险决策同时受漏报、正常交易打扰和复核容量约束。本研究对比规则与模型在固定工作点的表现，"
                      "用欺诈金额覆盖补充交易笔数指标。金额来自交易记录，无法衡量二次验证转化、真实挽损或经营收入。")
    doc.add_heading("3  数据与时间口径", level=1)
    doc.add_paragraph("TransactionID 在交易和身份表分别唯一。交易表 LEFT JOIN 身份表，保留缺少身份信息的交易。"
                      f"全量匹配 {overview.loc['全量','identity_count']:,.0f} 笔，覆盖率 {percent(overview.loc['全量','identity_coverage'])}。"
                      "TransactionDT 为相对秒。全量初步画像已查看标签，正式规则与训练拟合使用 Train，阈值使用 Valid。")
    grid(doc, ["数据集","交易笔数","欺诈笔数","欺诈率","欺诈金额占比","用途"],[
        [period,f"{r.transaction_count:,.0f}",f"{r.fraud_count:,.0f}",percent(r.fraud_rate),
         percent(r.fraud_amount_share),role]
        for period, role in zip(["Train","Valid","OOT"],["画像与拟合","工作点选择","跨时间复盘"])
        for r in [overview.loc[period]]
    ],[2.3,2.8,2.6,2.4,3.3,3.8],"来源 outputs/delivery/overview.csv。时间边界为 10,438,003 与 13,151,880。")
    figure(doc,"01_data_split","图 1  交易量与欺诈风险的时间分布", width=13.0)

    start_page(doc, "4  欺诈风险画像")
    doc.add_paragraph(
        f"Train 基准欺诈率为 {percent(overview.loc['Train','fraud_rate'],4)}，欺诈金额约 {overview.loc['Train','fraud_amount']:,.2f} 原始金额单位。"
        "产品按 ProductCD 聚合，金额采用左闭右开区间，支付卡按 card6 聚合。C 类信用卡组合触发了 R001。"
        "设备画像区分无身份记录和身份已关联但设备字段缺失。邮箱覆盖按产品分别统计付款侧与收款侧，域名高欺诈率需同时核对样本量。"
    )
    figure(doc,"02_product_risk","图 2  产品欺诈率与金额集中度。分母分别为组内交易笔数与 Train 欺诈总金额。")
    doc.add_heading("5  历史行为特征", level=1)
    a, b, c = proxy[proxy.cohort.eq("C 共同样本")].itertuples(index=False)
    coverage = proxy[proxy.cohort.eq("各自有效样本")].set_index("scheme")
    doc.add_paragraph(
        f"方案 A、B、C 分别使用 card1、card1–card6、card1–card6 与 addr1。以 C 的 {c.population:,} 笔固定样本比较，"
        f"最大组规模从 {a.max_transactions:,}、{b.max_transactions:,} 降为 {c.max_transactions:,}，"
        f"C 在全部 Train 的覆盖率为 {percent(coverage.loc['C','coverage'])}。代理组合无法验证真实用户或银行卡身份。"
    )
    grid(doc,["方案","全 Train 覆盖率","共同样本组数","共同样本平均组规模","共同样本重复组占比"],[
        [r.scheme,percent(coverage.loc[r.scheme,"coverage"]),f"{r.proxy_count:,}",
         f"{r.avg_transactions:.2f}",percent(r.repeated_pct)] for r in [a,b,c]
    ],[2.0,3.4,3.5,4.3,4.0],"来源 outputs/delivery/proxy_train.csv。重复组占比按属于多笔组的交易计算。")
    doc.add_paragraph("窗口按代理键分区，以相对秒排序。1 小时使用 [t−3600, t−1]，24 小时使用 [t−86400, t−1]。"
                      "同秒全部排除，边界秒纳入。六个字段包括代理可用标志、两档频次、24 小时累计金额、均值及当前金额与均值之比。"
                      "代理缺失时历史字段为 NULL。代理可用但无历史时，两档频次和累计金额为 0，均值与比值保留 NULL。")
    caption(doc,"来源 sql/analysis.sql 与 outputs/delivery/behavior_train.csv。")

    start_page(doc, "6  风控规则开发")
    doc.add_paragraph("R001 为 C 类且信用卡，R002 为 W 类且金额至少 200，R003 为移动设备，R004 为一小时历史至少 4 笔。"
                      "S1 为 R001，S2 为 R001 或 R003，S3 在 S2 加 R004，S4 在 S2 加 R002，S5 为 R001 且 R003。"
                      "通过规则交集扣除重复命中，以 R001 为基础计算各候选规则的新增 TP 与 FP。")
    subset = rules.query("period == 'OOT' and strategy in ['S1','S2','S3','S4','S5']")
    grid(doc,["OOT 策略","TP","FP","Precision","Recall","FPR","金额覆盖"],[
        [r.strategy,f"{r.TP:,}",f"{r.FP:,}",percent(r.Precision),percent(r.Recall),
         percent(r.FPR),percent(r.amount_coverage)] for r in subset.itertuples()
    ],[2.8,2,2,2.8,2.5,2.3,2.8],"来源 outputs/oot_model_results.csv。定义及 Train、Valid 完整结果见技术说明与工作簿。")
    doc.add_heading("7  评分卡与机器学习模型评价", level=1)
    doc.add_paragraph("22 个候选字段先在 Train 做 WOE/IV 分箱。金额等连续字段采用去重分位点或业务边界。类别按 0.5% 阈值合并低频，"
                      "缺失单独分箱，并对正常与欺诈分布加 0.5 平滑。未见类别先映射到 OTHER，映射缺失再回退到 WOE=0。"
                      "高 IV 表示样本内单变量区分能力，多个高 IV 字段可能重复表达同一风险信号。")
    doc.add_paragraph("A 组使用 15 个基础字段，B 增加 proxy_available，C 再增加五个行为字段。card4 参与 22 字段候选分析，"
                      "未进入基础模型。Logistic 使用 WOE 输入，LightGBM 使用原始数值及 Train 类别词表。各自工作点由 Valid 的 5% FPR 约束选定。")
    grid(doc,["模型","Valid AUC","OOT AUC","Valid AP","OOT AP","OOT Recall","OOT 金额覆盖"],[
        [name,*[f"{models.loc[(period,name),key]:.4f}" for key in ["AUC","AP"] for period in ["Valid","OOT"]],
         percent(models.loc[("OOT",name),"Recall"]),percent(models.loc[("OOT",name),"amount_coverage"])]
        for name in ["LR-A","LR-B","LR-C","LGB-A","LGB-B","LGB-C"]
    ],[2.1,2.45,2.45,2.35,2.35,2.55,2.95],"来源 outputs/logistic_results.csv、lightgbm_results.csv、oot_model_results.csv。")
    doc.add_paragraph(
        f"OOT 的 LGB-C 相对 LGB-A，AUC 增 {oc.AUC-models.loc[('OOT','LGB-A'),'AUC']:.4f}，金额覆盖增 "
        f"{100*(oc.amount_coverage-models.loc[('OOT','LGB-A'),'amount_coverage']):.2f} 个百分点。"
        "从 LGB-B 增加五项行为特征时，OOT AP 略降。LR-C 的 OOT Recall 和 AP 均低于 LR-A，表明增量依赖模型和工作点。"
    )

    start_page(doc, "8  三段式策略与跨时间验证")
    doc.add_paragraph(f"设预测概率为 p。p < {thresholds['threshold_low']} 时放行。"
                      f"{thresholds['threshold_low']} ≤ p < {thresholds['threshold_high']} 时二次验证。"
                      f"p ≥ {thresholds['threshold_high']} 时模拟拒绝。阈值分别在 Valid 的 5% 与 1% FPR 约束下最大化 Recall。"
                      "两条约束用于本研究的业务模拟，OOT 直接应用同一阈值。")
    grid(doc, ["窗口与口径","正常影响率","模拟上限","结论","欺诈笔数覆盖","欺诈金额覆盖"],[
        [f"{period} {action}",percent(r.FPR,4),percent(r.cap,0),"达标" if r.FPR <= r.cap else "超限",
         percent(r.Recall),percent(r.amount_coverage)] for (period, action),r in constraints.iterrows()
    ],[3.6,2.7,2.4,2.15,3.15,3.2],"来源 outputs/risk_strategy_valid.csv、risk_strategy_oot.csv；总打扰含验证与拒绝。")
    figure(doc,"15_strategy_constraints","图 3  验证集和跨时间评估的正常交易约束")
    doc.add_heading("给定审核容量的欺诈覆盖", level=2)
    doc.add_paragraph("Top-K 审核量占全部交易，以向上取整后的实际审核比例计算 Lift。排序并列时按 TransactionID 排序。"
                      "FPR 使用全部正常交易作分母。两种评估分别回答审核资源分配与误伤上限问题。")
    grid(doc,["LGB-C 审核比例","审核笔数","TP","Recall","Lift","欺诈金额覆盖"],[
        [f"{r.top_pct:.0f}%",f"{r.selected_count:,}",f"{r.TP:,}",percent(r.Recall),f"{r.Lift:.2f}",percent(r.amount_coverage)]
        for r in lift.itertuples()
    ],[3.6,2.8,2.3,2.7,2.6,3.2],"来源 outputs/oot_lift_results.csv。")

    start_page(doc, "9  评分卡问题诊断与优化")
    original = read("logistic_vif_coefficients").query("model == 'LR-C'")
    highest = read("vif_ranking").VIF.max()
    revised = binning.loc["BIN-20"]
    doc.add_paragraph(
        f"原始 LR-C 的最大 VIF 为 {highest:.2f}，有 {(original.coefficient > 1e-10).sum()} 个向正的 WOE 系数。"
        "WOE 定义为 ln(正常占比 / 欺诈占比)。正系数表示在模型其他变量固定时，较高 WOE 会提高模型的欺诈对数几率。"
        "Train 相关性矩阵显示 24 小时频次和累计金额高度相关。"
    )
    doc.add_paragraph("方案 A 逐次剔除最高 VIF 字段至最大 VIF 不超过 5，方案 B 在此过程中优先保留 ProductCD。"
                      "两种筛选后重新拟合 Logistic。随后以 L2 惩罚和斜率不大于 0 的约束分别拟合全量和 A 组特征。"
                      "保留 ProductCD 的约束对照中，该字段系数收缩到 0，分值贡献为 0。")
    grid(doc,["Valid 模型","低频阈值","最大 VIF","有效字段","AP","Recall","金额覆盖"],[
        [name, threshold, f"{r.max_VIF:.2f}", int(r.effective_features), f"{r.AP:.4f}",percent(r.Recall),
         percent(r.amount_coverage)]
        for (name,r),threshold in zip(binning.iterrows(),["0.5%","1%","2%"])
    ],[2.6,2.25,2.4,2.6,2.15,2.4,2.8],"来源 outputs/binning_experiment_results.csv。对照字段为 card1、addr1、DeviceInfo。")
    doc.add_paragraph(
        f"BIN-20 在非正系数、VIF ≤ 5、Valid FPR ≤ 5% 的候选中 AP 最高（{revised.AP:.4f}）。"
        f"最大 VIF 降至 {revised.max_VIF:.2f}，有效字段 {int(revised.effective_features)} 个。"
        f"已查看过的 OOT 上，BIN-20 AUC 为 {final.AUC:.4f}、欺诈金额覆盖 {percent(final.amount_coverage)}，"
        f"原始 LR-C 对应为 {models.loc[('OOT','LR-C'),'AUC']:.4f}、{percent(models.loc[('OOT','LR-C'),'amount_coverage'])}。"
    )
    figure(doc,"19_scorecard_tradeoff","图 4  Valid 稳健性对照与 OOT 工作点权衡")
    base = read("final_scorecard_points").query("feature == 'BASE'").iloc[0]
    doc.add_paragraph(f"PDO 为 20，正常与欺诈赔率 50:1 时基准分 600。BIN-20 的截距基础分为 {base.points:.2f}。"
                      "分箱贡献 = −(20/ln 2) × 系数 × WOE。基础分加贡献与模型 logit 转换分值已在 OOT 逐笔核对。")
    caption(doc,"来源 outputs/final_scorecard_points.csv、final_scorecard_oot.csv、logistic_vif_coefficients.csv、vif_ranking.csv。")

    start_page(doc, "10  模型监控与风险关系变化")
    doc.add_paragraph(
        f"LGB-C 的 Train → Valid、Train → OOT、Valid → OOT 输出 PSI 分别为 "
        f"{psi.PSI.iloc[0]:.6f}、{psi.PSI.iloc[1]:.6f}、{psi.PSI.iloc[2]:.6f}。"
        f"全部 21 个输入的 Valid → OOT CSI 低于 0.1，最大为 {csi.CSI_Valid_OOT.max():.4f}。"
        "Train 对比中 card5 与 card1 有 CSI 超过 0.1 的情况。缺失、已见低频、未见和原始 WOE 回退分别统计。"
    )
    doc.add_paragraph(
        f"同一时段，LGB-C AUC 从 {vc.AUC:.4f} 降至 {oc.AUC:.4f}，KS 从 {vc.KS:.4f} 降至 {oc.KS:.4f}。"
        f"固定风险箱 6 的真实欺诈率从 {percent(risk.loc[6,'Valid'])} 升至 {percent(risk.loc[6,'OOT'])}，"
        f"最高风险箱从 {percent(risk.loc[10,'Valid'])} 降至 {percent(risk.loc[10,'OOT'])}。"
        "设备、支付卡、产品和行为频次分组帮助定位风险变化。变化为可能的概念漂移提供间接证据，联合分布变化仍有待评估。"
    )
    figure(doc,"21_risk_bins","图 5  按 Train 切点冻结的风险十分位")
    figure(doc,"22_segment_drift","图 6  业务群体的真实欺诈率变化（小样本需结合明细）",width=15.3)
    caption(doc,"来源 outputs/score_psi.csv、csi_ranking.csv、category_stability.csv、risk_bin_drift.csv、feature_risk_drift.csv。")

    start_page(doc, "11  核心发现与策略建议")
    doc.add_heading("在模拟误伤预算内选择策略", level=2)
    doc.add_paragraph("冻结 LGB-C 可作为策略基线。OOT 总打扰告警应保留，后续用新的开发时间窗口重新评估阈值，再用独立时间段验证。"
                      "分别报告直接拒绝、二次验证和合计影响，并同步监控欺诈笔数与金额覆盖。")
    doc.add_heading("让复核容量和金额目标进入策略评审", level=2)
    doc.add_paragraph(
        f"在同一 OOT 窗口，S2 的召回率为 {percent(s2.Recall)}，冻结 LGB-C 总打扰工作点为 {percent(oc.Recall)}。"
        f"LGB-C 的正常误报由 {s2.FP:,.0f} 笔降至 {oc.FP:,.0f} 笔，降幅 {percent(lower_fp)}，"
        f"欺诈金额覆盖由 {percent(s2.amount_coverage)} 升至 {percent(oc.amount_coverage)}。"
        "S4 覆盖更多欺诈金额，同时带来最高的正常误伤。审核容量固定时，用 Top-K Lift 和金额覆盖选择排序方案。"
    )
    caption(doc, "来源 outputs/oot_model_results.csv。误报降幅以 S2 的 FP 为基准，比较各自既定工作点。")
    doc.add_heading("用可解释对照复盘群体表现", level=2)
    doc.add_paragraph("保留 LR-C 做原始性能基准，BIN-20 用于解释分值方向和特征稳定性，LGB-C 用于主策略模拟。"
                      "监控中需要将 PSI、CSI、固定风险箱真实欺诈率、金额覆盖和标签成熟度并读。")
    doc.add_heading("12  局限与后续工作", level=1)
    doc.add_paragraph("研究使用单份竞赛带标签交易及相对时间。代理键可能合并不同交易主体或分裂同一主体。"
                      "跨时间结果可能受到样本构成、风险关系、标签机制和联合分布变化影响。完整的生产评估还需真实验证行为、标签延迟与成本数据。")
    doc.add_paragraph("全量初步标签探索及后期反复查看 OOT 限制了独立外推。小样本与高基数类别波动较大。"
                      "新的独立样本可用于时间滚动验证及资金覆盖置信区间评估。")
    doc.add_heading("数据与结果出处", level=2)
    doc.add_paragraph("Kaggle IEEE-CIS Fraud Detection 竞赛数据与规则\n"
                      "https://www.kaggle.com/competitions/ieee-fraud-detection/data\n"
                      "https://www.kaggle.com/competitions/ieee-fraud-detection/rules")
    doc.add_paragraph("代码、字段字典、原始结果、派生结果与验证命令的对应关系见 docs/analysis-reference.md。"
                      "Word 学习记录中的演示样例和差异见 docs/reconciliation.md。")
    doc.save(ROOT / "reports" / f"{NAME}.docx")


if __name__ == "__main__":
    main()
