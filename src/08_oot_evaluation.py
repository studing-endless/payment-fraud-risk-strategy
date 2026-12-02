import pandas as pd
import numpy as np
import joblib
import json

from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    roc_curve
)

# 1. 读取数据
raw = pd.read_csv(
    "data/processed/model_data.csv",
    low_memory=False
)

train = raw[raw["TransactionDT"] < 10438003].copy()
oot = raw[raw["TransactionDT"] >= 13151880].copy()
del raw

assert len(train) == 413378
assert len(oot) == 88581
assert oot["TransactionID"].is_unique

woe = pd.read_csv("data/processed/woe_data.csv")

woe_oot = woe.set_index("TransactionID").loc[
    oot["TransactionID"]
]
del woe

y = oot["isFraud"].to_numpy()
amount = oot["TransactionAmt"].to_numpy()

results = []

# 2. 统一评价函数
def evaluate(name, pred, prob=None):

    tp = np.sum((pred == 1) & (y == 1))
    fp = np.sum((pred == 1) & (y == 0))

    result = {
        "model": name,
        "TP": tp,
        "FP": fp,
        "Precision": tp / max(tp + fp, 1),
        "Recall": tp / y.sum(),
        "FPR": fp / (1-y).sum(),
        "amount_coverage":
            np.sum(pred * y * amount)
            / np.sum(y * amount)
    }

    if prob is not None:
        fpr, tpr, _ = roc_curve(y, prob)

        result.update({
            "AUC": roc_auc_score(y, prob),
            "AP": average_precision_score(y, prob),
            "KS": np.max(tpr - fpr)
        })

    return result

# 3. Logistic评分卡测试
for name in ["LR-A", "LR-B", "LR-C"]:

    saved = joblib.load(f"outputs/{name}.joblib")

    prob = saved["model"].predict_proba(
        woe_oot[saved["features"]]
    )[:, 1]

    pred = (prob >= saved["threshold"]).astype(int)

    results.append(evaluate(name, pred, prob))

# 4. LightGBM测试
for name in ["LGB-A", "LGB-B", "LGB-C"]:

    saved = joblib.load(f"outputs/{name}.joblib")

    for col, categories in saved["categories"].items():
        oot[col] = pd.Categorical(
            oot[col], categories=categories
        )

    prob = saved["model"].predict_proba(
        oot[saved["features"]]
    )[:, 1]

    pred = (prob >= saved["threshold"]).astype(int)

    results.append(evaluate(name, pred, prob))

    if name == "LGB-C":
        final_prob = prob.copy()

        for col, categories in saved["categories"].items():
            train[col] = pd.Categorical(
                train[col], categories=categories
            )

        train_prob = saved["model"].predict_proba(
            train[saved["features"]]
        )[:, 1]

# 5. 传统规则基线
r1 = (
    (oot["ProductCD"] == "C") &
    (oot["card6"] == "credit")
)

r2 = (
    (oot["ProductCD"] == "W") &
    (oot["TransactionAmt"] >= 200)
)

r3 = oot["DeviceType"] == "mobile"
r4 = oot["txn_count_1h"] >= 4

strategies = {
    "S1": r1,
    "S2": r1 | r3,
    "S3": r1 | r3 | r4,
    "S4": r1 | r3 | r2,
    "S5": r1 & r3
}

for name, hit in strategies.items():
    results.append(
        evaluate(name, hit.to_numpy().astype(int))
    )

result = pd.DataFrame(results)

result.to_csv(
    "outputs/oot_model_results.csv", index=False
)

print("\n===== OOT模型与规则对比 =====")
print(result.round(4).to_string(index=False))

# 6. 固定阈值进行三段式策略测试
with open("outputs/strategy_thresholds.json") as f:
    thresholds = json.load(f)

high = thresholds["threshold_high"]
low = thresholds["threshold_low"]

oot["risk_prob"] = final_prob

oot["strategy"] = np.select(
    [final_prob >= high, final_prob >= low],
    ["Reject", "Review"],
    default="Pass"
)

oot["fraud_amount"] = amount * y

strategy = oot.groupby("strategy").agg(
    transaction_count=("isFraud", "size"),
    fraud_count=("isFraud", "sum"),
    fraud_amount=("fraud_amount", "sum"),
    total_amount=("TransactionAmt", "sum")
)

strategy = strategy.reindex(
    ["Pass", "Review", "Reject"], fill_value=0
)

strategy["normal_count"] = (
    strategy["transaction_count"]
    - strategy["fraud_count"]
)

strategy["fraud_rate"] = (
    strategy["fraud_count"]
    / strategy["transaction_count"]
)

strategy["fraud_coverage"] = (
    strategy["fraud_count"] / y.sum()
)

strategy["normal_affected_rate"] = (
    strategy["normal_count"] / (1-y).sum()
)

strategy["amount_coverage"] = (
    strategy["fraud_amount"] / np.sum(amount * y)
)

strategy.to_csv("outputs/risk_strategy_oot.csv")

print("\n===== OOT三段式策略 =====")
print(strategy.round(4).to_string())

reject_rate = strategy.loc[
    "Reject", "normal_affected_rate"
]

affected_rate = strategy.loc[
    ["Reject", "Review"], "normal_affected_rate"
].sum()

print("\n正常拒绝率：", reject_rate)
print("正常总打扰率：", affected_rate)
print("满足1%拒绝约束：", reject_rate <= 0.01)
print("满足5%打扰约束：", affected_rate <= 0.05)

# 7. PSI稳定性分析
# 仅用训练集预测值确定分箱边界
cuts = np.unique(
    np.quantile(train_prob, np.arange(0.1, 1, 0.1))
)

edges = np.r_[-np.inf, cuts, np.inf]

train_counts = np.histogram(train_prob, bins=edges)[0]
oot_counts = np.histogram(final_prob, bins=edges)[0]

# 0.5平滑，防止出现ln(0)
k = len(train_counts)

p = (train_counts + 0.5) / (train_counts.sum() + 0.5*k)
q = (oot_counts + 0.5) / (oot_counts.sum() + 0.5*k)

psi_values = (q-p) * np.log(q/p)

psi_table = pd.DataFrame({
    "bin": np.arange(1, k+1),
    "lower": edges[:-1],
    "upper": edges[1:],
    "train_pct": p,
    "oot_pct": q,
    "PSI": psi_values
})

psi_table.to_csv(
    "outputs/score_psi.csv", index=False
)

print("\n===== PSI稳定性分析 =====")
print(psi_table.round(4).to_string(index=False))
print("总PSI：", round(psi_values.sum(), 6))
