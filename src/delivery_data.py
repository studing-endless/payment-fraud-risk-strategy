"""汇总并核对当前实验产物，可额外验收已发布的冻结策略。"""

import argparse
import json
from itertools import combinations
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lightgbm import Booster
from scipy.special import expit
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve, precision_recall_curve

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
DERIVED = OUT / "delivery"
CONFIG = json.loads((ROOT / "config/delivery.json").read_text(encoding="utf-8"))
TRAIN_END, VALID_END = CONFIG["boundaries"]
PERIODS = CONFIG["periods"]
MODELS = ["LR-A", "LR-B", "LR-C", "LGB-A", "LGB-B", "LGB-C"]
CARD = [f"card{i}" for i in range(1, 7)]
HISTORY = ["proxy_available", "txn_count_1h", "txn_count_24h", "txn_amount_24h", "avg_amount_24h", "amount_ratio_24h"]
RULES = ["R001", "R002", "R003", "R004"]


def dataset():
    data = pd.read_csv(ROOT / "data/processed/model_data.csv", low_memory=False)
    data["period"] = np.select(
        [data.TransactionDT < TRAIN_END, data.TransactionDT < VALID_END],
        PERIODS[:2], default=PERIODS[2],
    )
    return data


def export(name, frame):
    frame.to_csv(DERIVED / f"{name}.csv", index=False, encoding="utf-8")


def summarize(data, keys, train_rate, train_amount):
    result = data.groupby(keys, dropna=False, observed=True).agg(
        transaction_count=("isFraud", "size"), fraud_count=("isFraud", "sum"),
        total_amount=("TransactionAmt", "sum"), fraud_amount=("fraud_amount", "sum"),
    ).reset_index()
    result["fraud_rate"] = result.fraud_count / result.transaction_count
    result["fraud_amount_share"] = result.fraud_amount / result.total_amount
    result["lift"] = result.fraud_rate / train_rate
    result["train_fraud_amount_share"] = result.fraud_amount / train_amount
    return result


