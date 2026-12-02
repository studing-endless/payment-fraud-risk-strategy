"use strict";

const D = window.RISK_DATA;
const main = document.querySelector("#main");
const nav = document.querySelector("#nav");
const counts = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const pct = (value, digits = 2) => (100 * value).toFixed(digits) + "%";
const fixed = digits => value => value.toFixed(digits);
const percent = digits => value => pct(value, digits);
const modelNames = ["LR-A", "LR-B", "LR-C", "LGB-A", "LGB-B", "LGB-C"];
const period2 = ["Valid", "OOT"];
const labels = {
  period:"数据集", group:"分组", strategy:"规则／策略", dimension:"维度", model:"模型", feature:"字段",
  transaction_count:"交易笔数", fraud_count:"欺诈笔数", fraud_rate:"欺诈率", fraud_amount:"欺诈金额",
  total_amount:"交易金额", fraud_amount_share:"组内欺诈金额占比", train_fraud_amount_share:"占 Train 欺诈金额",
  identity_group:"身份关联分组", identity_count:"身份关联数", identity_coverage:"身份覆盖率", proxy_coverage:"代理可用率",
  start_time:"最小相对秒", end_time:"最大相对秒", coverage:"覆盖率", repeated_pct:"重复组交易占比",
  proxy_count:"代理组数", single_proxy_count:"单笔组数", avg_transactions:"平均组大小", max_transactions:"最大组大小",
  hit_count:"命中笔数", hit_rate:"命中率", amount_coverage:"欺诈金额覆盖率", metric:"约束口径", cap:"模拟上限",
  fraud_coverage:"欺诈笔数覆盖率", normal_affected_rate:"占全部正常交易", normal_count:"正常交易笔数",
  top_pct:"审核比例", selected_count:"审核笔数", mean_prob:"预测概率均值", population_pct:"交易占比",
  count:"交易笔数", risk_bin:"风险箱", woe_fallback_pct:"原始 WOE 回退率", missing_pct:"缺失率",
  rare_pct:"已见低频占比", unseen_pct:"未见类别占比", p_coverage:"付款邮箱覆盖", r_coverage:"收款邮箱覆盖",
  p_email_count:"付款邮箱笔数", r_email_count:"收款邮箱笔数", both_email_count:"两侧均有记录",
  PSI:"PSI", comparison:"比较时期", max_VIF:"最大 VIF", positive_coef:"正系数个数",
  effective_features:"有效特征数", points:"分值", coefficient:"系数", bin:"分箱", cohort:"样本口径",
  scheme:"方案", fields:"分组字段", covered_transactions:"有效交易笔数", hit_rules:"规则命中条数",
  features:"字段数", threshold:"冻结工作点（约）", source:"来源文件", prevalence:"样本欺诈率",
  lift:"提升度", FPR:"正常误报率", Recall:"欺诈召回率", Precision:"精确率", TP:"命中欺诈笔数",
  FP:"误报正常笔数", ProductCD:"产品类型", first:"规则一", second:"规则二", step:"剔除顺序",
  feature1:"字段一", feature2:"字段二", correlation:"相关系数",
  CSI_Train_Valid:"Train → Valid CSI", CSI_Train_OOT:"Train → OOT CSI", CSI_Valid_OOT:"Valid → OOT CSI"
};
const rateFields = new Set(("fraud_rate fraud_amount_share train_fraud_amount_share identity_coverage proxy_coverage coverage " +
  "repeated_pct hit_rate amount_coverage cap fraud_coverage normal_affected_rate mean_prob population_pct " +
  "p_coverage r_coverage Precision Recall FPR prevalence Train Valid OOT").split(" "));
const sourceFor = (...keys) => keys.map(key => D.sources[key]).filter(Boolean).join("、");
const filter = (key, field, value) => D[key].filter(row => row[field] === value);
const optionsFor = (key, field, order) => order.filter(value => D[key].some(row => row[field] === value));
const series = (name, color, values, extra) => ({name, color, values, ...extra});

