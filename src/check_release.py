"""在暂存区或当前文件中检查 GitHub 发布清单及可识别的敏感内容。"""

import argparse
import io
import json
import re
import subprocess
import zipfile
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "config/release-files.txt"
PUBLIC_BUNDLE = "dashboard/data-public.js"
MAX_FILE_SIZE = 5 * 1024 * 1024
LOCAL_ONLY = (
    "data/*", "models/*", "archive/*", "outputs/delivery/*", "outputs/*predictions.csv",
    "dashboard/data.js", "dashboard/local.html", "dist/*", ".*qa*/*", ".vscode/*",
    "progress.md", "figures/04_product_card.png",
    "sql/ooo.sql", "sql/rule_hits_train.csv", "sql/*local*", "excel/支付反欺诈综合风控分析.xlsx",
    "*.docx", "*.joblib", "*.pkl", "*.key", "*.pem", "*.log", "*.inspect.ndjson",
    "*.partial", "*/.env", ".env*", "*/.env.*", "*mysql.local.cnf", "*.mylogin.cnf",
)
SECRET = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"(?:gh[pousr]_[A-Za-z0-9]{24,}|github_pat_[A-Za-z0-9_]{24,}|sk-[A-Za-z0-9_-]{24,}|AKIA[A-Z0-9]{16})|"
    r"(?:mysql(?:\+[a-z]+)?|postgres(?:ql)?|mongodb(?:\+srv)?)://[^\s:/]+:[^\s@]+@|"
    r"(?:password|api[_-]?key|access[_-]?token)\s*[:=]\s*['\"][^'\"]{4,}['\"]|"
    r"[A-Za-z]:[\\/](?:Users|data_analysis)[\\/]|"
    r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}",
    re.IGNORECASE,
)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def read_file(path, staged):
    return git("show", f":{path}") if staged else (ROOT / path).read_bytes()


def verify_bundle(content):
    text = content.decode("utf-8").strip()
    prefix = "window.RISK_DATA = "
    if not (text.startswith(prefix) and text.endswith(";")):
        raise ValueError("公开数据包格式错误")
    bundle = json.loads(text[len(prefix):-1])
    if bundle.get("public") is not True or {"csi_bin_details", "binning_experiment_details"} & bundle.keys():
        raise ValueError("公开数据包含本地结果")
    for table, orders in {
        "profiles_train": ("dimension", {"产品", "金额", "支付卡", "产品×支付卡", "设备"}, "transaction_count"),
        "feature_risk_drift": ("feature", {"ProductCD","card6","DeviceType","frequency_group","proxy_available"}, "count"),
    }.items():
        group, allowed, count = orders
        if any(row[group] not in allowed or row[count] < 100 for row in bundle[table]):
            raise ValueError(f"公开数据包含未批准的分组：{table}")
    for key in ["woe_bin_details", "scorecard_points", "final_scorecard_points"]:
        if any(row["feature"] not in {"BASE", "txn_count_1h"} for row in bundle[key]):
            raise ValueError(f"公开数据包含未批准的编码分箱：{key}")
    forbidden = {"transactionid", "isfraud", "card1_code", "sequence_id"}
    if any(forbidden.intersection(k.lower() for k in row)
           for rows in bundle.values() if isinstance(rows, list)
           for row in rows if isinstance(row, dict)):
        raise ValueError("公开数据包含逐笔字段")


def check_file(path, content):
    if any(fnmatch(path.lower(), pattern.lower()) for pattern in LOCAL_ONLY):
        raise ValueError(f"发布清单包含仅限本地的文件：{path}")
    if len(content) > MAX_FILE_SIZE:
        raise ValueError(f"文件超出发布大小范围：{path}")
    suffix = Path(path).suffix.lower()
    if suffix == ".xlsx":
        with zipfile.ZipFile(io.BytesIO(content)) as book:
            if any("externalLinks/" in name or "embeddings/" in name for name in book.namelist()):
                raise ValueError(f"工作簿含外部连接或嵌入文件：{path}")
            for name in book.namelist():
                if name.endswith((".xml", ".rels")) and SECRET.search(book.read(name).decode("utf-8")):
                    raise ValueError(f"工作簿含疑似凭据或个人路径：{path} / {name}")
    elif suffix in {".png", ".pdf"}:
        if not content.startswith(b"\x89PNG" if suffix == ".png" else b"%PDF-"):
            raise ValueError(f"文件格式不符：{path}")
    else:
        # 正则审查器自身包含这些模式的定义。
        if path != "src/check_release.py" and SECRET.search(content.decode("utf-8-sig")):
            raise ValueError(f"文本含疑似凭据或个人路径：{path}")
    if path == PUBLIC_BUNDLE:
        verify_bundle(content)


def check_history(paths):
    checked = set()
    for commit in git("rev-list", "--all").decode("ascii").splitlines():
        for entry in git("ls-tree", "-r", "-z", commit).split(b"\0"):
            if not entry:
                continue
            metadata, raw_path = entry.split(b"\t", 1)
            mode, _, object_id = metadata.decode("ascii").split()
            path = raw_path.decode("utf-8")
            if path not in paths or mode not in {"100644", "100755"}:
                raise ValueError(f"Git 历史含清单外文件、符号链接或子模块：{path}")
            key = (path, object_id)
            if key not in checked:
                check_file(path, git("cat-file", "blob", object_id))
                checked.add(key)


def check(staged, history):
    entries = read_file(MANIFEST, staged).decode("utf-8").splitlines()
    paths = set(entries)
    if len(paths) != len(entries) or any(
        not name or "\\" in name or Path(name).is_absolute() or ".." in Path(name).parts
        for name in entries
    ):
        raise ValueError("发布清单含重复或无效路径")
    if staged:
        actual = {item.decode("utf-8") for item in git("ls-files", "--cached", "-z").split(b"\0") if item}
        if actual != paths:
            raise ValueError(f"暂存区与发布清单不一致，多出 {sorted(actual-paths)}，缺少 {sorted(paths-actual)}")
        modes = (entry.split(b" ", 1)[0] for entry in git("ls-files", "--stage", "-z").split(b"\0") if entry)
        if any(mode not in {b"100644", b"100755"} for mode in modes):
            raise ValueError("暂存区包含符号链接或子模块")
    else:
        for name in entries:
            if (ROOT/name).is_symlink():
                raise ValueError(f"发布清单含符号链接：{name}")
    contents = {name: read_file(name, staged) for name in sorted(paths)}
    for name, content in contents.items():
        check_file(name, content)
    if history:
        check_history(paths)
    print(f"发布检查通过，共 {len(paths)} 个文件，{sum(map(len, contents.values())):,} 字节")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--staged", action="store_true", help="检查 Git 暂存区的实际内容")
    parser.add_argument("--history", action="store_true", help="同时检查已有提交历史")
    args = parser.parse_args()
    check(args.staged, args.history)