def profiles(data):
    data["fraud_amount"] = data.TransactionAmt * data.isFraud
    identity = pd.read_csv(ROOT / "data/raw/train_identity.csv", usecols=["TransactionID", "DeviceType", "DeviceInfo"])
    transaction = pd.read_csv(ROOT / "data/raw/train_transaction.csv",
                              usecols=["TransactionID", "TransactionDT", "isFraud", "TransactionAmt"])
    assert transaction.TransactionID.is_unique and identity.TransactionID.is_unique and data.TransactionID.is_unique
    assert len(transaction) == len(data)
    aligned = transaction.set_index("TransactionID").loc[data.TransactionID].reset_index()
    pd.testing.assert_frame_equal(aligned, data[aligned.columns], check_dtype=False)
    assert identity.TransactionID.isin(data.TransactionID).all()
    data["identity_available"] = data.TransactionID.isin(identity.TransactionID)
    joined = data[["TransactionID", "DeviceType", "DeviceInfo"]].merge(
        identity, on="TransactionID", how="left", validate="one_to_one", suffixes=("", "_raw"),
    )
    for field in ["DeviceType", "DeviceInfo"]:
        pd.testing.assert_series_equal(joined[field], joined[f"{field}_raw"], check_names=False)
    raw_stats = []
    for period, frame in [("全量", data), *((p, data[data.period.eq(p)]) for p in PERIODS)]:
        raw_stats.append({
            "period": period, "transaction_count": len(frame), "fraud_count": int(frame.isFraud.sum()),
            "fraud_rate": frame.isFraud.mean(), "total_amount": frame.TransactionAmt.sum(),
            "fraud_amount": frame.fraud_amount.sum(),
            "fraud_amount_share": frame.fraud_amount.sum() / frame.TransactionAmt.sum(),
            "identity_count": int(frame.identity_available.sum()), "identity_coverage": frame.identity_available.mean(),
            "proxy_coverage": frame.proxy_available.mean(),
            "start_time": frame.TransactionDT.min(), "end_time": frame.TransactionDT.max(),
        })
    assert [row["transaction_count"] for row in raw_stats[1:]] == CONFIG["sample_counts"]
    export("overview", pd.DataFrame(raw_stats))
    train = data[data.period.eq("Train")].copy()
    rate, amount = train.isFraud.mean(), train.fraud_amount.sum()
    device = train.DeviceType.fillna("设备类型缺失").where(train.identity_available, "无身份记录")
    amount_group = pd.cut(train.TransactionAmt, [-np.inf, 0, 50, 100, 200, 500, np.inf],
                          labels=["负金额", "0–50", "50–100", "100–200", "200–500", "500+"], right=False)
    dimensions = {
        "产品": train.ProductCD, "金额": amount_group, "支付卡": train.card6,
        "产品×支付卡": train.ProductCD + " / " + train.card6.fillna("缺失"),
        "设备": device, "付款邮箱": train.P_emaildomain, "收款邮箱": train.R_emaildomain,
    }
    tables = [
        summarize(train.assign(group=group.astype("string").fillna("缺失")), "group", rate, amount)
        .assign(dimension=dimension)
        for dimension, group in dimensions.items()
    ]
    export("profiles_train", pd.concat(tables, ignore_index=True))
    export("identity_exploration_full", summarize(data.assign(
        identity_group=np.where(data.identity_available, "有身份记录", "无身份记录"),
    ), "identity_group", data.isFraud.mean(), data.fraud_amount.sum()).drop(columns="train_fraud_amount_share"))
    email = train.assign(p=train.P_emaildomain.notna(), r=train.R_emaildomain.notna())
    export("email_coverage_train", email.assign(both=email.p & email.r).groupby("ProductCD").agg(
        transaction_count=("p", "size"), p_email_count=("p", "sum"), p_coverage=("p", "mean"),
        r_email_count=("r", "sum"), r_coverage=("r", "mean"), both_email_count=("both", "sum"),
    ).reset_index())
    missing = list(data.columns[3:25])
    export("raw_missingness", data.groupby("period")[missing].agg(lambda s: s.isna().mean())
           .transpose().rename_axis("feature").reset_index())
    return train


def proxy_summary(train):
    rows = []
    for cohort, population in [("各自有效样本", train), ("C 共同样本", train.dropna(subset=CARD + ["addr1"]))]:
        for scheme, keys in zip("ABC", [CARD[:1], CARD, CARD + ["addr1"]]):
            counts = population.groupby(keys, observed=True).size()
            covered, singles = int(counts.sum()), int(counts.eq(1).sum())
            rows.append({
                "cohort": cohort, "scheme": scheme, "fields": "+".join(keys),
                "population": len(population), "covered_transactions": covered,
                "coverage": covered / len(population), "proxy_count": len(counts),
                "single_proxy_count": singles, "repeated_transactions": covered - singles,
                "repeated_pct": (covered - singles) / covered,
                "avg_transactions": counts.mean(), "max_transactions": counts.max(),
            })
    export("proxy_train", pd.DataFrame(rows))
    groups = {}
    for field in ["txn_count_1h", "txn_count_24h"]:
        groups[field] = pd.cut(train[field], [-np.inf, 0, 1, 3, 9, np.inf],
                               labels=["0", "1", "2–3", "4–9", "10+"]).astype("string").fillna("缺失")
    for field, edges, labels in [
        ("txn_amount_24h", [-np.inf, 100, 500, 1000, np.inf], ["<100", "100–500", "500–1000", "1000+"]),
        ("amount_ratio_24h", [-np.inf, 0, .5, 1, 2, 5, np.inf], ["负比值", "0–0.5", "0.5–1", "1–2", "2–5", "5+"]),
    ]:
        groups[field] = (pd.cut(train[field], edges, labels=labels, right=False).astype("string")
                         .fillna("不可计算").mask(train.txn_count_24h.eq(0), "无历史")
                         .mask(train.proxy_available.eq(0), "缺失"))
    export("behavior_train", pd.concat([
        summarize(train.assign(group=group), "group", train.isFraud.mean(), train.fraud_amount.sum())
        .assign(feature=feature) for feature, group in groups.items()
    ], ignore_index=True))


