"""Render business-facing figures from delivery and original aggregate results."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.ticker import PercentFormatter

from delivery_data import ROOT, OUT, DERIVED, MODELS, PERIODS, CONFIG

NAVY, TEAL, ORANGE, GRAY = "#24509a", "#087e8b", "#b64d28", "#65758a"
COLORS = [NAVY, TEAL, ORANGE, "#7357a9", "#397857", "#995a81"]
FIGURES = ROOT / "figures"


def read(name, derived=False, **kwargs):
    return pd.read_csv((DERIVED if derived else OUT) / f"{name}.csv", **kwargs)


def setup():
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    preferred = ["Microsoft YaHei", "Noto Sans CJK SC", "SimHei", "PingFang SC"]
    font = next((f for f in preferred if f in fonts), None)
    if not font:
        raise RuntimeError("请安装 Microsoft YaHei、Noto Sans CJK SC 或 SimHei 中文字体。")
    plt.rcParams.update({
        "font.family": font, "font.size": 10, "axes.unicode_minus": False,
        "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
        "axes.edgecolor": "#c2cddc", "axes.labelcolor": "#344357", "xtick.color": "#344357",
        "ytick.color": "#344357", "axes.titleweight": "bold", "axes.titlesize": 11,
        "axes.axisbelow": True, "grid.color": "#e6edf5", "legend.frameon": False,
        "text.color": "#182942",
    })
    FIGURES.mkdir(exist_ok=True)


def canvas(columns=1, height=4.3):
    return plt.subplots(1, columns, figsize=(10.7, height), squeeze=False)


def save(fig, name, title, note):
    fig.suptitle(title, fontsize=17, fontweight="bold", x=.055, ha="left", y=.97)
    fig.tight_layout(rect=(.025, .08, .98, .88), w_pad=2)
    fig.text(.055, .036, note, color=GRAY, fontsize=8.5)
    fig.savefig(FIGURES / f"{name}.png", dpi=190, facecolor="white")
    plt.close(fig)


def percent(ax, direction="y"):
    getattr(ax, f"{direction}axis").set_major_formatter(PercentFormatter(1))


def bars(ax, labels, series, names=None, pct=False, horizontal=False):
    width = .78 / len(series)
    x = np.arange(len(labels))
    for i, values in enumerate(series):
        offset = x - .39 + width * (i+.5)
        kwargs = {"color": COLORS[i], "label": None if names is None else names[i]}
        if horizontal:
            ax.barh(offset, values, height=width, **kwargs)
        else:
            ax.bar(offset, values, width=width, **kwargs)
    if horizontal:
        ax.set_yticks(x, labels)
        ax.invert_yaxis()
        ax.grid(axis="x")
    else:
        ax.set_xticks(x, labels)
        ax.grid(axis="y")
    if names:
        ax.legend(loc="best", fontsize=8, facecolor="white", framealpha=.88, frameon=True, edgecolor="none")
    if pct:
        percent(ax, "x" if horizontal else "y")


def heatmap(fig, ax, frame, pct=False, cmap="Blues", **limits):
    image = ax.imshow(frame, aspect="auto", cmap=cmap, **limits)
    ax.set_xticks(range(len(frame.columns)), frame.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(frame.index)), frame.index)
    fig.colorbar(image, ax=ax, shrink=.82, format=PercentFormatter(1) if pct else None)
    if pct:
        for (i, j), value in np.ndenumerate(frame.to_numpy()):
            if np.isfinite(value):
                ax.text(j, i, f"{value:.1%}", ha="center", va="center",
                        color="white" if value > .10 else "#182942", fontsize=9)


def risk_profiles():
    overview = read("overview", True).set_index("period").loc[PERIODS]
    fig, ((ax, bx),) = canvas(2)
    bars(ax, PERIODS, [overview.transaction_count])
    ax.set_title("交易笔数")
    bars(bx, PERIODS, [overview.fraud_rate, overview.fraud_amount_share], ["欺诈率", "欺诈金额占比"], True)
    save(fig, "01_data_split", "三段时间样本的交易量与资金风险", "来源：overview.csv · 边界 10,438,003 与 13,151,880（相对秒）")
    profile = read("profiles_train", True)
    products = profile[profile.dimension.eq("产品")].sort_values("fraud_rate", ascending=False)
    fig, ((ax, bx),) = canvas(2)
    bars(ax, products.group, [products.fraud_rate], pct=True)
    bars(bx, products.group, [products.train_fraud_amount_share], pct=True)
    ax.set_title("组内欺诈率")
    bx.set_title("占 Train 欺诈总金额的比例")
    save(fig, "02_product_risk", "C 类欺诈率最高  W 类聚集更多欺诈金额", "来源：profiles_train.csv · 产品维度")
    fig, axes = canvas(2)
    for ax, dim in zip(axes[0], ["金额", "支付卡"]):
        group = profile[profile.dimension.eq(dim)]
        if dim == "金额":
            group = group.set_index("group").reindex(["0–50", "50–100", "100–200", "200–500", "500+"]).reset_index()
        labels = group.group.replace({"debit or credit": "未明确", "charge card": "签账卡", "credit": "信用卡", "debit": "借记卡"})
        bars(ax, labels, [group.fraud_rate, group.train_fraud_amount_share], ["组内欺诈率", "欺诈金额集中度"], True)
        ax.set_title(dim)
    save(fig, "03_amount_card", "金额区间和支付卡类型的风险如何分布", "来源：profiles_train.csv · Train；金额为原始单位")
    fig, ((ax,),) = canvas(height=5)
    cross = profile[profile.dimension.eq("产品×支付卡")].copy()
    cross[["product", "card"]] = cross.group.str.split(" / ", expand=True)
    heatmap(fig, ax, cross.pivot(index="product", columns="card", values="fraud_rate"), True)
    save(fig, "04_product_card", "产品与支付卡叠加后 哪些组合更易发生欺诈", "来源：profiles_train.csv · Train 组内欺诈率；空格表示无样本，稀有组合需结合表中笔数解读")
    proxy = read("proxy_train", True)
    own, common = [proxy[proxy.cohort.eq(c)] for c in ["各自有效样本", "C 共同样本"]]
    fig, ((ax, bx, cx),) = canvas(3)
    bars(ax, own.scheme, [own.coverage, own.repeated_pct], ["覆盖率", "重复组交易占比"], True)
    bars(bx, common.scheme, [common.avg_transactions])
    bars(cx, common.scheme, [common.max_transactions])
    for axes, title in zip((ax,bx,cx), ["各自有效样本", "共同样本平均组大小", "共同样本最大组大小"]):
        axes.set_title(title)
    save(fig, "05_proxy", "增加卡属性和地址能否减少代理主体过度合并", "来源：proxy_train.csv · Train；共同样本为 C 的有效交易")
    behavior = read("behavior_train", True)
    fig, axes = canvas(2)
    for ax, name, labels in zip(axes[0], ["txn_count_1h", "amount_ratio_24h"],
        [["缺失", "0", "1", "2–3", "4–9", "10+"], ["缺失", "无历史", "0–0.5", "0.5–1", "1–2", "2–5", "5+"]]):
        group = behavior[behavior.feature.eq(name)].set_index("group").reindex(labels)
        bars(ax, labels, [group.fraud_rate], pct=True)
        ax.set_title("1 小时交易笔数" if name == "txn_count_1h" else "当前金额与历史均值之比")
    save(fig, "06_history", "短时高频与金额偏离提供怎样的风险信号", "来源：behavior_train.csv · Train；1 小时 10+ 组为小样本")


def rules_and_models():
    overlap = read("rule_overlap", True).query("period == 'Train'")
    inc = read("rule_increment", True).query("period == 'Train'")
    fig, ((ax,bx),) = canvas(2)
    bars(ax, overlap["first"].str[-1] + " × " + overlap["second"].str[-1], [overlap.TP, overlap.FP], ["欺诈", "正常"])
    bars(bx, inc.strategy, [inc.TP, inc.FP], ["新增 TP", "新增 FP"])
    ax.set_title("规则编号两两交集")
    bx.set_title("在 R001 之外的增量")
    save(fig, "07_rule_overlap", "规则叠加带来多少新增识别与误伤", "来源：rule_overlap.csv、rule_increment.csv · Train")
    rules = read("rules_by_period", True)
    fig, axes = canvas(3)
    for i, (ax, period) in enumerate(zip(axes[0], PERIODS)):
        series = rules[(rules.period == period) & rules.strategy.str.startswith("S")]
        ax.scatter(series.FPR, series.Recall, s=47, color=COLORS[i])
        for row in series.itertuples():
            offset = (-13, -13) if row.strategy == "S2" else (5, 5)
            ax.annotate(row.strategy, (row.FPR,row.Recall), xytext=offset, textcoords="offset points")
        ax.set(xlim=(0,.31), ylim=(0,.64), title=period, xlabel="FPR")
        ax.grid()
        percent(ax); percent(ax, "x")
    axes[0,0].set_ylabel("Recall")
    save(fig, "08_rule_tradeoff", "S1 至 S5 的覆盖率需要付出多少正常交易误伤", "来源：rules_by_period.csv · 同一策略定义应用于三个时间窗口")
    iv = read("iv_ranking")
    fig, ((ax,),) = canvas(height=7.8)
    bars(ax, iv.feature, [iv.IV], horizontal=True)
    save(fig, "09_iv", "单变量分箱中 哪些字段更能区分欺诈交易", "来源：iv_ranking.csv · Train 拟合 22 个候选字段；IV 衡量单变量区分能力")
    models = read("models_by_period", True)
    valid, oot = [models[models.period.eq(p)].set_index("model").loc[MODELS] for p in PERIODS[1:]]
    fig, axes = canvas(3)
    for ax, key in zip(axes[0], ["AUC", "AP", "KS"]):
        bars(ax, MODELS, [valid[key], oot[key]], ["Valid", "OOT"], horizontal=True)
        ax.set_title(key)
    save(fig, "10_model_comparison", "跨时间后 六组模型还能维持多少排序能力", "来源：logistic_results.csv、lightgbm_results.csv、oot_model_results.csv")
    fig, axes = canvas(2)
    for ax, p, frame in zip(axes[0], PERIODS[1:], [valid, oot]):
        deltas = []
        for a, b in [("LR-A","LR-B"),("LR-B","LR-C"),("LGB-A","LGB-B"),("LGB-B","LGB-C")]:
            deltas.append(frame.loc[b, ["AUC", "AP", "Recall", "amount_coverage"]].astype(float)
                          - frame.loc[a, ["AUC", "AP", "Recall", "amount_coverage"]].astype(float))
        bars(ax, ["AUC", "AP", "Recall", "金额覆盖"], deltas, ["LR B−A","LR C−B","LGB B−A","LGB C−B"])
        ax.axhline(0,color=GRAY,linewidth=.8); ax.set_title(p)
    save(fig, "11_feature_increment", "代理可用性与历史行为带来了多少增量", "来源：models_by_period.csv · 纵轴为指标绝对变化；工作点由各模型在 Valid 选取")


def strategy_and_curves():
    points = read("prediction_curves", True)
    for period in PERIODS[1:]:
        fig, axes = canvas(3)
        for ax, metric, labels in zip(axes[0], ["ROC","PR","KS"],
                                      [("FPR","Recall"),("Recall","Precision"),("预测概率阈值","Recall − FPR")]):
            for i, name in enumerate(MODELS):
                curve = points[(points.period == period) & (points.model == name) & (points.curve == metric)].dropna()
                ax.plot(curve.x, curve.y, color=COLORS[i], lw=1.2, label=name)
            ax.set(title=metric, xlabel=labels[0], ylabel=labels[1]); ax.grid()
        axes[0,0].plot([0,1],[0,1],ls=":",color=GRAY)
        axes[0,1].axhline(read("overview",True).set_index("period").loc[period,"fraud_rate"],ls=":",color=GRAY)
        axes[0,-1].legend(fontsize=8, ncol=2)
        save(fig, f"12_curves_{period.lower()}", f"{period} 模型排序在不同工作点如何变化",
             "来源：保存的 Valid 预测与冻结模型 OOT 推理；绘图按真实曲线取点")
    lift = pd.concat([read("oot_lift_results"),read("final_scorecard_lift").assign(model="BIN-20")])
    fig, axes = canvas(3)
    for ax, key, title in zip(axes[0], ["Lift","Recall","amount_coverage"], ["累计 Lift","欺诈笔数覆盖","欺诈金额覆盖"]):
        for i,(name, group) in enumerate(lift.groupby("model", sort=False)):
            ax.plot(group.top_pct,group[key],marker="o",markersize=3,label=name,color=COLORS[i%6],
                    ls="--" if name == "BIN-20" else "-")
        ax.set(title=title, xlabel="OOT 审核比例 (%)", xticks=[1,5,10,20]); ax.grid()
        if key != "Lift":
            percent(ax)
    axes[0,0].legend(fontsize=8)
    save(fig, "13_lift", "给定审核容量 可以覆盖多少欺诈", "来源：oot_lift_results.csv、final_scorecard_lift.csv · Top-K 占全量交易")
    layers = [read(f"risk_strategy_{p.lower()}").set_index("strategy") for p in PERIODS[1:]]
    fig, axes = canvas(3)
    for ax,key,title in zip(axes[0],["transaction_count","fraud_coverage","amount_coverage"],["交易笔数","占欺诈笔数","占欺诈金额"]):
        bars(ax, ["放行","二次验证","模拟拒绝"], [f[key] for f in layers], PERIODS[1:], key!="transaction_count")
        ax.set_title(title)
    save(fig, "14_strategy_layers", "冻结阈值下 哪一层承载了多少风险与交易量", "来源：risk_strategy_valid.csv、risk_strategy_oot.csv")
    fig, ((ax,bx),) = canvas(2)
    constraints = read("strategy_constraints", True)
    for chart, action in [(ax,"拒绝"),(bx,"总打扰")]:
        frame = constraints[constraints.metric.eq(action)]
        bars(chart, frame.period, [frame.FPR], pct=True)
        chart.patches[-1].set_color(ORANGE if frame.FPR.iloc[-1] > frame.cap.iloc[-1] else TEAL)
        chart.axhline(frame.cap.iloc[-1],ls="--",color=ORANGE,label="模拟约束")
        chart.legend()
        for index, value in enumerate(frame.FPR):
            chart.annotate(f"{value:.4%}", (index,value), xytext=(0,4), textcoords="offset points",ha="center")
        chart.set(ylim=(0,frame.cap.iloc[-1]*1.30), title=f"正常交易{action}率")
    oot = constraints.loc[constraints.period.eq("OOT") & constraints.metric.eq("总打扰")].iloc[0]
    status = "超过" if oot.FPR > oot.cap else "满足"
    save(fig, "15_strategy_constraints", f"OOT 正常交易总打扰率{status} {oot.cap:.0%} 约束", "来源：strategy_constraints.csv · 分母为各窗口的全部正常交易")


def diagnostics():
    corr = read("correlation_matrix", index_col=0)
    fig, ((ax,),) = canvas(height=7.2)
    heatmap(fig,ax,corr,cmap="RdBu",vmin=-1,vmax=1)
    ax.tick_params(labelsize=7)
    save(fig,"16_woe_corr","哪些 WOE 特征携带高度重叠的信息","来源：correlation_matrix.csv · Train Pearson 相关系数")
    bins = read("binning_experiment_results").set_index("model")
    fig, ((ax,bx),) = canvas(2, 5)
    orig = read("vif_ranking").head(9)
    bars(ax,orig.feature,[orig.VIF],horizontal=True)
    bars(bx,["原始 LR-C","VIF 方案 A","VIF 方案 B","BIN-20"],
         [[orig.VIF.max(),read("vif_selected_features").VIF.max(),read("vif_selected_features_b").VIF.max(),
           bins.loc["BIN-20","max_VIF"]]],horizontal=True)
    for chart in [ax,bx]:
        chart.axvline(5,ls="--",color=ORANGE)
    ax.set_title("原始高 VIF 特征"); bx.set_title("各阶段最大 VIF")
    save(fig,"17_vif","多重共线性在筛选与重分箱后降低多少","来源：vif_ranking.csv、vif_selected_features*.csv、binning_experiment_results.csv")
    original = read("logistic_vif_coefficients").query("model == 'LR-C'").set_index("feature").coefficient
    constrained = read("LR-C-Constrained_coefficients").set_index("feature").coefficient
    final = read("final_scorecard_points").query("feature != 'BASE'").drop_duplicates("feature").set_index("feature").coefficient
    fig, ((ax,),) = canvas(height=7.4)
    bars(ax,original.index,[original,constrained.reindex(original.index),final.reindex(original.index)],
         ["原始 LR-C","全量符号约束","BIN-20（空白为移除）"],horizontal=True)
    ax.axvline(0, color=GRAY,lw=1)
    save(fig,"18_coefficients","方向约束压缩了哪些正向 WOE 系数","来源：logistic_vif_coefficients.csv、LR-C-Constrained_coefficients.csv、final_scorecard_points.csv")
    fig, ((ax,bx),) = canvas(2)
    bars(ax,bins.index,[bins.AUC,bins.AP],["Valid AUC","Valid AP"])
    final_oot = pd.concat([read("oot_model_results").query("model in ['LR-C','LGB-C']"),read("final_scorecard_oot")]).set_index("model").loc[["LR-C","BIN-20","LGB-C"]]
    bars(bx,final_oot.index,[final_oot.Recall,final_oot.FPR,final_oot.amount_coverage],
         ["Recall","FPR","欺诈金额覆盖率"],True)
    ax.set_title("Valid 高基数分箱对照"); bx.set_title("OOT 各模型工作点")
    save(fig,"19_scorecard_tradeoff","评分卡更易解释时 预测性能如何变化","来源：binning_experiment_results.csv、oot_model_results.csv、final_scorecard_oot.csv")
    fig, ((ax,bx),) = canvas(2,7)
    psi = read("score_psi_pairs",True)
    bars(ax,psi.comparison,[psi.PSI],horizontal=True)
    ax.set_title("LGB-C 输出 PSI")
    csi = read("csi_ranking")
    bars(bx,csi.feature,[csi.CSI_Train_Valid,csi.CSI_Train_OOT,csi.CSI_Valid_OOT],
         ["Train → Valid","Train → OOT","Valid → OOT"],horizontal=True)
    bx.set_title("21 个输入 CSI")
    save(fig,"20_psi_csi","输出和单变量分布变动能解释模型衰减吗","来源：score_psi.csv、risk_bin_drift.csv、csi_ranking.csv")
    risk = read("risk_bin_drift")
    fig, ((ax,bx),) = canvas(2)
    for chart, zoom in [(ax,risk),(bx,risk[risk.risk_bin.le(9)])]:
        for i,period in enumerate(PERIODS[1:]):
            g = zoom[zoom.period.eq(period)]
            chart.plot(g.risk_bin,g.fraud_rate,color=COLORS[i],marker="o",lw=1.5,label=f"{period} 实际")
            chart.plot(g.risk_bin,g.mean_prob,color=COLORS[i],ls="--",lw=1.3,label=f"{period} 预测均值")
        chart.set(xticks=sorted(zoom.risk_bin.unique()),xlabel="Train 固定风险箱")
        percent(chart); chart.grid(); chart.legend(fontsize=8)
    ax.set_title("全风险范围"); bx.set_title("风险箱 1–9 的细节")
    save(fig,"21_risk_bins","跨时间后 中低风险箱恶化与最高风险箱失去富集","来源：risk_bin_drift.csv · Train 固定切点；虚线为平均模型概率")
    drift = read("feature_risk_drift")
    fig, axes = canvas(3,5)
    for chart, name in zip(axes[0],["ProductCD","card6","DeviceType"]):
        group=drift[drift.feature.eq(name)].pivot(index="group",columns="period",values="fraud_rate")
        bars(chart,group.index,[group.Valid,group.OOT],PERIODS[1:],True,True)
        chart.set_title(name)
    save(fig,"22_segment_drift","哪些业务群体的真实风险随时间变化","来源：feature_risk_drift.csv · 交易笔数及更多业务群体见看板和 Excel")


if __name__ == "__main__":
    setup()
    risk_profiles()
    rules_and_models()
    strategy_and_curves()
    diagnostics()
