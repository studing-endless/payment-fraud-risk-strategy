"use strict";

const D = window.RISK_DATA;
const main = document.querySelector("#main");
const nav = document.querySelector("#nav");
const counts = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const pct = (value, digits = 2) => (100 * value).toFixed(digits) + "%";
const modelNames = ["LR-A", "LR-B", "LR-C", "LGB-A", "LGB-B", "LGB-C"];
const period2 = ["Valid", "OOT"];
const labels = {
  period:"数据集", group:"分组", strategy:"规则／策略", dimension:"维度", model:"模型", feature:"字段",
  transaction_count:"交易笔数", fraud_count:"欺诈笔数", fraud_rate:"欺诈率", fraud_amount:"欺诈金额",
  total_amount:"交易金额", fraud_amount_share:"组内欺诈金额占比", train_fraud_amount_share:"占 Train 欺诈金额",
  identity_count:"身份关联数", identity_coverage:"身份覆盖率", proxy_coverage:"代理可用率",
  start_time:"最小相对秒", end_time:"最大相对秒", coverage:"覆盖率", repeated_pct:"重复组交易占比",
  proxy_count:"代理组数", single_proxy_count:"单笔组数", avg_transactions:"平均组大小", max_transactions:"最大组大小",
  hit_count:"命中笔数", hit_rate:"命中率", amount_coverage:"欺诈金额覆盖率", metric:"约束口径", cap:"模拟上限",
  fraud_coverage:"欺诈笔数覆盖率", normal_affected_rate:"占全部正常交易", normal_count:"正常交易笔数",
  top_pct:"审核比例", selected_count:"审核笔数", mean_prob:"预测概率均值", population_pct:"交易占比",
  count:"交易笔数", risk_bin:"风险箱", woe_fallback_pct:"原始 WOE 回退率", missing_pct:"缺失率",
  rare_pct:"已见低频占比", unseen_pct:"未见类别占比", p_coverage:"付款邮箱覆盖", r_coverage:"收款邮箱覆盖",
  p_email_count:"付款邮箱笔数", r_email_count:"收款邮箱笔数", both_email_count:"两侧均有记录",
  PSI:"PSI", comparison:"比较时期", max_VIF:"最大 VIF", positive_coef:"正系数数",
  effective_features:"有效特征数", points:"分值", coefficient:"系数", bin:"分箱", cohort:"样本口径",
  scheme:"方案", fields:"分组字段", covered_transactions:"有效交易笔数", hit_rules:"规则命中条数",
  features:"字段数", threshold:"冻结工作点", source:"来源文件", prevalence:"样本欺诈率"
};
const rateFields = new Set(("fraud_rate fraud_amount_share train_fraud_amount_share identity_coverage proxy_coverage coverage " +
  "repeated_pct hit_rate amount_coverage cap fraud_coverage normal_affected_rate mean_prob population_pct " +
  "p_coverage r_coverage Precision Recall FPR prevalence").split(" "));
const sourceFor = (...keys) => keys.map(key => D.sources[key]).join("、");
const filter = (key, field, value) => D[key].filter(row => row[field] === value);
const optionsFor = (key, field, order) => order.filter(value => D[key].some(row => row[field] === value));