def evaluate(frame, hit):
    hit = np.asarray(hit, dtype=bool)
    bad = frame.isFraud.to_numpy(dtype=bool)
    tp, fp = int((hit & bad).sum()), int((hit & ~bad).sum())
    return dict(hit_count=tp + fp, TP=tp, FP=fp, hit_rate=hit.mean(),
                Precision=tp / (tp + fp) if tp + fp else np.nan, Recall=tp / bad.sum(),
                FPR=fp / (~bad).sum(), amount_coverage=frame.fraud_amount[hit].sum() / frame.fraud_amount.sum(),
                Lift=(tp / (tp + fp)) / bad.mean() if tp + fp else np.nan)


def rule_summary(data):
    r1 = data.ProductCD.eq("C") & data.card6.eq("credit")
    r2 = data.ProductCD.eq("W") & data.TransactionAmt.ge(200)
    r3 = data.DeviceType.eq("mobile")
    r4 = data.txn_count_1h.ge(4)
    flags = pd.DataFrame(dict(zip(RULES, [r1, r2, r3, r4])))
    hit_count = flags.sum(axis=1)
    train = data.period.eq("Train")
    legacy_export = ROOT / "sql/rule_hits_train.csv"
    if legacy_export.exists():
        old = pd.read_csv(legacy_export).set_index("TransactionID")
        aligned = flags[train].set_axis(data.TransactionID[train]).loc[old.index].astype(int)
        assert old.index.is_unique
        pd.testing.assert_frame_equal(aligned, old[RULES], check_dtype=False)
        available_counts = old.hit_rule_count.notna()
        np.testing.assert_array_equal(aligned.sum(axis=1)[available_counts], old.hit_rule_count[available_counts])
        print(f"原始规则明细核对 {len(old):,} 行，命中条数空白 {(~available_counts).sum()} 行")
    indicators = dict(zip(["S1", "S2", "S3", "S4", "S5"],
                          [r1, r1 | r3, r1 | r3 | r4, r1 | r3 | r2, r1 & r3]))
    rows, overlaps, increments, risk = [], [], [], []
    for period, frame in data.groupby("period", sort=False):
        idx = frame.index
        for name, hit in {**dict(flags.items()), **indicators}.items():
            rows.append({"period": period, "strategy": name, **evaluate(frame, hit.loc[idx])})
        for first, second in combinations(RULES, 2):
            result = evaluate(frame, (flags[first] & flags[second]).loc[idx])
            overlaps.append(dict(period=period, first=first, second=second, TP=result["TP"], FP=result["FP"]))
        for name in RULES[1:]:
            increments.append(dict(period=period, strategy=name, **evaluate(frame, (flags[name] & ~r1).loc[idx])))
        risk.append(summarize(frame.assign(hit_rules=hit_count.loc[idx]), "hit_rules",
                              frame.isFraud.mean(), frame.fraud_amount.sum()).assign(period=period))
    results = pd.DataFrame(rows)
    stored = pd.read_csv(ROOT / "sql/strategy_evaluation_train.csv").set_index("strategy")
    rebuilt = results[results.period.eq("Train")].set_index("strategy").loc[stored.index]
    for col in ["hit_count", "TP", "FP"]:
        np.testing.assert_array_equal(rebuilt[col], stored[col])
    for col, original in zip(["Precision", "Recall", "FPR", "amount_coverage"],
                             ["precision_pct", "recall_pct", "fpr_pct", "fraud_amount_coverage_pct"]):
        np.testing.assert_allclose(rebuilt[col] * 100, stored[original], atol=0.0000501, rtol=0)
    oot = pd.read_csv(OUT / "oot_model_results.csv").set_index("model").loc[list(indicators)]
    rebuilt_oot = results[results.period.eq("OOT")].set_index("strategy").loc[oot.index]
    for col in ["TP", "FP", "Precision", "Recall", "FPR", "amount_coverage"]:
        np.testing.assert_allclose(rebuilt_oot[col], oot[col], atol=1e-12)
    for name, result in [("rules_by_period", results), ("rule_overlap", pd.DataFrame(overlaps)),
                         ("rule_increment", pd.DataFrame(increments)), ("rule_count_risk", pd.concat(risk))]:
        export(name, result)


