import fs from "node:fs/promises";
import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";

// Execute from the project root after delivery_dashboard.py. The module can be
// placed next to the bundled node_modules when that dependency is managed.
const publicVersion = process.argv.includes("--public");
const text = await fs.readFile(publicVersion ? "dashboard/data-public.js" : "dashboard/data.js", "utf8");
const data = JSON.parse(text.trim().slice("window.RISK_DATA = ".length, -1));
const wb = Workbook.create();
const fontName = "Microsoft YaHei";
const percentFields = new Set(`fraud_rate fraud_amount_share train_fraud_amount_share identity_coverage proxy_coverage
  coverage repeated_pct hit_rate Precision Recall FPR amount_coverage cap fraud_coverage normal_affected_rate mean_prob
  population_pct p_coverage r_coverage prevalence good_pct bad_pct`.split(/\s+/));
const percentagePoints = new Set(`missing_pct rare_pct unseen_pct woe_fallback_pct top_pct train_other_pct
  valid_other_pct valid_unseen_pct`.split(/\s+/));
const names = {
  period:"时段", strategy:"规则或策略", feature:"特征", model:"模型", group:"风险分组", dimension:"分析维度",
  transaction_count:"交易笔数", fraud_count:"欺诈笔数", fraud_rate:"欺诈率", fraud_amount:"欺诈金额",
  total_amount:"总金额", fraud_amount_share:"组内欺诈金额占比", train_fraud_amount_share:"占 Train 欺诈金额",
  identity_count:"身份关联笔数", identity_coverage:"身份覆盖率", proxy_coverage:"代理可用率",
  start_time:"最小相对秒", end_time:"最大相对秒", identity_group:"身份关联状态", ProductCD:"产品",
  cohort:"样本口径", scheme:"方案", fields:"分组字段", coverage:"覆盖率", population:"样本笔数",
  covered_transactions:"有效交易笔数", proxy_count:"代理组数", single_proxy_count:"单笔组数",
  repeated_transactions:"重复组交易笔数", repeated_pct:"重复组交易占比", avg_transactions:"平均组规模", max_transactions:"最大组规模",
  hit_count:"命中数", hit_rate:"命中率", amount_coverage:"欺诈金额覆盖率", hit_rules:"规则命中数", first:"规则一", second:"规则二",
  p_coverage:"付款邮箱覆盖", r_coverage:"收款邮箱覆盖", p_email_count:"付款邮箱数", r_email_count:"收款邮箱数",
  both_email_count:"双侧均记录", features:"输入数", source:"原始结果文件", threshold:"模型工作点", prevalence:"窗口欺诈率",
  metric:"影响口径", cap:"模拟上限", status:"约束状态", normal_count:"正常笔数", normal_affected_rate:"占全部正常交易",
  fraud_coverage:"欺诈笔数覆盖", top_pct:"审核比例", selected_count:"审核笔数", bin:"分箱", total:"分箱交易数",
  good:"正常笔数", bad:"欺诈笔数", good_pct:"正常分布", bad_pct:"欺诈分布", points:"分值",
  coefficient:"系数", max_VIF:"最大 VIF", positive_coef:"正系数数", effective_features:"有效字段数",
  feature1:"特征一", feature2:"特征二", correlation:"相关系数", comparison:"比较窗口",
  woe_fallback_pct:"原始 WOE 回退率", missing_pct:"原始缺失率", rare_pct:"已见低频占比", unseen_pct:"未见类别占比",
  risk_bin:"固定风险箱", count:"交易笔数", mean_prob:"平均预测概率", population_pct:"窗口交易占比"
};
const definitions = [
  ["指标", "口径"],
  ["总体欺诈率", "欺诈交易笔数 ÷ 全部交易笔数"],
  ["欺诈金额占比", "组内欺诈交易金额 ÷ 组内全部交易金额"],
  ["金额集中度", "分组欺诈交易金额 ÷ Train 全部欺诈交易金额"],
  ["Precision / Recall / FPR", "TP ÷ 命中数 / TP ÷ 全部欺诈笔数 / FP ÷ 全部正常笔数"],
  ["欺诈金额覆盖", "命中欺诈金额 ÷ 当前窗口全部欺诈金额"],
  ["Lift", "分组欺诈率或 Precision ÷ 当前总体欺诈率；Top-K 用 Recall ÷ 实际全样本审核比例"],
  ["AUC / AP / KS", "ROC 曲线下面积 / Average Precision / ROC 最大 TPR − FPR"],
  ["代理主体复用比例", "属于多笔交易代理组的交易数 ÷ 可构造代理的交易数"],
  ["窗口", "仅同一完整代理键，历史区间为 [t−3600,t−1] 或 [t−86400,t−1]"],
  ["PSI / CSI", "模型分数或单字段固定分箱的 (对照占比−基准占比) × ln(对照占比÷基准占比) 逐箱求和"],
  ["WOE / IV", "ln(正常分布÷欺诈分布)；用两类分布差对 WOE 加权求和得到 IV"],
  ["PDO", "正常与欺诈赔率翻倍时增加 20 分，赔率 50:1 对应 600 分"],
  ["时间口径", "Train < 10438003；10438003 ≤ Valid < 13151880；OOT ≥ 13151880，均为相对秒"],
  ["模型定位", "LR-C 原评分卡对照；BIN-20 探索性可解释评分卡；LGB-C 冻结主策略"],
  ["数据来源", "Kaggle IEEE-CIS Fraud Detection；原始与交易级衍生数据保留在本地"],
];

