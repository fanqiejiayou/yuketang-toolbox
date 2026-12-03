# -*- coding: utf-8 -*-
"""第三方应用联动：OCS Desktop / 鸿鹄易学 的登录态读取与导入。

用法：
    python third_party_bridge.py --app ocs --status
    python third_party_bridge.py --app ocs --export
    python third_party_bridge.py --app ocs --export --import-profile
    python third_party_bridge.py --app ocs --sync-to-app

注意：Electron 应用运行时 Cookies SQLite 会被锁住，导出/同步前请先退出对应应用。
"""
import argparse
import base64
import ctypes
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

try:
    from Crypto.Cipher import AES
except Exception:
    AES = None

try:
    import psutil
except Exception:
    psutil = None

from account_paths import EDGE_ARGS, profile_disc

APPDATA = Path(os.environ.get("APPDATA", ""))
LOCALAPPDATA = Path(os.environ.get("LOCALAPPDATA", ""))
APPS = {
    "ocs": {
        "name": "OCS Desktop",
        "data": APPDATA / "OCS Desktop",
        "exe": Path(os.environ.get("OCS_EXE") or (LOCALAPPDATA / "Programs" / "OCS Desktop" / "OCS Desktop.exe")),
    },
    "honghue": {
        "name": "鸿鹄易学",
        "data": APPDATA / "鸿鹄易学",
        "exe": Path(os.environ.get("HONGHUE_EXE") or (LOCALAPPDATA / "Programs" / "鸿鹄易学" / "鸿鹄易学.exe")),
    },
}
PROFILE_DIR = profile_disc()
OUT_DIR = Path(__file__).resolve().parent / "third_party_cookies"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def dpapi_unprotect(data):
    buf = ctypes.create_string_buffer(data)
    blob_in = DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()
    if not ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
    ):
        raise OSError("CryptUnprotectData failed")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob_out.pbData)


def dpapi_protect(data):
    buf = ctypes.create_string_buffer(data)
    blob_in = DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()
    if not ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(blob_in), "yuketang-toolbox-cookies", None, None, None, 0, ctypes.byref(blob_out)
    ):
        raise OSError("CryptProtectData failed")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob_out.pbData)


def get_master_key(data_dir):
    local_state = data_dir / "Local State"
    if not local_state.exists():
        return None
    data = json.loads(local_state.read_text(encoding="utf-8"))
    enc = data.get("os_crypt", {}).get("encrypted_key")
    if not enc:
        return None
    raw = base64.b64decode(enc)
    if raw.startswith(b"DPAPI"):
        raw = raw[5:]
    return dpapi_unprotect(raw)


def decrypt_value(encrypted_value, master_key):
    if not encrypted_value:
        return ""
    if AES is None:
        return None
    if encrypted_value[:3] in (b"v10", b"v11"):
        if not master_key:
            return None
        nonce = encrypted_value[3:15]
        ciphertext = encrypted_value[15:-16]
        tag = encrypted_value[-16:]
        try:
            cipher = AES.new(master_key, AES.MODE_GCM, nonce=nonce)
            return cipher.decrypt_and_verify(ciphertext, tag).decode("utf-8", "replace")
        except Exception:
            return None
    return None


def encrypt_value(value, master_key):
    if AES is None or not master_key:
        return b""
    nonce = os.urandom(12)
    cipher = AES.new(master_key, AES.MODE_GCM, nonce=nonce)
    ciphertext, tag = cipher.encrypt_and_digest(value.encode("utf-8"))
    return b"v10" + nonce + ciphertext + tag


def app_running(app_key):
    exe = APPS[app_key]["exe"].name.lower()
    if psutil is None:
        return False
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info.get("name") or "").lower() == exe:
                return True
        except Exception:
            pass
    return False


def cookie_db_specs(app_key):
    """返回 [(Cookies DB, Local State 所在目录)]，包含根 session 和 userDataDirs 会话。"""
    data = APPS[app_key]["data"]
    specs = [(data / "Network" / "Cookies", data)]
    user_dirs = data / "userDataDirs"
    if user_dirs.exists():
        for db in user_dirs.glob("*/Default/Network/Cookies"):
            specs.append((db, db.parents[2]))
    return specs


def stop_app(app_key):
    """结束目标应用所有进程，返回是否原本在运行。"""
    app = APPS[app_key]
    exe = app["exe"].name.lower()
    procs = []
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if (p.info.get("name") or "").lower() == exe:
                procs.append(p)
        except Exception:
            pass
    if not procs:
        return False
    log(f"检测到 {app['name']} 运行中，正在结束 {len(procs)} 个进程…")
    for p in procs:
        try:
            p.terminate()
        except Exception:
            pass
    for p in procs:
        try:
            p.wait(timeout=8)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
    time.sleep(2)
    log(f"{app['name']} 已退出")
    return True


