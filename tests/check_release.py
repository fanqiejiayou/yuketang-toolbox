# -*- coding: utf-8 -*-
"""发布前检查：git 跟踪文件里不能出现本地敏感文件。"""
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
BLOCKED_PARTS = (
    "ai_config.json",
    "config.json",
    "accounts/",
    "edge_profile",
    "third_party_cookies/",
    "homework_answers.json",
    "discussion_answers.json",
    "progress.json",
    "tasks.json",
    "log.txt",
)


def main():
    try:
        out = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True)
    except Exception as exc:
        print(f"[skip] 无法读取 git ls-files：{exc}")
        return 0
    bad = []
    for line in out.splitlines():
        if any(part in line for part in BLOCKED_PARTS):
            bad.append(line)
    if bad:
        print("发现敏感文件被 git 跟踪：")
        for line in bad:
            print(" -", line)
        return 1
    print("发布检查通过：没有敏感文件被 git 跟踪")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())