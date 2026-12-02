-- 在已选中的项目数据库中执行。先用 src/02_import_mysql.py 导入分析字段。

SELECT DATABASE();
SHOW TABLES;

SHOW FULL COLUMNS FROM transactions;
SHOW FULL COLUMNS FROM identity;





-- 数据质量与多表关联
SELECT COUNT(*) FROM transactions;
SELECT COUNT(*) FROM identity;

-- 建立主键索引
ALTER TABLE transactions
ADD PRIMARY KEY (TransactionID);

ALTER TABLE identity
ADD PRIMARY KEY (TransactionID);

-- 检查身份信息覆盖情况：平台有多少笔交易能够关联到身份信息？
SELECT
	COUNT(*) AS total_transactions,
    COUNT(i.TransactionID) AS matched_transactions,
    COUNT(*) - COUNT(i.TransactionID) AS unmatched_transactions,
    ROUND(COUNT(i.TransactionID) / COUNT(*) * 100, 2) AS identity_coverage_pct
FROM transactions t
LEFT JOIN identity i
	ON t.TransactionID = i.TransactionID;

-- 初步风险分析:身份信息记录是否与欺诈风险有关？
-- 将交易分成两组，分别统计
SELECT
	CASE
		WHEN i.TransactionID IS NULL THEN '无身份记录'
        ELSE '有身份记录'
	END AS identity_status,
    COUNT(*) AS transaction_count,
    SUM(t.isFraud) AS fraud_count,
    ROUND(AVG(t.isFraud)*100, 2) AS fraud_rate_oct,
    ROUND(SUM(t.TransactionAMT), 2) AS total_amount,
    ROUND(SUM(t.TransactionAmt * t.isFraud), 2) AS fraud_amount
FROM transactions t
LEFT JOIN identity i
	ON t.TransactionID = i.TransactionID
GROUP BY identity_status;

-- OOT 跨时间划分
-- 首先找出70%(413378)和85%位置对应的交易时间。 训练集与验证集的时间分界点
SELECT TransactionDT
FROM transactions
ORDER BY TransactionDT, TransactionID
LIMIT 1 OFFSET 413378;

-- 验证集与OOT集的时间分界点
SELECT TransactionDT
FROM transactions
ORDER BY TransactionDT, TransactionID
LIMIT 1 OFFSET 501959;

-- 验证时间划分结果
SELECT
	CASE
		WHEN TransactionDT < 10438003 THEN 'Train'
        WHEN TransactionDT < 13151880 THEN 'Valid'
        ELSE "OOT"
	END AS dataset,
    COUNT(*) AS transaction_count,
    MIN(TransactionDT) AS start_time,
    MAX(TransactionDT) AS end_time
FROM transactions
GROUP BY dataset;

-- 建立训练集风险基线
-- 分析不同群体之前，必须先知道整体风险水平，否则无法判断某个群体属于高风险还是低风险。
SELECT
    COUNT(*) AS transaction_count,
    SUM(isFraud) AS fraud_count,
    ROUND(AVG(isFraud) * 100, 4) AS fraud_rate_pct,
    ROUND(SUM(TransactionAmt), 2) AS total_amount,
    ROUND(SUM(TransactionAmt * isFraud), 2) AS fraud_amount,
    ROUND(
        SUM(TransactionAmt * isFraud)
        / SUM(TransactionAmt) * 100, 4
    ) AS fraud_amount_pct
FROM transactions
WHERE TransactionDT < 10438003;

-- 产品类型风险分析
-- 不同产品类型的交易，是否存在明显的欺诈风险差异？ 标量子查询
SELECT
	ProductCD,
    COUNT(*) AS transaction_count,
    SUM(isFraud) AS fraud_count,
    ROUND(AVG(isFraud) * 100, 4) AS fraud_rate_pct,
    ROUND(SUM(TransactionAmt * isFraud), 2) AS fraud_amount,
    ROUND(
		AVG(isFraud) /
        (SELECT AVG(isFraud)
        FROM transactions
        WHERE TransactionDT < 10438003),
        4
	) AS lift
FROM transactions
WHERE TransactionDT < 10438003
GROUP BY ProductCD
ORDER BY lift DESC;