def verify_strategy(frame, prob, period, thresholds):
    high, low = thresholds["threshold_high"], thresholds["threshold_low"]
    expected = pd.read_csv(OUT / f"risk_strategy_{period.lower()}.csv").set_index("strategy")
    assert 0 < low < high < 1
    groups = np.select([prob >= high, prob >= low], ["Reject", "Review"], default="Pass")
    caps = {"拒绝": CONFIG["reject_fpr_limit"], "总打扰": CONFIG["affected_fpr_limit"]}
    for action, row in expected.iterrows():
        selection = groups == action
        stats = evaluate(frame, selection)
        observed = [stats["hit_count"], stats["TP"], stats["FP"], stats["Recall"], stats["FPR"],
                    stats["amount_coverage"], stats["Precision"], frame.fraud_amount[selection].sum(),
                    frame.TransactionAmt[selection].sum()]
        columns = ["transaction_count", "fraud_count", "normal_count", "fraud_coverage",
                   "normal_affected_rate", "amount_coverage", "fraud_rate", "fraud_amount", "total_amount"]
        np.testing.assert_allclose(observed, row[columns], rtol=1e-10, atol=1e-12)
    rows = []
    for name, selected in [("拒绝", ["Reject"]), ("总打扰", ["Reject", "Review"])]:
        rows.append(dict(period=period, metric=name, cap=caps[name], **evaluate(frame, np.isin(groups, selected))))
    return rows, groups


def strategy_summary(valid_rows, oot_rows, thresholds, *, verify_frozen=False):
    if verify_frozen:
        # 独立锚定已发布的阈值及 OOT 误报计数，避免把重训产物当作原冻结结果。
        frozen_thresholds = {"threshold_high": 0.2682178602934613, "threshold_low": 0.086682547208175}
        if thresholds != frozen_thresholds:
            raise ValueError("策略阈值与已发布的冻结版本不一致")
        rates = {row["metric"]: row["FPR"] for row in oot_rows}
        np.testing.assert_allclose(
            [rates["拒绝"], rates["总打扰"]], [821 / 85498, 4360 / 85498],
            rtol=0, atol=1e-12, err_msg="OOT 正常交易影响率与已发布的冻结结果不一致",
        )
    return pd.DataFrame(valid_rows + oot_rows)


def predict_frozen(frozen, frame):
    ordered = frame[frozen["features"]]
    if "categories" not in frozen:
        return frozen["model"].predict_proba(ordered)[:, 1]
    booster = frozen["model"].booster_
    # LightGBM 3.x loads the 4.x booster payload as text under _handle.
    # Rehydrate the original trees in memory without mutating the archive.
    serialized = getattr(booster, "_handle", None)
    if isinstance(serialized, str):
        booster = Booster(model_str=serialized)
    return booster.predict(ordered, num_threads=2)


def verify_lift(frame, prob, expected):
    ordering = np.lexsort((frame.TransactionID.to_numpy(), -prob))
    for row in expected.itertuples(index=False):
        k = int(np.ceil(len(frame) * (row.top_pct / 100)))
        selected = np.zeros(len(frame), dtype=bool)
        selected[ordering[:k]] = True
        metrics = evaluate(frame, selected)
        for key in ["TP", "FP", "Precision", "Recall", "amount_coverage"]:
            if hasattr(row, key):
                np.testing.assert_allclose(metrics[key], getattr(row, key), atol=1e-12)
        np.testing.assert_allclose(metrics["Lift"], row.Lift, atol=1e-12)
        if hasattr(row, "selected_count"):
            assert k == row.selected_count


