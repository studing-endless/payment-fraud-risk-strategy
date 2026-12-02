import pandas as pd
import numpy as np
import joblib

# 1. 读取数据
df = pd.read_csv(
    "data/processed/model_data.csv",
    low_memory=False
)

train = df[df["TransactionDT"] < 10438003]

# 2. 确定类别特征
cat_cols = [
    "ProductCD",
    "card1", "card2", "card3",
    "card4", "card5", "card6",
    "addr1", "addr2",
    "P_emaildomain", "R_emaildomain",
    "DeviceType", "DeviceInfo",
    "proxy_available"
]

# 沿用前面的业务分箱
fixed_bins = {
    "txn_count_1h": [-np.inf, 0, 1, 3, 9, np.inf],
    "txn_count_24h": [-np.inf, 0, 1, 3, 9, np.inf],
    "txn_amount_24h": [
        -np.inf, 0, 100, 500, 1000, np.inf
    ],
    "amount_ratio_24h": [
        -np.inf, 0.5, 1, 2, 5, np.inf
    ]
}

features = [
    c for c in df.columns
    if c not in [
        "TransactionID", "TransactionDT", "isFraud"
    ]
]

iv_results = []
bin_details = []
rules = {}

encoded = df[
    ["TransactionID", "TransactionDT", "isFraud"]
].copy()

# 3. 逐个特征计算
for col in features:

    if col in cat_cols:
        x = train[col].astype("string")
        counts = x.value_counts()

        # 合并占比低于0.5%的类别
        keep = counts[
            counts >= len(train) * 0.005
        ].index.tolist()

        x_all = df[col].astype("string")
        bins = x_all.where(
            x_all.isin(keep), "__OTHER__"
        )
        bins = bins.mask(
            x_all.isna(), "__MISSING__"
        )

        rule = {"type": "category", "keep": keep}

    else:
        if col in fixed_bins:
            edges = fixed_bins[col]
        else:
            values = train[col].dropna()
            cuts = values.quantile(
                np.arange(0.1, 1, 0.1)
            ).dropna().unique()

            edges = sorted(set(
                [-np.inf, *cuts, np.inf]
            ))

        bins = pd.cut(
            df[col], bins=edges
        ).astype("string").fillna("__MISSING__")

        rule = {"type": "numeric", "edges": edges}

    # 4. 仅使用训练集标签计算WOE
    temp = pd.DataFrame({
        "bin": bins.loc[train.index],
        "bad": train["isFraud"]
    })

    stat = temp.groupby("bin").agg(
        total=("bad", "size"),
        bad=("bad", "sum")
    )

    stat["good"] = stat["total"] - stat["bad"]
    stat["fraud_rate"] = stat["bad"] / stat["total"]

    # 平滑处理，防止出现除零和ln(0)
    k = len(stat)

    stat["good_pct"] = (
        (stat["good"] + 0.5)
        / (stat["good"].sum() + 0.5 * k)
    )

    stat["bad_pct"] = (
        (stat["bad"] + 0.5)
        / (stat["bad"].sum() + 0.5 * k)
    )

    stat["woe"] = np.log(
        stat["good_pct"] / stat["bad_pct"]
    )

    stat["iv"] = (
        stat["good_pct"] - stat["bad_pct"]
    ) * stat["woe"]

    iv = stat["iv"].sum()

    iv_results.append({
        "feature": col,
        "IV": iv
    })

    stat["feature"] = col
    bin_details.append(stat.reset_index())

    # 保存训练集得到的映射
    mapping = stat["woe"].to_dict()
    rule["mapping"] = mapping
    rules[col] = rule

    # 未见过的分箱暂采用中性WOE
    encoded[col] = bins.map(mapping).fillna(0.0)

    print(f"{col:25s} IV = {iv:.4f}")

# 5. 保存结果
iv_table = pd.DataFrame(iv_results)
iv_table = iv_table.sort_values(
    "IV", ascending=False
)

iv_table.to_csv(
    "outputs/iv_ranking.csv", index=False
)

pd.concat(bin_details).to_csv(
    "outputs/woe_bin_details.csv", index=False
)

encoded.to_csv(
    "data/processed/woe_data.csv", index=False
)

joblib.dump(rules, "outputs/woe_rules.joblib")

print("\nIV排名：")
print(iv_table.to_string(index=False))
print("\nWOE和IV计算完成")