let count = 0;
function sheet(name, title, note) {
  const ws = wb.worksheets.add(name);
  ws.showGridLines = false;
  ws.tabColor = "#24509A";
  for (const [row, textValue, size, background, color] of [
    [1, title, 19, "#203D62", "#FFFFFF"],
    [2, note, 10, "#E9F1FA", "#29486B"],
  ]) {
    const band = ws.getRange(`A${row}:H${row}`);
    band.merge();
    ws.getCell(row-1, 0).values = [[textValue]];
    band.format = {fill:background, font:{name:fontName,size,color,bold:row===1},verticalAlignment:"center"};
    band.format.rowHeight = row === 1 ? 36 : 25;
  }
  ws.freezePanes.freezeRows(5);
  let cursor = 3;
  function add(key, heading, options = {}) {
    const rows = options.rows || data[key];
    if (!rows?.length) return;
    const columns = options.columns || Object.keys(rows[0]);
    const n = columns.length;
    const section = ws.getRangeByIndexes(cursor, 0, 1, n);
    section.merge();
    ws.getCell(cursor, 0).values = [[heading + (options.source || data.sources[key] ? "  ·  " + (options.source || data.sources[key]) : "")]];
    section.format = {fill:"#E5EDF6",font:{name:fontName,bold:true,color:"#203D62"}, verticalAlignment:"center"};
    section.format.rowHeight = 23;
    const header = cursor + 1;
    const range = ws.getRangeByIndexes(header, 0, rows.length+1, n);
    range.values = [columns.map(k => names[k] || k), ...rows.map(row => columns.map(k => {
      const value = row[k] ?? null;
      return typeof value === "number" && percentagePoints.has(k) ? value/100 : value;
    }))];
    range.format.font = {name:fontName,size:10,color:"#233246"};
    range.format.rowHeight = 18;
    const object = ws.tables.add(range.address.split("!").at(-1), true, "RiskTable" + ++count);
    object.style = "TableStyleLight9";
    object.showFilterButton = true;
    const headerRange = ws.getRangeByIndexes(header,0,1,n);
    headerRange.format = {fill:"#203D62",font:{name:fontName,bold:true,color:"#FFFFFF"},verticalAlignment:"center"};
    headerRange.format.rowHeight = 22;
    columns.forEach((key,i) => {
      const col = ws.getRangeByIndexes(header+1,i,rows.length,1);
      const width = key === "source" ? 34 : key === "fields" || key === "feature" || key === "bin" ? 27
        : key.startsWith("CSI") || key === "comparison" ? 21 : 17;
      const widest = Math.max(width, ws.getRangeByIndexes(0,i,1,1).format.columnWidth || 0);
      col.format.columnWidth = Math.min(widest, 34);
      if (percentFields.has(key) || percentagePoints.has(key) || options.percentColumns?.includes(key)) {
        col.setNumberFormat(["FPR","normal_affected_rate","unseen_pct","woe_fallback_pct"].includes(key) ? "0.0000%" : "0.00%");
      } else if (key === "threshold") col.setNumberFormat("0.000000000000000");
      else if (key.includes("amount") || key === "points") col.setNumberFormat("#,##0.00");
      else if (["AUC","AP","KS","correlation","coefficient","IV","iv","woe","WOE","Lift","lift","PSI","max_VIF","VIF","avg_transactions"].includes(key) || key.startsWith("CSI")) {
        col.setNumberFormat(key.startsWith("CSI") || key === "PSI" ? "0.000000" : "0.0000");
      } else if (rows.some(r => typeof r[key] === "number")) col.setNumberFormat("#,##0");
    });
    cursor = header + rows.length + 3;
    return {header:header+1, last:header+rows.length+1};
  }
  return {ws, add};
}

