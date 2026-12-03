# -*- coding: utf-8 -*-
"""网课全流程编排：视频 → 课件 → 图文 → 讨论 → 作业。

支持单步：video / courseware / tuwen / discussion / screenshot / ai / homework
默认只执行不提交；加 --submit 才提交作业/讨论。
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

from course_config import get_course_name

BASE_DIR = Path(__file__).resolve().parent
PYTHON = sys.executable


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def run(cmd, stage):
    log(f"开始 {stage}：{' '.join(cmd)}")
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run(cmd, cwd=str(BASE_DIR), env=env)
    log(f"结束 {stage}，exit code={p.returncode}")
    return p.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["all", "video", "courseware", "tuwen", "discussion", "screenshot", "ai", "homework"], default="all")
    ap.add_argument("--course", default=get_course_name())
    ap.add_argument("--submit", action="store_true", help="作业/讨论真正提交")
    ap.add_argument("--dwell", type=float, default=1.0)
    args = ap.parse_args()
    os.environ["YT_COURSE"] = args.course

    stages = ["video", "courseware", "tuwen", "discussion", "homework"] if args.stage == "all" else [args.stage]
    results = {}
    for stage in stages:
        if stage == "video":
            results[stage] = run([PYTHON, "-X", "utf8", "-u", "auto.py", "--course", args.course], stage)
        elif stage == "courseware":
            cmd = [PYTHON, "-X", "utf8", "-u", "courseware_helper.py", "--dwell", str(args.dwell)]
            if args.submit:
                cmd.append("--submit")
            results[stage] = run(cmd, stage)
        elif stage == "tuwen":
            results[stage] = run([PYTHON, "-X", "utf8", "-u", "tuwen_helper.py", "--dwell", str(args.dwell)], stage)
        elif stage == "discussion":
            cmd = [PYTHON, "-X", "utf8", "-u", "discussion_ai.py"]
            if args.submit:
                cmd.append("--submit")
            results[stage] = run(cmd, stage)
        elif stage == "screenshot":
            cmd = [PYTHON, "-X", "utf8", "-u", "homework_upload.py", "--attach"]
            if args.submit:
                cmd.append("--submit")
            results[stage] = run(cmd, "作业-截图")
        elif stage == "ai":
            cmd = [PYTHON, "-X", "utf8", "-u", "homework_ai.py"]
            if args.submit:
                cmd.append("--submit")
            results[stage] = run(cmd, "作业-AI")
        elif stage == "homework":
            upload_cmd = [PYTHON, "-X", "utf8", "-u", "homework_upload.py", "--attach"]
            if args.submit:
                upload_cmd.append("--submit")
            results[stage] = run(upload_cmd, "作业-截图")
            if results[stage] == 0:
                ai_cmd = [PYTHON, "-X", "utf8", "-u", "homework_ai.py"]
                if args.submit:
                    ai_cmd.append("--submit")
                results[stage] = run(ai_cmd, "作业-AI")
        if results.get(stage, 0) != 0:
            log(f"阶段失败，停止后续阶段：{stage}")
            break
    log("全流程汇总：" + ", ".join(f"{k}={v}" for k, v in results.items()))
    return 0 if results and all(v == 0 for v in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
