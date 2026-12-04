# -*- coding: utf-8 -*-
"""雨课堂作业截图匹配/上传助手

用法：
    python homework_upload.py --dry-run          # 只读取作业列表并输出匹配结果，不碰作业
    python homework_upload.py --attach           # 打开匹配的作业并上传附件，不点提交
    python homework_upload.py --attach --submit  # 上传附件后点击提交（谨慎）

匹配关系按作业标题关键词对应到“整理版/截图”里的对照图。
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from homework_ai import get_homework_items
from yt_selectors import SUBMIT_BUTTON, UEDITOR_IFRAME, ATTACHMENT_INPUT, ATTACHMENT_ITEMS
from account_paths import EDGE_ARGS, account_dir, cleanup_profile_edge, profile_disc

BASE_DIR = Path(__file__).resolve().parent
SCREENSHOT_DIR = BASE_DIR / "screenshots"
ACCOUNT_DIR = account_dir()
PROFILE_DIR = profile_disc()

# (作业标题关键词, 截图文件名关键词, 说明)
MATCH_RULES = [
    ("动手实践1", "第1章_Web网站初体验__第1题_我的第一个前端页面", "第1章第一个页面"),
    ("动手实践2", "第2章_搭建网站雏形__第2题_自我介绍", "第2章自我介绍"),
    ("动手实践3", "第3章_用CSS装饰网站__第3题_浮动布局", "第3章浮动布局/商品列表"),
    ("动手实践4", "第4章_HTML多媒体__第1题_DIY视频播放器带弹幕", "第4章多媒体播放器"),
    ("实践作业5", "第5章_HTML表单与用户交互__第2题_用户信息表单", "第5章用户信息表单"),
    ("动手实践6", "第6章_列表与表格__第2题_课程表", "第6章课程表"),
    ("动手实践7", "第7章_CSS布局与动画__第2题_轮播图", "第7章轮播图"),
]


def find_screenshot(keyword):
    for p in SCREENSHOT_DIR.glob("*.png"):
        if keyword in p.name:
            return p
    return None


def match_item(title):
    for title_key, shot_key, note in MATCH_RULES:
        if title_key in title:
            shot = find_screenshot(shot_key)
            return shot, note
    return None, ""


def has_uploaded_attachment(page):
    selectors = ATTACHMENT_ITEMS
    for selector in selectors:
        try:
            if page.locator(selector).count():
                return True
        except Exception:
            pass
    # 不再用页面文本里的 .png 兜底；无法确认时宁可跳过，避免误提交。
    return False


def open_exercise(page, classroom_id, exercise_id):
    url = (
        "https://www.yuketang.cn/v2/web/iframe-exercise/"
        + str(classroom_id)
        + "/"
        + str(exercise_id)
        + "?noLeftMenu=1&is_chapter=1"
    )
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(8000)


def fill_editor_text(page, text="作业截图见附件。"):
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
        page.wait_for_timeout(1500)
    except Exception as exc:
        print(f"  填写正文失败：{exc}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只匹配，不上传")
    ap.add_argument("--attach", action="store_true", help="上传附件，但不提交")
    ap.add_argument("--submit", action="store_true", help="上传后点击提交（谨慎）")
    ap.add_argument("--submit-only", action="store_true", help="只提交已上传附件的匹配作业")
    ap.add_argument("--only", default="", help="只处理指定作业 ID，逗号分隔")
    ap.add_argument("--fallback-ai", action="store_true", help="截图未匹配的作业自动转 AI（仅 --submit 时生效）")
    args = ap.parse_args()
    if not (args.dry_run or args.attach or args.submit_only):
        ap.error("请指定 --dry-run、--attach 或 --submit-only")

    only = {x.strip() for x in args.only.split(",") if x.strip()}
    cleaned = cleanup_profile_edge(PROFILE_DIR)
    if cleaned:
        print(f"已清理占用 profile 的残留 Edge 进程 {cleaned} 个")
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(PROFILE_DIR), channel="msedge", headless=True, no_viewport=True, args=EDGE_ARGS
        )
        page = context.pages[0] if context.pages else context.new_page()
        classroom_id, items = get_homework_items(page)
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
        print(f"截图目录：{SCREENSHOT_DIR}")
        print(f"classroom_id={classroom_id}，作业 {len(items)} 个\n")
        matched = []
        unmatched = []
        for item in items:
            if not item["id"]:
                continue
            if only and item["id"] not in only:
                continue
            shot, note = match_item(item["title"])
            status = "MATCH" if shot else "UNMATCHED"
            print(f"[{status}] {item['id']} {item['title']}  ->  {shot.name if shot else '无匹配'}")
            if shot:
                matched.append((item, shot, note))
            else:
                unmatched.append(item)

        if args.dry_run:
            print(f"\n匹配 {len(matched)} 个，未匹配 {len(items) - len(matched)} 个（未匹配的可用 AI 作业或手动截图）")
            context.close()
            return

        if args.submit_only:
            for item, shot, note in matched:
                if args.only and item["id"] not in only:
                    continue
                print(f"\n打开 {item['id']} {item['title']}，准备提交")
                open_exercise(page, classroom_id, item["id"])
                body = page.inner_text("body")
                if not has_uploaded_attachment(page):
                    print("  没有检测到已上传附件，跳过")
                    continue
                try:
                    current = page.frame_locator(UEDITOR_IFRAME).locator("body").inner_text().strip()
                except Exception:
                    current = ""
                if not current:
                    fill_editor_text(page)
                submit_btn = page.locator(
                    SUBMIT_BUTTON
                ).filter(has_text="提交").first
                if not submit_btn.count():
                    print("  找不到提交按钮，跳过")
                    continue
                if "disabled" in (submit_btn.get_attribute("class") or ""):
                    print("  提交按钮不可用，跳过")
                    continue
                submit_btn.click(timeout=10000)
                page.wait_for_timeout(4000)
                print("  已点击提交，请到作业页确认状态")
            context.close()
            return

        for item, shot, note in matched:
            if args.only and item["id"] not in only:
                continue
            print(f"\n打开 {item['id']} {item['title']}，上传 {shot.name}")
            open_exercise(page, classroom_id, item["id"])
            file_input = page.locator(ATTACHMENT_INPUT).first
            if file_input.count() == 0:
                print("  没有找到附件上传控件，跳过")
                continue
            try:
                file_input.set_input_files(str(shot))
                page.wait_for_timeout(2000)
                fill_editor_text(page)
                page.wait_for_timeout(4000)
                body = page.inner_text("body")
                print("  已设置附件：" + shot.name)
                if args.submit:
                    submit_btn = page.locator(
                        SUBMIT_BUTTON
                    ).filter(has_text="提交").first
                    if submit_btn.count() and "disabled" not in (submit_btn.get_attribute("class") or ""):
                        submit_btn.click(timeout=10000)
                        page.wait_for_timeout(4000)
                        print("  已点击提交，请到作业页确认状态")
                    else:
                        print("  提交按钮不可用，仅上传了附件")
            except Exception as exc:
                print(f"  上传失败：{exc}")
        context.close()

    if args.fallback_ai:
        if not args.submit:
            print("\n未加 --submit，--fallback-ai 不执行；截图上传完成。")
        elif unmatched:
            ids = [x["id"] for x in unmatched if x.get("id")]
            print(f"\n截图未匹配 {len(ids)} 个，转 AI 补答：{','.join(ids)}")
            ai_cmd = [sys.executable, "-X", "utf8", "-u", "homework_ai.py", "--only", ",".join(ids), "--submit"]
            rc = subprocess.run(ai_cmd, cwd=str(BASE_DIR)).returncode
            if rc != 0:
                raise SystemExit(rc)
        else:
            print("\n所有作业都匹配到截图，无需 AI 补答。")


if __name__ == "__main__":
    main()
