"""供导入和导出脚本共用的本地 MySQL 连接。"""

import os
from getpass import getpass

import pymysql


def connect():
    password = os.environ.get("RISK_DB_PASSWORD")
    if password is None:
        password = getpass("MySQL 密码：")
    return pymysql.connect(
        host=os.getenv("RISK_DB_HOST", "127.0.0.1"),
        port=int(os.getenv("RISK_DB_PORT", "3306")),
        user=os.getenv("RISK_DB_USER", "root"),
        password=password,
        database=os.getenv("RISK_DB_NAME", "payment_fraud"),
        charset="utf8mb4",
        connect_timeout=10,
    )