def start_app(app_key):
    app = APPS[app_key]
    exe = app["exe"]
    if not exe.exists():
        log(f"找不到程序，无法重启：{exe}")
        return False
    try:
        # 直接 Popen Electron 在当前会话会秒退；通过 Explorer 的 ShellExecute 启动
        subprocess.Popen(["explorer.exe", str(exe)])
        log(f"{app['name']} 已重新拉起")
        time.sleep(3)
        return True
    except Exception as exc:
        log(f"重新拉起 {app['name']} 失败：{exc}")
        return False


def export_cookies(app_key):
    was_running = app_running(app_key)
    if was_running:
        stop_app(app_key)
    try:
        return _export_cookies(app_key)
    finally:
        if was_running:
            start_app(app_key)


def _export_cookies(app_key):
    app = APPS[app_key]
    data_dir = app["data"]
    log(f"{app['name']} 数据目录：{data_dir}")
    specs = cookie_db_specs(app_key)
    cookies = []
    failed = 0
    seen = set()
    found = False
    for db, key_dir in specs:
        if not db.exists():
            continue
        found = True
        master_key = get_master_key(key_dir)
        log(f"读取 Cookie 库：{db}（密钥{'有' if master_key else '无'}）")
        tmp = Path(tempfile.gettempdir()) / f"tp_cookies_{app_key}_{abs(hash(str(db)))}.sqlite"
        shutil.copy2(db, tmp)
        con = sqlite3.connect(str(tmp))
        con.row_factory = sqlite3.Row
        rows = con.execute(
            "SELECT host_key,name,value,encrypted_value,path,expires_utc,is_secure,is_httponly,samesite FROM cookies"
        ).fetchall()
        con.close()
        for row in rows:
            val = row["value"] or decrypt_value(row["encrypted_value"], master_key)
            if val is None:
                failed += 1
                continue
            dedupe = (row["host_key"], row["name"], row["path"] or "/")
            if dedupe in seen:
                continue
            seen.add(dedupe)
            exp = row["expires_utc"] or 0
            expires = -1 if exp <= 0 else int(exp / 1_000_000 - 11644473600)
            same = {0: "None", 1: "Lax", 2: "Strict"}.get(row["samesite"], "Lax")
            cookies.append({
                "domain": row["host_key"],
                "name": row["name"],
                "value": val,
                "path": row["path"] or "/",
                "expires": expires,
                "secure": bool(row["is_secure"]),
                "httpOnly": bool(row["is_httponly"]),
                "sameSite": same,
            })
    if not found:
        raise FileNotFoundError(f"找不到 {app['name']} 的 Cookie 数据库")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    plain = OUT_DIR / f"{app_key}_cookies.json"
    if plain.exists():
        plain.write_text("{}", encoding="utf-8")
    out = OUT_DIR / f"{app_key}_cookies.dpapi"
    out.write_bytes(dpapi_protect(json.dumps(cookies, ensure_ascii=False).encode("utf-8")))
    log(f"导出 {len(cookies)} 条 Cookie（DPAPI 加密），失败 {failed} 条 -> {out}")
    return cookies


def import_to_profile(cookies):
    from playwright.sync_api import sync_playwright
    # 只导入雨课堂相关域
    keep = [c for c in cookies if "yuketang" in c["domain"].lower()]
    if not keep:
        log("没有发现雨课堂相关 Cookie，未导入")
        return 0
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(PROFILE_DIR), channel="msedge", headless=True, no_viewport=True, args=EDGE_ARGS
        )
        context.add_cookies(keep)
        context.close()
    log(f"已导入 {len(keep)} 条雨课堂 Cookie 到 {PROFILE_DIR.name}")
    return len(keep)


def export_profile_cookies():
    """从工作台自己的 Edge profile 读取雨课堂 Cookie。"""
    from playwright.sync_api import sync_playwright
    log(f"读取工作台 profile：{PROFILE_DIR}")
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(PROFILE_DIR), channel="msedge", headless=True, no_viewport=True, args=EDGE_ARGS
        )
        cookies = [c for c in context.cookies() if "yuketang" in c.get("domain", "").lower()]
        context.close()
    log(f"工作台雨课堂 Cookie：{len(cookies)} 条")
    return cookies


def import_to_app(app_key, cookies):
    was_running = app_running(app_key)
    if was_running:
        stop_app(app_key)
    try:
        return _import_to_app(app_key, cookies)
    finally:
        if was_running:
            start_app(app_key)


