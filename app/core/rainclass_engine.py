# -*- coding: utf-8 -*-
"""随堂测试/签到适配器：直接 import Rainclass_Assistant 的 main.run_app()。"""
import multiprocessing
import os
import sys
from pathlib import Path


def _run_rainclass(project_dir: str):
    sys.path.insert(0, project_dir)
    os.chdir(project_dir)
    import main as rain_main  # noqa: WPS433  (runtime import by design)

    rain_main.run_app()


class RainclassEngine:
    def __init__(self, project_dir):
        self.project_dir = str(Path(project_dir).resolve())
        self._proc = None

    def start(self):
        if self.is_running():
            raise RuntimeError("随堂测试助手已经在运行")
        self._proc = multiprocessing.Process(
            target=_run_rainclass, args=(self.project_dir,), daemon=False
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