-- 交易金额风险分析 交易金额越大，发生欺诈的概率就越高吗？
SELECT
	CASE
		WHEN TransactionAmt IS NULL THEN '缺失'
        WHEN TransactionAmt < 0 THEN '负金额'
         WHEN TransactionAmt < 50 THEN 'A: 0-50'
        WHEN TransactionAmt < 100 THEN 'B: 50-100'
        WHEN TransactionAmt < 200 THEN 'C: 100-200'
        WHEN TransactionAmt < 500 THEN 'D: 200-500'
        ELSE 'E: 500+'
	END AS amount_group,
    COUNT(*) AS transaction_count,
    SUM(isFraud) AS fraud_count,
    ROUND(AVG(isFraud) * 100, 4) AS fraud_rate_pct,
    ROUND(SUM(TransactionAmt), 2) AS total_amount,
    ROUND(SUM(TransactionAmt * isFraud), 2) AS fraud_amount,
    ROUND(
        AVG(isFraud) /
        (SELECT AVG(isFraud)
         FROM transactions
         WHERE TransactionDT < 10438003),
        4
    ) AS lift
FROM transactions
WHERE TransactionDT < 10438003
GROUP BY amount_group
ORDER BY amount_group;


-- 支付卡类型风险分析 不同支付卡类型是否具有不同的欺诈风险？
SELECT
    card6,
    COUNT(*) AS transaction_count,
    SUM(isFraud) AS fraud_count,
    ROUND(AVG(isFraud) * 100, 4) AS fraud_rate_pct,
    ROUND(SUM(TransactionAmt), 2) AS total_amount,
    ROUND(SUM(TransactionAmt * isFraud), 2) AS fraud_amount,
    ROUND(
        AVG(isFraud) /
        (SELECT AVG(isFraud)
         FROM transactions
         WHERE TransactionDT < 10438003),
        4
    ) AS lift
FROM transactions
WHERE TransactionDT < 10438003
GROUP BY card6
ORDER BY lift DESC;

-- 多维交叉风险分析
-- 一笔交易同时满足 C类产品＋信用卡支付，欺诈风险是否更高？
SELECT
	ProductCD,
    card6,
    COUNT(*) AS transaction_count,
    SUM(isFraud) AS Fraud_count,
    ROUND(AVG(isFraud) * 100, 4) AS fraud_rate_pct,
    ROUND(SUM(TransactionAmt * isFraud), 2) AS fraud_amount,
    ROUND(
        AVG(isFraud) /
        (SELECT AVG(isFraud)
         FROM transactions
         WHERE TransactionDT < 10438003),
        4
    ) AS lift
FROM transactions
WHERE TransactionDT < 10438003
GROUP BY ProductCD, card6
ORDER BY lift DESC;

-- 候选风控规则评估  R001：ProductCD = 'C' AND card6 = 'credit'
WITH rule_data AS (
	SELECT
		isFraud,
        TransactionAmt,
        CASE
			WHEN ProductCD = 'C'
				AND card6 = 'credit'
			THEN 1
            ELSE 0
		END AS hit
	FROM transactions
	WHERE TransactionDT < 10438003
)
-- TP：正确命中的欺诈交易。
-- FP：错误命中的正常交易。
SELECT
	SUM(hit) AS hit_count,
    SUM(hit * isFraud) AS TP,
    SUM(hit * (1-isFraud)) AS FP,
    ROUND(AVG(hit)*100, 4) AS hit_rate_pct,
    ROUND(SUM(hit*isFraud)/SUM(hit)*100, 4)
		AS precision_pct,
	ROUND(SUM(hit*isFraud)/SUM(isFraud)*100, 4)
		AS recall_pct,
	ROUND(SUM(hit*(1-isFraud))/SUM(1-isFraud)*100,4)
		AS fpr_pct,
	ROUND(
		SUM(hit*isFraud*TransactionAmt)
        /SUM(isFraud*TransactionAmt)*100, 4
	) AS fraud_amount_coverage_pct
FROM rule_data;

-- 挖掘资金风险规则 第二条候选规则 R002：
WITH rule_data AS (
	SELECT
		isFraud,
        TransactionAmt,
        CASE
			WHEN ProductCD = 'W'
				 AND TransactionAmt >= 200
			THEN 1
            ELSE 0
		END AS hit
	FROM transactions
	WHERE TransactionDT < 10438003
)
-- TP：正确命中的欺诈交易。
-- FP：错误命中的正常交易。
SELECT
	SUM(hit) AS hit_count,
    SUM(hit * isFraud) AS TP,
    SUM(hit * (1-isFraud)) AS FP,
    ROUND(AVG(hit)*100, 4) AS hit_rate_pct,
    ROUND(SUM(hit*isFraud)/SUM(hit)*100, 4)
		AS precision_pct,
	ROUND(SUM(hit*isFraud)/SUM(isFraud)*100, 4)
		AS recall_pct,
	ROUND(SUM(hit*(1-isFraud))/SUM(1-isFraud)*100,4)
		AS fpr_pct,
	ROUND(
		SUM(hit*isFraud*TransactionAmt)
        /SUM(isFraud*TransactionAmt)*100, 4
	) AS fraud_amount_coverage_pct