function node(tag, content, className) {
  const item = document.createElement(tag);
  if (content !== undefined) item.textContent = content;
  if (className) item.className = className;
  return item;
}
function display(key, value, exact = false) {
  if (value === null || value === undefined) return "—";
  if (typeof value !== "number") return value;
  if (rateFields.has(key)) return pct(value, key === "FPR" || key === "normal_affected_rate" ? 4 : 2);
  if (/^(top|missing|rare|unseen|woe_fallback|train_other|valid_other|valid_unseen)_pct$/.test(key)) {
    return value.toFixed(key === "top_pct" ? 0 : 4) + "%";
  }
  if (key === "threshold") return exact ? String(value) : value.toFixed(4);
  if (key.includes("amount") || key === "points" || key === "avg_transactions") return decimal.format(value);
  if (["AUC","AP","KS","Lift","lift"].includes(key)) return value.toFixed(4);
  return Number.isInteger(value) ? counts.format(value) : value.toFixed(key.startsWith("CSI") || key === "PSI" ? 6 : 4);
}
function table(rows, columns = Object.keys(rows[0] || {}), {exact = false} = {}) {
  if (!rows.length) return node("p", "当前筛选条件无数据。", "note");
  const wrap = node("div", undefined, "table-wrap");
  wrap.tabIndex = 0;
  wrap.setAttribute("role", "region");
  wrap.setAttribute("aria-label", "可滚动数据表");
  const t = node("table"), head = t.createTHead().insertRow();
  for (const key of columns) {
    const th = node("th", exact && key === "threshold" ? "冻结工作点（完整精度）" : labels[key] || key);
    th.scope = "col";
    if (rows.some(row => typeof row[key] === "number")) th.classList.add("numeric");
    head.append(th);
  }
  const body = t.createTBody();
  for (const row of rows) {
    const tr = body.insertRow();
    for (const key of columns) {
      const td = tr.insertCell();
      td.textContent = display(key, row[key], exact);
      if (typeof row[key] === "number") td.classList.add("numeric");
      if ((key === "FPR" && row.cap !== undefined && row.FPR > row.cap) || row[key] === "超过上限") td.classList.add("bad");
    }
  }
  wrap.append(t);
  return wrap;
}
function panel(title, children, sources = "", description = "") {
  const section = node("section", undefined, "card");
  if (title) section.append(node("h2", title));
  if (description) section.append(node("p", description, "card-context"));
  section.append(...children);
  if (sources) section.append(node("p", "本地来源 · " + sources, "source"));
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
  const area = node("div", undefined, "interactive");
  const toolbar = node("div", undefined, "toolbar");
  const results = node("div", undefined, "control-result");
  const selects = definitions.map(([caption, values, initial]) => {
    const label = node("label", caption), element = node("select");
    element.setAttribute("aria-label", caption);
    for (const option of values) {
      const [value, text] = Array.isArray(option) ? option : [option, option];
      element.append(new Option(text, value));
    }
    if (initial) element.value = initial;
    label.append(element);
    toolbar.append(label);
    return element;
  });
  const refresh = () => results.replaceChildren(...render(...selects.map(el => el.value)));
  selects.forEach(el => el.addEventListener("change", refresh));
  refresh();
  area.append(toolbar, results);
  return area;
}
function grid(...content) {
  const item = node("div", undefined, "grid");
  item.append(...content);
  return item;
}
function split(...content) {
  const item = grid(...content);
  item.classList.add("split");
  return item;
}
function detailsTable(title, key, columns) {
  return expandable(title, table(D[key], columns), node("p", "本地来源 · " + sourceFor(key), "source"));
}
function heading(title, context, conclusion) {
  const wrap = node("header", undefined, "heading");
  const meta = node("div", undefined, "page-meta");
  meta.append(node("span", "IEEE-CIS", "meta-source"), node("span", context),
    node("span", D.public ? "离线评估 · 公开汇总" : "离线评估 · 本地汇总", "meta-scope"));
  wrap.append(meta, node("h1", title), node("p", conclusion, "subtitle"));
  main.append(wrap);
}
function stats(items, className = "") {
  const list = node("dl", undefined, "stats " + className);
  for (const [label, value, caption] of items) {
    const item = node("div", undefined, "stat");
    item.append(node("dt", label), node("dd", value));
    if (caption) item.append(node("small", caption));
    list.append(item);
  }
  return list;
}

const constraintRows = period => filter("strategy_constraints", "period", period)
  .map(row => ({...row, 状态:row.FPR > row.cap ? "超过上限" : "达标"}));