function chart(ws, title, refs, from, to, percent = true) {
  const shape = ws.charts.add("line",refs.map(address => ws.getRange(address)));
  shape.title = title;
  shape.titleTextStyle.typeface = fontName;
  shape.titleTextStyle.fontSize = 14;
  shape.legend = {position:"bottom",textStyle:{typeface:fontName}};
  shape.xAxis = {axisType:"textAxis",textStyle:{typeface:fontName}};
  shape.yAxis = {numberFormatCode:percent ? "0%" : "0.00",numberFormatSourceLinked:false,textStyle:{typeface:fontName}};
  shape.series.items.forEach((series,i) => { series.fill = ["#24509A","#087E8B","#B64D28"][i%3]; });
  shape.setPosition(from,to);
}
const overview = sheet("风险总览","支付反欺诈与风控策略分析",publicVersion
  ? "IEEE-CIS 公开汇总 · 金额沿用原始单位 · 分箱、群体和分值使用选定的汇总示例"
  : "IEEE-CIS 竞赛样本 · 金额沿用原始单位 · 全量初步探索与时间窗口分列");
const o = overview.add("overview","风险基线与样本划分");
chart(overview.ws,"各阶段欺诈率与欺诈金额占比",[`A${o.header}:A${o.last}`,`D${o.header}:D${o.last}`,`G${o.header}:G${o.last}`],"N4","U19");
overview.add("identity_exploration_full","全量初步探索");
overview.add("raw_missingness","原始业务与行为字段缺失率",{
  percentColumns:["Train","Valid","OOT"]
});

const profiles = sheet("风险画像","训练期风险画像","按维度筛选。组内欺诈率和欺诈金额集中度使用不同分母");
profiles.add("profiles_train",publicVersion ? "产品、金额、卡类型、交叉和设备" : "产品、金额、卡类型、交叉、设备与邮箱",{
  columns:["dimension","group","transaction_count","fraud_count","fraud_rate","total_amount","fraud_amount","fraud_amount_share","train_fraud_amount_share","lift"]
});
profiles.add("email_coverage_train","邮箱覆盖按产品");

const proxy = sheet("代理主体对照","代理主体覆盖与历史行为","各自有效样本与 C 共同样本并排保留。分组字段为交易代理键");
proxy.add("proxy_train","代理主体 A B C");
proxy.add("behavior_train","Train 历史频次、累计金额与金额比值");

const rules = sheet("规则策略评价","规则策略覆盖与误伤","R001 C 且信用卡 · R002 W 且金额≥200 · R003 移动设备 · R004 1小时≥4笔");
rules.add("rules_by_period","各时期单规则与 S1 至 S5");
rules.add("rule_overlap","规则两两交集");
rules.add("rule_increment","在 R001 之外的增量");
rules.add("rule_count_risk","按命中条数分组");

const models = sheet("模型性能评价","基础模型工作点与评分卡对照","A 业务基础 · B 增代理可用性 · C 增五项历史特征 · 工作点在 Valid 选取");
models.add("models_by_period","六组基础模型");
models.add("final_scorecard_oot","BIN-20 探索性 OOT 评价");
models.add("logistic_vif_results","Valid VIF 筛选");
models.add("logistic_constrained_results","Valid 符号约束");

const ootAffected = data.strategy_constraints.find(r=>r.period==="OOT" && r.metric==="总打扰");
const affectedStatus = ootAffected.FPR > ootAffected.cap ? "超限" : "达标";
const strategy = sheet("三段式风控策略","冻结策略的正常交易影响",`1% 拒绝与 5% 总打扰为模拟约束。OOT 总打扰${affectedStatus}`);
const s = strategy.add("strategy_constraints","正常交易约束与命中覆盖",{
  rows:data.strategy_constraints.map(r=>({...r,status:r.FPR>r.cap?"超限":"达标"})),
  columns:["period","metric","FPR","cap","status","TP","FP","Recall","amount_coverage","Precision","Lift"]
});
strategy.ws.getRange(`C${s.header+1}:C${s.last}`).conditionalFormats.addCustom(`C${s.header+1}>D${s.header+1}`,{
  fill:"#FFE5D8",font:{bold:true,color:"#9B3D20"}
});
strategy.add("thresholds","冻结阈值按原始精度保存",{
  rows:Object.entries(data.thresholds).map(([key,value])=>({"阈值":key,"完整精度":String(value)})),
  source:"outputs/strategy_thresholds.json"
});
strategy.add("risk_strategy_valid","Valid 放行 二次验证 模拟拒绝");
strategy.add("risk_strategy_oot","OOT 放行 二次验证 模拟拒绝");

