import pandas as pd
import numpy as np
import joblib
import json

# 1. 加载冻结的模型
saved = joblib.load("outputs/LGB-C.joblib")
features = saved["features"]

df = pd.read_csv(
    "data/processed/model_data.csv",
    low_memory=False
)

df["period"] = np.select(
    [
        df["TransactionDT"] < 10438003,
        df["TransactionDT"] < 13151880
    ],
    ["Train", "Valid"],
    default="OOT"
)

# 保留原始类别用于业务分析
X = df[features].copy()

for col, categories in saved["categories"].items():
    if col in X.columns:
        X[col] = pd.Categorical(
            X[col], categories=categories
        )

df["prob"] = saved["model"].predict_proba(X)[:, 1]

del X

# 2. 使用Train确定固定风险分箱
train_prob = df.loc[df["period"] == "Train", "prob"]

cuts = np.unique(
    train_prob.quantile(np.arange(0.1, 1, 0.1))
)

edges = np.r_[-np.inf, cuts, np.inf]

df["risk_bin"] = pd.cut(
    df["prob"],
    bins=edges,
    labels=False,
    right=False
) + 1

# 3. 补充Valid与OOT输出PSI
counts = pd.crosstab(
    df["risk_bin"], df["period"]
).reindex(range(1, len(edges)), fill_value=0)

pct = (counts + 0.5) / (
    counts.sum() + 0.5 * len(counts)
)

for a, b in [
    ("Train", "Valid"),
    ("Train", "OOT"),
    ("Valid", "OOT")
]:
    p, q = pct[a], pct[b]

    psi = ((q-p) * np.log(q/p)).sum()

    print(f"{a} -> {b} PSI: {psi:.6f}")

# 4. 计算各风险组的真实风险
df["fraud_amount"] = (
    df["TransactionAmt"] * df["isFraud"]
)

data = df[df["period"] != "Train"].copy()

def summarize(group_col):

    result = data.groupby(
        [group_col, "period"],
        observed=True
    ).agg(
        count=("isFraud", "size"),
        fraud_count=("isFraud", "sum"),
        fraud_rate=("isFraud", "mean"),
        mean_prob=("prob", "mean"),
        fraud_amount=("fraud_amount", "sum")
    ).reset_index()

    result["population_pct"] = (
        result["count"] / 88581
    )

    return result

# 风险十分位分析
risk = summarize("risk_bin")

risk.to_csv(
    "outputs/risk_bin_drift.csv",
    index=False
)

print("\n===== 固定风险分箱欺诈率 =====")

print(
    risk.pivot(
        index="risk_bin",
        columns="period",
        values=["population_pct", "fraud_rate", "mean_prob"]
    ).round(4).to_string()
)

# 5. 固定业务特征分组
data["frequency_group"] = pd.cut(
    data["txn_count_1h"],
    bins=[-np.inf, 0, 1, 3, 9, np.inf],
    labels=["0", "1", "2-3", "4-9", "10+"]
).astype("string").fillna("Missing")

group_cols = [
    "frequency_group",
    "card6",
    "card3",
    "ProductCD",
    "DeviceType",
    "proxy_available"
]

tables = []

for col in group_cols:

    data[col] = (
        data[col].astype("string")
        .fillna("Missing")
    )

    result = summarize(col)

    print(f"\n===== {col} 风险变化 =====")

    print(
        result.pivot(
            index=col,
            columns="period",
            values=["count", "population_pct", "fraud_rate"]
        ).round(4).to_string()
    )

    result = result.rename(columns={col: "group"})
    result["feature"] = col

    tables.append(result)

pd.concat(tables).to_csv(
    "outputs/feature_risk_drift.csv",
    index=False
)

# 6. 原三段式策略分层
with open("outputs/strategy_thresholds.json") as f:
    thresholds = json.load(f)

data["risk_level"] = np.select(
    [
        data["prob"] >= thresholds["threshold_high"],
        data["prob"] >= thresholds["threshold_low"]
    ],
    ["Reject", "Review"],
    default="Pass"
)

summarize("risk_level").to_csv(
    "outputs/strategy_risk_drift.csv",
    index=False
)

print("\n漂移诊断完成")