FROM rule_data;

-- 设备信息风险分析
-- 不同设备类型的欺诈风险是否存在明显差异？
SELECT
	CASE
		WHEN i.TransactionID IS NULL THEN '无身份记录'
        WHEN i.DeviceType IS NULL THEN '设备类型缺失'
        ELSE i.DeviceType
	END AS device_type,
    COUNT(*) AS transaction_count,
    SUM(t.isFraud) AS fraud_count,
    ROUND(AVG(t.isFraud)*100, 4) AS fraud_rate_pct,
    ROUND(SUM(t.TransactionAmt*t.isFraud), 2)
        AS fraud_amount,
    ROUND(
        AVG(t.isFraud) /
        (SELECT AVG(isFraud)
         FROM transactions
         WHERE TransactionDT < 10438003),
        4
    ) AS lift
FROM transactions t
LEFT JOIN identity i
    ON t.TransactionID = i.TransactionID
WHERE t.TransactionDT < 10438003
GROUP BY device_type
ORDER BY lift DESC;


-- 邮箱域名风险分析
-- 不同付款方邮箱域名是否具有不同的欺诈风险？
SELECT
    P_emaildomain,
    COUNT(*) AS transaction_count,
    SUM(isFraud) AS fraud_count,
    ROUND(AVG(isFraud)*100, 4) AS fraud_rate_pct,
    ROUND(SUM(TransactionAmt*isFraud), 2) AS fraud_amount,
    ROUND(
        AVG(isFraud) /
        (SELECT AVG(isFraud)
         FROM transactions
         WHERE TransactionDT < 10438003),
        4
    ) AS lift
FROM transactions
WHERE TransactionDT < 10438003
GROUP BY P_emaildomain
ORDER BY lift DESC;

-- 邮箱域名风险分析
-- 先检查各产品下的邮箱覆盖率
SELECT
	ProductCD,
    COUNT(*) AS transaction_count,
    COUNT(P_emaildomain) AS p_email_count,
    ROUND(
		100.0 * COUNT(P_emaildomain) / COUNT(*), 2
	) AS p_coverage_pct,
    COUNT(R_emaildomain) AS r_email_count,
    ROUND(
        100.0 * COUNT(R_emaildomain) / COUNT(*), 2
    ) AS r_coverage_pct,

    SUM(
		CASE
			WHEN P_emaildomain IS NOT NULL
            AND R_emaildomain IS NOT NULL
			THEN 1	ELSE 0
		END
	) AS both_email_count

FROM transactions
WHERE TransactionDT < 10438003
GROUP BY ProductCD;

-- 历史交易行为特征工程
-- 构造代理交易主体标识
-- 比较代理支付主体标识
WITH card_groups AS (
	SELECT
		card1,
        COUNT(*) AS txn_count
        FROM transactions
        WHERE TransactionDT < 10438003
			AND card1 IS NOT NULL
		GROUP BY card1
)

SELECT
	COUNT(*) AS proxy_count,
    SUM(txn_count) AS covered_transactions,
    ROUND(
		SUM(txn_count) * 100.0 / 413378, 4
	) AS coverage_pct,

    SUM(CASE WHEN txn_count = 1
		THEN 1 ELSE 0 END) AS single_proxy_count,
	SUM(CASE WHEN txn_count > 1
        THEN txn_count ELSE 0 END)
        AS repeated_transactions,
	ROUND(100.0 * SUM(CASE WHEN txn_count > 1
		THEN txn_count ELSE 0 END)
        / SUM(txn_count), 4
	) AS repeated_pct,

    ROUND(AVG(txn_count),2) AS avg_transactions,
    MAX(txn_count) AS max_transactions
	FROM card_groups;

