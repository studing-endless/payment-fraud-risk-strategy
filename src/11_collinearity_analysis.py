import pandas as pd

df = pd.read_csv("data/processed/woe_data.csv")

# 仅使用训练集
train = df[df["TransactionDT"] < 10438003]

# 获取LR-C使用的21个特征
X = train.drop(columns=[
    "TransactionID",
    "TransactionDT",
    "isFraud",
    "card4"
])

# 计算Pearson相关性矩阵
corr = X.corr(method="pearson")

print(corr.round(3))

corr.to_csv("outputs/correlation_matrix.csv")

#提取高度相关的特征对
pairs = []

for i in range(len(corr.columns)):
    for j in range(i + 1, len(corr.columns)):

        r = corr.iloc[i, j]

        if abs(r) >= 0.8:
            pairs.append({
                "feature1": corr.columns[i],
                "feature2": corr.columns[j],
                "correlation": r
            })

high_corr = pd.DataFrame(
    pairs,
    columns=["feature1", "feature2", "correlation"]
)

print("\n高度相关的特征对：")
print(high_corr)

high_corr.to_csv(
    "outputs/high_correlation_pairs.csv",
    index=False
)

# 多重共线性
import numpy as np

vif_results = []

R = corr.to_numpy()

# 检查是否存在常量列或无效相关系数
assert np.isfinite(R).all()

for i, col in enumerate(corr.columns):

    # 当前变量以外的其他变量
    mask = np.arange(len(R)) != i

    R_other = R[mask][:, mask]
    r = R[mask, i]

    # 利用相关性矩阵求辅助回归系数
    beta = np.linalg.lstsq(
        R_other, r, rcond=None
    )[0]

    r2 = np.clip(r @ beta, 0, 1)

    vif = (
        np.inf if 1-r2 <= 1e-10
        else 1 / (1-r2)
    )

    vif_results.append({
        "feature": col,
        "R2": r2,
        "VIF": vif
    })

vif_table = pd.DataFrame(vif_results)

vif_table = vif_table.sort_values(
    "VIF", ascending=False
)

print("\nVIF共线性诊断：")
print(vif_table.round(4).to_string(index=False))

vif_table.to_csv(
    "outputs/vif_ranking.csv",
    index=False
)


# 迭代VIF筛选
def calculate_vif(corr_matrix):

    R = corr_matrix.to_numpy()
    results = []

    for i, col in enumerate(corr_matrix.columns):

        mask = np.arange(len(R)) != i

        R_other = R[mask][:, mask]
        r = R[mask, i]

        beta = np.linalg.lstsq(
            R_other, r, rcond=None
        )[0]

        r2 = np.clip(r @ beta, 0, 1)

        vif = (
            np.inf if 1-r2 <= 1e-10
            else 1 / (1-r2)
        )

        results.append({
            "feature": col,
            "VIF": vif
        })

    return pd.DataFrame(results).sort_values(
        "VIF", ascending=False
    )


# 初始特征
remaining = X.columns.tolist()

removed = []
step = 1

while True:

    current_corr = corr.loc[remaining, remaining]

    current_vif = calculate_vif(current_corr)

    max_vif = current_vif.iloc[0]["VIF"]
    worst_feature = current_vif.iloc[0]["feature"]

    if max_vif <= 5:
        break

    print(
        f"第{step}轮：删除 {worst_feature}，"
        f"VIF = {max_vif:.4f}"
    )

    removed.append({
        "step": step,
        "feature": worst_feature,
        "VIF": max_vif
    })

    remaining.remove(worst_feature)

    step += 1

# 输出最终结果
print("\n最终保留特征：")
print(current_vif.round(4).to_string(index=False))

print("\n原始特征数量：", X.shape[1])
print("删除特征数量：", len(removed))
print("保留特征数量：", len(remaining))

# 保存筛选记录
pd.DataFrame(removed).to_csv(
    "outputs/vif_removed_features.csv",
    index=False
)

current_vif.to_csv(
    "outputs/vif_selected_features.csv",
    index=False
)

 #构建保留 ProductCD 的筛选方案
 # 方案B：优先保留ProductCD

remaining_b = X.columns.tolist()
removed_b = []

while True:

    current_corr = corr.loc[remaining_b, remaining_b]
    current_vif = calculate_vif(current_corr)

    if current_vif["VIF"].max() <= 5:
        break

    candidates = current_vif[
        current_vif["feature"] != "ProductCD"
    ]

    worst = candidates.iloc[0]
    feature = worst["feature"]

    removed_b.append({
        "feature": feature,
        "VIF": worst["VIF"]
    })

    remaining_b.remove(feature)

    print(
        f"删除 {feature}，"
        f"VIF = {worst['VIF']:.4f}"
    )

print("\n方案B最终保留特征：")
print(current_vif.round(4).to_string(index=False))

pd.DataFrame(removed_b).to_csv(
    "outputs/vif_removed_features_b.csv",
    index=False
)

current_vif.to_csv(
    "outputs/vif_selected_features_b.csv",
    index=False
)