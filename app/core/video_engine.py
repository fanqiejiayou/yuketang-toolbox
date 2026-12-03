# -*- coding: utf-8 -*-
"""视频刷课适配器：直接 import yuketang-auto 的 auto 模块，在子进程中执行。"""
import multiprocessing
import os
import sys
from pathlib import Path


def _run_auto(project_dir: str, argv: list, account: str = ""):
    # 子进程里把项目目录放到首位，直接 import 原始 auto 模块
    sys.path.insert(0, project_dir)
    os.chdir(project_dir)
    if account:
        os.environ["YT_ACCOUNT"] = account
    import auto  # noqa: WPS433  (runtime import by design)

    auto.main(argv)


class VideoEngine:
    def __init__(self, project_dir):
        self.project_dir = str(Path(project_dir).resolve())
        self._proc = None

    def start(self, course_name, headless=True, account="default"):
        if self.is_running():
            raise RuntimeError("视频任务已经在运行")
        argv = ["--course", course_name]
        if headless:
            argv.append("--headless")
        self._proc = multiprocessing.Process(
            target=_run_auto, args=(self.project_dir, argv, account), daemon=False
        )
        self._proc.start()
        return self._proc.pid

    def stop(self):
        proc = self._proc
        if proc and proc.is_alive():
            proc.terminate()
            proc.join(timeout=10)
        self._proc = None

    def is_running(self):
        return bool(self._proc and self._proc.is_alive())

    @property
    def pid(self):
        return self._proc.pid if self.is_running() else None