-- 执行方案 B：card1～card6
WITH card_groups AS (
	SELECT
		card1, card2, card3,
        card4, card5, card6,
        COUNT(*) AS txn_count
	FROM transactions
    WHERE TransactionDT < 10438003
      AND card1 IS NOT NULL
      AND card2 IS NOT NULL
      AND card3 IS NOT NULL
      AND card4 IS NOT NULL
      AND card5 IS NOT NULL
      AND card6 IS NOT NULL
    GROUP BY card1, card2, card3,
             card4, card5, card6
)

SELECT
	COUNT(*) AS proxy_count,
    SUM(txn_count) AS covered_transactions,
    ROUND(
		SUM(txn_count) * 100.0/413378, 4
	) AS coverage_pct,
    SUM(CASE WHEN txn_count = 1
		THEN 1 ELSE 0 END) AS single_proxy_count,
	SUM(CASE WHEN txn_count > 1
		THEN txn_count ELSE 0 END)
        AS repeated_transactions,
	ROUND(
        100.0 * SUM(CASE WHEN txn_count > 1
            THEN txn_count ELSE 0 END)
        / SUM(txn_count), 4
    ) AS repeated_pct,
    ROUND(AVG(txn_count), 2) AS avg_transactions,
    MAX(txn_count) AS max_transactions
FROM card_groups;

-- 行方案 C：card1～card6＋addr1
WITH card_groups AS (
    SELECT
        card1, card2, card3,
        card4, card5, card6,
        addr1,
        COUNT(*) AS txn_count
    FROM transactions
    WHERE TransactionDT < 10438003
      AND card1 IS NOT NULL
      AND card2 IS NOT NULL
      AND card3 IS NOT NULL
      AND card4 IS NOT NULL
      AND card5 IS NOT NULL
      AND card6 IS NOT NULL
      AND addr1 IS NOT NULL
    GROUP BY card1, card2, card3,
             card4, card5, card6, addr1
)
SELECT
    COUNT(*) AS proxy_count,
    SUM(txn_count) AS covered_transactions,
    ROUND(
        SUM(txn_count)*100.0/413378, 4
    ) AS coverage_pct,
    SUM(CASE WHEN txn_count = 1
        THEN 1 ELSE 0 END) AS single_proxy_count,
    SUM(CASE WHEN txn_count > 1
        THEN txn_count ELSE 0 END)
        AS repeated_transactions,
    ROUND(
        100.0 * SUM(CASE WHEN txn_count > 1
            THEN txn_count ELSE 0 END)
        / SUM(txn_count), 4
    ) AS repeated_pct,
    ROUND(AVG(txn_count), 2) AS avg_transactions,
    MAX(txn_count) AS max_transactions
FROM card_groups;

-- 统一样本对照 UNION ALL：将三个方案的查询结果纵向拼接，再统一计算评价指标。
-- 以方案 C 的358,264笔有效交易为共同样本，重新比较 A、B、C。
WITH base AS (
    SELECT
        card1, card2, card3,
        card4, card5, card6, addr1
    FROM transactions
    WHERE TransactionDT < 10438003
      AND card1 IS NOT NULL
      AND card2 IS NOT NULL
      AND card3 IS NOT NULL
      AND card4 IS NOT NULL
      AND card5 IS NOT NULL
      AND card6 IS NOT NULL
      AND addr1 IS NOT NULL
),

card_groups AS (
    SELECT 'A' AS scheme, COUNT(*) AS txn_count
    FROM base
    GROUP BY card1

    UNION ALL

    SELECT 'B', COUNT(*)
    FROM base
    GROUP BY card1, card2, card3,
             card4, card5, card6

    UNION ALL

    SELECT 'C', COUNT(*)
    FROM base
    GROUP BY card1, card2, card3,
             card4, card5, card6, addr1
)

SELECT
    scheme,
    COUNT(*) AS proxy_count,
    SUM(txn_count) AS transaction_count,
    ROUND(AVG(txn_count), 2) AS avg_transactions,
    MAX(txn_count) AS max_transactions
FROM card_groups
GROUP BY scheme
ORDER BY scheme;



-- 构造历史交易频次特征
SELECT
    TransactionID,
    TransactionDT,
    card1, card2, card3,
    card4, card5, card6,
    addr1,

	COUNT(*) OVER (
		PARTITION BY card1, card2, card3,
					card4, card5, card6, addr1
		ORDER BY TransactionDT
        RANGE BETWEEN 3600 PRECEDING
					AND 1 PRECEDING
	) AS txn_count_1h,

    COUNT(*) OVER (
		PARTITION BY card1, card2, card3,
					card4, card5, card6, addr1
		ORDER BY TransactionDT
        RANGE BETWEEN 86400 PRECEDING
					AND 1 PRECEDING
	) AS txn_count_24h