def model_evidence(data, *, verify_frozen=False):
    valid, oot = [data[data.period.eq(p)].copy() for p in PERIODS[1:]]
    valid_preds = valid[["TransactionID"]].merge(
        pd.read_csv(OUT / "lr_valid_predictions.csv"), on="TransactionID", validate="one_to_one",
    ).merge(pd.read_csv(OUT / "lgb_valid_predictions.csv"), on="TransactionID", validate="one_to_one")
    assert len(valid_preds) == len(valid)
    thresholds = json.loads((OUT / "strategy_thresholds.json").read_text())
    v_fpr, v_tpr, v_cuts = roc_curve(valid.isFraud, valid_preds["LGB-C_prob"], drop_intermediate=False)
    for key, cap in [("threshold_high", CONFIG["reject_fpr_limit"]), ("threshold_low", CONFIG["affected_fpr_limit"])]:
        eligible = np.flatnonzero(v_fpr <= cap)
        assert thresholds[key] == v_cuts[eligible[np.argmax(v_tpr[eligible])]]
    strategy, _ = verify_strategy(valid, valid_preds["LGB-C_prob"].to_numpy(), "Valid", thresholds)
    curves, scores, comparisons = [], {}, []
    woe = pd.concat(
        [c.loc[c.TransactionDT.ge(VALID_END)].drop(columns="TransactionDT")
         for c in pd.read_csv(ROOT / "data/processed/woe_data.csv", chunksize=40000,
                              usecols=lambda c: c != "isFraud")],
        ignore_index=True,
    ).set_index("TransactionID").loc[oot.TransactionID]
    oot_exp = pd.read_csv(OUT / "oot_model_results.csv").set_index("model")
    oot_lift = pd.read_csv(OUT / "oot_lift_results.csv")
    for name in MODELS:
        frozen = joblib.load(OUT / f"{name}.joblib")
        oot_features = woe if name.startswith("LR") else oot[frozen["features"]].copy()
        for col, categories in frozen.get("categories", {}).items():
            oot_features[col] = pd.Categorical(oot_features[col], categories=categories)
        prob = predict_frozen(frozen, oot_features)
        scores[name] = prob
        verify_lift(oot, prob, oot_lift[oot_lift.model.eq(name)])
        metrics = evaluate(oot, prob >= frozen["threshold"])
        np.testing.assert_allclose([metrics[k] for k in ["TP", "FP", "Recall", "FPR", "amount_coverage"]],
                                   oot_exp.loc[name, ["TP", "FP", "Recall", "FPR", "amount_coverage"]].astype(float),
                                   rtol=1e-10)
        for period, frame, p, src in [
            ("Valid", valid, valid_preds[f"{name}_prob"].to_numpy(),
             "logistic_results" if name.startswith("LR") else "lightgbm_results"),
            ("OOT", oot, prob, "oot_model_results"),
        ]:
            reference = pd.read_csv(OUT / f"{src}.csv").set_index("model").loc[name]
            fpr, tpr, cut = roc_curve(frame.isFraud, p)
            precision, recall, _ = precision_recall_curve(frame.isFraud, p)
            auc, ap, ks = roc_auc_score(frame.isFraud, p), average_precision_score(frame.isFraud, p), max(tpr-fpr)
            np.testing.assert_allclose([auc, ap, ks], reference[["AUC", "AP", "KS"]].astype(float), atol=1e-10)
            comparisons.append(dict(period=period, source=f"outputs/{src}.csv", model=name,
                                    threshold=frozen["threshold"], prevalence=frame.isFraud.mean(),
                                    **reference.drop(labels=["threshold"], errors="ignore").to_dict(),
                                    Lift=reference.Precision / frame.isFraud.mean()))
            for curve, x, y in [("ROC", fpr, tpr), ("PR", recall, precision), ("KS", cut, tpr-fpr)]:
                # Largest KS is always retained; the other points are downsampled for delivery.
                pick = np.unique(np.r_[np.linspace(0, len(x)-1, min(350, len(x)), dtype=int), np.argmax(y)])
                curves.append(pd.DataFrame(dict(period=period, model=name, curve=curve, x=x[pick], y=y[pick])))
    results, _ = verify_strategy(oot, scores["LGB-C"], "OOT", thresholds)
    export("strategy_constraints", strategy_summary(strategy, results, thresholds, verify_frozen=verify_frozen))
    export("models_by_period", pd.DataFrame(comparisons))
    export("prediction_curves", pd.concat(curves, ignore_index=True).replace([np.inf, -np.inf], np.nan))
    verify_scorecard(oot, woe)
    psi()


