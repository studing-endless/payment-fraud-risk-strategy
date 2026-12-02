import pandas as pd
import numpy as np
import joblib

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    roc_curve
)

# 1. 读取WOE编码后的数据
df = pd.read_csv("data/processed/woe_data.csv")

train = df[df["TransactionDT"] < 10438003]

valid = df[
    (df["TransactionDT"] >= 10438003) &
    (df["TransactionDT"] < 13151880)
]

y_train = train["isFraud"]
y_valid = valid["isFraud"].to_numpy()

# 获取验证集原始交易金额
raw = pd.read_csv(
    "data/processed/model_data.csv",
    usecols=["TransactionID", "TransactionAmt"]
)

amount = valid[["TransactionID"]].merge(
    raw, on="TransactionID",
    how="left", validate="one_to_one"
)["TransactionAmt"].to_numpy()

assert np.isfinite(amount).all()
assert (amount >= 0).all()

# 2. 设置三个对照模型
behavior = [
    "txn_count_1h",
    "txn_count_24h",
    "txn_amount_24h",
    "avg_amount_24h",
    "amount_ratio_24h"
]

exclude = [
    "TransactionID", "TransactionDT",
    "isFraud", "card4", "proxy_available"
] + behavior

base_features = [
    c for c in df.columns if c not in exclude
]

groups = {
    "LR-A": base_features,
    "LR-B": base_features + ["proxy_available"],
    "LR-C": base_features + ["proxy_available"] + behavior
}

results = []
predictions = valid[["TransactionID"]].copy()

# 3. 评分卡转换参数
factor = 20 / np.log(2)
offset = 600 - factor * np.log(50)

# 4. 训练与评估
for name, features in groups.items():

    model = LogisticRegression(
        C=1.0,
        solver="lbfgs",
        max_iter=500
    )

    model.fit(train[features], y_train)

    prob = model.predict_proba(
        valid[features]
    )[:, 1]

    auc = roc_auc_score(y_valid, prob)
    ap = average_precision_score(y_valid, prob)

    fpr, tpr, thresholds = roc_curve(
        y_valid, prob,
        drop_intermediate=False
    )

    ks = np.max(tpr - fpr)

    # 验证集上寻找FPR不超过5%的工作点
    eligible = np.where(fpr <= 0.05)[0]
    idx = eligible[np.argmax(tpr[eligible])]
    threshold = thresholds[idx]

    pred = (prob >= threshold).astype(int)

    tp = np.sum((pred == 1) & (y_valid == 1))
    fp = np.sum((pred == 1) & (y_valid == 0))

    precision = tp / max(tp + fp, 1)
    recall = tp / np.sum(y_valid == 1)
    actual_fpr = fp / np.sum(y_valid == 0)

    amount_coverage = (
        np.sum(amount * pred * y_valid)
        / np.sum(amount * y_valid)
    )

    # 5. 将Logistic输出转换为评分
    log_odds = model.decision_function(
        valid[features]
    )

    score = offset - factor * log_odds

    predictions[name + "_prob"] = prob
    predictions[name + "_score"] = score

    results.append({
        "model": name,
        "features": len(features),
        "AUC": auc,
        "AP": ap,
        "KS": ks,
        "threshold": threshold,
        "Precision": precision,
        "Recall": recall,
        "FPR": actual_fpr,
        "amount_coverage": amount_coverage,
        "TP": tp,
        "FP": fp
    })

    # 保存模型和评分参数
    joblib.dump({
        "model": model,
        "features": features,
        "factor": factor,
        "offset": offset,
        "threshold": threshold
    }, f"outputs/{name}.joblib")

    print(f"{name} 训练完成")

# 6. 汇总实验结果
result = pd.DataFrame(results)

result.to_csv(
    "outputs/logistic_results.csv",
    index=False
)

predictions.to_csv(
    "outputs/lr_valid_predictions.csv",
    index=False
)

print("\n模型对比结果：")
print(result.round(4).to_string(index=False))