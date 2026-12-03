# -*- coding: utf-8 -*-
"""命名账号的目录/文件路径。"""
import os
import re
import time
from pathlib import Path

try:
    import psutil
except Exception:
    psutil = None

# Edge 的 DoH/Async DNS 在本机访问雨课堂会触发连接重置，统一关闭。
EDGE_ARGS = ["--mute-audio", "--disable-features=UseDnsHttpsSvcb,AsyncDns"]

BASE_DIR = Path(__file__).resolve().parent


def safe_name(name):
    name = (name or "").strip()
    name = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", name)
    return name or "default"


def active_name():
    return (os.environ.get("YT_ACCOUNT") or "").strip() or "default"


def is_default(name=None):
    n = (name or active_name()).strip()
    return n.lower() in ("", "default", "默认", "默认账号")


def account_dir(name=None):
    n = (name or active_name()).strip() or "default"
    if is_default(n):
        return BASE_DIR
    return BASE_DIR / "accounts" / safe_name(n)


def profile_disc(name=None):
    return account_dir(name) / "edge_profile_disc"


def profile_hw(name=None):
    return account_dir(name) / "edge_profile_hw"


def progress_file(name=None):
    return account_dir(name) / "progress.json"


def tasks_file(name=None):
    return account_dir(name) / "tasks.json"


def log_file(name=None):
    return account_dir(name) / "log.txt"


def homework_log(name=None):
    return account_dir(name) / "homework_answers.json"


def discussion_log(name=None):
    return account_dir(name) / "discussion_answers.json"


def cleanup_profile_edge(profile_dir=None):
    """清理占用当前 profile 的残留 Edge 进程（尤其是 Playwright 已退出后的孤儿子进程）。"""
    if psutil is None:
        return 0
    target = str(profile_dir or profile_disc()).lower()
    procs = []
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            name = (p.info.get("name") or "").lower()
            cmd = " ".join(p.info.get("cmdline") or []).lower()
            if name in ("msedge.exe", "msedgewebview2.exe") and target in cmd:
                procs.append(p)
        except Exception:
            pass
    for p in procs:
        try:
            p.terminate()
        except Exception:
            pass
    for p in procs:
        try:
            p.wait(timeout=5)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
    if procs:
        time.sleep(1)
    return len(procs)