const riskLabels = {Pass:"放行", Review:"二次验证", Reject:"模拟拒绝"};
const layersFor = period => D["risk_strategy_" + period.toLowerCase()];
function riskStatus(period) {
  const group = node("div", undefined, "risk-status");
  for (const row of constraintRows(period)) {
    const failed = row.FPR > row.cap;
    const item = node("div", undefined, "risk-status-item " + (failed ? "is-bad" : "is-good"));
    const top = node("div", undefined, "risk-status-title");
    top.append(node("strong", row.metric === "拒绝" ? "正常交易直接拒绝率" : "正常交易总打扰率"),
      node("span", failed ? "超限" : "达标", "status-pill"));
    const bullet = svgNode("svg",{viewBox:"0 0 120 14",preserveAspectRatio:"none",class:"constraint-bullet",
      role:"img","aria-label":"实际 " + pct(row.FPR,4) + "，模拟上限 " + pct(row.cap,0)});
    // 横轴从零到约束的 1.2 倍。不同指标的基准用各自上限归一化。
    bullet.append(svgNode("rect",{x:0,y:3,width:120,height:8,rx:1,class:"bullet-bg"}),
      svgNode("rect",{x:0,y:3,width:Math.min(120,100*row.FPR/row.cap),height:8,rx:1,class:"bullet-value"}),
      svgNode("line",{x1:100,x2:100,y1:0,y2:14,class:"bullet-cap"}));
    item.append(top, node("b", pct(row.FPR, 4)), bullet, node("small", "模拟上限 " + pct(row.cap, 0)));
    group.append(item);
  }
  return group;
}
function layerChart(period, fraud = false) {
  const rows = layersFor(period);
  const total = rows.reduce((sum, row) => sum + row.transaction_count, 0);
  const label = fraud ? "风险层欺诈笔数覆盖" : "风险层交易占比";
  return distributionPlot(period + " " + label, rows.map(r => ({
    name:riskLabels[r.strategy], color:chartColors[r.strategy],
    value:fraud ? r.fraud_coverage : r.transaction_count / total,
    detail:fraud ? counts.format(r.fraud_count) + " 笔欺诈" : counts.format(r.transaction_count) + " 笔 · 组内欺诈率 " + pct(r.fraud_rate)
  })), percent(2));
}
function outcomeData() {
  const model = period => D.models_by_period.find(r => r.model === "LGB-C" && r.period === period);
  const valid = model("Valid"), oot = model("OOT");
  const s2 = D.rules_by_period.find(r => r.strategy === "S2" && r.period === "OOT");
  const lift = D.oot_lift_results.find(r => r.model === "LGB-C" && r.top_pct === 5);
  return {valid, oot, s2, lift, reduced:1 - oot.FP / s2.FP};
}
function comparisonCard(oot, s2) {
  const rules = filter("rules_by_period","period","OOT").filter(r => /^S[1-5]$/.test(r.strategy));
  return panel("风险覆盖与正常交易误伤的权衡", [
    scatterPlot("OOT 规则与模型既定工作点", [
      ...rules.map(r => ({name:r.strategy,x:r.FPR,y:r.Recall,kind:"规则"})),
      {name:"LGB-C",x:oot.FPR,y:oot.Recall,kind:"模型"}
    ]),
    node("p","每个散点对应一个既定工作点。LGB-C 的欺诈召回率为 " + pct(oot.Recall) + "，接近 S2 的 " + pct(s2.Recall) +
      "。正常误报由 " + counts.format(s2.FP) + " 笔降至 " + counts.format(oot.FP) + " 笔。","note"),
    expandable("查看既定工作点明细",table([...rules,{...oot,strategy:"LGB-C"}],["strategy","Recall","FP","FPR","amount_coverage"]))
  ], sourceFor("rules_by_period","models_by_period"), "OOT 同一窗口 · 各自既定工作点");
}
function overviewRiskChart() {
  const rows = [...D.risk_bin_drift].sort((a,b) => a.risk_bin-b.risk_bin);
  const keys = [...new Set(rows.map(r => r.risk_bin))];
  const lines = period2.map(period => series(period,chartColors[period],
    keys.map(key => rows.find(r => r.period===period && r.risk_bin===key).fraud_rate)));
  // 图的四个等距刻度按整个百分点显示，悬浮信息仍保留两位小数。
  const step = Math.ceil(Math.max(...lines.flatMap(row => row.values)) * 25) / 100;
  return linePlot("固定风险箱的真实欺诈率",keys,lines,percent(2),4 * step,percent(0));
}
function overview() {
  const all = D.overview.find(row => row.period === "全量");
  const {valid, oot, s2, lift, reduced} = outcomeData();
  const product = filter("profiles_train","dimension","产品");
  const c = product.find(r => r.group === "C"), w = product.find(r => r.group === "W");
  heading("业务风险总览", "Train / Valid / OOT",
    "在相近的欺诈召回率下，LGB-C 减少正常交易误报，同时覆盖更多欺诈金额。跨时间评估中，冻结策略总打扰率仍超过模拟上限。");
  const lead = node("section", undefined, "card outcome");
  const pair = node("div", undefined, "outcome-pair");
  for (const [label,value,unit,detail] of [
    ["正常交易误报降幅",pct(reduced),"",counts.format(s2.FP) + " → " + counts.format(oot.FP) + " 笔"],
    ["欺诈金额覆盖提升","+" + ((oot.amount_coverage - s2.amount_coverage) * 100).toFixed(2),
      "个百分点",pct(s2.amount_coverage) + " → " + pct(oot.amount_coverage)]
  ]) {
    const item = node("div",undefined,"outcome-item");
    const number = node("strong",value,"outcome-number");
    if (unit) number.append(node("small",unit));
    item.append(node("h3",label),number,node("p",detail,"outcome-context"));
    pair.append(item);
  }
  lead.append(node("h2", "策略价值 · 减少误伤，扩大金额覆盖"),pair,
    node("p","OOT · LGB-C 对比 S2 · 欺诈召回率 " + pct(s2.Recall) + " → " + pct(oot.Recall),"outcome-context"),
    stats([["LGB-C OOT AUC", oot.AUC.toFixed(4), "跨时间排序能力"],
      ["Top 5% 累计 Lift", lift.Lift.toFixed(4), "按预测风险优先审核"]], "compact"),
    node("p","金额覆盖按命中的欺诈金额占全部欺诈金额计算。实际挽损需另行验证。","outcome-context"));
  const first = grid(lead, panel("冻结策略约束", [
    riskStatus("OOT"), node("p","总打扰包含二次验证与模拟拒绝。纵线标记各自的模拟上限，两项均以正常交易为分母。","note")
  ], sourceFor("strategy_constraints"), "OOT · Valid 确定的冻结阈值"));
  first.classList.add("primary-grid");
  main.append(first, stats([["交易总量", counts.format(all.transaction_count)], ["整体欺诈率", pct(all.fraud_rate)],
    ["已标记欺诈", counts.format(all.fraud_count) + " 笔"]], "dataset-stats"),
  split(comparisonCard(oot, s2), panel("产品风险集中度", [
    bubblePlot("Train 产品风险规模气泡图",product,counts.format,pct,decimal.format),
    node("p","横轴为交易笔数，纵轴为组内欺诈率，气泡面积表示源数据单位下的欺诈金额。","chart-key"),
    node("p","C 类欺诈率为 " + pct(c.fraud_rate) + "。W 类贡献了 Train 欺诈金额的 " + pct(w.train_fraud_amount_share) + "。","note")
  ], sourceFor("profiles_train"), "Train · 各点代表一种产品")),
  split(panel("三段式风险分层", [layerChart("OOT"),
    node("h3","各层占全部欺诈笔数", "chart-subtitle"),
    layerChart("OOT",true)
  ], sourceFor("risk_strategy_oot"), "OOT · 各层占全部交易比例"), panel("模型监控 · 风险分箱变化", [
    stats(["AUC","AP","KS"].map(key => [key+" · OOT",oot[key].toFixed(4),"Valid "+valid[key].toFixed(4)]),"compact monitoring-stats"),
    overviewRiskChart(),
    node("p","固定训练期分箱。最高风险箱欺诈富集减弱，部分中低风险箱欺诈率上升；仅为风险关系变化的间接证据。","note"),
    node("p", "LGB-C 欺诈金额覆盖率由 " + pct(valid.amount_coverage) + " 降至 " + pct(oot.amount_coverage) + "。", "note")
  ], sourceFor("risk_bin_drift","models_by_period"), "LGB-C · Valid 与 OOT")),
  expandable("时间划分与风险基线",
    table([...D.overview.filter(r => r.period !== "全量"), all],
      ["period","transaction_count","fraud_count","fraud_rate","fraud_amount_share","identity_coverage","start_time","end_time"]),
    node("p","全量带标签的初步画像用于探索，正式规则开发以 Train 为口径。","note")),
  detailsTable("全量身份关联探索","identity_exploration_full"),
  detailsTable("各期原始缺失率","raw_missingness",["feature","Train","Valid","OOT"]));
}
function profiles() {
  const cross = filter("profiles_train","dimension","产品×支付卡");
  const products = [...new Set(cross.map(row => row.group.split(" / ")[0]))];
  const cards = [...new Set(cross.map(row => row.group.split(" / ")[1]))];
  const crossValues = products.map(product => cards.map(card => {
    const row = cross.find(row => row.group === product + " / " + card);
    return row && {value:row.fraud_rate,detail:counts.format(row.transaction_count) + " 笔交易"};
  }));
  heading("风险画像与规则分析", "Train 画像 · Train / Valid / OOT 规则",
    "高欺诈率和高金额贡献对应不同群体。规则组合扩大覆盖时，需要同时衡量正常交易误报。");
  main.append(split(panel("按业务维度查看风险", [controls([
    ["风险维度", optionsFor("profiles_train","dimension",["产品","金额","支付卡","产品×支付卡","设备","付款邮箱","收款邮箱"])],
    ["排序", ["欺诈金额","欺诈率","交易笔数"]]
  ], (dimension, sort) => {
    const field = {"欺诈金额":"fraud_amount","欺诈率":"fraud_rate","交易笔数":"transaction_count"}[sort];
    const rows = filter("profiles_train","dimension",dimension).sort((a,b) => b[field]-a[field]);
    const top = rows.slice(0,8);
    return [dotRows(sort + "最高的分组", top.map(r => r.group),
      [series(sort, chartColors.Train, top.map(r => r[field]))], v => display(field,v) + (field === "transaction_count" ? " 笔" : ""),
      {scaleFormat:field === "fraud_amount" ? v => (v/10000).toFixed(0) + "万" : v => display(field,v)}),
    expandable("查看全部分组及指标", table(rows,
      ["group","transaction_count","fraud_count","fraud_rate","fraud_amount","train_fraud_amount_share","lift"]))];
  })], sourceFor("profiles_train"), "Train · 最多展示前 8 组 · 金额采用源数据单位"),
  panel("产品与支付卡类型交叉风险", [
    heatMatrix("Train 产品与卡类型欺诈率",products,cards.map(card => ({credit:"信用卡",debit:"借记卡"}[card] || card)),
      crossValues,percent(2)),
    node("p","颜色越深，组内欺诈率越高。横杠表示公开汇总缺少对应组合。","chart-key")
  ],sourceFor("profiles_train"),"Train · 每格以对应产品与卡类型的交易笔数为分母")),
  panel("规则和组合策略的覆盖与误报", [
    controls([["数据集",D.config.periods],["类型",["组合策略","单规则"]]], (period, type) => {
      const rows = filter("rules_by_period","period",period).filter(r => r.strategy.startsWith(type === "组合策略" ? "S" : "R"));
      const codes = ["R001","R002","R003","R004"];
      const overlap = filter("rule_overlap","period",period);
      const cells = codes.map(first => codes.map(second => {
        const row = overlap.find(row => row.first === first && row.second === second);
        return row && {value:row.TP+row.FP,detail:"欺诈 " + counts.format(row.TP) + " 笔 · 正常 " + counts.format(row.FP) + " 笔"};
      }));
      return [split(scatterPlot(period + " 规则工作点",rows.map(row => ({name:row.strategy,x:row.FPR,y:row.Recall,kind:"规则"}))),
      panel("规则交集", [
        heatMatrix(period + " 规则共同命中",codes,codes,cells,counts.format),
        node("p","每个有效单元格为两条规则共同命中的交易笔数。矩阵对每对规则展示一次。","chart-key")
      ],sourceFor("rule_overlap"),period + " · 共同命中交易笔数")),
      expandable("查看命中量、金额覆盖与 Lift", table(rows,
        ["strategy","hit_count","hit_rate","TP","FP","Precision","Recall","FPR","amount_coverage","Lift"]))];
    }),
    expandable("规则与组合策略定义",
      node("p","R001 为 C 类且信用卡，R002 为 W 类且金额 ≥ 200，R003 为移动设备，R004 为 1 小时历史交易 ≥ 4 笔。","note"),
      node("p","S1 = R001，S2 = R001 或 R003，S3 = S2 或 R004，S4 = S2 或 R002，S5 = R001 且 R003。","note"))
  ], sourceFor("rules_by_period")),
  detailsTable("按产品查看邮箱覆盖率","email_coverage_train"),
  detailsTable("规则两两重叠","rule_overlap"),detailsTable("R001 基础上的增量","rule_increment"),
  detailsTable("命中条数与风险","rule_count_risk"));
}
function features() {
  heading("特征工程与模型评估", "Train 历史窗口 · Valid / OOT 模型",
    "历史窗口特征的边际价值有限。对照六个模型的跨期表现，并检查代理主体覆盖率与行为风险。");
  main.append(panel("特征阶段与模型排序表现", [
    controls([["数据集",period2],["系列",["全部","LR","LGB"]]], (period, family) => {
      const rows = filter("models_by_period","period",period).filter(r => family === "全部" || r.model.startsWith(family));
      const models = rows.map(r => r.model);
      const panels = [
        panel("AUC 跨期对照", [dotRows("六组模型 AUC 跨期哑铃图",models,period2.map(key =>
          series(key,chartColors[key],models.map(name => D.models_by_period.find(r => r.period === key && r.model === name).AUC))),
          fixed(4),{max:1,scaleFormat:fixed(0)})],"","同一模型连线 · Valid 与 OOT"),
        panel(period + " 平均精确率", [dotRows(period + " 模型 AP",models,
          [series("AP",chartColors[period],rows.map(r => r.AP))],fixed(4),{max:1,scaleFormat:fixed(0)})],"","AP · 比较同一窗口的特征增量")
      ];
      return [split(...panels),
      expandable("查看完整模型指标", table(rows,["model","AUC","AP","KS","Precision","Recall","FPR","TP","FP","amount_coverage","Lift","threshold"])),
      expandable("查看模型工作点完整精度", table(rows,["model","threshold"], {exact:true}))];
    })
  ], sourceFor("models_by_period"), "LR 与 LightGBM · A / B / C 特征组"),
  panel("从代理主体到历史行为特征", [
    stats([["代理主体","卡字段与地址","三种代理键对照"],["历史窗口","1 小时／24 小时","只纳入严格早于当前交易的记录"],
      ["特征增量","A → B → C","业务字段 → 代理可用性 → 历史行为"]],"feature-flow")
  ]),
  split(panel("代理主体对照", [controls([["样本口径",["各自有效样本","C 共同样本"]]], cohort => {
    const rows = filter("proxy_train","cohort",cohort);
    return [dotRows("代理主体覆盖与重复组", rows.map(r => r.scheme),
      [series("有效交易覆盖率", chartColors.Train, rows.map(r => r.coverage)),
        series("重复组交易占比", chartColors.indigo, rows.map(r => r.repeated_pct))], percent(2), {max:1, scaleFormat:percent(0)}),
    expandable("查看字段组合及组大小", table(rows,
      ["scheme","fields","covered_transactions","coverage","proxy_count","repeated_pct","avg_transactions","max_transactions"]))];
  }), node("p","代理组合基于卡字段及地址区域。历史窗口排除同秒和未来交易，代理缺失时历史值保留为空。","note")], sourceFor("proxy_train"), "Train · 三种代理方案"),
  panel("历史行为分组风险", [
    controls([["行为特征",["txn_count_1h","txn_count_24h","txn_amount_24h","amount_ratio_24h"]]], feature => {
      const rows = filter("behavior_train","feature",feature);
      const ratioBins = ["0–0.5","0.5–1","1–2","2–5","5+","无历史","缺失"];
      if (feature === "amount_ratio_24h") rows.sort((a,b) => ratioBins.indexOf(a.group) - ratioBins.indexOf(b.group));
      return [dotRows("各分箱欺诈率", rows.map(r => r.group), [series("欺诈率", chartColors.Train, rows.map(r => r.fraud_rate))], percent(2)),
        expandable("查看分箱明细",table(rows,["group","transaction_count","fraud_count","fraud_rate","fraud_amount","lift"]))];
    })
  ],sourceFor("behavior_train"), "Train · 按分箱统计真实欺诈率")),
  expandable("22 个候选特征的 IV 排名",
    dotRows("Train IV 排名前八的字段",D.iv_ranking.slice(0,8).map(r => r.feature),
      [series("IV",chartColors.Train,D.iv_ranking.slice(0,8).map(r => r.IV))],fixed(4)),
    table(D.iv_ranking,["feature","IV"]),node("p","本地来源 · " + sourceFor("iv_ranking"),"source")),
  expandable("查看 ROC、PR 与 KS 原始曲线", controls([["数据集",period2]], period =>
    [picture("12_curves_" + period.toLowerCase(), period + " 的 ROC、PR 与 KS 原始曲线")])));
}
function strategy() {
  heading("风控策略评估", "Valid 定阈值 · Valid / OOT 评估",
    "低风险放行，中风险二次验证，高风险模拟拒绝。OOT 直接拒绝率达标，总打扰率超限。");
  const {oot, s2} = outcomeData();
  const {threshold_low:low, threshold_high:high} = D.thresholds;
  main.append(panel("三段式策略与模拟约束", [
    stats([["放行", "p < " + low.toFixed(4)], ["二次验证", low.toFixed(4) + " ≤ p < " + high.toFixed(4)],
      ["模拟拒绝", "p ≥ " + high.toFixed(4)]], "threshold-stats decision-flow"),
    node("p","上方阈值为四位小数近似展示值。冻结工作点从 Valid ROC 候选中分别在 1% 和 5% FPR 约束下最大化召回率。","note"),
    expandable("查看冻结策略阈值完整精度", table([
      {metric:"二次验证下限", threshold:low}, {metric:"模拟拒绝下限", threshold:high}
    ],["metric","threshold"],{exact:true})),
    controls([["评估数据集",period2,"OOT"]], period => {
      const rows = constraintRows(period), layers = layersFor(period);
      return [split(panel(period + " 分层规模", [
        layerChart(period),
        node("h3","欺诈笔数在各层的分布","chart-subtitle"),
        layerChart(period,true)
      ], "", "上图以全部交易为分母，下图以全部欺诈笔数为分母"),
      panel(period + " 正常交易约束", [riskStatus(period),
        node("h3","Valid 与 OOT 正常交易影响率","chart-subtitle"),
        bars("Valid 与 OOT 正常交易影响率", ["直接拒绝","总打扰"], period2.map(name =>
          series(name,chartColors[name],constraintRows(name).map(r => r.FPR))), percent(4),
        {max:.06,guides:constraintRows("Valid").map(r => r.cap),scaleFormat:percent(0)}),
        node("p","纵线标记各自的模拟上限。直接拒绝为 1%，总打扰为 5%。","chart-key")], "", "以全部正常交易为分母")),
        expandable("查看分层与约束明细",
          table(rows,["metric","FPR","cap","状态","Recall","amount_coverage","TP","FP"]),
          table(layers.map(r => ({...r,strategy:riskLabels[r.strategy]})),["strategy","transaction_count","normal_count","fraud_count",
            "fraud_rate","fraud_coverage","normal_affected_rate","fraud_amount","amount_coverage"]))];
    })
  ], "outputs/strategy_thresholds.json、outputs/risk_strategy_valid.csv、outputs/risk_strategy_oot.csv"),
  split(panel("同一窗口的业务效果", [
    dotRows("OOT 欺诈捕获效果", ["欺诈召回","金额覆盖"], [s2,oot].map((row,i) =>
      series(i === 0 ? "S2" : "LGB-C",i === 0 ? chartColors.slate : chartColors.blue,[row.Recall,row.amount_coverage])),
    percent(2),{max:1,scaleFormat:percent(0)}),
    stats([["S2 正常误报",counts.format(s2.FP) + " 笔"],["LGB-C 正常误报",counts.format(oot.FP) + " 笔"]],"compact"),
    node("p","各自沿用既定工作点。金额覆盖率描述被命中样本的资金风险，实际挽损需另行验证。","note"),
    expandable("查看工作点明细", table([s2,{...oot,strategy:"LGB-C"}],["strategy","Recall","FP","FPR","amount_coverage"]))
  ], sourceFor("rules_by_period","strategy_constraints"), "OOT · S2 与 LGB-C"),
  panel("给定审核容量下的欺诈捕获", [
    controls([["模型",["LGB-C",...modelNames.filter(m => m !== "LGB-C"),"BIN-20"]],
      ["审核指标",[["Lift","累计 Lift"],["Recall","欺诈召回率"],["amount_coverage","欺诈金额覆盖率"]]]], (name,key) => {
      const rows = name === "BIN-20" ? D.final_scorecard_lift : filter("oot_lift_results","model",name);
      const label = {Lift:"累计 Lift",Recall:"欺诈召回率",amount_coverage:"欺诈金额覆盖率"}[key];
      const values = rows.map(r => r[key]), lift = key === "Lift";
      const max = lift ? Math.ceil(Math.max(...values) / 4) * 4 : 1;
      return [linePlot(name + " OOT " + label,rows.map(r => r.top_pct + "%"),
        [series(label,chartColors.OOT,values)],lift ? value => value.toFixed(4) + "×" : percent(2),max,
        lift ? value => value.toFixed(0) + "×" : percent(0),{xValues:rows.map(r => r.top_pct),area:true,guide:lift ? 1 : undefined}),
        node("p","横轴为审核笔数占全部 OOT 交易的比例。图中各点对应已评估的四种审核容量。","chart-key"),
        expandable("查看审核容量、召回与金额覆盖", table(rows,["top_pct","TP","Recall","Lift","amount_coverage"]))];
    })
  ],sourceFor("oot_lift_results","final_scorecard_lift"),"OOT · Top-K 以全部交易为分母")));
}
function scorecard() {
  const raw = D.logistic_vif_coefficients.filter(row => row.model === "LR-C");
  const constrained = D["LR-C-VIF-Constrained_coefficients"];
  const rawVif = Math.max(...D.vif_ranking.map(r => r.VIF));
  const bin = D.binning_experiment_results.find(r => r.model === "BIN-20");
  const lrOOT = D.models_by_period.find(r => r.period === "OOT" && r.model === "LR-C");
  const [binOOT] = D.final_scorecard_oot;
  const base = D.final_scorecard_points.find(row => row.feature === "BASE");
  const exampleNames = {BASE:"基础分", txn_count_1h:"1 小时历史交易笔数"};
  const pointKeys = new Set(D.final_scorecard_points.map(row => row.feature));
  const pointFields = [...new Set([...Object.keys(exampleNames), ...pointKeys])]
    .filter(key => pointKeys.has(key)).map(key => [key, exampleNames[key] || key]);
  const revisedByFeature = new Map(constrained.map(row => [row.feature,row.coefficient]));
  const retained = raw.filter(row => row.coefficient <= 0 && revisedByFeature.has(row.feature))
    .sort((a,b) => Math.abs(b.coefficient) - Math.abs(a.coefficient)).slice(0,3);
  heading("评分卡解释与诊断", "Valid 方案选择 · OOT 探索性评估",
    "共线性降低，系数方向更一致。BIN-20 的预测表现并未全面改善。");
  main.append(stats([["最大 VIF", rawVif.toFixed(2) + " → " + bin.max_VIF.toFixed(2), "原始 LR-C → BIN-20"],
    ["正向系数", raw.filter(r => r.coefficient > 0).length + " → " + bin.positive_coef, "原始 LR-C → BIN-20"],
    ["有效特征", raw.length + " → " + bin.effective_features, "原始 LR-C → BIN-20"]], "dataset-stats score-stats"),
  split(panel("共线性筛选与重分箱", [
    dotRows("各方案最大 VIF",["原始 LR-C","VIF-A","VIF-B",...D.binning_experiment_results.map(r => r.model)],
      [series("VIF",chartColors.blue,[rawVif,Math.max(...D.vif_selected_features.map(r => r.VIF)),
        Math.max(...D.vif_selected_features_b.map(r => r.VIF)),...D.binning_experiment_results.map(r => r.max_VIF)])],
      fixed(2),{max:50,scaleFormat:fixed(0)}),
    node("p","VIF 衡量单个特征与其他特征的线性共线性。这里比较各方案保留特征中的最高值。","note")
  ], sourceFor("vif_ranking","binning_experiment_results")),
  panel("跨时间预测表现", [
    dotRows("OOT LR-C 与 BIN-20",["AUC","AP","KS"], [lrOOT,binOOT].map((row,i) =>
      series(row.model,i === 0 ? chartColors.slate : chartColors.OOT,[row.AUC,row.AP,row.KS])), fixed(4),{max:1,scaleFormat:fixed(0)}),
    node("p","OOT 欺诈金额覆盖率从 " + pct(lrOOT.amount_coverage) + " 降至 " + pct(binOOT.amount_coverage) +
      "。该窗口此前已用于诊断，BIN-20 的结果属于探索性跨时间评价。","note"),
    expandable("查看 OOT 工作点指标", table([lrOOT,binOOT],["model","AUC","AP","KS","Recall","FPR","amount_coverage"]))
  ],sourceFor("final_scorecard_oot"),"OOT · LR-C 与 BIN-20")),
  split(panel("WOE 系数方向", [
    (() => {
      const examples = [...raw.filter(r => r.coefficient > 0),...retained];
      const revisions = examples.map(row => revisedByFeature.get(row.feature));
      const extent = Math.ceil(10 * Math.max(...examples.map(r => Math.abs(r.coefficient)),
        ...revisions.filter(Number.isFinite).map(Math.abs))) / 10;
      return bars("原始与约束方案的 WOE 系数对照",examples.map(r => r.feature),[
        series("原始 LR-C",chartColors.slate,examples.map(r => r.coefficient)),
        series("LR-C-VIF-Constrained",chartColors.blue,revisions)],fixed(4),{min:-extent,max:extent,scaleFormat:fixed(1)});
    })(),
    node("p","展示原始正系数字段及原系数绝对值最大的三个保留字段。被筛除的字段无修订柱。","note"),
    expandable("查看原始与约束系数", table([...raw,...constrained.map(row => ({...row, model:"LR-C-VIF-Constrained"}))],
      ["model","feature","coefficient"]))
  ], "", "以零为界 · VIF 筛选后施加非正符号约束"),
  panel(D.public ? "BIN-20 分值 · 公开节选示例" : "BIN-20 分值贡献", [
    node("p","总分为基础分与各字段分箱分值之和。WOE 使用 ln(正常占比 / 欺诈占比)，分数越高代表模型风险越低。","note"),
    controls([["字段",pointFields,"txn_count_1h"]], feature => {
      const rows = filter("final_scorecard_points","feature",feature);
      const limits = Math.ceil(Math.max(1,...rows.map(row => Math.abs(row.points))));
      return [
        ...(feature === "BASE" ? [] : [dotRows("分箱对 BIN-20 分值的有符号贡献",rows.map(row => row.bin),
          [series("分值",chartColors.blue,rows.map(row => row.points),{colors:rows.map(row =>
            row.points < 0 ? chartColors.indigo : chartColors.blue)})],fixed(2),{min:-limits,max:limits,scaleFormat:fixed(0)})]),
        table(rows,["feature","bin","WOE","coefficient","points"])
      ];
    })
  ],sourceFor("final_scorecard_points"),"基础分 " + decimal.format(base.points) + " · 默认查看 1 小时历史交易笔数")),
  expandable("查看 Valid 重分箱方案指标",
    node("p","BIN-20 以 Valid AP 为主要选择指标。","note"),
    table(D.binning_experiment_results,["model","max_VIF","positive_coef","effective_features","AUC","AP","KS","Recall","FPR","amount_coverage"])),
  detailsTable("WOE 高相关特征对","high_correlation_pairs"),
  expandable("VIF 方案 A 剔除过程",
    linePlot("VIF 方案 A 迭代剔除前的最大 VIF",D.vif_removed_features.map(row => row.step),
      [series("最大 VIF",chartColors.blue,D.vif_removed_features.map(row => row.VIF))],fixed(2),48,fixed(0)),
    node("p","横轴为剔除轮次。每个点表示该轮剔除前的最大 VIF。","chart-key"),
    table(D.vif_removed_features)),
  detailsTable("VIF 方案 B 剔除过程","vif_removed_features_b"),
  ...[["VIF 筛选后模型","logistic_vif_results"],["符号约束实验","logistic_constrained_results"]].map(([title,key]) =>
    expandable(title, table(D[key]),
      expandable("查看工作点完整精度",table(D[key],["model","threshold"],{exact:true})))),
  expandable("高基数诊断",table(D.binning_diagnosis.map(({threshold,...row}) => ({
    ...row, "低频并箱比例":pct(threshold)
  })),["feature","低频并箱比例","min_count","original_categories","retained_categories",
    "train_other_pct","valid_other_pct","valid_unseen_pct"])));
}
function monitoring() {
  const {valid,oot} = outcomeData();
  heading("风险监控与模型复盘", "Train / Valid / OOT · 冻结 LGB-C",
    "分数 PSI 较低，跨时间识别能力仍有下降。结合单变量 CSI 与风险箱实际欺诈率定位变化。");
  main.append(stats([...D.score_psi_pairs.map(row => [row.comparison + " PSI",row.PSI.toFixed(6)]),
    ["LGB-C AUC",valid.AUC.toFixed(4) + " → " + oot.AUC.toFixed(4),"Valid → OOT"]], "dataset-stats"),
  split(panel("主要输入变量分布变化", [
    controls([["CSI 比较", [["CSI_Train_Valid","Train → Valid"],["CSI_Train_OOT","Train → OOT"],
      ["CSI_Valid_OOT","Valid → OOT"]], "CSI_Valid_OOT"]], key => {
      const rows = [...D.csi_ranking].sort((a,b) => b[key]-a[key]), top = rows.slice(0,8);
      const keys = ["CSI_Train_Valid","CSI_Train_OOT","CSI_Valid_OOT"];
      return [heatMatrix("三个时期比较的 CSI 热力图",top.map(r => r.feature),
        keys.map(name => labels[name].replace(" CSI","")),top.map(row => keys.map(name => ({
          value:row[name],detail:"CSI " + row[name].toFixed(6)
        }))),fixed(6),{max:.2,threshold:.1}),
        node("p","颜色深浅表示 CSI 大小，琥珀色标出达到 0.1 监控参考值的格子。","chart-key"),
        expandable("查看全部单变量 CSI",table(rows,["feature",key]))];
    }),
    node("p","仅 Valid → OOT 的 21 个单变量 CSI 全部低于 0.1。card1 与 card5 相对 Train 的 CSI 均超过 0.1。","note")
  ],sourceFor("csi_ranking"),"按所选比较窗口展示 CSI 最高的 8 个字段"),
  panel("冻结风险箱的真实欺诈率", [
    (() => {
      const rows = [...D.risk_bin_drift].sort((a,b) => a.risk_bin - b.risk_bin);
      const lines = period2.flatMap(period => {
        const subset = rows.filter(r => r.period === period);
        return [series(period + " 实际",chartColors[period],subset.map(r => r.fraud_rate)),
          series(period + " 预测",chartColors[period],subset.map(r => r.mean_prob),{dashed:true})];
      });
      const max = Math.ceil(5 * Math.max(...lines.flatMap(line => line.values))) / 5;
      return linePlot("固定风险箱的实际欺诈率与平均预测概率", [...new Set(rows.map(r => r.risk_bin))],lines,percent(2),max,percent(0));
    })(),
    node("p","实线为实际欺诈率，虚线为预测概率均值。部分中低风险箱实际欺诈率上升，最高风险箱的欺诈富集减弱。","note")
  ],sourceFor("risk_bin_drift"),"Valid / OOT · 分箱边界固定")),
  panel("风险箱与业务群体实际表现",[
    controls([["诊断维度",["风险十分位",...optionsFor("feature_risk_drift","feature",
      ["ProductCD","card6","card3","DeviceType","frequency_group","proxy_available"])]],
      ["时间窗口",period2,"OOT"]], (feature,period) => {
      const isRisk = feature === "风险十分位";
      const groups = isRisk ? D.risk_bin_drift : filter("feature_risk_drift","feature",feature);
      const rows = groups.filter(r => r.period === period);
      const key = isRisk ? "risk_bin" : "group";
      if (isRisk) rows.sort((a,b) => a.risk_bin-b.risk_bin);
      return [dotRows("按组实际欺诈率跨期对比",rows.map(r => String(r[key])),
        period2.map(name => series(name,chartColors[name],rows.map(row =>
          groups.find(r => r.period === name && r[key] === row[key])?.fraud_rate))),percent(2)),
        node("p","以所选窗口中公开的分组为准。横杠表示另一窗口缺少该组的公开结果。","chart-key"),
        expandable("查看群体及风险箱明细",table(rows,[key,"count","population_pct","fraud_count","fraud_rate","mean_prob","fraud_amount"]))];
    }),
    node("p","分组变化为潜在概念漂移提供间接证据。联合分布变化仍有待检验。","note")
  ],sourceFor("risk_bin_drift","feature_risk_drift")),
  expandable("查看原始 WOE 类别稳定性",
    controls([["数据集",D.config.periods,"OOT"]], period =>
      [table(filter("category_stability","period",period),["feature","missing_pct","rare_pct","unseen_pct","woe_fallback_pct"])]),
    node("p","未见类别可以进入已有 OTHER 箱。回退率统计 WOE 映射实际使用默认值的比例。","note")),
  expandable("查看原始字段缺失率矩阵",heatMatrix("各期原始缺失率",D.raw_missingness.map(row => row.feature),
    D.config.periods,D.raw_missingness.map(row => D.config.periods.map(period => ({value:row[period]}))),
    percent(2),{max:1,shade:chartColors.Valid}),
    node("p","分母为各期的全部交易。","chart-key")));
}

