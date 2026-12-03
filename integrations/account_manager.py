# -*- coding: utf-8 -*-
"""命名账号管理：创建、切换、覆盖登录、删除（移入 backup）。

账号目录：accounts/<名字>/edge_profile_disc
默认账号沿用根目录的 edge_profile_disc。
"""
import argparse
import json
import os
import shutil
import time
from pathlib import Path

import psutil
from playwright.sync_api import sync_playwright

from account_paths import BASE_DIR, EDGE_ARGS, account_dir, is_default, profile_disc, safe_name

META_FILE = BASE_DIR / "accounts.json"
BACKUP_DIR = BASE_DIR / "backup" / "accounts"
INDEX_URL = "https://www.yuketang.cn/v2/web/index"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_meta():
    meta = {"active": "default", "accounts": {"default": {"name": "默认账号"}}}
    if META_FILE.exists():
        try:
            data = json.loads(META_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                meta.update(data)
        except Exception:
            pass
    meta.setdefault("accounts", {})["default"] = {"name": "默认账号"}
    accounts_root = BASE_DIR / "accounts"
    if accounts_root.exists():
        for d in accounts_root.iterdir():
            if d.is_dir():
                meta["accounts"].setdefault(d.name, {"name": d.name})
    if meta.get("active") not in meta["accounts"]:
        meta["active"] = "default"
    return meta


def save_meta(meta):
    META_FILE.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def list_accounts():
    meta = load_meta()
    save_meta(meta)
    for key, info in meta["accounts"].items():
        marker = "*" if key == meta.get("active") else " "
        print(f"{marker} {key}\t{info.get('name', key)}")


def close_edge_for(profile_dir):
    target = str(profile_dir).lower()
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            name = (p.info.get("name") or "").lower()
            if name not in ("msedge.exe", "msedgewebview2.exe"):
                continue
            cmd = " ".join(p.info.get("cmdline") or []).lower()
            if target in cmd:
                log(f"关闭占用 profile 的 Edge 进程 PID={p.info['pid']}")
                p.terminate()
        except Exception:
            pass
    time.sleep(2)


def backup_old(name):
    adir = account_dir(name)
    profile = adir / "edge_profile_disc"
    if not profile.exists():
        return None
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    dest = BACKUP_DIR / f"{safe_name(name)}_{time.strftime('%Y%m%d_%H%M%S')}_edge_profile_disc"
    close_edge_for(profile)
    try:
        shutil.move(str(profile), str(dest))
        log(f"旧 profile 已备份到 {dest}")
    except Exception as exc:
        raise RuntimeError(f"备份旧 profile 失败：{exc}")
    for fname in ("edge_profile_hw", "progress.json", "homework_answers.json", "discussion_answers.json", "log.txt"):
        src = adir / fname
        if src.exists():
            shutil.move(str(src), str(BACKUP_DIR / f"{safe_name(name)}_{time.strftime('%Y%m%d_%H%M%S')}_{fname}"))
    return dest


def login(name, reset=False):
    meta = load_meta()
    if name not in meta["accounts"] and not is_default(name):
        raise RuntimeError("账号不存在，请先新建")
    if reset:
        backup_old(name)
    adir = account_dir(name)
    adir.mkdir(parents=True, exist_ok=True)
    profile = profile_disc(name)
    profile.mkdir(parents=True, exist_ok=True)
    close_edge_for(profile)
    log(f"打开登录页，请扫码登录账号：{name}")
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(profile), channel="msedge", headless=False, no_viewport=True,
            args=EDGE_ARGS,
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(INDEX_URL, timeout=60000, wait_until="domcontentloaded")
        ok = False
        for _ in range(150):
            page.wait_for_timeout(2000)
            try:
                if page.get_by_text("我听的课", exact=True).count():
                    ok = True
                    break
            except Exception:
                pass
        context.close()
    if not ok:
        raise RuntimeError("登录等待超时，请重新运行并扫码")
    log(f"账号 {name} 登录成功，profile：{profile}")
    return 0


def create(name):
    if is_default(name):
        raise RuntimeError("默认账号不需要新建")
    meta = load_meta()
    if name in meta["accounts"]:
        raise RuntimeError("账号已存在")
    adir = account_dir(name)
    adir.mkdir(parents=True, exist_ok=True)
    meta["accounts"][name] = {"name": name}
    meta["active"] = name
    save_meta(meta)
    log(f"已创建账号目录：{adir}")
    return login(name, reset=False)


def switch(name):
    meta = load_meta()
    if name not in meta["accounts"]:
        raise RuntimeError("账号不存在")
    meta["active"] = name
    save_meta(meta)
    log(f"已切换到账号：{name}")


def delete(name):
    if is_default(name):
        raise RuntimeError("默认账号不能删除")
    meta = load_meta()
    if name not in meta["accounts"]:
        raise RuntimeError("账号不存在")
    adir = account_dir(name)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    dest = BACKUP_DIR / f"{safe_name(name)}_{time.strftime('%Y%m%d_%H%M%S')}_deleted"
    close_edge_for(profile_disc(name))
    if adir.exists():
        shutil.move(str(adir), str(dest))
    meta["accounts"].pop(name, None)
    if meta.get("active") == name:
        meta["active"] = "default"
    save_meta(meta)
    log(f"账号 {name} 已移到备份：{dest}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--create", metavar="NAME")
    ap.add_argument("--switch", metavar="NAME")
    ap.add_argument("--login", metavar="NAME")
    ap.add_argument("--delete", metavar="NAME")
    ap.add_argument("--reset", action="store_true")
    args = ap.parse_args()
    try:
        if args.list:
            list_accounts()
        elif args.create:
            create(args.create)
        elif args.switch:
            switch(args.switch)
        elif args.login:
            login(args.login, reset=args.reset)
        elif args.delete:
            delete(args.delete)
        else:
            ap.print_help()
    except Exception as exc:
        log(f"失败：{exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
