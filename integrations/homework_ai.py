# -*- coding: utf-8 -*-
"""雨课堂主站课后作业 AI 自动作答（仅文本类“课后作业”）

用法：
    python homework_ai.py --dry-run                 # 只生成答案，不写入不提交
    python homework_ai.py --only 89717773 --submit  # 只做指定作业并提交
    python homework_ai.py --submit                  # 处理所有“课后作业”

注意：提交会消耗作业次数（每题剩余 3 次），请确认后再加 --submit。
"""
import argparse
import html
import os
import json
import re
import time
import unicodedata
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

try:
    from decrypt_problem import Decrypt_problem
except Exception:
    Decrypt_problem = None
from account_paths import EDGE_ARGS, account_dir, cleanup_profile_edge, homework_log, profile_disc
from course_config import get_course_name
from log_utils import rotate_log
from yt_selectors import COURSE_CARD, UNFINISHED_TEXT, SUBJECT_ITEM, PROBLEM_BODY, ITEM_TYPE, SUBMIT_BUTTON, UEDITOR_IFRAME

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "ai_config.json"
ACCOUNT_DIR = account_dir()
PROFILE_DIR = profile_disc()
LOG_FILE = homework_log()
COURSE_NAME = get_course_name()
INDEX_URL = "https://www.yuketang.cn/v2/web/index"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_config():
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def ask_ai(config, question, course_name):
    if question.strip() in ("自我介绍", "自我介绍。") or (
        "自我介绍" in question and len(question.strip()) <= 12
    ):
        prompt = (
            f"请以一名{config.get('student_name') or '大学生'}的口吻，写一篇 200-300 字的自我介绍。"
            "内容包含性格特点、学习方向、兴趣爱好和团队合作，语言自然真诚，不要分点，不要代码，"
            "不要出现“作为一名AI”之类表述。直接输出正文。"
        )
    else:
        prompt = (
            "你是一名中国大学生，正在完成《"
            + course_name
            + "》课程的课后作业。请根据题目要求给出完整、可直接提交的答案。"
            "如果题目要求代码，给出完整可运行的 HTML/CSS/JS 代码并附简短说明；"
            "如果题目要求文字，用中文分段作答。不要使用 Markdown 代码围栏，不要输出思考过程。\n\n"
            "题目：\n"
            + question
        )
    payload = {
        "model": config["model"],
        "messages": [
            {"role": "system", "content": config.get("system_prompt") or "你是一个严谨、务实的大学课程作业助手。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.6,
        "max_tokens": 2000,
    }
    last_error = None
    for attempt in range(1, 4):
        try:
            response = requests.post(
                config["base_url"].rstrip("/") + "/chat/completions",
                headers={
                    "Authorization": "Bearer " + (os.environ.get("AI_API_KEY") or os.environ.get("OPENAI_API_KEY") or config.get("key", "")),
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=360,
            )
            response.raise_for_status()
            data = response.json()
            message = data["choices"][0]["message"]
            answer = (message.get("content") or "").strip()
            if not answer:
                answer = (message.get("reasoning_content") or "").strip()
            answer = re.sub(r"^```[a-zA-Z]*\s*", "", answer)
            answer = re.sub(r"\s*```$", "", answer)
            return answer.strip()
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            last_error = exc
            log(f"AI 请求超时/连接失败，第 {attempt}/3 次重试……")
            time.sleep(5 * attempt)
    raise RuntimeError(f"AI 请求连续失败：{last_error}")


def get_homework_items(page):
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
    match = re.search(r"classroom_id=(\d+)", page.url)
    if match:
        classroom_id = match.group(1)
    items = page.evaluate(
        """() => Array.from(document.querySelectorAll('li.unfinished-study__item'))
            .filter(li => li.innerText.trim().startsWith('作业'))
            .map(li => ({
                id: li.querySelector('[data-title-key]')?.getAttribute('data-title-key'),
                text: li.innerText
            }))"""
    )
    result = []
    for item in items or []:
        lines = [x.strip() for x in item["text"].split("\n") if x.strip()]
        title = lines[2] if len(lines) > 2 else ""
        result.append({"id": item["id"], "title": title, "lines": lines})
    return classroom_id, result


def font_mapping(page):
    html_text = page.content()
    m = re.search(
        r'@font-face\s*\{\s*font-family:\s*"exam-data-decrypt-font";\s*src:\s*url\("([^"]+)"\)',
        html_text,
    )
    if not m:
        return {}
    if Decrypt_problem is None:
        log("未提供可合法分发的字体解密模块，题目文字可能乱码；请自行提供有授权的 decrypt_problem")
        return {}
    decrypt = Decrypt_problem(header={"User-Agent": "Mozilla/5.0"})
    mapping_path = BASE_DIR / "mapping_file.json"
    if not mapping_path.exists():
        log("缺少 mapping_file.json，题目文字可能乱码")
        return {}
    try:
        return decrypt.decrypt_font(m.group(1), str(mapping_path))
    except Exception as exc:
        log(f"字体解密不可用，题目文字可能乱码：{exc}")
        return {}


def decrypt_text(text, mapping):
    if not mapping:
        return text
    decoded = "".join(chr(mapping.get(ord(c), ord(c))) for c in text)
    return unicodedata.normalize("NFKC", decoded)


def process_one(page, classroom_id, item, config, submit=False):
    exercise_id = item["id"]
    url = (
        "https://www.yuketang.cn/v2/web/iframe-exercise/"
        + str(classroom_id)
        + "/"
        + str(exercise_id)
        + "?noLeftMenu=1&is_chapter=1"
    )
    log(f"打开作业 {exercise_id}：{item['title']}")
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    time.sleep(8)
    mapping = font_mapping(page)
    log(f"字体映射 {len(mapping)} 项")
    subject_items = page.locator(SUBJECT_ITEM)
    records = []
    editor_keys = page.evaluate("() => Object.keys((window.UE && window.UE.instants) || {})")

    for i in range(subject_items.count()):
        subject = subject_items.nth(i)
        if subject.locator(PROBLEM_BODY).count() == 0:
            continue
        raw = subject.locator(PROBLEM_BODY).inner_text().strip()
        question = decrypt_text(raw, mapping)
        type_text = ""
        if subject.locator(ITEM_TYPE).count():
            type_text = subject.locator(ITEM_TYPE).inner_text().strip().replace("\n", " ")
        log(f"[{i + 1}] 题目类型：{type_text}")
        log(f"[{i + 1}] 题目全文：{question[:500].replace(chr(10), ' ')}")
        answer = ask_ai(config, question, COURSE_NAME)
        log(f"[{i + 1}] AI 答案（前 300 字）：{answer[:300].replace(chr(10), ' ')}")
        record = {
            "id": exercise_id,
            "title": item["title"],
            "index": i + 1,
            "type": type_text,
            "question": question,
            "answer": answer,
            "submitted": False,
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        if submit:
            html_answer = "".join(
                "<p>" + html.escape(line) + "</p>" for line in answer.split("\n") if line.strip()
            ) or "<p></p>"
            page.evaluate(
                """({key, content}) => {
                    const eds = window.UE.instants || {};
                    const keys = Object.keys(eds);
                    const ed = eds[key] || eds[keys[0]];
                    if (ed) ed.setContent(content);
                }""",
                {"key": editor_keys[i] if i < len(editor_keys) else "", "content": html_answer},
            )
            time.sleep(1)
        records.append(record)

    if submit and records:
        submit_btn = page.locator(
            SUBMIT_BUTTON
        ).filter(has_text="提交").first
        if submit_btn.count() == 0:
            log("找不到提交按钮")
        else:
            before_text = submit_btn.inner_text().strip()
            submit_btn.click(timeout=10000)
            time.sleep(10)
            body_text = page.inner_text("body")
            after_btn = page.locator(
                SUBMIT_BUTTON
            ).filter(has_text="提交").first
            after_text = after_btn.inner_text().strip() if after_btn.count() else ""
            success = (
                "提交成功" in body_text
                or "本题得分" in body_text
                or "未批改" in body_text
                or (after_text and after_text != before_text and "剩余" in after_text)
            )
            if not success:
                for label in ("帮我提交", "仅提交本题", "确定"):
                    btn = page.get_by_text(label, exact=True)
                    if btn.count():
                        try:
                            btn.first.click(timeout=3000)
                            time.sleep(3)
                            if (
                                "提交成功" in page.inner_text("body")
                                or "本题得分" in page.inner_text("body")
                                or "未批改" in page.inner_text("body")
                            ):
                                success = True
                                break
                        except Exception:
                            pass
            for record in records:
                record["submitted"] = success
            if success:
                log(f"作业 {exercise_id} 提交成功，共 {len(records)} 题")
            else:
                log(f"作业 {exercise_id} 提交状态未确认，请检查")

    with open(LOG_FILE, "a", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return len(records)

def main():
    rotate_log(LOG_FILE)
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="", help="只处理指定作业 ID，逗号分隔")
    parser.add_argument("--submit", action="store_true", help="真正写入并提交（默认只生成答案）")
    parser.add_argument("--dry-run", action="store_true", help="只生成答案，不提交（默认行为）")
    parser.add_argument("--all", action="store_true", help="包含所有作业（默认只处理课后作业）")
    args = parser.parse_args()

    config = load_config()
    only_ids = {x.strip() for x in args.only.split(",") if x.strip()}
    if not PROFILE_DIR.exists():
        raise SystemExit(f"缺少登录 profile：{PROFILE_DIR}")
    cleaned = cleanup_profile_edge(PROFILE_DIR)
    if cleaned:
        log(f"已清理占用 profile 的残留 Edge 进程 {cleaned} 个")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(PROFILE_DIR), channel="msedge", headless=True, no_viewport=True, args=EDGE_ARGS
        )
        page = context.pages[0] if context.pages else context.new_page()
        classroom_id, items = get_homework_items(page)
        existing_ids = {item["id"] for item in items}
        for only_id in only_ids:
            if only_id not in existing_ids:
                items.append({"id": only_id, "title": "课后作业", "lines": []})
        log(f"classroom_id={classroom_id}，共 {len(items)} 个作业")
        for item in items:
            if not item["id"]:
                continue
            if only_ids and item["id"] not in only_ids:
                continue
            if not args.all and item["title"] != "课后作业":
                log(f"跳过非课后作业：{item['id']} {item['title']}")
                continue
            process_one(page, classroom_id, item, config, submit=args.submit)
        context.close()


if __name__ == "__main__":
    main()
