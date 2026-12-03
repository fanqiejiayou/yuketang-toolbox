# -*- coding: utf-8 -*-
"""最小冒烟测试：导入所有 integration 模块，确保发布前不缺依赖。"""
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTEGRATIONS = ROOT / "integrations"
sys.path.insert(0, str(INTEGRATIONS))

MODULES = [
    "account_paths",
    "account_manager",
    "course_config",
    "courseware_helper",
    "decrypt_problem",
    "discussion_ai",
    "full_workflow",
    "homework_ai",
    "homework_upload",
    "third_party_bridge",
    "tuwen_helper",
]


def main():
    failed = []
    for name in MODULES:
        try:
            importlib.import_module(name)
            print(f"[ok] {name}")
        except Exception as exc:
            failed.append((name, exc))
            print(f"[fail] {name}: {type(exc).__name__}: {exc}")
    if failed:
        print(f"\n{len(failed)} 个模块导入失败")
        return 1
    print(f"\n全部 {len(MODULES)} 个集成模块导入成功")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())