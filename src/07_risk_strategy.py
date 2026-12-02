import pandas as pd
import numpy as np
import json
from sklearn.metrics import roc_curve

# 读取验证集真实标签和金额
raw = pd.read_csv(
    "data/processed/model_data.csv",
    usecols=[
        "TransactionID", "TransactionDT",
        "isFraud", "TransactionAmt"
    ]
)

valid = raw[
    (raw["TransactionDT"] >= 10438003) &
    (raw["TransactionDT"] < 13151880)
]

# 关联之前保存的模型预测结果
pred = pd.read_csv(
    "outputs/lgb_valid_predictions.csv"
)

df = valid.merge(
    pred[["TransactionID", "LGB-C_prob"]],
    on="TransactionID",
    validate="one_to_one"
)

assert len(df) == 88581

y = df["isFraud"]
prob = df["LGB-C_prob"]

# 1. 根据FPR约束选择阈值
fpr, tpr, thresholds = roc_curve(
    y, prob, drop_intermediate=False
)

def select_threshold(max_fpr):
    eligible = np.where(fpr <= max_fpr)[0]
    idx = eligible[np.argmax(tpr[eligible])]
    return float(thresholds[idx])

threshold_high = select_threshold(0.01)
threshold_low = select_threshold(0.05)

# 2. 风险分层
df["strategy"] = np.select(
    [
        prob >= threshold_high,
        prob >= threshold_low
    ],
    ["Reject", "Review"],
    default="Pass"
)

# 3. 计算各风险层的业务指标
df["fraud_amount"] = (
    df["TransactionAmt"] * df["isFraud"]
)

result = df.groupby("strategy").agg(
    transaction_count=("isFraud", "size"),
    fraud_count=("isFraud", "sum"),
    total_amount=("TransactionAmt", "sum"),
    fraud_amount=("fraud_amount", "sum")
)

result["normal_count"] = (
    result["transaction_count"]
    - result["fraud_count"]
)

result["fraud_rate"] = (
    result["fraud_count"]
    / result["transaction_count"]
)

result["fraud_coverage"] = (
    result["fraud_count"] / y.sum()
)

result["normal_affected_rate"] = (
    result["normal_count"] / (1-y).sum()
)

result["amount_coverage"] = (
    result["fraud_amount"]
    / df["fraud_amount"].sum()
)

result = result.reindex(
    ["Pass", "Review", "Reject"]
)

# 4. 保存策略阈值
with open(
    "outputs/strategy_thresholds.json",
    "w"
) as f:
    json.dump({
        "threshold_high": threshold_high,
        "threshold_low": threshold_low
    }, f, indent=4)

result.to_csv(
    "outputs/risk_strategy_valid.csv"
)

print("高风险阈值：", threshold_high)
print("中风险阈值：", threshold_low)
print("\n三段式策略评估：")
print(result.round(4).to_string())