def verify_scorecard(oot, woe):
    for name, source in [("LR-C", "scorecard_points"), ("BIN-20", "final_scorecard_points")]:
        frozen = joblib.load(OUT / f"{name}.joblib")
        features = frozen["features"]
        x = woe[features].copy()
        for feature, rule in frozen.get("updated_woe_rules", {}).items():
            raw = oot.set_index("TransactionID")[feature].astype("string")
            group = raw.where(raw.isin(rule["keep"]), "__OTHER__").mask(raw.isna(), "__MISSING__")
            x[feature] = group.map(rule["mapping"]).fillna(0.0)
        if name == "BIN-20":
            coef, intercept = frozen["coefficients"], frozen["intercept"]
            assert (coef <= 1e-10).all()
        else:
            coef, intercept = frozen["model"].coef_[0], frozen["model"].intercept_[0]
        factor, offset = frozen["factor"], frozen["offset"]
        points = pd.read_csv(OUT / f"{source}.csv")
        base = points.loc[points.feature.eq("BASE"), "points"].item()
        bins = points[points.feature.ne("BASE")]
        np.testing.assert_allclose(base, offset - factor * intercept, atol=1e-10)
        np.testing.assert_allclose(bins.points, -factor*bins.coefficient*bins.WOE, atol=1e-10)
        log_odds = intercept + x.to_numpy() @ coef
        difference = np.max(np.abs(offset - factor*log_odds - (base + x.to_numpy() @ (-factor*coef))))
        assert difference < 1e-9
        if name == "BIN-20":
            p = expit(log_odds)
            verify_lift(oot, p, pd.read_csv(OUT / "final_scorecard_lift.csv"))
            metrics = evaluate(oot, p >= frozen["threshold"])
            stored = pd.read_csv(OUT / "final_scorecard_oot.csv").iloc[0]
            np.testing.assert_allclose(roc_auc_score(oot.isFraud, p), stored.AUC, atol=1e-10)
            for key in ["TP", "FP", "Recall", "FPR", "amount_coverage"]:
                np.testing.assert_allclose(metrics[key], stored[key], atol=1e-10)
        print(f"{name} OOT 评分一致性 {len(x):,} 行，最大绝对误差 {difference:.3g} 分")


def psi():
    baseline = pd.read_csv(OUT / "score_psi.csv")
    risk = pd.read_csv(OUT / "risk_bin_drift.csv")
    counts = risk.pivot(index="risk_bin", columns="period", values="count")
    fractions = (counts + 0.5) / (counts.sum() + 0.5*len(counts))
    fractions["Train"] = baseline.train_pct.to_numpy()
    np.testing.assert_allclose(fractions.OOT, baseline.oot_pct)
    export("score_psi_pairs", pd.DataFrame([
        dict(comparison=f"{left} → {right}",
             PSI=((fractions[right]-fractions[left])*np.log(fractions[right]/fractions[left])).sum())
        for left, right in combinations(PERIODS, 2)
    ]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-frozen", action="store_true", help="校验已发布的冻结阈值及 OOT 正常交易影响率")
    args = parser.parse_args()
    DERIVED.mkdir(exist_ok=True)
    data = dataset()
    train = profiles(data)
    proxy_summary(train)
    rule_summary(data)
    model_evidence(data, verify_frozen=args.verify_frozen)
    print("交付汇总与当前实验产物一致")
    if args.verify_frozen:
        print("已发布的冻结阈值及 OOT 正常交易影响率校验通过")


if __name__ == "__main__":
    main()
