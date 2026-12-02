import pandas as pd
import numpy as np
import joblib

# =====================================
# Part 1：生成评分卡分值明细
# =====================================

saved = joblib.load("outputs/LR-C.joblib")
rules = joblib.load("outputs/woe_rules.joblib")

model = saved["model"]
features = saved["features"]
factor = saved["factor"]
offset = saved["offset"]

base_points = offset - factor * model.intercept_[0]

rows = [{
    "feature": "BASE",
    "bin": "Intercept",
    "WOE": np.nan,
    "coefficient": model.intercept_[0],
    "points": base_points
}]

for feature, coef in zip(features, model.coef_[0]):

    mapping = rules[feature]["mapping"]

    for bin_name, woe in mapping.items():

        points = -factor * coef * woe

        rows.append({
            "feature": feature,
            "bin": bin_name,
            "WOE": woe,
            "coefficient": coef,
            "points": points
        })

    # 未见过的分箱使用中性WOE
    rows.append({
        "feature": feature,
        "bin": "__UNSEEN_FALLBACK__",
        "WOE": 0.0,
        "coefficient": coef,
        "points": 0.0
    })

scorecard = pd.DataFrame(rows)

scorecard.to_csv(
    "outputs/scorecard_points.csv",
    index=False
)

print("===== 评分卡分值明细 =====")
print("基础分值：", round(base_points, 4))
print(scorecard.head(20).round(4).to_string(index=False))


# =====================================
# Part 2：读取OOT测试数据
# =====================================

raw = pd.read_csv(
    "data/processed/model_data.csv",
    low_memory=False
)

oot = raw[
    raw["TransactionDT"] >= 13151880
].copy()

del raw

woe = pd.read_csv("data/processed/woe_data.csv")

woe_oot = woe.set_index("TransactionID").loc[
    oot["TransactionID"]
]

del woe

assert len(oot) == 88581

y = oot["isFraud"].to_numpy()
amount = oot["TransactionAmt"].to_numpy()
ids = oot["TransactionID"].to_numpy()


# =====================================
# Part 3：验证评分卡分值计算
# =====================================

X = woe_oot[features].to_numpy()

manual_score = (
    base_points
    + X @ (-factor * model.coef_[0])
)

model_score = (
    offset
    - factor * model.decision_function(
        woe_oot[features]
    )
)

assert np.allclose(manual_score, model_score)

print("\n评分卡分值一致性检查：通过")


# =====================================
# Part 4：定义Top-K Lift评价函数
# =====================================

results = []

def evaluate_lift(name, prob):

    # 风险从高到低排序
    # 分数相同时按交易ID排序
    order = np.lexsort((ids, -prob))

    for ratio in [0.01, 0.05, 0.10, 0.20]:

        k = int(np.ceil(len(y) * ratio))
        selected = order[:k]

        tp = y[selected].sum()
        fp = k - tp

        recall = tp / y.sum()
        precision = tp / k

        actual_ratio = k / len(y)

        lift = recall / actual_ratio

        amount_coverage = (
            (amount[selected] * y[selected]).sum()
            / (amount * y).sum()
        )

        results.append({
            "model": name,
            "top_pct": ratio * 100,
            "selected_count": k,
            "TP": tp,
            "FP": fp,
            "Precision": precision,
            "Recall": recall,
            "Lift": lift,
            "amount_coverage": amount_coverage
        })


# =====================================
# Part 5：评价三个Logistic模型
# =====================================

for name in ["LR-A", "LR-B", "LR-C"]:

    saved = joblib.load(f"outputs/{name}.joblib")

    prob = saved["model"].predict_proba(
        woe_oot[saved["features"]]
    )[:, 1]

    evaluate_lift(name, prob)


# =====================================
# Part 6：评价三个LightGBM模型
# =====================================

for name in ["LGB-A", "LGB-B", "LGB-C"]:

    saved = joblib.load(f"outputs/{name}.joblib")

    for col, categories in saved["categories"].items():

        oot[col] = pd.Categorical(
            oot[col],
            categories=categories
        )

    prob = saved["model"].predict_proba(
        oot[saved["features"]]
    )[:, 1]

    evaluate_lift(name, prob)


# =====================================
# Part 7：保存结果
# =====================================

lift_table = pd.DataFrame(results)

lift_table.to_csv(
    "outputs/oot_lift_results.csv",
    index=False
)

print("\n===== OOT Lift评价 =====")
print(lift_table.round(4).to_string(index=False))

print("\n===== Top 5% / Top 10% Lift对比 =====")

print(
    lift_table.pivot(
        index="model",
        columns="top_pct",
        values="Lift"
    )[[5.0, 10.0]].round(4)
)

print("\n全部计算完成")
