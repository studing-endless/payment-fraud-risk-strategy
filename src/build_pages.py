"""仅将静态公开素材复制到 GitHub Pages 的输出目录。"""

import argparse
from pathlib import Path
from shutil import copyfile

ROOT = Path(__file__).resolve().parents[1]
PAGES_FILES = (
    "dashboard/index.html", "dashboard/style.css", "dashboard/app.js", "dashboard/data-public.js",
    "figures/02_product_risk.png", "figures/08_rule_tradeoff.png", "figures/11_feature_increment.png",
    "figures/12_curves_valid.png", "figures/12_curves_oot.png", "figures/15_strategy_constraints.png",
    "figures/17_vif.png", "figures/18_coefficients.png", "figures/19_scorecard_tradeoff.png",
    "figures/21_risk_bins.png",
    "reports/支付反欺诈与风控策略分析报告.pdf", "excel/支付反欺诈综合风控分析-公开版.xlsx",
)


def build(target):
    expected = set(PAGES_FILES) | {"index.html"}
    if target.exists():
        extra = [p.relative_to(target).as_posix() for p in target.rglob("*")
                 if p.is_file() and p.relative_to(target).as_posix() not in expected]
        if extra or any(p.is_symlink() for p in target.rglob("*")):
            raise ValueError("输出目录已有白名单以外的文件，请指定一个空目录。")
    for item in PAGES_FILES:
        source = ROOT / item
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"Pages 素材缺失或是符号链接：{item}")
        destination = target / item
        destination.parent.mkdir(parents=True, exist_ok=True)
        copyfile(source, destination)
    (target / "index.html").write_text("""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>支付反欺诈与风控策略分析</title><meta http-equiv="refresh" content="0; url=dashboard/">
<a href="dashboard/">打开支付风控分析工作台</a></html>
""", encoding="utf-8")
    print(f"Pages 静态站点已生成，共 {len(expected)} 个文件：{target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    build(parser.parse_args().output)