FROM transactions
WHERE TransactionDT < 10438003
  AND card1 IS NOT NULL
  AND card2 IS NOT NULL
  AND card3 IS NOT NULL
  AND card4 IS NOT NULL
  AND card5 IS NOT NULL
  AND card6 IS NOT NULL
  AND addr1 IS NOT NULL
ORDER BY TransactionDT, TransactionID
LIMIT 20;



-- 验证历史频次特征
WITH velocity AS (
    SELECT
        TransactionID,
        TransactionDT,
        card1, card2, card3,
        card4, card5, card6, addr1,

        COUNT(*) OVER (
            PARTITION BY card1, card2, card3,
                         card4, card5, card6, addr1
            ORDER BY TransactionDT
            RANGE BETWEEN 3600 PRECEDING
                      AND 1 PRECEDING
        ) AS txn_count_1h,

        COUNT(*) OVER (
            PARTITION BY card1, card2, card3,
                         card4, card5, card6, addr1
            ORDER BY TransactionDT
            RANGE BETWEEN 86400 PRECEDING
                      AND 1 PRECEDING
        ) AS txn_count_24h

    FROM transactions
    WHERE TransactionDT < 10438003
      AND card1 IS NOT NULL
      AND card2 IS NOT NULL
      AND card3 IS NOT NULL
      AND card4 IS NOT NULL
      AND card5 IS NOT NULL
      AND card6 IS NOT NULL
      AND addr1 IS NOT NULL
)

SELECT *
FROM velocity
WHERE txn_count_1h > 0
ORDER BY TransactionDT, TransactionID
LIMIT 20;

-- 核验窗口边界。按时间确定一笔完整代理交易，仅在本地查询逐笔记录。
WITH sample AS (
    SELECT TransactionDT, card1, card2, card3, card4, card5, card6, addr1
    FROM transactions
    WHERE card1 IS NOT NULL AND card2 IS NOT NULL AND card3 IS NOT NULL
      AND card4 IS NOT NULL AND card5 IS NOT NULL AND card6 IS NOT NULL AND addr1 IS NOT NULL
    ORDER BY TransactionDT, TransactionID
    LIMIT 1 OFFSET 1000
)
SELECT t.TransactionID, t.TransactionDT, t.TransactionAmt, t.isFraud
FROM transactions t
JOIN sample s USING (card1, card2, card3, card4, card5, card6, addr1)
WHERE t.TransactionDT BETWEEN s.TransactionDT - 3600 AND s.TransactionDT - 1
ORDER BY t.TransactionDT, t.TransactionID;

-- 构建历史行为特征表
CREATE TABLE behavior_features_c AS
WITH history AS (
	SELECT
		TransactionID,
        TransactionAmt,

        COUNT(*) OVER w1h AS txn_count_1h,
        COUNT(*) OVER w24h AS txn_count_24h,
        -- 当x为NULL时返回0
        -- 如果过去24小时没有任何交易，SUM() 会返回 NULL，但此时历史累计交易金额应该记为0。
        COALESCE(
			SUM(TransactionAmt) OVER w24h, 0
		) AS txn_amount_24h,

        AVG(TransactionAmt) OVER w24h
			AS avg_amount_24h
	FROM transactions
	WHERE card1 IS NOT NULL
		  AND card2 IS NOT NULL
		  AND card3 IS NOT NULL
		  AND card4 IS NOT NULL
		  AND card5 IS NOT NULL
		  AND card6 IS NOT NULL
		  AND addr1 IS NOT NULL
	WINDOW
		w1h AS (
			PARTITION BY card1, card2, card3,
						 card4, card5, card6, addr1
			ORDER BY TransactionDT
            RANGE BETWEEN 3600 PRECEDING
					AND 1 PRECEDING
		),

        w24h AS (
			PARTITION BY card1, card2, card3,
						card4, card5, card6, addr1
			ORDER BY TransactionDT
            RANGE BETWEEN 86400 PRECEDING
						AND 1 PRECEDING
		)
)