const lift = sheet("Lift评价","固定审核容量下的捕获能力","按全部 OOT 交易的 1%、5%、10%、20% 审核。以实际选中比例计算累计 Lift");
lift.add("oot_lift_results","六组基础模型");
lift.add("final_scorecard_lift","BIN-20 探索性 OOT");

const iv = sheet("IV与WOE","Train 单变量区分能力与 WOE","候选特征 22 个，Train 拟合分箱和映射");
iv.add("iv_ranking","IV 排名");
iv.add("woe_bin_details","原始各分箱 WOE 与 IV");

const points = sheet("评分卡分值","基础分与各分箱评分贡献","总分 = 基础分加各分箱分值。PDO 20，正常与欺诈赔率 50:1 时 600 分");
points.add("final_scorecard_points","BIN-20 最终分值");
points.add("scorecard_points","原始 LR-C 分值");
points.add("logistic_vif_coefficients","原始及 VIF 对照系数");
points.add("LR-C-Constrained_coefficients","全量特征符号约束");
points.add("LR-C-VIF-Constrained_coefficients","方案 A 特征符号约束");

const vif = sheet("VIF诊断","WOE 相关性与 VIF 筛选","方案 A 逐轮去掉最高 VIF，方案 B 优先保留 ProductCD");
vif.add("vif_ranking","原始 Train VIF");
vif.add("vif_selected_features","方案 A 保留");
vif.add("vif_removed_features","方案 A 移除路径");
vif.add("vif_selected_features_b","方案 B 保留");
vif.add("vif_removed_features_b","方案 B 移除路径");
vif.add("high_correlation_pairs","绝对 Pearson 相关不低于 0.8");

const bins = sheet("分箱对照","高基数特征低频合并对照","比较 0.5%、1%、2% 在 Valid 的预测性能和 Train 共线性");
bins.add("binning_experiment_results","三个低频合并阈值");
bins.add("binning_diagnosis","card1、addr1、DeviceInfo 的类别稳定性",{percentColumns:["threshold"]});
bins.add("binning_experiment_details","各方案分箱明细");

const stability = sheet("PSI与CSI","模型输出与输入分布监控","冻结 LGB-C 分数 PSI 及全部 21 个输入的 CSI");
stability.add("score_psi_pairs","三组输出 PSI");
stability.add("csi_ranking","三组输入 CSI");
stability.add("category_stability","类别缺失、低频、未见与原始 WOE 回退");

const drift = sheet("风险关系变化","固定分箱与业务群体风险变化","真实欺诈率与平均预测概率并列。小样本波动结合交易笔数判断");
drift.add("risk_bin_drift","Train 固定风险十分位");
drift.add("strategy_risk_drift","冻结策略三层风险变化");
drift.add("feature_risk_drift","产品、卡、设备、代理可用性与频次");
const validAndOot = data.risk_bin_drift.filter(r => r.period === "Valid");
drift.ws.getRange("K5:M15").values = [["风险箱","Valid 欺诈率","OOT 欺诈率"],...validAndOot.map(r=>[
  String(r.risk_bin),r.fraud_rate,data.risk_bin_drift.find(o=>o.period === "OOT" && o.risk_bin === r.risk_bin).fraud_rate
])];
drift.ws.getRange("L6:M15").setNumberFormat("0.00%");
chart(drift.ws,"固定风险箱实际欺诈率",["K5:K15","L5:L15","M5:M15"],"K18","R32");

const glossary = sheet("指标口径","指标定义与来源","离线策略模拟 · 交易级数据与完整模型保留在本地");
glossary.add("metrics","口径索引",{
  rows:definitions.slice(1).map(([key,value])=>({"指标":key,"口径":value}))
});
glossary.ws.getRange("A:A").format.columnWidth = 30;
glossary.ws.getRange("B:B").format.columnWidth = 92;
glossary.ws.getRange("B6:B20").format.wrapText = true;
glossary.ws.getRange("B6:B20").format.rowHeight = 28;

wb.recalculate();
const xlsx = await SpreadsheetFile.exportXlsx(wb);
await xlsx.save(publicVersion ? "excel/支付反欺诈综合风控分析-公开版.xlsx" : "excel/支付反欺诈综合风控分析.xlsx");
if (process.argv.includes("--preview")) {
  const image = await wb.render({sheetName:"风险总览",range:"A1:L15",scale:1,format:"png"});
  await fs.writeFile(".qa/workbook-preview.png",new Uint8Array(await image.arrayBuffer()));
}
console.log("已生成 14 个主题工作表");