function node(tag, content, className) {
  const item = document.createElement(tag);
  if (content !== undefined) item.textContent = content;
  if (className) item.className = className;
  return item;
}
function display(key, value) {
  if (value === null || value === undefined) return "—";
  if (typeof value !== "number") return value;
  if (rateFields.has(key)) return pct(value, key === "FPR" || key === "normal_affected_rate" ? 4 : 2);
  if (key === "top_pct" || ["missing_pct","rare_pct","unseen_pct","woe_fallback_pct","train_other_pct","valid_other_pct","valid_unseen_pct"].includes(key)) {
    return value.toFixed(key === "top_pct" ? 0 : 4) + "%";
  }
  if (key === "threshold") return String(value);
  if (key.includes("amount") || key === "points" || key === "avg_transactions") return decimal.format(value);
  return Number.isInteger(value) ? counts.format(value) : value.toFixed(key.startsWith("CSI") || key === "PSI" ? 6 : 4);
}
function table(rows, columns = Object.keys(rows[0] || {})) {
  if (!rows.length) return node("p", "当前筛选条件无数据。", "note");
  const wrap = node("div", undefined, "table-wrap");
  wrap.tabIndex = 0;
  const t = node("table"), head = t.createTHead().insertRow();
  for (const key of columns) {
    const th = node("th", labels[key] || key);
    th.scope = "col";
    head.append(th);
  }
  const body = t.createTBody();
  for (const row of rows) {
    const tr = body.insertRow();
    for (const key of columns) {
      const td = tr.insertCell();
      td.textContent = display(key, row[key]);
      if ((key === "FPR" && row.cap !== undefined && row.FPR > row.cap) ||
          (key === "状态" && row[key] === "超过上限")) td.className = "bad";
    }
  }
  wrap.append(t);
  return wrap;
}
function panel(title, children, sources = "") {
  const section = node("section", undefined, "card");
  if (title) section.append(node("h2", title));
  section.append(...children);
  if (sources) section.append(node("p", "来源 · " + sources, "source"));
  return section;
}
function picture(file, alt) {
  const img = node("img", undefined, "chart-embed");
  img.src = "../figures/" + file + ".png";
  img.alt = alt;
  img.loading = "lazy";
  return img;
}
function expandable(title, ...children) {
  const details = node("details");
  details.append(node("summary", title), ...children);
  return details;
}
function controls(definitions, render) {
  const area = node("div");
  const toolbar = node("div", undefined, "toolbar");
  const results = node("div");
  const selects = definitions.map(([caption, values]) => {
    const label = node("label", caption), element = node("select");
    for (const option of values) element.append(new Option(option, option));
    label.append(element); toolbar.append(label);
    return element;
  });
  const refresh = () => results.replaceChildren(...render(...selects.map(el => el.value)));
  selects.forEach(el => el.addEventListener("change", refresh));
  refresh(); area.append(toolbar, results);
  return area;
}
function barList(rows, label, value) {
  const bars = node("div", undefined, "bar-list");
  const max = Math.max(.0001, ...rows.map(row => row[value]));
  for (const row of rows) {
    const line = node("div", undefined, "bar-row");
    const track = node("div", undefined, "track"), fill = node("div", undefined, "fill");
    fill.style.width = 100 * row[value] / max + "%";
    track.append(fill);
    line.append(node("span", row[label]), track, node("strong", display(value, row[value])));
    bars.append(line);
  }
  return bars;
}
function chartPanel(file, title) {
  return panel(null, [picture(file, title)]);
}
function detailsTable(title, key, columns) {
  return expandable(title, panel(null, [table(D[key], columns)], sourceFor(key)));
}
function heading(title, description) {
  const wrap = node("div", undefined, "heading");
  const left = node("div");
  left.append(node("h1", title), node("p", description, "subtitle"));
  wrap.append(left);
  main.append(wrap);
}
function overview() {
  heading("业务风险总览", "支付反欺诈与风控策略分析 · 公开竞赛交易样本");
  const tiles = node("div", undefined, "tiles");
  const all = D.overview[0];
  for (const key of ["transaction_count","fraud_count","fraud_rate","fraud_amount_share","identity_coverage"]) {
    const item = node("div", undefined, "metric");
    item.append(node("small", labels[key]), node("strong", display(key, all[key])));
    tiles.append(item);
  }
  const affected = D.strategy_constraints.find(r => r.period === "OOT" && r.metric === "总打扰");
  const exceeds = affected.FPR > affected.cap;
  const status = exceeds ? "未达标" : "达标";
  main.append(tiles, node("div",
    `OOT 约束${status} · 冻结策略正常交易总打扰率 ${pct(affected.FPR, 4)}，模拟上限 ${pct(affected.cap, 0)}。`,
    exceeds ? "notice" : "note"));
  const grid = node("div", undefined, "grid");
  const findings = node("div", undefined, "key-list");
  const product = filter("profiles_train","dimension","产品");
  const c = product.find(r => r.group === "C"), w = product.find(r => r.group === "W");
  const valid = D.models_by_period.find(r => r.model === "LGB-C" && r.period === "Valid");
  const oot = D.models_by_period.find(r => r.model === "LGB-C" && r.period === "OOT");
  const s2 = D.rules_by_period.find(r => r.strategy === "S2" && r.period === "OOT");
  const reduced = 1 - oot.FP / s2.FP;
  for (const [title, note] of [
    ["频率和金额给出不同优先级", "Train 的 C 类欺诈率 " + pct(c.fraud_rate) + "。W 类占 Train 欺诈金额 " + pct(w.train_fraud_amount_share) + "。"],
    ["接近的召回率，更少的正常误报", "OOT 上 LGB-C 与 S2 的召回率分别为 " + pct(oot.Recall) + " 和 " + pct(s2.Recall) + "，正常误报减少 " + pct(reduced) + "。"],
    ["跨时间排序与金额覆盖下降", "LGB-C 的 AUC 从 " + valid.AUC.toFixed(4) + " 降至 " + oot.AUC.toFixed(4) + "，欺诈金额覆盖率从 " + pct(valid.amount_coverage) + " 降至 " + pct(oot.amount_coverage) + "。"],
    ["评分卡方向更一致", "BIN-20 最大 VIF " + D.binning_experiment_results[2].max_VIF.toFixed(2) + "，无正向 WOE 系数，OOT 欺诈金额覆盖率 " + pct(D.final_scorecard_oot[0].amount_coverage) + "。"]
  ]) {
    const item = node("div", undefined, "key-item");
    item.append(node("h3", title), node("p", note)); findings.append(item);
  }
  grid.append(panel("主要发现", [findings], sourceFor("profiles_train","rules_by_period","models_by_period","binning_experiment_results","final_scorecard_oot")),
              chartPanel("02_product_risk","Train 产品欺诈率与欺诈金额集中度"));
  main.append(grid, panel("时间划分与风险基线", [
    table(D.overview, ["period","transaction_count","fraud_count","fraud_rate","fraud_amount_share","identity_coverage","start_time","end_time"]),
    node("p","全量可见标签的初步画像用于学习探索，正式规则开发使用 Train。","note")
  ], sourceFor("overview")), detailsTable("全量身份关联探索","identity_exploration_full"), detailsTable("各期原始缺失率","raw_missingness"));
}
function profiles() {
  heading("风险画像与规则分析", "Train 开发画像 · 相同规则在三个时间窗口的覆盖与误伤");
  main.append(panel("按业务维度查看风险", [controls([
    ["风险维度", optionsFor("profiles_train","dimension",["产品","金额","支付卡","产品×支付卡","设备","付款邮箱","收款邮箱"])],
    ["排序", ["欺诈金额","欺诈率","交易笔数"]]
  ], (dimension, sort) => {
    const field = {"欺诈金额":"fraud_amount","欺诈率":"fraud_rate","交易笔数":"transaction_count"}[sort];
    const rows = filter("profiles_train","dimension",dimension).sort((a,b) => b[field]-a[field]);
    return [barList(rows.slice(0, 8),"group",field), table(rows,
      ["group","transaction_count","fraud_count","fraud_rate","fraud_amount","train_fraud_amount_share","lift"])];
  })], sourceFor("profiles_train")), detailsTable("按产品查看邮箱覆盖率","email_coverage_train"));
  main.append(panel("规则和组合策略的跨时间表现", [
    node("p","R001 为 C 类且信用卡，R002 为 W 类且金额 ≥ 200，R003 为移动设备，R004 为 1 小时历史交易 ≥ 4 笔。","note"),
    node("p","S1 = R001，S2 = R001 或 R003，S3 = S2 或 R004，S4 = S2 或 R002，S5 = R001 且 R003。","note"),
    controls([["数据集",D.config.periods],["类型",["组合策略","单规则"]]], (period, type) => {
      const rows = filter("rules_by_period","period",period).filter(r => r.strategy.startsWith(type === "组合策略" ? "S" : "R"));
      return [table(rows, ["strategy","hit_count","hit_rate","TP","FP","Precision","Recall","FPR","amount_coverage","Lift"])];
    })
  ], sourceFor("rules_by_period")), chartPanel("08_rule_tradeoff","组合规则的 Recall 与 FPR"),
  detailsTable("规则两两重叠","rule_overlap"),detailsTable("R001 基础上的增量","rule_increment"),
  detailsTable("命中条数与风险","rule_count_risk"));
}
function features() {
  heading("特征工程与模型评估", "代理主体方案 · 历史特征 · 基础模型消融");
  main.append(panel("代理主体对照", [controls([["样本口径",["各自有效样本","C 共同样本"]]],
    cohort => [table(filter("proxy_train","cohort",cohort),
      ["scheme","fields","covered_transactions","coverage","proxy_count","repeated_pct","avg_transactions","max_transactions"])]),
    node("p","代理组合以卡字段与地址区域构成。窗口排除同秒与后续交易，代理缺失时保留历史特征为空。","note")
  ], sourceFor("proxy_train")),panel("Train 历史行为分组",[
    controls([["行为特征",["txn_count_1h","txn_count_24h","txn_amount_24h","amount_ratio_24h"]]],
      feature => [table(filter("behavior_train","feature",feature),["group","transaction_count","fraud_count","fraud_rate","fraud_amount","lift"])])
  ],sourceFor("behavior_train")),panel("验证集与跨时间模型对比",[
    controls([["数据集",period2],["系列",["全部","LR","LGB"]]], (period, family) => {
      const rows = filter("models_by_period","period",period).filter(r => family === "全部" || r.model.startsWith(family));
      return [table(rows,["model","AUC","AP","KS","Precision","Recall","FPR","TP","FP","amount_coverage","Lift"])];
    })
  ],"outputs/logistic_results.csv、outputs/lightgbm_results.csv、outputs/oot_model_results.csv"),
  chartPanel("11_feature_increment","模型特征阶段的边际变化"),
  detailsTable("22 个候选特征的 IV 排名","iv_ranking"),
  expandable("查看 ROC PR 与 KS 曲线",panel(null,[controls([["数据集",period2]],
    period => [picture("12_curves_"+period.toLowerCase(),period+" 的 ROC PR KS")])]))
  );
}
function strategy() {
  heading("风控策略评估", "LGB-C 冻结阈值 · 低风险放行、中风险二次验证、高风险模拟拒绝");
  const high = String(D.thresholds.threshold_high), low = String(D.thresholds.threshold_low);
  main.append(panel("冻结策略", [
    node("p","放行 p < " + low + "，二次验证 " + low + " ≤ p < " + high + "，模拟拒绝 p ≥ " + high + "。","note"),
    node("p","阈值从 Valid ROC 候选中分别在 1% 和 5% 的模拟 FPR 约束下最大化 Recall。","note"),
    controls([["评估数据集",["OOT","Valid"]]], period => {
      const rows = filter("strategy_constraints","period",period).map(r => ({...r,"状态":r.FPR > r.cap ? "超过上限":"达标"}));
      const layer = D["risk_strategy_" + period.toLowerCase()].map(r => ({...r,
        strategy: {"Pass":"放行","Review":"二次验证","Reject":"模拟拒绝"}[r.strategy]}));
      return [table(rows,["metric","FPR","cap","状态","Recall","amount_coverage","TP","FP"]),
              node("h3","各层构成"),table(layer,["strategy","transaction_count","normal_count","fraud_count","fraud_rate",
                "fraud_coverage","normal_affected_rate","fraud_amount","amount_coverage"])];
    })
  ],"outputs/strategy_thresholds.json、outputs/risk_strategy_valid.csv、outputs/risk_strategy_oot.csv"),
  chartPanel("15_strategy_constraints","Valid 与 OOT 正常交易影响率"),
  panel("OOT 冻结策略与传统规则的工作点", [
    table([
      D.rules_by_period.find(r => r.period === "OOT" && r.strategy === "S2"),
      {...D.strategy_constraints.find(r => r.period === "OOT" && r.metric === "总打扰"), strategy:"LGB-C"}
    ],["strategy","Recall","FP","FPR","amount_coverage"]),
    node("p","比较同一窗口各自既定工作点。欺诈金额覆盖衡量命中样本中的资金风险覆盖。","note")
  ],sourceFor("rules_by_period","strategy_constraints")),
  panel("给定审核容量下的 OOT 捕获",[
    node("p","Top-K 以全部交易为分母。FPR 以正常交易为分母。","note"),
    controls([["模型",["LGB-C",...modelNames.filter(m => m !== "LGB-C"),"BIN-20"]]], name => [
      table(name === "BIN-20" ? D.final_scorecard_lift : filter("oot_lift_results","model",name),
        ["top_pct","TP","Recall","Lift","amount_coverage"])
    ])
  ],sourceFor("oot_lift_results","final_scorecard_lift")));
}
function scorecard() {
  heading("评分卡解释与诊断", "原始 LR-C · VIF 筛选 · 符号约束 · 高基数重分箱");
  main.append(panel(D.public ? "BIN-20 分值示例" : "BIN-20 的分值贡献", [
    node("p","总分 = 基础分 + 各字段分箱分值。WOE 定义为 ln(正常占比 / 欺诈占比)，分数越高对应更低的模型风险。","note"),
    controls([["字段",[...new Set(D.final_scorecard_points.map(r => r.feature))]]], feature =>
      [table(filter("final_scorecard_points","feature",feature),["feature","bin","WOE","coefficient","points"])])
  ],sourceFor("final_scorecard_points")),chartPanel("17_vif","筛选与分箱前后最大 VIF"),
  chartPanel("18_coefficients","原始与修订系数"),
  panel("Valid 低频合并阈值对照",[
    table(D.binning_experiment_results,["model","max_VIF","positive_coef","effective_features","AUC","AP","KS","Recall","FPR","amount_coverage"]),
    node("p","BIN-20 以 Valid AP 为主要选择指标。OOT 评估沿用已查看过的窗口，属于探索性跨时间评价。","note")
  ],sourceFor("binning_experiment_results")),chartPanel("19_scorecard_tradeoff","评分卡的解释性与预测权衡"),
  detailsTable("WOE 高相关特征对","high_correlation_pairs"),detailsTable("VIF 方案 A 剔除过程","vif_removed_features"),
  detailsTable("VIF 方案 B 剔除过程","vif_removed_features_b"),detailsTable("VIF 筛选后模型","logistic_vif_results"),
  detailsTable("符号约束实验","logistic_constrained_results"),detailsTable("高基数诊断","binning_diagnosis"));
}
function monitoring() {
  heading("风险监控与模型复盘", "分布稳定性、风险关系变化与跨时间性能");
  main.append(panel("冻结 LGB-C 的输出与输入分布", [
    table(D.score_psi_pairs),
    controls([["CSI 比较",["CSI_Valid_OOT","CSI_Train_Valid","CSI_Train_OOT"]]], key =>
      [table([...D.csi_ranking].sort((a,b) => b[key]-a[key]),["feature",key])]),
    node("p","Valid → OOT 的单变量 CSI 均低于 0.1。card5 和 card1 在一些 Train 对比中超过 0.1。","note")
  ],sourceFor("score_psi_pairs","csi_ranking")),chartPanel("21_risk_bins","固定风险分箱的实际欺诈率与预测均值"),
  panel("风险箱与业务群体实际表现",[
    controls([["诊断维度",["风险十分位",...optionsFor("feature_risk_drift","feature",
      ["ProductCD","card6","card3","DeviceType","frequency_group","proxy_available"])]],
      ["时间窗口",["OOT","Valid"]]], (feature,period) => {
      const isRisk = feature === "风险十分位";
      const rows = isRisk ? D.risk_bin_drift : filter("feature_risk_drift","feature",feature);
      return [table(rows.filter(r => r.period === period),[isRisk ? "risk_bin":"group","count","population_pct",
        "fraud_count","fraud_rate","mean_prob","fraud_amount"])];
    }),
    node("p","部分中低风险箱真实欺诈率上升，最高风险箱欺诈富集下降。结果为风险关系变化与可能的概念漂移提供间接证据，联合分布变化仍有待检验。","note")
  ],sourceFor("risk_bin_drift","feature_risk_drift")),panel("原始 WOE 类别稳定性",[
    controls([["数据集",["OOT","Valid","Train"]]], period =>
      [table(filter("category_stability","period",period),["feature","missing_pct","rare_pct","unseen_pct","woe_fallback_pct"])]),
    node("p","未见类别可以进入已有 OTHER 箱；回退率衡量原始 WOE 映射实际落入默认值的次数。","note")
  ],sourceFor("category_stability")));
}

const views = [
  ["业务风险总览",overview], ["风险画像与规则",profiles], ["特征工程与模型",features],
  ["风控策略评估",strategy], ["评分卡解释与诊断",scorecard], ["风险监控与复盘",monitoring]
];
function openView(index) {
  const selected = Number.isInteger(index) && index >= 0 && index < views.length ? index : 0;
  for (const [i, button] of Array.from(nav.children).entries()) {
    if (i === selected) button.setAttribute("aria-current","page"); else button.removeAttribute("aria-current");
  }
  main.replaceChildren(); views[selected][1]();
  window.scrollTo(0,0);
}
if (D) {
  document.querySelector("#scope").textContent = D.public ? "IEEE-CIS · 公开汇总" : "IEEE-CIS · 本地明细";
  views.forEach(([title], index) => {
    const button = node("button", title);
    button.type = "button";
    button.addEventListener("click", () => {
      if (location.hash === "#"+index) return;
      location.hash = String(index);
    });
    nav.append(button);
  });
  const route = () => openView(Number(location.hash.slice(1)));
  window.addEventListener("hashchange", () => {
    route();
    main.focus({preventScroll:true});
  });
  route();
}