SELECT
	t.TransactionID,
    CASE
		WHEN h.TransactionID IS NULL THEN 0
        ELSE 1
	END AS proxy_available,
	h.txn_count_1h,
    h.txn_count_24h,
    h.txn_amount_24h,
    h.avg_amount_24h,
    -- 表示当前交易金额是过去24小时平均交易金额的多少倍。 NULLIF 是为了避免分母为0时发生除零问题。
    h.TransactionAmt / NULLIF(h.avg_amount_24h, 0)
        AS amount_ratio_24h
FROM transactions t
LEFT JOIN history h
    ON t.TransactionID = h.TransactionID;


SELECT
	COUNT(*) AS total_count,
    COUNT(DISTINCT TransactionID) AS unique_count,
    SUM(proxy_available) AS available_count,
    SUM(1 - proxy_available) AS unavailable_count
FROM behavior_features_c;


-- 历史行为特征质量检查
-- 检查历史交易频次是否合理 1小时交易次数不可能超过24小时交易次数。
SELECT
	SUM(CASE
		WHEN txn_count_1h > txn_count_24h
        THEN 1 ELSE 0
	END) AS count_error,

    -- 检查交易次数是否为负数 交易次数不可能是负数。
    SUM(CASE
		WHEN txn_count_1h < 0 OR txn_count_24h < 0
        THEN 1 ELSE 0
	END) AS negative_count_error,
    -- ：<=>，即 NULL 安全等于运算符，可以避免普通等号在遇到 NULL 时无法直接判断的问题。


    -- 检查没有历史交易时的金额特征
    -- 没有历史交易，累计金额自然为0，但历史平均金额和金额比值没有定义。
    SUM(CASE
        WHEN txn_count_24h = 0
         AND (
             NOT (txn_amount_24h <=> 0)
             OR avg_amount_24h IS NOT NULL
             OR amount_ratio_24h IS NOT NULL
         )
        THEN 1 ELSE 0
    END) AS no_history_error,

    -- 检查代理主体不可用的交易
    -- 对于无法构造代理主体的交易，我们规定五个历史行为特征全部保留为NULL。
	SUM(CASE
		WHEN proxy_available = 0
			 AND (
             txn_count_1h IS NOT NULL
             OR txn_count_24h IS NOT NULL
             OR txn_amount_24h IS NOT NULL
             OR avg_amount_24h IS NOT NULL
             OR amount_ratio_24h IS NOT NULL
         )
        THEN 1 ELSE 0
    END) AS missing_proxy_error,


    -- 检查代理主体可用的交易
    -- 既然能够构造代理主体，那么历史交易次数就应该能够计算出来，即使没有历史交易，也应该返回0，而不是NULL。
    SUM(CASE
        WHEN proxy_available = 1
         AND (
             txn_count_1h IS NULL
             OR txn_count_24h IS NULL
         )
        THEN 1 ELSE 0
    END) AS available_proxy_error

FROM behavior_features_c;

-- 历史行为特征的风险分析
-- 首先分析短期交易频次:同一代理主体在短时间内发生的交易越频繁，欺诈风险可能越高。
-- 本次分析仍然使用全部413,378笔训练集交易，不改变样本口径。
SELECT
	CASE
		WHEN b.txn_count_1h IS NULL THEN 'A:缺失'
        WHEN b.txn_count_1h = 0 THEN 'B:0'
        WHEN b.txn_count_1h = 1 THEN 'C:1'
        WHEN b.txn_count_1h <= 3 THEN 'D: 2-3'
        WHEN b.txn_count_1h <= 9 THEN 'E:4-9'
        ELSE 'F:10+'
	END AS frequency_group,
    COUNT(*) AS transaction_count,
    SUM(t.isFraud) AS fraud_count,
    ROUND(AVG(t.isFraud)*100, 4) AS fraud_rate_pct,


    ROUND(
        AVG(t.isFraud) /
        (SELECT AVG(isFraud)
         FROM transactions
         WHERE TransactionDT < 10438003),
        4
    ) AS lift,
    ROUND(SUM(t.TransactionAmt*t.isFraud), 2)
        AS fraud_amount
FROM transactions t
LEFT JOIN behavior_features_c b
	ON t.TransactionID = b.TransactionID
WHERE t.TransactionDT < 10438003
GROUP BY frequency_group
ORDER BY frequency_group;

-- 24小时交易频次分析
-- 业务问题：短期密集交易与较长时间内的交易活跃程度，哪个更具有风险区分价值？


