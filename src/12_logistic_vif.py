import pandas as pd
import numpy as np
import joblib

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    roc_curve
)

# 1. 读取数据
df = pd.read_csv("data/processed/woe_data.csv")

train = df[df["TransactionDT"] < 10438003]

valid = df[
    (df["TransactionDT"] >= 10438003) &
    (df["TransactionDT"] < 13151880)
]

y_train = train["isFraud"]
y_valid = valid["isFraud"].to_numpy()

raw = pd.read_csv(
    "data/processed/model_data.csv",
    usecols=["TransactionID", "TransactionAmt"]
)

amount = valid[["TransactionID"]].merge(
    raw,
    on="TransactionID",
    validate="one_to_one"
)["TransactionAmt"].to_numpy()

assert len(amount) == len(valid)

# 2. 读取两种VIF筛选结果
features_a = pd.read_csv(
    "outputs/vif_selected_features.csv"
)["feature"].tolist()

features_b = pd.read_csv(
    "outputs/vif_selected_features_b.csv"
)["feature"].tolist()

groups = {
    "LR-C-VIF-A": features_a,
    "LR-C-VIF-B": features_b
}

original = joblib.load("outputs/LR-C.joblib")

results = []
coef_results = []

# 3. 统一训练模型
for name, features in groups.items():

    model = LogisticRegression(
        **original["model"].get_params()
    )

    model.fit(train[features], y_train)

    prob = model.predict_proba(
        valid[features]
    )[:, 1]

    # 4. 模型性能评价
    fpr, tpr, thresholds = roc_curve(
        y_valid, prob,
        drop_intermediate=False
    )

    eligible = np.where(fpr <= 0.05)[0]
    idx = eligible[np.argmax(tpr[eligible])]
    threshold = thresholds[idx]

    pred = (prob >= threshold).astype(int)

    tp = np.sum(pred * y_valid)
    fp = np.sum(pred * (1-y_valid))

    results.append({
        "model": name,
        "features": len(features),
        "AUC": roc_auc_score(y_valid, prob),
        "AP": average_precision_score(y_valid, prob),
        "KS": np.max(tpr-fpr),
        "threshold": threshold,
        "Precision": tp / max(tp+fp, 1),
        "Recall": tp / y_valid.sum(),
        "FPR": fp / (1-y_valid).sum(),
        "amount_coverage":
            np.sum(amount * pred * y_valid)
            / np.sum(amount * y_valid),
        "TP": tp,
        "FP": fp
    })

    # 5. 检查回归系数方向
    coef_table = pd.DataFrame({
        "model": name,
        "feature": features,
        "coefficient": model.coef_[0]
    })

    coef_results.append(coef_table)

    print(f"\n{name} 系数方向检查：")

    positive = coef_table[
        coef_table["coefficient"] > 0
    ]

    print(positive.to_string(index=False))
    print("正系数数量：", len(positive))

    # 6. 保存模型
    joblib.dump({
        "model": model,
        "features": features,
        "threshold": threshold,
        "factor": original["factor"],
        "offset": original["offset"]
    }, f"outputs/{name}.joblib")

# 7. 汇总模型结果
result = pd.DataFrame(results)

result.to_csv(
    "outputs/logistic_vif_results.csv",
    index=False
)

# 添加原始LR-C系数作为对照
original_coef = pd.DataFrame({
    "model": "LR-C",
    "feature": original["features"],
    "coefficient": original["model"].coef_[0]
})

coef_results.append(original_coef)

pd.concat(coef_results).to_csv(
    "outputs/logistic_vif_coefficients.csv",
    index=False
)

# 8. 与原始模型对比
old = pd.read_csv("outputs/logistic_results.csv")

comparison = pd.concat(
    [old, result],
    ignore_index=True
)

print("\n===== 评分卡模型对比 =====")
print(comparison.round(4).to_string(index=False))

print("\n===== 原始LR-C正系数 =====")
print(
    original_coef[
        original_coef["coefficient"] > 0
    ].to_string(index=False)
)


from scipy.optimize import minimize
from scipy.special import expit

constrained_groups = {
    "LR-C-Constrained": original["features"],
    "LR-C-VIF-Constrained": features_a
}

constrained_results = []

for name, features in constrained_groups.items():

    X_train = train[features].to_numpy(dtype=float)
    X_valid = valid[features].to_numpy(dtype=float)
    y = y_train.to_numpy(dtype=float)

    n = len(y)
    C = original["model"].C

    # Logistic损失函数 + L2正则化
    def objective(theta):

        intercept = theta[0]
        beta = theta[1:]

        z = intercept + X_train @ beta

        loss = np.mean(
            np.logaddexp(0, z) - y * z
        )

        loss += np.sum(beta ** 2) / (2 * C * n)

        error = expit(z) - y

        grad = np.r_[
            error.mean(),
            X_train.T @ error / n
            + beta / (C * n)
        ]

        return loss, grad

    # 截距不限制，特征系数不得大于0
    bounds = [(None, None)] + [
        (None, 0) for _ in features
    ]

    initial = np.zeros(len(features) + 1)
    initial[0] = np.log(y.mean() / (1-y.mean()))

    opt = minimize(
        objective,
        initial,
        method="L-BFGS-B",
        jac=True,
        bounds=bounds,
        options={
            "maxiter": 500,
            "ftol": 1e-12,
            "gtol": 1e-7
        }
    )

    if not opt.success:
        raise RuntimeError(str(opt.message))

    intercept = opt.x[0]
    beta = opt.x[1:]

    assert np.all(beta <= 1e-10)

    prob = expit(intercept + X_valid @ beta)

    fpr, tpr, thresholds = roc_curve(
        y_valid, prob,
        drop_intermediate=False
    )

    eligible = np.where(fpr <= 0.05)[0]
    idx = eligible[np.argmax(tpr[eligible])]
    threshold = thresholds[idx]

    pred = (prob >= threshold).astype(int)

    tp = np.sum(pred * y_valid)
    fp = np.sum(pred * (1-y_valid))

    constrained_results.append({
        "model": name,
        "features": len(features),
        "AUC": roc_auc_score(y_valid, prob),
        "AP": average_precision_score(y_valid, prob),
        "KS": np.max(tpr-fpr),
        "threshold": threshold,
        "Precision": tp / max(tp+fp, 1),
        "Recall": tp / y_valid.sum(),
        "FPR": fp / (1-y_valid).sum(),
        "amount_coverage":
            np.sum(amount * pred * y_valid)
            / np.sum(amount * y_valid),
        "TP": tp,
        "FP": fp
    })

    coef_table = pd.DataFrame({
        "feature": features,
        "coefficient": beta
    })

    coef_table.to_csv(
        f"outputs/{name}_coefficients.csv",
        index=False
    )

    joblib.dump({
        "features": features,
        "intercept": intercept,
        "coefficients": beta,
        "threshold": threshold,
        "factor": original["factor"],
        "offset": original["offset"]
    }, f"outputs/{name}.joblib")

    print(f"\n{name}")
    print(coef_table.round(6).to_string(index=False))
    print("优化收敛：", opt.success)
    print("正系数数量：", np.sum(beta > 1e-10))
    print("近零系数数量：", np.sum(abs(beta) < 1e-8))

new_result = pd.DataFrame(constrained_results)

new_result.to_csv(
    "outputs/logistic_constrained_results.csv",
    index=False
)

final_comparison = pd.concat(
    [comparison, new_result],
    ignore_index=True
)

print("\n===== 全部评分卡模型对比 =====")
print(final_comparison.round(4).to_string(index=False))