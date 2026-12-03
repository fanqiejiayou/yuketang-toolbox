# -*- coding: utf-8 -*-
"""雨课堂“图文”任务自动阅读助手。

逐个打开未完成的图文任务，停留几秒让平台记录“已读”，然后返回列表。
图文可能是文章、思维导图或附件说明页。
"""
import argparse
import re
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from account_paths import EDGE_ARGS, account_dir, cleanup_profile_edge, profile_disc
from course_config import get_course_name
from yt_selectors import COURSE_CARD, UNFINISHED_TEXT

BASE_DIR = Path(__file__).resolve().parent
COURSE_NAME = get_course_name()
INDEX_URL = "https://www.yuketang.cn/v2/web/index"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def get_tuwen_items(page):
    page.goto(INDEX_URL, wait_until="domcontentloaded", timeout=60000)
    time.sleep(5)
    try:
        page.get_by_role("tab", name="我听的课").first.click(timeout=5000)
    except Exception:
        page.get_by_text("我听的课", exact=True).first.click(timeout=5000)
    time.sleep(4)
    page.locator(COURSE_CARD).filter(has_text=COURSE_NAME).first.click(timeout=8000)
    time.sleep(4)
    page.get_by_text(UNFINISHED_TEXT, exact=True).first.click(timeout=5000)
    time.sleep(5)
    unfinished_url = page.url
    items = page.evaluate(
        """() => Array.from(document.querySelectorAll('li.unfinished-study__item'))
            .filter(li => li.innerText.trim().startsWith('图文'))
            .map(li => li.innerText)"""
    )
    parsed = []
    for text in items or []:
        lines = [x.strip() for x in text.split("\n") if x.strip()]
        if lines:
            parsed.append({"name": lines[2] if len(lines) > 2 else lines[-1], "text": text})
    return unfinished_url, parsed


def read_one(page, context, item, unfinished_url, dwell=6):
    name = item["name"]
    log(f"打开图文：{name}")
    before = len(context.pages)
    try:
        page.locator("li.unfinished-study__item").filter(has_text=name).first.click(timeout=8000)
        page.wait_for_timeout(4000)
    except Exception as exc:
        log(f"  打开失败：{exc}")
        return False
    target = page
    if len(context.pages) > before:
        target = context.pages[-1]
        try:
            target.wait_for_load_state("domcontentloaded", timeout=15000)
        except Exception:
            pass
    target.wait_for_timeout(int(dwell * 1000))
    body = target.inner_text("body")
    log("  页面已读" if "已读" in body else "  已打开（未检测到已读标记）")
    # 部分长图文需要滚动到底部
    try:
        target.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        target.wait_for_timeout(1000)
    except Exception:
        pass
    try:
        if target is not page:
            target.close()
    except Exception:
        pass
    try:
        page.goto(unfinished_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3500)
    except Exception:
        pass
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dwell", type=float, default=6.0)
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    cleaned = cleanup_profile_edge(profile_disc())
    if cleaned:
        log(f"已清理占用 profile 的残留 Edge 进程 {cleaned} 个")
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(profile_disc()), channel="msedge", headless=True, no_viewport=True, args=EDGE_ARGS
        )
        page = context.pages[0] if context.pages else context.new_page()
        unfinished_url, items = get_tuwen_items(page)
        log(f"待处理图文 {len(items)} 个")
        for item in items:
            if args.only and args.only not in item["name"]:
                continue
            read_one(page, context, item, unfinished_url, args.dwell)
        context.close()


if __name__ == "__main__":
    main()