SELECT
    CASE
        WHEN b.txn_count_24h IS NULL THEN 'A: 缺失'
        WHEN b.txn_count_24h = 0 THEN 'B: 0'
        WHEN b.txn_count_24h = 1 THEN 'C: 1'
        WHEN b.txn_count_24h <= 3 THEN 'D: 2-3'
        WHEN b.txn_count_24h <= 9 THEN 'E: 4-9'
        ELSE 'F: 10+'
    END AS frequency_group,

    COUNT(*) AS transaction_count,
    SUM(t.isFraud) AS fraud_count,
    ROUND(AVG(t.isFraud)*100, 4) AS fraud_rate_pct,

    ROUND(
        AVG(t.isFraud) /
        (SELECT AVG(isFraud)
         FROM transactions
         WHERE TransactionDT < 10438003),
        4
    ) AS lift,

    ROUND(SUM(t.TransactionAmt*t.isFraud), 2)
        AS fraud_amount

FROM transactions t
LEFT JOIN behavior_features_c b
    ON t.TransactionID = b.TransactionID
WHERE t.TransactionDT < 10438003
GROUP BY frequency_group
ORDER BY frequency_group;


-- 历史累计交易金额分析
-- 同一代理主体过去24小时的累计交易金额越大，当前交易的欺诈风险是否越高？
SELECT
    CASE
        WHEN b.proxy_available = 0 THEN 'A: 缺失'
        WHEN b.txn_count_24h = 0 THEN 'B: 无历史交易'
        WHEN b.txn_amount_24h < 100 THEN 'C: 0-100'
        WHEN b.txn_amount_24h < 500 THEN 'D: 100-500'
        WHEN b.txn_amount_24h < 1000 THEN 'E: 500-1000'
        ELSE 'F: 1000+'
    END AS amount_group,

    COUNT(*) AS transaction_count,
    SUM(t.isFraud) AS fraud_count,
    ROUND(AVG(t.isFraud)*100, 4) AS fraud_rate_pct,

    ROUND(
        AVG(t.isFraud) /
        (SELECT AVG(isFraud)
         FROM transactions
         WHERE TransactionDT < 10438003),
        4
    ) AS lift,

    ROUND(SUM(t.TransactionAmt*t.isFraud), 2)
        AS fraud_amount

FROM transactions t
LEFT JOIN behavior_features_c b
    ON t.TransactionID = b.TransactionID
WHERE t.TransactionDT < 10438003
GROUP BY amount_group
ORDER BY amount_group;

-- 交易金额偏离程度分析
-- 相比历史累计金额，当前交易金额突然偏离历史消费水平，是否是更有效的欺诈风险信号
SELECT
    CASE
        WHEN b.proxy_available = 0 THEN 'A: 缺失'
        WHEN b.txn_count_24h = 0 THEN 'B: 无历史交易'
        WHEN b.amount_ratio_24h IS NULL THEN 'C: 比值不可计算'
        WHEN b.amount_ratio_24h < 0 THEN 'D: 负比值'
        WHEN b.amount_ratio_24h < 0.5 THEN 'E: 0-0.5'
        WHEN b.amount_ratio_24h < 1 THEN 'F: 0.5-1'
        WHEN b.amount_ratio_24h < 2 THEN 'G: 1-2'
        WHEN b.amount_ratio_24h < 5 THEN 'H: 2-5'
        ELSE 'I: 5+'
    END AS ratio_group,

    COUNT(*) AS transaction_count,
    SUM(t.isFraud) AS fraud_count,
    ROUND(AVG(t.isFraud)*100, 4) AS fraud_rate_pct,

    ROUND(
        AVG(t.isFraud) /
        (SELECT AVG(isFraud)
         FROM transactions
         WHERE TransactionDT < 10438003),
        4
    ) AS lift,

    ROUND(SUM(t.TransactionAmt*t.isFraud), 2)
        AS fraud_amount

FROM transactions t
LEFT JOIN behavior_features_c b
    ON t.TransactionID = b.TransactionID
WHERE t.TransactionDT < 10438003
GROUP BY ratio_group
ORDER BY ratio_group;


-- 风控规则开发
-- 当前操作：评估新增行为规则 R004
WITH rule_data AS (
	SELECT
		t.isFraud,
        t.TransactionAmt,
        CASE
			WHEN b.txn_count_1h >= 4
            THEN 1 ELSE 0
		END AS hit
	FROM transactions t
    LEFT JOIN behavior_features_c b
		ON t.TransactionID = b.TransactionID
	WHERE t.TransactionDT < 10438003
)

