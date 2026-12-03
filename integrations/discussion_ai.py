# -*- coding: utf-8 -*-
"""雨课堂主站讨论区 AI 自动发帖

用法：
    python discussion_ai.py --dry-run
    python discussion_ai.py --only 89717787 --submit
    python discussion_ai.py --submit
"""
import argparse
import json
import os
import re
import time
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

from account_paths import EDGE_ARGS, account_dir, cleanup_profile_edge, discussion_log, profile_disc
from course_config import get_course_name
from log_utils import rotate_log
from yt_selectors import COURSE_CARD, UNFINISHED_TEXT

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "ai_config.json"
ACCOUNT_DIR = account_dir()
PROFILE_DIR = profile_disc()
LOG_FILE = discussion_log()
COURSE_NAME = get_course_name()
INDEX_URL = "https://www.yuketang.cn/v2/web/index"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_config():
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def ask_ai(config, topic):
    prompt = (
        "你是一名中国大学生，请针对下面这个课堂讨论题，用自然的口吻写一段 80-150 字的观点。"
        "要求：有自己的理解，最好举一个简单例子；不要分点，不要用“首先/其次/最后”，不要有 AI 腔，"
        "不要输出思考过程，直接输出正文。\n\n讨论题：" + topic
    )
    payload = {
        "model": config["model"],
        "messages": [
            {"role": "system", "content": config.get("system_prompt") or "你是一个乐于参与课堂讨论的软件工程专业学生。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.7,
        "max_tokens": 800,
    }
    last = None
    for attempt in range(1, 4):
        try:
            r = requests.post(
                config["base_url"].rstrip("/") + "/chat/completions",
                headers={"Authorization": "Bearer " + (os.environ.get("AI_API_KEY") or os.environ.get("OPENAI_API_KEY") or config.get("key", "")), "Content-Type": "application/json"},
                json=payload,
                timeout=180,
            )
            r.raise_for_status()
            msg = r.json()["choices"][0]["message"]
            text = (msg.get("content") or msg.get("reasoning_content") or "").strip()
            text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
            text = re.sub(r"\s*```$", "", text)
            return text
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            last = exc
            log(f"AI 请求失败，第 {attempt}/3 次重试……")
            time.sleep(3 * attempt)
    raise RuntimeError(f"AI 请求连续失败：{last}")


def get_discussions(page):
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
    classroom_id = None
    m = re.search(r"classroom_id=(\d+)", page.url)
    if m:
        classroom_id = m.group(1)
    raw = page.evaluate(
        """() => Array.from(document.querySelectorAll('li.unfinished-study__item'))
            .filter(li => li.innerText.trim().startsWith('讨论'))
            .map(li => ({
                id: li.querySelector('[data-title-key]')?.getAttribute('data-title-key'),
                text: li.innerText
            }))"""
    )
    out = []
    for item in raw or []:
        lines = [x.strip() for x in item["text"].split("\n") if x.strip()]
        title = lines[2] if len(lines) > 2 else ""
        out.append({"id": item["id"], "title": title, "lines": lines})
    return classroom_id, out


def process_one(page, classroom_id, item, config, submit=False):
    url = (
        "https://www.yuketang.cn/ai-workspace/lms-graph/"
        + str(classroom_id)
        + "/forum/"
        + str(item["id"])
        + "?node_id=0&is_chapter=1"
    )
    log(f"打开讨论 {item['id']}：{item['title']}")
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    time.sleep(8)
    topic = ""
    paragraphs = page.locator("p")
    for i in range(min(paragraphs.count(), 10)):
        text = paragraphs.nth(i).inner_text().strip()
        if len(text) >= 8:
            topic = text
            break
    log(f"讨论题：{topic}")
    answer = ask_ai(config, topic)
    log(f"AI 观点：{answer[:500]}")
    record = {
        "id": item["id"],
        "title": item["title"],
        "topic": topic,
        "answer": answer,
        "submitted": False,
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    if submit:
        textarea = page.locator("textarea.el-textarea__inner:visible").first
        textarea.click()
        textarea.fill(answer)
        time.sleep(1)
        textarea.press("Enter")
        time.sleep(4)
        body = page.inner_text("body")
        # 发送成功后输入框通常会被清空
        try:
            remaining = textarea.input_value()
        except Exception:
            remaining = ""
        if "已发言" in body or not remaining.strip():
            record["submitted"] = True
            log(f"讨论 {item['id']} 已发送")
        else:
            log(f"讨论 {item['id']} 发送状态未确认，请检查")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def main():
    rotate_log(LOG_FILE)
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="")
    parser.add_argument("--submit", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="只生成内容，不提交（默认行为）")
    args = parser.parse_args()
    config = load_config()
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    cleaned = cleanup_profile_edge(PROFILE_DIR)
    if cleaned:
        log(f"已清理占用 profile 的残留 Edge 进程 {cleaned} 个")
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(PROFILE_DIR), channel="msedge", headless=True, no_viewport=True, args=EDGE_ARGS
        )
        page = context.pages[0] if context.pages else context.new_page()
        classroom_id, items = get_discussions(page)
        log(f"classroom_id={classroom_id}，共 {len(items)} 个讨论")
        for item in items:
            if only and item["id"] not in only:
                continue
            process_one(page, classroom_id, item, config, submit=args.submit)
        context.close()


if __name__ == "__main__":
    main()
