import pandas as pd
import numpy as np
import joblib

from scipy.optimize import minimize
from scipy.special import expit
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    roc_curve
)

# 1. 读取已有模型及数据
saved = joblib.load(
    "outputs/LR-C-VIF-Constrained.joblib"
)
original = joblib.load("outputs/LR-C.joblib")

features = saved["features"]
target_cols = ["card1", "addr1", "DeviceInfo"]

df = pd.read_csv("data/processed/woe_data.csv")

# 本轮不使用OOT
df = df[df["TransactionDT"] < 13151880]
df = df.set_index("TransactionID")

raw = pd.read_csv(
    "data/processed/model_data.csv",
    usecols=[
        "TransactionID", "TransactionAmt"
    ] + target_cols,
    low_memory=False
).set_index("TransactionID").loc[df.index]

train = df["TransactionDT"] < 10438003
valid = ~train

y_train = df.loc[train, "isFraud"].to_numpy()
y_valid = df.loc[valid, "isFraud"].to_numpy()
amount = raw.loc[valid, "TransactionAmt"].to_numpy()

assert train.sum() == 413378
assert valid.sum() == 88581

results = []
details = []

# 2. 分别尝试三个合并阈值
for ratio in [0.005, 0.01, 0.02]:

    name = f"BIN-{int(ratio * 1000):02d}"

    X = df[features].copy()
    rules = {}

    for col in target_cols:

        x = raw[col].astype("string")
        counts = x.loc[train].value_counts()

        keep = counts[
            counts >= train.sum() * ratio
        ].index

        bins = x.where(
            x.isin(keep), "__OTHER__"
        ).fillna("__MISSING__")

        bins = bins.mask(
            x.isna(), "__MISSING__"
        )

        # 仅使用训练集计算WOE
        stat = pd.DataFrame({
            "bin": bins.loc[train],
            "bad": y_train
        }).groupby("bin").agg(
            total=("bad", "size"),
            bad=("bad", "sum")
        )

        stat["good"] = stat["total"] - stat["bad"]

        k = len(stat)

        good_pct = (
            (stat["good"] + 0.5)
            / (stat["good"].sum() + 0.5*k)
        )

        bad_pct = (
            (stat["bad"] + 0.5)
            / (stat["bad"].sum() + 0.5*k)
        )

        stat["WOE"] = np.log(good_pct / bad_pct)
        stat["IV"] = (
            good_pct - bad_pct
        ) * stat["WOE"]

        mapping = stat["WOE"].to_dict()

        X[col] = bins.map(mapping).fillna(0.0)

        rules[col] = {
            "keep": keep.tolist(),
            "mapping": mapping
        }

        stat["model"] = name
        stat["feature"] = col
        details.append(stat.reset_index())

    # 原方案编码一致性检查
    if ratio == 0.005:
        assert np.allclose(
            X[target_cols],
            df[target_cols]
        ), "原始WOE编码不一致"

    X_train = X.loc[train].to_numpy(dtype=float)
    X_valid = X.loc[valid].to_numpy(dtype=float)

    # 3. 重新检查VIF
    R = X.loc[train].corr().to_numpy()

    if (
        not np.isfinite(R).all()
        or np.linalg.matrix_rank(R) < len(features)
    ):
        max_vif = np.inf
    else:
        max_vif = np.diag(
            np.linalg.inv(R)
        ).max()

    # 4. 带L2正则化的约束Logistic
    n = len(y_train)
    C = original["model"].C

    def objective(theta):

        beta = theta[1:]
        z = theta[0] + X_train @ beta

        loss = np.mean(
            np.logaddexp(0, z) - y_train*z
        ) + np.sum(beta**2)/(2*C*n)

        error = expit(z) - y_train

        grad = np.r_[
            error.mean(),
            X_train.T @ error / n + beta/(C*n)
        ]

        return loss, grad

    opt = minimize(
        objective,
        np.r_[saved["intercept"],
              saved["coefficients"]],
        method="L-BFGS-B",
        jac=True,
        bounds=[(None, None)] + [
            (None, 0)
        ] * len(features),
        options={
            "maxiter": 500,
            "ftol": 1e-12,
            "gtol": 1e-7
        }
    )

    if not opt.success:
        raise RuntimeError(str(opt.message))

    # 5. 验证集评估
    prob = expit(
        opt.x[0] + X_valid @ opt.x[1:]
    )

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
        "max_VIF": max_vif,
        "positive_coef": np.sum(opt.x[1:] > 1e-10),
        "effective_features": np.sum(
            abs(opt.x[1:]) > 1e-8
        ),
        "AUC": roc_auc_score(y_valid, prob),
        "AP": average_precision_score(y_valid, prob),
        "KS": np.max(tpr-fpr),
        "Precision": tp / max(tp+fp, 1),
        "Recall": tp / y_valid.sum(),
        "FPR": fp / (1-y_valid).sum(),
        "amount_coverage":
            np.sum(amount * pred * y_valid)
            / np.sum(amount * y_valid),
        "TP": tp,
        "FP": fp
    })

    joblib.dump({
        "features": features,
        "intercept": opt.x[0],
        "coefficients": opt.x[1:],
        "threshold": threshold,
        "factor": saved["factor"],
        "offset": saved["offset"],
        "updated_woe_rules": rules
    }, f"outputs/{name}.joblib")

    print(f"{name} 训练完成")

# 6. 保存实验结果
result = pd.DataFrame(results)

result.to_csv(
    "outputs/binning_experiment_results.csv",
    index=False
)

pd.concat(details).to_csv(
    "outputs/binning_experiment_details.csv",
    index=False
)

print("\n===== 分箱粒度实验结果 =====")
print(result.round(4).to_string(index=False))