# -*- coding: utf-8 -*-
"""GUI 子进程公共封装：启动、读取日志、结束、停止进程树。"""
import os
import subprocess
import threading


class ProcessRunner:
    def __init__(self, log_callback, on_exit=None):
        self._log = log_callback
        self._on_exit = on_exit
        self._proc = None
        self._thread = None

    def is_running(self):
        return bool(self._proc and self._proc.poll() is None)

    @property
    def pid(self):
        return self._proc.pid if self._proc else None

    def start(self, cmd, cwd, env):
        if self.is_running():
            raise RuntimeError("任务已经在运行")
        self._proc = subprocess.Popen(
            cmd,
            cwd=cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        self._thread = threading.Thread(target=self._pump, args=(self._proc,), daemon=True)
        self._thread.start()

    def _pump(self, proc):
        try:
            for line in proc.stdout:
                self._log(line)
        finally:
            code = proc.wait()
            if self._on_exit:
                self._on_exit(code)

    def stop(self):
        proc = self._proc
        if not proc or proc.poll() is not None:
            return False
        try:
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                capture_output=True,
            )
        except Exception:
            pass
        self._proc = None
        return True