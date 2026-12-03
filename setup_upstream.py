# -*- coding: utf-8 -*-
"""把上游项目克隆到 upstream/，并把本仓库的 integrations 覆盖进去。

用法：
    python setup_upstream.py
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UPSTREAM = ROOT / "upstream"
YUKETANG = UPSTREAM / "yuketang-auto"
RAINCLASS = UPSTREAM / "Rainclass_Assistant"
INTEGRATIONS = ROOT / "integrations"
YUKETANG_COMMIT = "7e18c7f13bff86202928ee9e576024a4b3d71013"
RAINCLASS_COMMIT = "ba898b3e786b2a51df97b175a0f077cb940ef71e"


def clone(url, dst, commit=None):
    if dst.exists():
        print(f"[skip] 已存在：{dst}")
        return
    print(f"[clone] {url} -> {dst}")
    subprocess.check_call(["git", "clone", "--no-checkout", url, str(dst)])
    if commit:
        subprocess.check_call(["git", "-C", str(dst), "fetch", "--depth", "1", "origin", commit])
        subprocess.check_call(["git", "-C", str(dst), "checkout", "--detach", commit])
        print(f"[pin] {dst.name} -> {commit[:8]}")


def main():
    UPSTREAM.mkdir(exist_ok=True)
    try:
        clone("https://github.com/xyUUoo/yuketang-auto.git", YUKETANG, YUKETANG_COMMIT)
    except Exception as exc:
        print(f"[error] yuketang-auto 克隆失败：{exc}")
        return 1
    try:
        clone("https://github.com/CodingAQ/Rainclass_Assistant.git", RAINCLASS, RAINCLASS_COMMIT)
    except Exception as exc:
        print(f"[warn] Rainclass_Assistant 可选，克隆失败：{exc}")

    for src in INTEGRATIONS.glob("*.py"):
        shutil.copy2(src, YUKETANG / src.name)
        print(f"[copy] {src.name} -> {YUKETANG}")
    mapping = INTEGRATIONS / "mapping_file.json"
    if mapping.exists():
        shutil.copy2(mapping, YUKETANG / mapping.name)
        print(f"[copy] {mapping.name} -> {YUKETANG}")
    ai_example = INTEGRATIONS / "ai_config.example.json"
    ai_target = YUKETANG / "ai_config.json"
    if ai_example.exists() and not ai_target.exists():
        shutil.copy2(ai_example, ai_target)
        print(f"[copy] ai_config.example.json -> {ai_target}")
    cfg = ROOT / "app" / "config.example.json"
    target = ROOT / "app" / "config.json"
    if cfg.exists() and not target.exists():
        shutil.copy2(cfg, target)
        print(f"[copy] config.example.json -> {target}")
    print("完成。请编辑 app/config.json，然后运行 启动工具箱.bat")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