const views = [
  ["业务风险总览",overview,"M3 11h7V3H3zm11 10h7V9h-7zM3 21h7v-6H3zM14 5h7V3h-7z"],
  ["风险画像与规则",profiles,"M3 19h18M6 16v-4m6 4V5m6 11V9"],
  ["特征工程与模型",features,"M3 6h18M3 12h18M3 18h18M8 4v4m8 2v4m-6 2v4"],
  ["风控策略评估",strategy,"M12 22s7-3 7-10V5l-7-3-7 3v7c0 7 7 10 7 10zm-3-10 2 2 4-4"],
  ["评分卡解释与诊断",scorecard,"M6 3h12v18H6zM9 7h6m-6 5h6m-6 5h4"],
  ["风险监控与复盘",monitoring,"M3 4v16h18M6 15l4-5 4 3 6-7"]
];
function openView(index) {
  const selected = Number.isInteger(index) && index >= 0 && index < views.length ? index : 0;
  for (const [i, button] of Array.from(nav.children).entries()) {
    if (i === selected) button.setAttribute("aria-current","page");
    else button.removeAttribute("aria-current");
  }
  main.replaceChildren();
  views[selected][1]();
  window.scrollTo(0,0);
  const button = nav.children[selected];
  if (nav.scrollWidth > nav.clientWidth) nav.scrollLeft = button.offsetLeft - nav.offsetLeft - 12;
}
if (D) {
  views.forEach(([title,,iconPath], index) => {
    const button = node("button");
    button.type = "button";
    const icon = svgNode("svg",{viewBox:"0 0 24 24","aria-hidden":"true"});
    icon.append(svgNode("path",{d:iconPath}));
    button.append(icon,node("span",title));
    button.addEventListener("click", () => {
      if (location.hash === "#" + index) window.scrollTo(0,0);
      else location.hash = String(index);
    });
    nav.append(button);
  });
  const route = () => openView(Number(location.hash.slice(1)));
  document.querySelector(".skip").addEventListener("click", event => {
    event.preventDefault();
    main.focus();
  });
  window.addEventListener("hashchange", () => {
    route();
    main.focus({preventScroll:true});
  });
  route();
}
