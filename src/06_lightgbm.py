import pandas as pd
import numpy as np
import joblib

from lightgbm import LGBMClassifier
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    roc_curve
)

df = pd.read_csv(
    "data/processed/model_data.csv",
    low_memory=False
)

train = df[df["TransactionDT"] < 10438003].copy()

valid = df[
    (df["TransactionDT"] >= 10438003) &
    (df["TransactionDT"] < 13151880)
].copy()

del df

# 1. 类别特征处理
cat_cols = [
    "ProductCD", "card1", "card2",
    "card3", "card5", "card6",
    "addr1", "addr2",
    "P_emaildomain", "R_emaildomain",
    "DeviceType", "DeviceInfo"
]

categories = {}

for col in cat_cols:
    train[col] = train[col].astype("category")
    categories[col] = train[col].cat.categories

    valid[col] = pd.Categorical(
        valid[col],
        categories=categories[col]
    )

# 2. 设置对照组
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
    c for c in train.columns if c not in exclude
]

groups = {
    "LGB-A": base_features,
    "LGB-B": base_features + ["proxy_available"],
    "LGB-C": base_features + ["proxy_available"] + behavior
}

y_train = train["isFraud"]
y_valid = valid["isFraud"].to_numpy()
amount = valid["TransactionAmt"].to_numpy()

results = []
predictions = valid[["TransactionID"]].copy()

# 3. 模型训练
for name, features in groups.items():

    model = LGBMClassifier(
        objective="binary",
        n_estimators=200,
        learning_rate=0.05,
        num_leaves=31,
        min_child_samples=100,
        random_state=42,
        n_jobs=2,
        verbosity=-1
    )

    model.fit(
        train[features],
        y_train
    )

    prob = model.predict_proba(
        valid[features]
    )[:, 1]

    # 4. 模型评价
    auc = roc_auc_score(y_valid, prob)
    ap = average_precision_score(y_valid, prob)

    fpr, tpr, thresholds = roc_curve(
        y_valid, prob,
        drop_intermediate=False
    )

    ks = np.max(tpr - fpr)

    eligible = np.where(fpr <= 0.05)[0]
    idx = eligible[np.argmax(tpr[eligible])]
    threshold = thresholds[idx]

    pred = (prob >= threshold).astype(int)

    tp = np.sum((pred == 1) & (y_valid == 1))
    fp = np.sum((pred == 1) & (y_valid == 0))

    results.append({
        "model": name,
        "features": len(features),
        "AUC": auc,
        "AP": ap,
        "KS": ks,
        "threshold": threshold,
        "Precision": tp / max(tp + fp, 1),
        "Recall": tp / np.sum(y_valid == 1),
        "FPR": fp / np.sum(y_valid == 0),
        "amount_coverage":
            np.sum(amount * pred * y_valid)
            / np.sum(amount * y_valid),
        "TP": tp,
        "FP": fp
    })

    predictions[name + "_prob"] = prob

    joblib.dump({
        "model": model,
        "features": features,
        "categories": categories,
        "threshold": threshold
    }, f"outputs/{name}.joblib")

    print(f"{name} 训练完成")

# 5. 保存结果
result = pd.DataFrame(results)

result.to_csv(
    "outputs/lightgbm_results.csv",
    index=False
)

predictions.to_csv(
    "outputs/lgb_valid_predictions.csv",
    index=False
)

print("\n模型对比结果：")
print(result.round(4).to_string(index=False))