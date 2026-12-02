import pandas as pd
import numpy as np
import joblib

from scipy.special import expit
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    roc_curve
)

# 1. 加载最终评分卡
saved = joblib.load("outputs/BIN-20.joblib")
rules = joblib.load("outputs/woe_rules.joblib")

features = saved["features"]
beta = saved["coefficients"]
intercept = saved["intercept"]

# 2. 读取OOT数据
raw = pd.read_csv(
    "data/processed/model_data.csv",
    low_memory=False
)

oot = raw[
    raw["TransactionDT"] >= 13151880
].copy().set_index("TransactionID")

del raw

woe = pd.read_csv("data/processed/woe_data.csv")

X = woe.set_index("TransactionID").loc[
    oot.index, features
].copy()

del woe

assert len(oot) == 88581
assert oot.index.is_unique

# 3. 应用新版WOE映射
for col, rule in saved["updated_woe_rules"].items():

    x = oot[col].astype("string")

    bins = x.where(
        x.isin(rule["keep"]),
        "__OTHER__"
    )

    bins = bins.mask(
        x.isna(), "__MISSING__"
    )

    X[col] = bins.map(
        rule["mapping"]
    ).fillna(0.0)

    rules[col] = rule

# 4. 固定模型和阈值进行预测
y = oot["isFraud"].to_numpy()
amount = oot["TransactionAmt"].to_numpy()

log_odds = intercept + X.to_numpy() @ beta
prob = expit(log_odds)

threshold = saved["threshold"]
pred = (prob >= threshold).astype(int)

tp = np.sum(pred * y)
fp = np.sum(pred * (1-y))

fpr, tpr, _ = roc_curve(y, prob)

result = pd.DataFrame([{
    "model": "BIN-20",
    "AUC": roc_auc_score(y, prob),
    "AP": average_precision_score(y, prob),
    "KS": np.max(tpr-fpr),
    "Precision": tp / max(tp+fp, 1),
    "Recall": tp / y.sum(),
    "FPR": fp / (1-y).sum(),
    "amount_coverage":
        np.sum(amount*pred*y) / np.sum(amount*y),
    "TP": tp,
    "FP": fp
}])

result.to_csv(
    "outputs/final_scorecard_oot.csv",
    index=False
)

print("\n===== 最终评分卡OOT结果 =====")
print(result.round(4).to_string(index=False))

# 5. 计算Top-K Lift
order = np.lexsort(
    (oot.index.to_numpy(), -prob)
)

lift_results = []

for ratio in [0.01, 0.05, 0.10, 0.20]:

    k = int(np.ceil(len(y)*ratio))
    selected = order[:k]

    recall = y[selected].sum() / y.sum()

    lift_results.append({
        "top_pct": ratio*100,
        "TP": y[selected].sum(),
        "Recall": recall,
        "Lift": recall / (k/len(y)),
        "amount_coverage":
            np.sum(amount[selected]*y[selected])
            / np.sum(amount*y)
    })

lift = pd.DataFrame(lift_results)

lift.to_csv(
    "outputs/final_scorecard_lift.csv",
    index=False
)

print("\n===== 最终评分卡Lift =====")
print(lift.round(4).to_string(index=False))

# 6. 生成最终评分卡分值明细
factor = saved["factor"]
offset = saved["offset"]

base_points = offset - factor * intercept

rows = [{
    "feature": "BASE",
    "bin": "Intercept",
    "coefficient": intercept,
    "points": base_points
}]

for col, coef in zip(features, beta):

    for bin_name, woe_value in rules[col]["mapping"].items():

        rows.append({
            "feature": col,
            "bin": bin_name,
            "WOE": woe_value,
            "coefficient": coef,
            "points": -factor * coef * woe_value
        })

    rows.append({
        "feature": col,
        "bin": "__UNSEEN_FALLBACK__",
        "WOE": 0.0,
        "coefficient": coef,
        "points": 0.0
    })

scorecard = pd.DataFrame(rows)

scorecard.to_csv(
    "outputs/final_scorecard_points.csv",
    index=False
)

# 7. 评分一致性检查
score1 = offset - factor * log_odds
score2 = base_points + X.to_numpy() @ (-factor*beta)

assert np.allclose(score1, score2)
assert np.all(beta <= 1e-10)

print("\n评分一致性检查：通过")
print("系数方向检查：通过")
print("基础分值：", base_points)
print("最终评分卡评价完成")