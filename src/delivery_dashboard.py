"""从真实实验产物生成本地或公开看板的汇总数据。"""

import argparse
import csv
import json

from delivery_data import ROOT, OUT, DERIVED, CONFIG

SOURCE = {
    DERIVED: "overview profiles_train identity_exploration_full raw_missingness email_coverage_train proxy_train behavior_train rules_by_period rule_overlap rule_increment rule_count_risk models_by_period strategy_constraints score_psi_pairs",
    OUT: "risk_strategy_valid risk_strategy_oot oot_lift_results final_scorecard_lift iv_ranking woe_bin_details scorecard_points final_scorecard_points vif_ranking vif_selected_features vif_selected_features_b vif_removed_features vif_removed_features_b logistic_vif_results logistic_constrained_results logistic_vif_coefficients LR-C-Constrained_coefficients LR-C-VIF-Constrained_coefficients high_correlation_pairs binning_diagnosis binning_experiment_results binning_experiment_details final_scorecard_oot csi_ranking csi_bin_details category_stability risk_bin_drift feature_risk_drift strategy_risk_drift",
}
# 公开数据限于结果汇总与选定的分箱示例。完整编码映射和低样本业务分组保留在本地。
PUBLIC_TABLES = """
overview profiles_train identity_exploration_full raw_missingness email_coverage_train
proxy_train behavior_train rules_by_period rule_overlap rule_increment rule_count_risk
models_by_period strategy_constraints score_psi_pairs risk_strategy_valid risk_strategy_oot
oot_lift_results final_scorecard_lift iv_ranking woe_bin_details scorecard_points final_scorecard_points
vif_ranking vif_selected_features vif_selected_features_b vif_removed_features vif_removed_features_b
logistic_vif_results logistic_constrained_results logistic_vif_coefficients
LR-C-Constrained_coefficients LR-C-VIF-Constrained_coefficients high_correlation_pairs
binning_diagnosis binning_experiment_results final_scorecard_oot csi_ranking category_stability
risk_bin_drift feature_risk_drift strategy_risk_drift
""".split()
PROFILE_DIMENSIONS = {"产品", "金额", "支付卡", "产品×支付卡", "设备"}
DRIFT_FIELDS = {"ProductCD", "card6", "DeviceType", "frequency_group", "proxy_available"}
PUBLIC_SAMPLE_MIN = 100


def normalize(key, value):
    if value == "":
        return None
    if key in {"group", "bin", "model", "feature", "feature1", "feature2", "fields"}:
        return value
    try:
        return int(value)
    except ValueError:
        try:
            number = float(value)
            return number if abs(number) != float("inf") else value
        except ValueError:
            return value


def select_public(data):
    names = set(PUBLIC_TABLES)
    public = {name: data[name] for name in PUBLIC_TABLES}
    public["sources"] = {name: path for name, path in data["sources"].items() if name in names}
    public.update(config=data["config"], thresholds=data["thresholds"], public=True)
    public["profiles_train"] = [
        row for row in data["profiles_train"]
        if row["dimension"] in PROFILE_DIMENSIONS and row["transaction_count"] >= PUBLIC_SAMPLE_MIN
    ]
    public["feature_risk_drift"] = [
        row for row in data["feature_risk_drift"]
        if row["feature"] in DRIFT_FIELDS and row["count"] >= PUBLIC_SAMPLE_MIN
    ]
    for key in ["behavior_train", "rule_count_risk"]:
        public[key] = [row for row in data[key] if row["transaction_count"] >= PUBLIC_SAMPLE_MIN]
    keep_woe = [
        row for row in data["woe_bin_details"]
        if row["feature"] == "txn_count_1h" and row["total"] >= PUBLIC_SAMPLE_MIN
    ]
    public["woe_bin_details"] = keep_woe
    usable_bins = {row["bin"] for row in keep_woe}
    for key in ["scorecard_points", "final_scorecard_points"]:
        public[key] = [
            row for row in data[key] if row["feature"] == "BASE" or
            (row["feature"] == "txn_count_1h" and row["bin"] in usable_bins)
        ]
    return public


def write_bundle(public=False):
    data = {"config": CONFIG, "sources": {}, "public": False}
    path = OUT / "strategy_thresholds.json"
    data["thresholds"] = json.loads(path.read_text(encoding="utf-8"))
    for folder, names in SOURCE.items():
        for name in names.split():
            source = folder / f"{name}.csv"
            with source.open(encoding="utf-8-sig", newline="") as stream:
                data[name] = [{k: normalize(k, v) for k, v in row.items()} for row in csv.DictReader(stream)]
            data["sources"][name] = source.relative_to(ROOT).as_posix()
    name = "data-public.js" if public else "data.js"
    payload = json.dumps(select_public(data) if public else data, ensure_ascii=False,
                         allow_nan=False, separators=(",", ":"))
    dashboard = ROOT / "dashboard"
    (dashboard / name).write_text("window.RISK_DATA = " + payload + ";\n", encoding="utf-8")
    if not public:
        template = (dashboard / "index.html").read_text(encoding="utf-8")
        (dashboard / "local.html").write_text(template.replace('src="data-public.js"', 'src="data.js"'),
                                            encoding="utf-8")
    print(f"已更新 dashboard/{name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--public", action="store_true")
    write_bundle(parser.parse_args().public)
