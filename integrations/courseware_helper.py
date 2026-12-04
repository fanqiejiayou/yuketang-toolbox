# -*- coding: utf-8 -*-
"""雨课堂课件翻页助手：把每个课件的阅读进度补到最后一页。

课件里的“作答/正确”是 PPT 静态图层；本脚本按顺序翻页补进度，
加 --submit 时尝试提交可见的主观题、选择题和填空题。
"""
import argparse
import re
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from account_paths import EDGE_ARGS, account_dir, cleanup_profile_edge, profile_disc
from course_config import get_course_name
from yt_selectors import COURSE_CARD, UNFINISHED_TEXT, UNFINISHED_ITEM, PAGE_THUMB, SWIPER, SHORT_ANSWER_LAYER, FILL_BLANK_LAYER, MULTIPLE_CHOICE_LAYER, MULTIPLE_CHOICE_MA_LAYER, QUIZ_SUBMIT, UEDITOR_IFRAME

BASE_DIR = Path(__file__).resolve().parent
ACCOUNT_DIR = account_dir()
PROFILE_DIR = profile_disc()
COURSE_NAME = get_course_name()
INDEX_URL = "https://www.yuketang.cn/v2/web/index"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def get_courseware_items(page):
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
            .filter(li => li.innerText.trim().startsWith('课件'))
            .map(li => li.innerText)"""
    )
    parsed = []
    for text in items or []:
        lines = [x.strip() for x in text.split("\n") if x.strip()]
        if lines:
            parsed.append({"type": lines[0], "name": lines[1] if len(lines) > 1 else "", "text": text})
    return unfinished_url, parsed


def fill_ppt_editor(page, text="已完成本节内容的学习，理解并掌握了本节课的主要知识点。"):
    # UEditor 懒加载，刚打开弹窗时 window.UE 还没就绪
    for _ in range(20):
        try:
            if page.evaluate("() => !!(window.UE && window.UE.instants && Object.keys(window.UE.instants).length)"):
                break
        except Exception:
            pass
        page.wait_for_timeout(500)
    try:
        page.evaluate(
            """(text) => {
                const eds = window.UE && window.UE.instants;
                if (!eds) return;
                const ed = eds[Object.keys(eds)[0]];
                if (ed) ed.setContent('<p>' + text + '</p>');
            }""",
            text,
        )
        return True
    except Exception:
        pass
    for selector in (UEDITOR_IFRAME, 'iframe[src*="ueditor"]'):
        try:
            body = page.frame_locator(selector).locator("body")
            body.wait_for(timeout=8000)
            body.click(timeout=4000)
            page.keyboard.press("Control+A")
            page.keyboard.type(text, delay=20)
            return True
        except Exception:
            pass
    log("  编辑器填写失败")
    return False


def swiper_to(page, idx):
    """真正切换主课件 Swiper；进度是在离开当前页时由平台记录的。"""
    try:
        page.evaluate(
            """(idx) => {
                const s = document.querySelector('.pptSwiper') && document.querySelector('.pptSwiper').swiper;
                if (s) s.slideTo(idx, 400);
            }""",
            idx,
        )
    except Exception:
        pass


def answer_fill_blank(page):
    """处理当前页可见的填空题（最多两个空）。"""
    layers = page.locator(FILL_BLANK_LAYER)
    for i in range(layers.count()):
        el = layers.nth(i)
        try:
            if "作答" not in (el.inner_text() or ""):
                continue
            if el.evaluate("e => getComputedStyle(e).pointerEvents") == "none":
                continue
            btn = el.locator(QUIZ_SUBMIT)
            if btn.count() == 0:
                continue
            btn.first.click(timeout=4000)
            page.wait_for_timeout(1800)
            inputs = page.locator("input.el-input__inner:visible")
            n = inputs.count()
            if n == 0:
                return False
            # 常见填空题：<a target="_blank">；其他题填通用词占位
            values = ["target", "_blank"] if n >= 2 else ["target"]
            for j in range(n):
                inputs.nth(j).fill(values[j] if j < len(values) else values[-1])
            submit = page.get_by_role("button", name="提交答案")
            if submit.count():
                submit.first.click(timeout=4000)
                page.wait_for_timeout(4000)
                log("  已提交课件填空题")
                return True
        except Exception as exc:
            log(f"  填空题处理失败：{exc}")
    return False


def answer_short_question(page):
    """如果当前页有可作答的课件主观题，填入通用答案并提交。"""
    layers = page.locator(SHORT_ANSWER_LAYER)
    for i in range(layers.count()):
        el = layers.nth(i)
        try:
            text = (el.inner_text() or "").strip()
            if "作答" not in text:
                continue
            pe = el.evaluate("e => getComputedStyle(e).pointerEvents")
            if pe == "none":
                continue
            btn = el.locator(QUIZ_SUBMIT)
            if btn.count() == 0:
                continue
            btn.first.click(timeout=4000)
            page.wait_for_timeout(2000)
            submit = page.get_by_role("button", name="提交答案")
            if submit.count() == 0:
                log("  没有出现“提交答案”弹窗，跳过")
                return False
            if not fill_ppt_editor(page):
                return False
            page.wait_for_timeout(1000)
            submit.first.click(timeout=4000)
            page.wait_for_timeout(4000)
            log("  已提交课件主观题")
            return True
        except Exception as exc:
            log(f"  课件题处理失败：{exc}")
    return False


def answer_choice_question(page):
    """处理课件选择题：选择一个选项并点“提交”。"""
    for selector in (MULTIPLE_CHOICE_LAYER, MULTIPLE_CHOICE_MA_LAYER):
        layers = page.locator(selector)
        for i in range(layers.count()):
            el = layers.nth(i)
            try:
                text = (el.inner_text() or "").strip()
                if "提交" not in text:
                    continue
                if el.evaluate("e => getComputedStyle(e).pointerEvents") == "none":
                    continue
                options = el.locator(".problembullet")
                if options.count() == 0:
                    continue
                options.first.click(timeout=4000)
                page.wait_for_timeout(800)
                submit = el.locator(QUIZ_SUBMIT)
                if submit.count() == 0:
                    submit = el.locator(".submitButton")
                if submit.count():
                    submit.first.click(timeout=4000)
                    page.wait_for_timeout(3000)
                    log("  已提交课件选择题")
                    return True
            except Exception as exc:
                log(f"  选择题处理失败：{exc}")
    return False


def get_missing_pages(page):
    """通过 view_depth 找出尚未读的页索引（0-based）。"""
    m = re.search(r"/studentCards/(\d+)/(\d+)/", page.url)
    if not m:
        return []
    classroom_id, cards_id = m.group(1), m.group(2)
    try:
        data = page.evaluate(
            """async ({classroom_id, cards_id}) => {
                const r = await fetch(`/v2/api/web/cards/view_depth?classroom_id=${classroom_id}&cards_id=${cards_id}`);
                return await r.json();
            }""",
            {"classroom_id": classroom_id, "cards_id": cards_id},
        )
        detail = set(data.get("data", {}).get("depth_detail") or [])
        total = int(data.get("data", {}).get("depth", 0))
        # depth 是已完成页数，不是总页数；用页面元素数作为总页数更稳
        return sorted(detail), classroom_id, cards_id
    except Exception as exc:
        log(f"读取 view_depth 失败：{exc}")
        return [], "", ""


def brush_one(page, context, item, unfinished_url, dwell=1.0, submit=False):
    dwell = max(float(dwell), 2.0)
    name = item["name"]
    log(f"打开课件 {name}")
    before = len(context.pages)
    try:
        loc = page.locator(UNFINISHED_ITEM).filter(has_text=name).first
        loc.click(timeout=8000)
        page.wait_for_timeout(5000)
    except Exception as exc:
        log(f"打开失败：{exc}")
        return False
    target = page
    if len(context.pages) > before:
        target = context.pages[-1]
        try:
            target.wait_for_load_state("domcontentloaded", timeout=15000)
        except Exception:
            pass
        target.wait_for_timeout(4000)

    body = target.inner_text("body")
    m = re.search(r"学习进度[：:]\s*(\d+)\s*/\s*(\d+)", body)
    if not m:
        log(f"读不到学习进度，跳过：{body[:120]}")
        return False
    current, total = int(m.group(1)), int(m.group(2))
    log(f"{name} 当前进度 {current}/{total}")

    # 先拿所有页码，再找 depth_detail 中缺的页
    pages = target.locator(PAGE_THUMB)
    count = pages.count()
    if count:
        total = count
    detail, classroom_id, cards_id = get_missing_pages(target)
    missing = [i for i in range(total) if i not in detail]
    target_url = target.url
    log(f"  缺页索引（0-based）：{missing}")
    if not missing and current >= total:
        log(f"{name} 已完成")
    else:
        # 平台按“顺序翻页”记录阅读；跳页只换预览，不增加进度。
        # 一次不一定全部记满，最多补扫 3 轮，进度不动就停。
        last_progress = current
        for round_no in range(1, 5):
            log(f"  第 {round_no}/4 轮顺序翻页")
            for idx in range(total):
                try:
                    swiper_to(target, idx)
                    target.wait_for_timeout(int(max(dwell, 1.0) * 1000))
                    if submit:
                        if not answer_short_question(target):
                            if not answer_choice_question(target):
                                answer_fill_blank(target)
                except Exception as exc:
                    log(f"第 {idx + 1} 页处理失败：{exc}")
            # 让最后一页也产生一次“离开当前页”事件
            if total > 1:
                swiper_to(target, total - 2)
                target.wait_for_timeout(1200)
                swiper_to(target, total - 1)
                target.wait_for_timeout(1200)
            target.wait_for_timeout(1500)
            body = target.inner_text("body")
            m2 = re.search(r"学习进度[：:]\s*(\d+)\s*/\s*(\d+)", body)
            if not m2:
                log(f"{name} 翻页后进度：未知")
                break
            now = int(m2.group(1))
            log(f"{name} 第 {round_no} 轮后进度：{m2.group(1)}/{m2.group(2)}")
            if now >= total:
                break
            if now <= last_progress:
                log(f"{name} 进度未增加，停止补扫")
                break
            last_progress = now
        # 4 轮后仍有缺页：逐页定点补扫，优先处理课件题
        if last_progress < total:
            detail, _, _ = get_missing_pages(target)
            remaining = [i for i in range(total) if i not in detail]
            log(f"  四轮后仍有缺页，定点补扫：{remaining}")
            for idx in remaining:
                try:
                    swiper_to(target, max(0, idx - 1))
                    target.wait_for_timeout(1200)
                    swiper_to(target, idx)
                    target.wait_for_timeout(2500)
                    if submit:
                        if not answer_short_question(target):
                            if not answer_choice_question(target):
                                answer_fill_blank(target)
                    if idx + 1 < total:
                        swiper_to(target, idx + 1)
                        target.wait_for_timeout(1200)
                except Exception as exc:
                    log(f"定点补扫第 {idx + 1} 页失败：{exc}")
            target.wait_for_timeout(1500)
            body = target.inner_text("body")
            m3 = re.search(r"学习进度[：:]\s*(\d+)\s*/\s*(\d+)", body)
            if m3:
                log(f"{name} 定点补扫后进度：{m3.group(1)}/{m3.group(2)}")
    try:
        if target is not page:
            target.close()
    except Exception:
        pass
    try:
        page.goto(unfinished_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3000)
    except Exception:
        pass
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dwell", type=float, default=1.0, help="每页停留秒数")
    ap.add_argument("--only", default="", help="只处理指定课件名关键词")
    ap.add_argument("--submit", action="store_true", help="提交课件里的主观题/填空题")
    args = ap.parse_args()
    cleaned = cleanup_profile_edge(PROFILE_DIR)
    if cleaned:
        log(f"已清理占用 profile 的残留 Edge 进程 {cleaned} 个")
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(PROFILE_DIR), channel="msedge", headless=True, no_viewport=True, args=EDGE_ARGS
        )
        page = context.pages[0] if context.pages else context.new_page()
        unfinished_url, items = get_courseware_items(page)
        log(f"待处理课件 {len(items)} 个")
        for item in items:
            if args.only and args.only not in item["name"]:
                continue
            brush_one(page, context, item, unfinished_url, dwell=args.dwell, submit=args.submit)
        context.close()


if __name__ == "__main__":
    main()
