import pandas as pd
import numpy as np
import joblib

df = pd.read_csv(
    "data/processed/model_data.csv",
    low_memory=False
)

saved = joblib.load("outputs/LGB-C.joblib")
rules = joblib.load("outputs/woe_rules.joblib")

features = saved["features"]

# 1. 保持原有时间划分
periods = {
    "Train": df["TransactionDT"] < 10438003,

    "Valid": (
        (df["TransactionDT"] >= 10438003) &
        (df["TransactionDT"] < 13151880)
    ),

    "OOT": df["TransactionDT"] >= 13151880
}

assert [m.sum() for m in periods.values()] == [
    413378, 88581, 88581
]

train = periods["Train"]

# 2. 定义稳定性计算函数
def stability(p, q):
    return (q - p) * np.log(q / p)

results = []
details = []
category_results = []

# 3. 逐个特征分析
for col in features:

    x = df[col]
    rule = rules[col]

    if rule["type"] == "category":

        x = x.astype("string")

        seen = x.loc[train].dropna().unique()
        keep = rule["keep"]

        missing = x.isna()
        unseen = x.notna() & ~x.isin(seen)

        # 已见但被合并的低频类别
        rare = (
            x.notna() &
            x.isin(seen) &
            ~x.isin(keep)
        )

        # 原始WOE模型的实际分箱
        woe_bins = x.where(
            x.isin(keep), "__OTHER__"
        ).mask(missing, "__MISSING__")

        fallback = ~woe_bins.isin(
            rule["mapping"].keys()
        )

        # CSI额外区分未见类别
        bins = woe_bins.mask(
            unseen, "__UNSEEN__"
        )

        for name, mask in periods.items():

            category_results.append({
                "feature": col,
                "period": name,
                "missing_pct":
                    missing[mask].mean()*100,
                "rare_pct":
                    rare[mask].mean()*100,
                "unseen_pct":
                    unseen[mask].mean()*100,
                "woe_fallback_pct":
                    fallback[mask].mean()*100
            })

    else:

        # 沿用训练集分箱边界
        bins = pd.cut(
            x, bins=rule["edges"]
        ).astype("string")

        bins = bins.fillna("__MISSING__")

    # 4. 统计各时期分箱占比
    counts = pd.DataFrame({
        name: bins[mask].value_counts()
        for name, mask in periods.items()
    }).fillna(0)

    k = len(counts)

    # 0.5平滑，避免零频数
    pct = (counts + 0.5) / (
        counts.sum() + 0.5*k
    )

    # 5. 计算三组CSI
    csi_tv = stability(
        pct["Train"], pct["Valid"]
    )

    csi_to = stability(
        pct["Train"], pct["OOT"]
    )

    csi_vo = stability(
        pct["Valid"], pct["OOT"]
    )

    results.append({
        "feature": col,
        "CSI_Train_Valid": csi_tv.sum(),
        "CSI_Train_OOT": csi_to.sum(),
        "CSI_Valid_OOT": csi_vo.sum()
    })

    pct["CSI_Train_OOT"] = csi_to
    pct["CSI_Valid_OOT"] = csi_vo
    pct["feature"] = col

    details.append(pct.reset_index())

# 6. 汇总结果
result = pd.DataFrame(results)

result = result.sort_values(
    "CSI_Valid_OOT",
    ascending=False
)

result.to_csv(
    "outputs/csi_ranking.csv",
    index=False
)

pd.concat(details).to_csv(
    "outputs/csi_bin_details.csv",
    index=False
)

category_table = pd.DataFrame(
    category_results
)

category_table.to_csv(
    "outputs/category_stability.csv",
    index=False
)

print("\n===== CSI特征稳定性排名 =====")
print(result.round(6).to_string(index=False))

print("\n===== OOT类别稳定性 =====")
print(
    category_table[
        category_table["period"] == "OOT"
    ].round(4).to_string(index=False)
)