def _import_to_app(app_key, cookies):
    """把工作台 Cookie 写进 OCS/鸿鹄的所有 Electron Cookies 数据库（需先退出应用）。"""
    log("注意：直接写入第三方 Cookie 数据库是实验功能；若失败请用备份恢复")
    app = APPS[app_key]
    keep = [c for c in cookies if "yuketang" in c.get("domain", "").lower()]
    if not keep:
        raise RuntimeError("工作台没有雨课堂 Cookie，请先登录雨课堂")
    specs = [(db, key_dir) for db, key_dir in cookie_db_specs(app_key) if db.exists()]
    if not specs:
        raise FileNotFoundError(f"找不到 {app['name']} 的 Cookie 数据库")
    backup_dir = Path(__file__).resolve().parent / "backup" / "third_party"
    backup_dir.mkdir(parents=True, exist_ok=True)
    total = 0
    for idx, (cookie_db, key_dir) in enumerate(specs):
        master_key = get_master_key(key_dir)
        backup = backup_dir / f"{app_key}_{idx}_Cookies_{time.strftime('%Y%m%d_%H%M%S')}.sqlite"
        shutil.copy2(cookie_db, backup)
        log(f"已备份 {cookie_db.name} -> {backup.name}（密钥{'有' if master_key else '无'}）")
        con = sqlite3.connect(str(cookie_db))
        cols = [r[1] for r in con.execute("PRAGMA table_info(cookies)").fetchall()]
        now = int((time.time() + 11644473600) * 1_000_000)
        for c in keep:
            exp = c.get("expires", -1)
            exp_utc = 0 if exp in (-1, 0, None) else int((exp + 11644473600) * 1_000_000)
            vals = {
                "creation_utc": now,
                "host_key": c.get("domain", ""),
                "top_frame_site_key": "",
                "name": c.get("name", ""),
                "value": c.get("value", "") if not master_key else "",
                "encrypted_value": encrypt_value(c.get("value", ""), master_key),
                "path": c.get("path", "/"),
                "expires_utc": exp_utc,
                "is_secure": 1 if c.get("secure") else 0,
                "is_httponly": 1 if c.get("httpOnly") else 0,
                "last_access_utc": now,
                "has_expires": 0 if exp_utc == 0 else 1,
                "is_persistent": 0 if exp_utc == 0 else 1,
                "priority": 1,
                "samesite": {"None": 0, "Lax": 1, "Strict": 2}.get(c.get("sameSite"), -1),
                "source_scheme": 2,
                "source_port": 443,
                "is_monitoring_reason": 0,
                "last_update_utc": now,
                "source_type": 0,
                "has_cross_site_ancestor": 0,
            }
            use_cols = [k for k in vals if k in cols]
            placeholders = ",".join("?" for _ in use_cols)
            sql = f"INSERT OR REPLACE INTO cookies ({','.join(use_cols)}) VALUES ({placeholders})"
            con.execute(sql, [vals[k] for k in use_cols])
        con.commit()
        con.close()
        total += len(keep)
    log(f"已同步 {total} 条雨课堂 Cookie 到 {app['name']}（{len(specs)} 个 Cookie 库）")
    return total


def status(app_key):
    app = APPS[app_key]
    running = app_running(app_key)
    log(f"{app['name']}：{'运行中' if running else '未运行'}")
    log(f"  程序：{app['exe']} {'存在' if app['exe'].exists() else '不存在'}")
    log(f"  数据：{app['data']} {'存在' if app['data'].exists() else '不存在'}")
    for db, key_dir in cookie_db_specs(app_key):
        log(f"  Cookie 库：{db} {'存在' if db.exists() else '不存在'}")
    log(f"  导出文件：{OUT_DIR / (app_key + '_cookies.dpapi')}（DPAPI 加密）")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", choices=["ocs", "honghue"], required=True)
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--import-profile", action="store_true")
    ap.add_argument("--sync-to-app", action="store_true")
    args = ap.parse_args()
    if args.status:
        status(args.app)
        return 0
    if args.sync_to_app:
        try:
            cookies = export_profile_cookies()
            import_to_app(args.app, cookies)
            return 0
        except Exception as exc:
            log(f"失败：{exc}")
            return 1
    if args.export:
        try:
            cookies = export_cookies(args.app)
            if args.import_profile:
                import_to_profile(cookies)
            return 0
        except Exception as exc:
            log(f"失败：{exc}")
            return 1
    ap.error("请指定 --status、--export 或 --sync-to-app")


if __name__ == "__main__":
    raise SystemExit(main())