SELECT
	SUM(hit) AS hit_count,
    SUM(hit * isFraud) AS TP,
    SUM(hit * (1 - isFraud)) AS FP,
    ROUND (100.000000 * SUM(hit)/COUNT(*), 4)
        AS hit_rate_pct,

    ROUND(100.000000 * SUM(hit*isFraud)/SUM(hit), 4)
        AS precision_pct,

    ROUND(100.000000 * SUM(hit*isFraud)/SUM(isFraud), 4)
        AS recall_pct,

    ROUND(100.000000 * SUM(hit*(1-isFraud))/SUM(1-isFraud), 4)
        AS fpr_pct,

    ROUND(
        100.000000 * SUM(hit*isFraud*TransactionAmt)
        / SUM(isFraud*TransactionAmt), 4
    ) AS fraud_amount_coverage_pct

FROM rule_data;


-- 构建规则命中明细表
CREATE TABLE rule_hits_train AS
SELECT
	t.TransactionID,
    t.isFraud,
    t.TransactionAmt,

    CASE
		WHEN t.ProductCD = 'C'
			AND t.card6 = 'credit'
		THEN 1 ELSE 0
	END AS R001,

    CASE
		WHEN t.ProductCD = 'W'
			AND t.TransactionAmt >= 200
		THEN 1 ELSE 0
	END AS R002,

    CASE
		WHEN i.DeviceType = 'mobile'
        THEN 1 ELSE 0
	END AS R003,
    CASE
		WHEN b.txn_count_1h >= 4
        THEN 1 ELSE 0
	END AS R004

FROM transactions t
LEFT JOIN identity i
	ON  t.TransactionID = i.TransactionID
LEFT JOIN behavior_features_c b
	ON t.TransactionID = b.TransactionID
WHERE t.TransactionDT < 10438003;


-- 检查规则命中明细表
SELECT
	COUNT(*) AS total_count,
    COUNT(DISTINCT TransactionID) AS unique_count,
      SUM(R001) AS R001_hits,
    SUM(R002) AS R002_hits,
    SUM(R003) AS R003_hits,
    SUM(R004) AS R004_hits
FROM rule_hits_train;

-- 计算四条规则的两两重叠情况
SELECT
	isFraud,
    COUNT(*) AS total_count,
    SUM(R001 * R002) AS overlap_12,
    SUM(R001 * R003) AS overlap_13,
    SUM(R001 * R004) AS overlap_14,

    SUM(R002 * R003) AS overlap_23,
    SUM(R002 * R004) AS overlap_24,

    SUM(R003 * R004) AS overlap_34

FROM rule_hits_train
GROUP BY isFraud
ORDER BY isFraud;

-- 规则增量贡献分析
-- 假设平台目前已经使用R001作为基础规则，那么加入R002、R003、R004中的哪一条更有价值？

WITH candidates AS (
	SELECT
		'R002' AS rule_id,
        isFraud, TransactionAmt,
        R001 AS base_hit,
        R002 AS new_hit
	FROM rule_hits_train

    UNION ALL


    SELECT
		'R003',
        isFraud, TransactionAmt,
        R001,R003
	FROM rule_hits_train

    UNION ALL

    SELECT
		'R004',
        isFraud, TransactionAmt,
        R001, R004
	FROM rule_hits_train
),

increment_data AS (
	SELECT *,
		(1 - base_hit) * new_hit AS inc_hit
	FROM candidates
)


SELECT
	rule_id,

    SUM(inc_hit * isFraud) AS incremental_tp,
    SUM(inc_hit * (1 - isFraud)) AS incremental_fp,

    ROUND(
		100.000000 * SUM(inc_hit * isFraud)
        / NULLIF(SUM(inc_hit), 0), 4
	) AS incremental_precision,

   ROUND(
        100.000000 * SUM(inc_hit * isFraud)
        / SUM(isFraud), 4
    ) AS delta_recall,

    ROUND(
        100.000000 * SUM(inc_hit * (1-isFraud))
        / SUM(1-isFraud), 4
    ) AS delta_fpr,

    ROUND(
        100.000000 * SUM(inc_hit * isFraud * TransactionAmt)
        / SUM(isFraud * TransactionAmt), 4
    ) AS delta_amount_coverage

FROM increment_data
GROUP BY rule_id;
