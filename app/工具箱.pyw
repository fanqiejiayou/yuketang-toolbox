# -*- coding: utf-8 -*-
"""网课工具箱 - 统一控制台

把现有几个可用成品统一到一个桌面窗口里：
1. 雨课堂视频刷课（yuketang-auto，Playwright + Edge）
2. 雨课堂随堂测试/签到（Rainclass_Assistant）
3. 通用刷课脚本（courseauto 油猴脚本）
4. 多平台助手（鸿鹄易学安装包）
5. OCS 网课助手桌面端
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from core import RainclassEngine, VideoEngine

try:
    import psutil
except Exception:  # pragma: no cover
    psutil = None

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config.json"

DEFAULT_CONFIG = {
    "python": sys.executable,
    "pythonw": str(Path(sys.executable).with_name("pythonw.exe")),
    "yuketang_dir": "upstream/yuketang-auto",
    "rainclass_dir": "upstream/Rainclass_Assistant",
    "course_name": "Web前端开发技术与实践",
    "ocs_exe": "",
    "honghue_exe": "",
    "ocs_installer": "",
    "honghue_installer": "",
    "courseauto_userscript": "",
    "ocs_userscript": "",
}

COLORS = {
    "bg": "#F4F7FC",
    "header": "#1E2A44",
    "header_sub": "#B9C7E4",
    "card": "#FFFFFF",
    "border": "#DDE5F1",
    "text": "#1F2937",
    "muted": "#64748B",
    "accent": "#3B6EF6",
    "danger": "#D9534F",
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg


def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def open_path(path):
    path = str(path)
    if not os.path.exists(path):
        messagebox.showwarning("文件不存在", "路径不存在：\n" + path)
        return
    os.startfile(path)


def open_url(url):
    webbrowser.open(url)


class Toolbox(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.current_account = "default"
        self.account_display_map = {"default": "默认账号"}
        self.video_proc = None
        self.video_engine = VideoEngine(self.cfg["yuketang_dir"])
        self.rainclass_engine = RainclassEngine(self.cfg["rainclass_dir"])
        self.hw_proc = None
        self.flow_proc = None
        self.tp_proc = None
        self.account_proc = None
        self.last_log_text = ""
        self._tick = 0
        self.title("网课工具箱 - 统一控制台")
        self.geometry("1040x760")
        self.minsize(900, 640)
        self.configure(bg=COLORS["bg"])
        self.option_add("*Font", ("Microsoft YaHei UI", 10))
        self._build_ui()
        self.after(1500, self.refresh_video_status)

    # ---------------- UI ----------------
    def python_exe(self):
        """把配置里的 python 路径解析成绝对路径，便携版可随目录移动。"""
        raw = self.cfg.get("python") or sys.executable
        p = Path(raw)
        if p.is_absolute():
            return str(p)
        for base in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
            cand = base / p
            if cand.exists():
                return str(cand)
        return str(p)

    def _build_ui(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TFrame", background=COLORS["card"])
        style.configure("TLabel", background=COLORS["card"], foreground=COLORS["text"])
        style.configure("Sub.TLabel", foreground=COLORS["muted"], background=COLORS["card"])
        style.configure("Title.TLabel", font=("Microsoft YaHei UI", 18, "bold"), background=COLORS["card"], foreground=COLORS["text"])
        style.configure("Section.TLabelframe", background=COLORS["card"], bordercolor=COLORS["border"], relief="solid", borderwidth=1)
        style.configure("Section.TLabelframe.Label", font=("Microsoft YaHei UI", 11, "bold"), background=COLORS["card"], foreground=COLORS["text"])
        style.configure("TNotebook", background=COLORS["bg"], borderwidth=0)
        style.configure("TNotebook.Tab", padding=(20, 9), font=("Microsoft YaHei UI", 10, "bold"), background="#E7EDF8")
        style.map("TNotebook.Tab", background=[("selected", COLORS["card"])], foreground=[("selected", COLORS["accent"])])
        style.configure("TButton", padding=(12, 6), font=("Microsoft YaHei UI", 9))
        style.configure("Accent.TButton", background=COLORS["accent"], foreground="#FFFFFF", borderwidth=0, padding=(14, 7))
        style.map("Accent.TButton", background=[("active", "#2F5BCC"), ("pressed", "#2A4FB3")])
        style.configure("Danger.TButton", background=COLORS["danger"], foreground="#FFFFFF", borderwidth=0, padding=(14, 7))
        style.map("Danger.TButton", background=[("active", "#B94340")])
        style.configure("Ghost.TButton", background=COLORS["card"], foreground=COLORS["text"], bordercolor=COLORS["border"], padding=(12, 6))

        header = tk.Frame(self, bg=COLORS["header"], height=92)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="网课工具箱", bg=COLORS["header"], fg="#FFFFFF", font=("Microsoft YaHei UI", 22, "bold")).pack(side="left", padx=24)
        tk.Label(
            header,
            text="统一入口：雨课堂视频 / 随堂测试 / 作业截图 / 通用脚本 / 鸿鹄易学 / OCS",
            bg=COLORS["header"],
            fg=COLORS["header_sub"],
            font=("Microsoft YaHei UI", 10),
        ).pack(side="left", padx=6, pady=(14, 0))
        tk.Label(header, text="本地控制台", bg=COLORS["header"], fg="#7FA4FF", font=("Microsoft YaHei UI", 10, "bold")).pack(side="right", padx=24)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=16, pady=12)
        self._build_video_tab()
        self._build_rainclass_tab()
        self._build_homework_tab()
        self._build_workflow_tab()
        self._build_third_party_tab()
        self._build_account_tab()
        self._build_general_tab()
        self._build_settings_tab()

        self.status_var = tk.StringVar(value="就绪")
        status = tk.Frame(self, bg="#E8EEF9", height=28)
        status.pack(fill="x")
        status.pack_propagate(False)
        tk.Label(status, textvariable=self.status_var, bg="#E8EEF9", fg=COLORS["muted"], font=("Microsoft YaHei UI", 9)).pack(side="left", padx=16)

    def _build_video_tab(self):
        tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab, text="雨课堂视频")

        info = ttk.LabelFrame(tab, text="刷课状态", padding=10, style="Section.TLabelframe")
        info.pack(fill="x")
        self.video_status_var = tk.StringVar(value="状态：未运行")
        self.video_progress_var = tk.StringVar(value="课程：" + self.cfg.get("course_name", ""))
        self.current_video_var = tk.StringVar(value="当前视频：—")
        self.conflict_var = tk.StringVar(value="其他自动化：检测中…")
        ttk.Label(info, textvariable=self.video_status_var, font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w")
        ttk.Label(info, textvariable=self.video_progress_var).pack(anchor="w", pady=(4, 0))
        ttk.Label(info, textvariable=self.current_video_var).pack(anchor="w", pady=(2, 0))
        ttk.Label(info, textvariable=self.conflict_var).pack(anchor="w", pady=(2, 0))

        btns = ttk.Frame(tab, padding=(0, 10))
        btns.pack(fill="x")
        ttk.Button(btns, text="开始 / 继续刷课", style="Accent.TButton", command=self.start_video).pack(side="left")
        ttk.Button(btns, text="停止刷课", style="Danger.TButton", command=self.stop_video).pack(side="left", padx=8)
        ttk.Button(btns, text="打开实时日志文件", command=lambda: open_path(self.account_root() / "log.txt")).pack(side="left")
        ttk.Button(btns, text="打开项目目录", command=lambda: open_path(self.cfg["yuketang_dir"])).pack(side="left", padx=8)
        ttk.Button(btns, text="刷新", command=self.refresh_video_status).pack(side="left")

        ttk.Label(tab, text="最近日志（自动刷新）", style="Sub.TLabel").pack(anchor="w", pady=(6, 2))
        self.log_box = scrolledtext.ScrolledText(
            tab, height=18, wrap="none", font=("Consolas", 9),
            bg="#0F172A", fg="#D1D5DB", insertbackground="#FFFFFF", borderwidth=0,
        )
        self.log_box.pack(fill="both", expand=True)
        self.log_box.configure(state="disabled")

    def _build_rainclass_tab(self):
        tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab, text="随堂测试 / 签到")

        box = ttk.LabelFrame(tab, text="Rainclass_Assistant", padding=12, style="Section.TLabelframe")
        box.pack(fill="x")
        ttk.Label(
            box,
            text="雨课堂随堂测试、自动答题、签到辅助（Playwright + Edge）。\n启动后是一个独立窗口，登录和设置按它自己的界面操作。",
            justify="left",
        ).pack(anchor="w")
        ttk.Label(box, text="项目路径：" + self.cfg["rainclass_dir"], style="Sub.TLabel").pack(anchor="w", pady=(8, 0))

        btns = ttk.Frame(tab, padding=(0, 10))
        btns.pack(fill="x")
        ttk.Button(btns, text="启动雨课堂自动助手", style="Accent.TButton", command=self.start_rainclass).pack(side="left")
        ttk.Button(btns, text="停止随堂助手", command=self.stop_rainclass).pack(side="left", padx=8)
        ttk.Button(btns, text="打开项目目录", command=lambda: open_path(self.cfg["rainclass_dir"])).pack(side="left")
        ttk.Button(btns, text="检查依赖", command=self.check_rainclass_deps).pack(side="left", padx=8)

        tips = ttk.LabelFrame(tab, text="说明", padding=12, style="Section.TLabelframe")
        tips.pack(fill="both", expand=True, pady=(8, 0))
        ttk.Label(
            tips,
            text=(
                "1. 首次使用先在它自己的设置里获取登录 Cookies。\n"
                "2. 它主要处理“随堂测试/签到”，不负责刷视频；视频请用“雨课堂视频”页。\n"
                "3. 如果启动报缺少 customtkinter，点“检查依赖”按提示安装。"
            ),
            justify="left",
        ).pack(anchor="w")

    def _build_homework_tab(self):
        tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab, text="作业 / AI")

        box = ttk.LabelFrame(tab, text="截图匹配 / 上传 / 提交", padding=10, style="Section.TLabelframe")
        box.pack(fill="x")
        ttk.Label(
            box,
            text=(
                "读取雨课堂作业列表，按作业标题匹配“整理版/截图”里的对照图。\n"
                "建议顺序：预览匹配 → 上传附件（不提交）→ 检查无误后点“只提交已上传”。"
            ),
            justify="left",
        ).pack(anchor="w")

        btns = ttk.Frame(tab, padding=(0, 10))
        btns.pack(fill="x")
        ttk.Button(btns, text="预览匹配", style="Ghost.TButton", command=lambda: self.run_homework_upload(["--dry-run"])).pack(side="left")
        ttk.Button(btns, text="上传附件（不提交）", style="Ghost.TButton", command=lambda: self.run_homework_upload(["--attach"])).pack(side="left", padx=8)
        ttk.Button(btns, text="只提交已上传", style="Accent.TButton", command=lambda: self.run_homework_upload(["--submit-only"])).pack(side="left")
        ttk.Button(btns, text="上传并提交", style="Danger.TButton", command=self.confirm_submit_homework).pack(side="left", padx=8)

        ai_box = ttk.LabelFrame(tab, text="AI 文本作业（课后作业）", padding=10, style="Section.TLabelframe")
        ai_box.pack(fill="x", pady=(0, 8))
        self.homework_ai_label = ttk.Label(
            ai_box,
            text="自动读取课后作业题目，用 AI 生成答案并填写到编辑器。当前接口：" + self.ai_model_summary(),
            style="Sub.TLabel",
        )
        self.homework_ai_label.pack(anchor="w")
        ai_row = ttk.Frame(ai_box)
        ai_row.pack(fill="x", pady=(8, 0))
        ttk.Button(ai_row, text="生成答案（不提交）", style="Ghost.TButton", command=lambda: self.run_homework_ai([])).pack(side="left")
        ttk.Button(ai_row, text="AI 作答并提交", style="Danger.TButton", command=self.confirm_ai_submit).pack(side="left", padx=8)
        ttk.Button(ai_row, text="刷新配置", style="Ghost.TButton", command=lambda: self.homework_ai_label.configure(text="当前 AI：" + self.ai_model_summary())).pack(side="left")

        self.decrypt_var = tk.StringVar(value=self.decrypt_status())
        ttk.Label(
            tab, textvariable=self.decrypt_var, foreground="#C62828",
            font=("Microsoft YaHei UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        single_box = ttk.LabelFrame(tab, text="单步学习任务（不提交）", padding=10, style="Section.TLabelframe")
        single_box.pack(fill="x", pady=(0, 8))
        ttk.Label(single_box, text="从当前账号单独执行视频、课件或图文任务；日志在“全流程”页。", style="Sub.TLabel").pack(anchor="w")
        single_row = ttk.Frame(single_box)
        single_row.pack(fill="x", pady=(8, 0))
        ttk.Button(single_row, text="仅视频", style="Ghost.TButton", command=lambda: self.run_flow(["--stage", "video"])).pack(side="left")
        ttk.Button(single_row, text="仅课件", style="Accent.TButton", command=lambda: self.run_flow(["--stage", "courseware"])).pack(side="left", padx=8)
        ttk.Button(single_row, text="仅课件（提交）", style="Danger.TButton", command=lambda: self.run_flow(["--stage", "courseware", "--submit"])).pack(side="left")
        ttk.Button(single_row, text="仅图文", style="Accent.TButton", command=lambda: self.run_flow(["--stage", "tuwen"])).pack(side="left", padx=8)

        ttk.Label(tab, text="执行日志", style="Sub.TLabel").pack(anchor="w", pady=(4, 2))
        self.hw_log = scrolledtext.ScrolledText(
            tab, height=14, wrap="word", font=("Consolas", 9),
            bg="#0F172A", fg="#D1D5DB", insertbackground="#FFFFFF", borderwidth=0,
        )
        self.hw_log.pack(fill="both", expand=True)
        self.hw_log.configure(state="disabled")

    def ai_model_summary(self):
        try:
            data = json.loads((Path(self.cfg["yuketang_dir"]) / "ai_config.json").read_text(encoding="utf-8"))
            return f"{data.get('base_url', '')} / {data.get('model', '')}"
        except Exception:
            return "未配置"

    def decrypt_status(self):
        mapping = Path(self.cfg["yuketang_dir"]) / "mapping_file.json"
        if not mapping.exists() or mapping.stat().st_size < 100:
            return "字体解密：未配置（作业题目可能乱码；有授权实现可覆盖 decrypt_problem.py，见 docs/decrypt-extension.md）"
        return "字体解密：已配置（如题目仍乱码请检查实现）"

    def confirm_submit_homework(self):
        if messagebox.askyesno(
            "确认提交",
            "这会重新上传附件并点击“提交”，提交后可能无法撤回。\n确定继续吗？",
        ):
            self.run_homework_upload(["--attach", "--submit"])

    def confirm_ai_submit(self):
        if messagebox.askyesno(
            "确认提交",
            "这会用 AI 生成答案并直接提交，提交后可能无法撤回。\n确定继续吗？",
        ):
            self.run_homework_ai(["--submit"])

    def run_homework_upload(self, extra_args):
        self._run_homework_script("homework_upload.py", extra_args)

    def run_homework_ai(self, extra_args):
        self._run_homework_script("homework_ai.py", extra_args)

    def _run_homework_script(self, script_name, extra_args):
        if self.hw_proc and self.hw_proc.poll() is None:
            messagebox.showinfo("正在运行", "上一个作业任务还在执行，请等它结束")
            return
        yt = Path(self.cfg["yuketang_dir"])
        script = yt / script_name
        if not script.exists():
            messagebox.showerror("找不到脚本", "找不到：" + str(script))
            return
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["YT_ACCOUNT"] = self.current_account
        env["YT_COURSE"] = self.cfg.get("course_name", "")
        cmd = [self.python_exe(), "-X", "utf8", "-u", script_name] + extra_args
        self._append_hw_log("\n$ " + " ".join(cmd) + "\n")
        try:
            self.hw_proc = subprocess.Popen(
                cmd, cwd=str(yt), env=env,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
            )
        except Exception as exc:
            messagebox.showerror("启动失败", str(exc))
            return
        threading.Thread(target=self._pump_hw_output, args=(self.hw_proc,), daemon=True).start()

    def _pump_hw_output(self, proc):
        try:
            for line in proc.stdout:
                self._append_hw_log(line)
        finally:
            code = proc.wait()
            self._append_hw_log(f"\n[进程结束，exit code={code}]\n")

    def _append_hw_log(self, text):
        def do_append():
            self.hw_log.configure(state="normal")
            self.hw_log.insert("end", text)
            self.hw_log.see("end")
            self.hw_log.configure(state="disabled")
        try:
            self.after(0, do_append)
        except Exception:
            pass

    def _build_workflow_tab(self):
        tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab, text="全流程")

        box = ttk.LabelFrame(tab, text="视频 → 课件 → 图文 → 讨论 → 作业", padding=10, style="Section.TLabelframe")
        box.pack(fill="x")
        ttk.Label(
            box,
            text=(
                "按顺序跑完整流程；作业/讨论是否提交由按钮决定。\n"
                "首次使用请先在“雨课堂视频”页点开始，或运行 yuketang-auto\\首次登录.bat 扫码登录。"
            ),
            justify="left",
        ).pack(anchor="w")

        status_row = ttk.Frame(tab, padding=(0, 8, 0, 0))
        status_row.pack(fill="x")
        ttk.Label(status_row, text="运行状态：", style="Sub.TLabel").pack(side="left")
        self.flow_status_var = tk.StringVar(value="未运行")
        self.flow_status_label = ttk.Label(
            status_row, textvariable=self.flow_status_var,
            font=("Microsoft YaHei UI", 10, "bold"), foreground="#64748B",
        )
        self.flow_status_label.pack(side="left")

        row = ttk.Frame(tab, padding=(0, 10))
        row.pack(fill="x")
        ttk.Button(row, text="一键全流程（含提交）", style="Danger.TButton", command=lambda: self.run_flow(["--submit"])).pack(side="left")
        ttk.Button(row, text="仅截图作业（提交）", style="Danger.TButton", command=lambda: self.run_flow(["--stage", "screenshot", "--submit"])).pack(side="left", padx=8)
        ttk.Button(row, text="仅 AI 作业（提交）", style="Danger.TButton", command=lambda: self.run_flow(["--stage", "ai", "--submit"])).pack(side="left")
        ttk.Button(row, text="仅讨论（提交）", style="Danger.TButton", command=lambda: self.run_flow(["--stage", "discussion", "--submit"])).pack(side="left", padx=8)
        ttk.Button(row, text="停止", style="Danger.TButton", command=self.stop_flow).pack(side="left")

        ttk.Label(tab, text="全流程日志", style="Sub.TLabel").pack(anchor="w", pady=(4, 2))
        self.flow_log = scrolledtext.ScrolledText(
            tab, height=20, wrap="word", font=("Consolas", 9),
            bg="#0F172A", fg="#D1D5DB", insertbackground="#FFFFFF", borderwidth=0,
        )
        self.flow_log.pack(fill="both", expand=True)
        self.flow_log.configure(state="disabled")

    def _set_flow_status(self, text, color="#64748B"):
        def do_set():
            self.flow_status_var.set(text)
            self.flow_status_label.configure(foreground=color)
        try:
            self.after(0, do_set)
        except Exception:
            pass

    def run_flow(self, extra_args):
        if self.flow_proc and self.flow_proc.poll() is None:
            messagebox.showinfo("正在运行", "全流程任务还在执行，请等它结束")
            return
        yt = Path(self.cfg["yuketang_dir"])
        script = yt / "full_workflow.py"
        if not script.exists():
            messagebox.showerror("找不到脚本", "找不到：" + str(script))
            return
        cmd = [self.python_exe(), "-X", "utf8", "-u", "full_workflow.py", "--course", self.cfg.get("course_name", "")] + extra_args
        self._append_flow_log("\n$ " + " ".join(cmd) + "\n")
        self._set_flow_status("启动中…（账号：" + self.current_account + "）", "#B26A00")
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["YT_ACCOUNT"] = self.current_account
        try:
            self.flow_proc = subprocess.Popen(
                cmd, cwd=str(yt), env=env,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
            )
        except Exception as exc:
            messagebox.showerror("启动失败", str(exc))
            self._set_flow_status("启动失败", "#C62828")
            return
        self._set_flow_status("运行中（账号：" + self.current_account + "）", "#2F5BCC")
        threading.Thread(target=self._pump_flow_output, args=(self.flow_proc,), daemon=True).start()

    def stop_flow(self):
        proc = self.flow_proc
        if not proc or proc.poll() is not None:
            self._set_flow_status("未运行", "#64748B")
            return
        try:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        except Exception as exc:
            self._append_flow_log(f"\n[停止失败：{exc}]\n")
        self._append_flow_log("\n[用户停止了全流程]\n")
        self._set_flow_status("已停止", "#C62828")
        self.flow_proc = None

    def _pump_flow_output(self, proc):
        stage_names = {
            "video": "视频", "courseware": "课件", "tuwen": "图文",
            "discussion": "讨论", "screenshot": "截图作业",
            "ai": "AI 作业", "homework": "作业",
        }
        try:
            for line in proc.stdout:
                self._append_flow_log(line)
                for key, label in stage_names.items():
                    if f"开始 {key}" in line:
                        self._set_flow_status(f"运行中 · 正在跑{label}", "#2F5BCC")
                    elif f"结束 {key}" in line:
                        self._set_flow_status(f"运行中 · {label}完成", "#2F5BCC")
                if "阶段失败，停止后续阶段" in line:
                    self._set_flow_status("运行中 · 有阶段失败", "#C62828")
        finally:
            code = proc.wait()
            self._append_flow_log(f"\n[全流程结束，exit code={code}]\n")
            self._set_flow_status(
                "已完成" if code == 0 else f"已结束（exit {code}）",
                "#2E7D32" if code == 0 else "#C62828",
            )

    def _append_flow_log(self, text):
        def do_append():
            self.flow_log.configure(state="normal")
            self.flow_log.insert("end", text)
            self.flow_log.see("end")
            self.flow_log.configure(state="disabled")
        try:
            self.after(0, do_append)
        except Exception:
            pass

    def _build_third_party_tab(self):
        tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab, text="第三方联动")

        box = ttk.LabelFrame(tab, text="OCS Desktop / 鸿鹄易学 登录态联动", padding=10, style="Section.TLabelframe")
        box.pack(fill="x")
        ttk.Label(
            box,
            text=(
                "这两个是 Electron 应用，运行时会锁住自己的 Cookies 数据库。\n"
                "导出/导入前请先完全退出对应应用；导入目标是雨课堂工作台的 edge_profile_disc。"
            ),
            justify="left",
        ).pack(anchor="w")

        row1 = ttk.Frame(tab, padding=(0, 8))
        row1.pack(fill="x")
        ttk.Button(row1, text="扫描 OCS 状态", style="Ghost.TButton", command=lambda: self.run_bridge(["--app", "ocs", "--status"])).pack(side="left")
        ttk.Button(row1, text="导出 OCS Cookie", style="Accent.TButton", command=lambda: self.run_bridge(["--app", "ocs", "--export"])).pack(side="left", padx=6)
        ttk.Button(row1, text="导入 OCS → 雨课堂", style="Danger.TButton", command=lambda: self.run_bridge(["--app", "ocs", "--export", "--import-profile"])).pack(side="left")
        ttk.Button(row1, text="工作台 → OCS", style="Accent.TButton", command=lambda: self.run_bridge(["--app", "ocs", "--sync-to-app"])).pack(side="left", padx=6)
        ttk.Button(row1, text="启动 OCS", command=lambda: self.launch_app("ocs_exe")).pack(side="left", padx=6)

        row2 = ttk.Frame(tab, padding=(0, 0))
        row2.pack(fill="x")
        ttk.Button(row2, text="扫描鸿鹄状态", style="Ghost.TButton", command=lambda: self.run_bridge(["--app", "honghue", "--status"])).pack(side="left")
        ttk.Button(row2, text="导出鸿鹄 Cookie", style="Accent.TButton", command=lambda: self.run_bridge(["--app", "honghue", "--export"])).pack(side="left", padx=6)
        ttk.Button(row2, text="导入鸿鹄 → 雨课堂", style="Danger.TButton", command=lambda: self.run_bridge(["--app", "honghue", "--export", "--import-profile"])).pack(side="left")
        ttk.Button(row2, text="工作台 → 鸿鹄", style="Accent.TButton", command=lambda: self.run_bridge(["--app", "honghue", "--sync-to-app"])).pack(side="left", padx=6)
        ttk.Button(row2, text="启动鸿鹄", command=lambda: self.launch_app("honghue_exe")).pack(side="left", padx=6)

        ttk.Label(tab, text="联动日志", style="Sub.TLabel").pack(anchor="w", pady=(10, 2))
        self.tp_log = scrolledtext.ScrolledText(
            tab, height=18, wrap="word", font=("Consolas", 9),
            bg="#0F172A", fg="#D1D5DB", insertbackground="#FFFFFF", borderwidth=0,
        )
        self.tp_log.pack(fill="both", expand=True)
        self.tp_log.configure(state="disabled")

    def run_bridge(self, extra_args):
        if self.tp_proc and self.tp_proc.poll() is None:
            messagebox.showinfo("正在运行", "第三方联动任务还在执行")
            return
        yt = Path(self.cfg["yuketang_dir"])
        script = yt / "third_party_bridge.py"
        if not script.exists():
            messagebox.showerror("找不到脚本", "找不到：" + str(script))
            return
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["YT_ACCOUNT"] = self.current_account
        cmd = [self.python_exe(), "-X", "utf8", "-u", "third_party_bridge.py"] + extra_args
        self._append_tp_log("\n$ " + " ".join(cmd) + "\n")
        try:
            self.tp_proc = subprocess.Popen(
                cmd, cwd=str(yt), env=env,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
            )
        except Exception as exc:
            messagebox.showerror("启动失败", str(exc))
            return
        threading.Thread(target=self._pump_tp_output, args=(self.tp_proc,), daemon=True).start()

    def _pump_tp_output(self, proc):
        try:
            for line in proc.stdout:
                self._append_tp_log(line)
        finally:
            code = proc.wait()
            self._append_tp_log(f"\n[第三方联动结束，exit code={code}]\n")

    def _append_tp_log(self, text):
        def do_append():
            self.tp_log.configure(state="normal")
            self.tp_log.insert("end", text)
            self.tp_log.see("end")
            self.tp_log.configure(state="disabled")
        try:
            self.after(0, do_append)
        except Exception:
            pass

    def _build_account_tab(self):
        tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab, text="账号管理")

        box = ttk.LabelFrame(tab, text="命名账号 / Profile", padding=10, style="Section.TLabelframe")
        box.pack(fill="x")
        ttk.Label(
            box,
            text=(
                "每个账号独立使用 accounts/<名字>/edge_profile_disc，进度和作业记录也按账号隔离。\n"
                "删除会把整个账号目录移到 backup/accounts，不会永久删除；默认账号不能删除。"
            ),
            justify="left",
        ).pack(anchor="w")

        row = ttk.Frame(tab, padding=(0, 10))
        row.pack(fill="x")
        ttk.Label(row, text="当前账号：").pack(side="left")
        self.account_combo = ttk.Combobox(row, state="readonly", width=24)
        self.account_combo.pack(side="left", padx=(4, 10))
        ttk.Button(row, text="刷新列表", style="Ghost.TButton", command=self.refresh_accounts).pack(side="left")
        ttk.Button(row, text="切换到此账号", style="Accent.TButton", command=self.switch_account).pack(side="left", padx=8)

        row2 = ttk.Frame(tab)
        row2.pack(fill="x", pady=(0, 8))
        ttk.Label(row2, text="新账号名字：").pack(side="left")
        self.new_account_var = tk.StringVar()
        ttk.Entry(row2, textvariable=self.new_account_var, width=24).pack(side="left", padx=(4, 8))
        ttk.Button(row2, text="新建并登录", style="Accent.TButton", command=self.create_account).pack(side="left")
        ttk.Button(row2, text="覆盖登录（重新扫码）", style="Danger.TButton", command=self.overwrite_account).pack(side="left", padx=8)
        ttk.Button(row2, text="删除账号（备份）", style="Danger.TButton", command=self.delete_account).pack(side="left")

        self.account_status_var = tk.StringVar(value="当前：默认账号")
        ttk.Label(tab, textvariable=self.account_status_var, style="Sub.TLabel").pack(anchor="w", pady=(4, 6))
        self.account_log = scrolledtext.ScrolledText(
            tab, height=10, wrap="word", font=("Consolas", 9),
            bg="#0F172A", fg="#D1D5DB", insertbackground="#FFFFFF", borderwidth=0,
        )
        self.account_log.pack(fill="both", expand=True)
        self.account_log.configure(state="disabled")
        self.refresh_accounts()

    def _account_meta(self):
        yt = Path(self.cfg["yuketang_dir"])
        meta = {"active": "default", "accounts": {"default": {"name": "默认账号"}}}
        f = yt / "accounts.json"
        if f.exists():
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    meta.update(data)
            except Exception:
                pass
        meta.setdefault("accounts", {})["default"] = {"name": "默认账号"}
        adir = yt / "accounts"
        if adir.exists():
            for d in adir.iterdir():
                if d.is_dir():
                    meta["accounts"].setdefault(d.name, {"name": d.name})
        if meta.get("active") not in meta["accounts"]:
            meta["active"] = "default"
        return meta

    def account_root(self):
        yt = Path(self.cfg["yuketang_dir"])
        if not self.current_account or self.current_account == "default":
            return yt
        return yt / "accounts" / self.current_account

    def refresh_accounts(self, select=None):
        meta = self._account_meta()
        self.account_display_map = {k: (v.get("name") or k) for k, v in meta["accounts"].items()}
        self.account_display_map.setdefault("default", "默认账号")
        values = [f"{self.account_display_map[k]}（{k}）" if k != "default" else "默认账号" for k in self.account_display_map]
        self.account_combo["values"] = values
        active = select or meta.get("active", "default")
        if active not in self.account_display_map:
            active = "default"
        self.current_account = active
        idx = list(self.account_display_map.keys()).index(active)
        self.account_combo.current(idx)
        self.account_status_var.set(f"当前：{self.account_display_map[active]}（{active}）")
        return meta

    def _selected_account_key(self):
        idx = self.account_combo.current()
        keys = list(self.account_display_map.keys())
        if 0 <= idx < len(keys):
            return keys[idx]
        return "default"

    def run_account_cmd(self, extra_args):
        if self.account_proc and self.account_proc.poll() is None:
            messagebox.showinfo("正在运行", "账号任务还在执行，请等它结束")
            return
        yt = Path(self.cfg["yuketang_dir"])
        script = yt / "account_manager.py"
        if not script.exists():
            messagebox.showerror("找不到脚本", "找不到：" + str(script))
            return
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        cmd = [self.python_exe(), "-X", "utf8", "-u", "account_manager.py"] + extra_args
        self._append_account_log("\n$ " + " ".join(cmd) + "\n")
        try:
            self.account_proc = subprocess.Popen(
                cmd, cwd=str(yt), env=env,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
            )
        except Exception as exc:
            messagebox.showerror("启动失败", str(exc))
            return
        threading.Thread(target=self._pump_account_output, args=(self.account_proc,), daemon=True).start()

    def _pump_account_output(self, proc):
        try:
            for line in proc.stdout:
                self._append_account_log(line)
        finally:
            code = proc.wait()
            self._append_account_log(f"\n[账号任务结束，exit code={code}]\n")
            self.after(0, self.refresh_accounts)

    def _append_account_log(self, text):
        def do_append():
            self.account_log.configure(state="normal")
            self.account_log.insert("end", text)
            self.account_log.see("end")
            self.account_log.configure(state="disabled")
        try:
            self.after(0, do_append)
        except Exception:
            pass

    def switch_account(self):
        key = self._selected_account_key()
        self.current_account = key
        self.account_status_var.set(f"当前：{self.account_display_map.get(key, key)}（{key}）")
        self.run_account_cmd(["--switch", key])

    def create_account(self):
        name = self.new_account_var.get().strip()
        if not name:
            messagebox.showwarning("账号名不能为空", "请先输入新账号名字")
            return
        self.run_account_cmd(["--create", name])

    def overwrite_account(self):
        key = self._selected_account_key()
        if not messagebox.askyesno("覆盖登录", f"将备份并清空账号 {key} 的登录态，然后重新扫码。\n确定继续吗？"):
            return
        self.run_account_cmd(["--login", key, "--reset"])

    def delete_account(self):
        key = self._selected_account_key()
        if key == "default":
            messagebox.showinfo("不能删除", "默认账号不能删除，只能覆盖登录")
            return
        if not messagebox.askyesno("删除账号", f"账号 {key} 会移到 backup/accounts，确认删除吗？"):
            return
        self.run_account_cmd(["--delete", key])
        self.current_account = "default"

    def _build_general_tab(self):
        tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab, text="通用脚本 / 多平台")

        # courseauto
        b1 = ttk.LabelFrame(tab, text="courseauto（油猴脚本：学习通 / 智慧树 / 雨课堂）", padding=10, style="Section.TLabelframe")
        b1.pack(fill="x", pady=(0, 8))
        ttk.Label(b1, text="轻量脚本，装到 Tampermonkey 后打开课程页即可。适合临时用，不依赖 Python。").pack(anchor="w")
        row1 = ttk.Frame(b1)
        row1.pack(fill="x", pady=(8, 0))
        ttk.Button(row1, text="打开脚本文件", command=lambda: open_path(self.cfg["courseauto_userscript"])).pack(side="left")
        ttk.Button(row1, text="打开安装说明", command=lambda: open_url("https://github.com/None-wu/courseauto")).pack(side="left", padx=8)
        ttk.Button(row1, text="打开 Tampermonkey", command=lambda: open_url("https://www.tampermonkey.net/")).pack(side="left")
        ttk.Button(row1, text="复制脚本路径", command=lambda: self.copy_text(self.cfg["courseauto_userscript"])).pack(side="left", padx=8)

        # honghue
        b2 = ttk.LabelFrame(tab, text="鸿鹄易学（多平台桌面端 / 扩展）", padding=10, style="Section.TLabelframe")
        b2.pack(fill="x", pady=(0, 8))
        ttk.Label(b2, text="支持超星、智慧树、职教云、中国大学 MOOC、雨课堂等多平台，体积较大，需安装后使用。").pack(anchor="w")
        ttk.Label(b2, text="安装路径：" + self.cfg.get("honghue_exe", ""), style="Sub.TLabel").pack(anchor="w", pady=(4, 0))
        row2 = ttk.Frame(b2)
        row2.pack(fill="x", pady=(8, 0))
        ttk.Button(row2, text="启动鸿鹄易学", style="Accent.TButton", command=lambda: self.launch_app("honghue_exe")).pack(side="left")
        ttk.Button(row2, text="安装 / 下载鸿鹄易学", command=lambda: self.run_installer("honghue_installer")).pack(side="left", padx=8)
        ttk.Button(row2, text="打开项目主页", command=lambda: open_url("https://github.com/HONGHUTECHNOLOGY/honghueasystudy")).pack(side="left")
        ttk.Button(row2, text="打开安装包目录", command=lambda: open_path(Path(self.cfg["honghue_installer"]).parent)).pack(side="left", padx=8)

        # OCS
        b3 = ttk.LabelFrame(tab, text="OCS 网课助手（桌面端）", padding=10, style="Section.TLabelframe")
        b3.pack(fill="x")
        ttk.Label(b3, text="OCS 桌面端安装包，装好后作为独立程序使用；也保留了 OCS 油猴脚本作为备用。").pack(anchor="w")
        ttk.Label(b3, text="安装路径：" + self.cfg.get("ocs_exe", ""), style="Sub.TLabel").pack(anchor="w", pady=(4, 0))
        row3 = ttk.Frame(b3)
        row3.pack(fill="x", pady=(8, 0))
        ttk.Button(row3, text="启动 OCS", style="Accent.TButton", command=lambda: self.launch_app("ocs_exe")).pack(side="left")
        ttk.Button(row3, text="安装 / 下载 OCS", command=lambda: self.run_installer("ocs_installer")).pack(side="left", padx=8)
        ttk.Button(row3, text="打开 OCS 官网", command=lambda: open_url("https://docs.ocsjs.com/")).pack(side="left")
        ttk.Button(row3, text="打开 OCS 油猴脚本", command=lambda: open_path(self.cfg["ocs_userscript"])).pack(side="left", padx=8)
        ttk.Button(row3, text="打开安装包目录", command=lambda: open_path(Path(self.cfg["ocs_installer"]).parent)).pack(side="left")

    def _build_settings_tab(self):
        tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab, text="设置")

        box = ttk.LabelFrame(tab, text="路径与课程", padding=12, style="Section.TLabelframe")
        box.pack(fill="x")
        self.entries = {}
        fields = [
            ("yuketang_dir", "刷课项目目录"),
            ("rainclass_dir", "随堂测试项目目录"),
            ("ocs_exe", "OCS 程序路径"),
            ("honghue_exe", "鸿鹄易学程序路径"),
            ("course_name", "要刷的课程名"),
        ]
        for row, (key, label) in enumerate(fields):
            ttk.Label(box, text=label).grid(row=row, column=0, sticky="w", pady=5)
            var = tk.StringVar(value=self.cfg.get(key, ""))
            ttk.Entry(box, textvariable=var, width=80).grid(row=row, column=1, sticky="we", padx=8, pady=5)
            self.entries[key] = var
        box.columnconfigure(1, weight=1)

        btns = ttk.Frame(tab, padding=(0, 10))
        btns.pack(fill="x")
        ttk.Button(btns, text="保存设置", command=self.save_settings).pack(side="left")
        ttk.Button(btns, text="打开 AI 配置文件", command=lambda: open_path(Path(self.cfg["yuketang_dir"]) / "ai_config.json")).pack(side="left", padx=8)
        ttk.Button(btns, text="打开工具箱目录", command=lambda: open_path(BASE_DIR)).pack(side="left")

        info = ttk.LabelFrame(tab, text="AI 配置（作业/讨论用，视频不需要）", padding=12, style="Section.TLabelframe")
        info.pack(fill="x", pady=(8, 0))
        self.settings_ai_label = ttk.Label(info, text=self.ai_summary())
        self.settings_ai_label.pack(anchor="w")
        ttk.Button(info, text="刷新 AI 配置", command=lambda: self.settings_ai_label.configure(text=self.ai_summary())).pack(anchor="w", pady=(8, 0))

    # ---------------- helpers ----------------
    def ai_summary(self):
        path = Path(self.cfg["yuketang_dir"]) / "ai_config.json"
        if not path.exists():
            return "未找到 ai_config.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return f"接口：{data.get('base_url','')}    模型：{data.get('model','')}    Key：{'已填写' if data.get('key') else '未填写'}"
        except Exception as e:
            return "读取失败：" + str(e)

    def copy_text(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status_var.set("已复制到剪贴板")

    def run_installer(self, key):
        path = Path(self.cfg.get(key, ""))
        if path.exists() and path.stat().st_size > 1024 * 1024:
            try:
                subprocess.Popen([str(path)])
                self.status_var.set("已启动安装程序：" + path.name)
            except Exception as e:
                messagebox.showerror("启动失败", str(e))
            return
        urls = {
            "ocs_installer": "https://github.com/ocsjs/ocs-desktop/releases/latest",
            "honghue_installer": "https://github.com/HONGHUTECHNOLOGY/honghueasystudy/releases/latest",
        }
        url = urls.get(key)
        if url:
            messagebox.showinfo(
                "下载安装包",
                "本地还没有有效的安装包，将在浏览器打开官方下载页：\n" + url,
            )
            open_url(url)
        else:
            messagebox.showwarning("安装包不存在", "路径不存在：\n" + str(path))

    def launch_app(self, key):
        path = Path(self.cfg.get(key, ""))
        if not path.exists():
            messagebox.showwarning(
                "未安装",
                "没有找到程序：\n" + str(path) + "\n\n请先点旁边的“安装 / 下载”完成安装。",
            )
            return
        try:
            os.startfile(str(path))
            self.status_var.set("已启动：" + path.name)
        except Exception as exc:
            messagebox.showerror("启动失败", str(exc))

    # ---------------- video ----------------
    def find_auto_pids(self):
        pids = set()
        if psutil is None:
            return pids
        for proc in psutil.process_iter(["pid", "cmdline"]):
            try:
                cmd = " ".join(proc.info.get("cmdline") or [])
                if "auto.py" not in cmd:
                    continue
                cwd = ""
                try:
                    cwd = proc.cwd()
                except Exception:
                    pass
                project = Path(self.cfg["yuketang_dir"]).resolve()
                cwd_path = Path(cwd).resolve() if cwd else None
                if project.name in cmd or (cwd_path and cwd_path == project):
                    pids.add(proc.info["pid"])
            except Exception:
                continue
        return pids

    def start_video(self):
        yt = Path(self.cfg["yuketang_dir"])
        auto = yt / "auto.py"
        if not auto.exists():
            messagebox.showerror("找不到项目", "找不到：" + str(auto))
            return
        if self.video_engine.is_running():
            messagebox.showinfo("已有刷课任务", "当前控制台已经有一个刷课进程在运行，请先停止或等它结束。")
            return
        existing = self.find_auto_pids()
        if existing:
            messagebox.showinfo(
                "已有刷课任务",
                "检测到已有刷课进程（PID：" + ", ".join(map(str, existing)) + "）。\n"
                "请先点“停止刷课”，再重新启动，避免两个任务抢进度。",
            )
            return
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["YT_ACCOUNT"] = self.current_account
        try:
            pid = self.video_engine.start(self.cfg["course_name"], headless=True, account=self.current_account)
            self.status_var.set("已启动刷课进程，PID=" + str(pid))
        except Exception as e:
            # core 模块方式失败时，退回外部脚本方式，保证能用
            try:
                cmd = [
                    self.python_exe(), "-X", "utf8", "auto.py",
                    "--course", self.cfg["course_name"], "--headless",
                ]
                self.video_proc = subprocess.Popen(
                    cmd, cwd=str(yt), env=env,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
                )
                self.status_var.set("已启动刷课进程（兼容模式），PID=" + str(self.video_proc.pid))
            except Exception as e2:
                messagebox.showerror("启动失败", f"{e}\n\n兼容模式也失败：{e2}")

    def stop_video(self):
        self.video_engine.stop()
        pids = self.find_auto_pids()
        if self.video_proc and self.video_proc.poll() is None:
            pids.add(self.video_proc.pid)
        for pid in pids:
            try:
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
            except Exception:
                pass
        self.video_proc = None
        self.status_var.set("已停止刷课进程")

    def refresh_video_status(self):
        yt = Path(self.cfg["yuketang_dir"])
        log_path = self.account_root() / "log.txt"
        if log_path.exists():
            try:
                text = log_path.read_text(encoding="utf-8", errors="replace")
                tail = "\n".join(text.splitlines()[-120:])
                if tail != self.last_log_text:
                    self.last_log_text = tail
                    self.log_box.configure(state="normal")
                    self.log_box.delete("1.0", "end")
                    self.log_box.insert("end", tail)
                    self.log_box.see("end")
                    self.log_box.configure(state="disabled")
                current = None
                for line in text.splitlines():
                    if "开始学习:" in line:
                        current = line.split("开始学习:", 1)[1].split("|")[0].strip()
                if current:
                    eta = ""
                    for line in reversed(text.splitlines()):
                        m = re.search(r"(\d+)/(\d+)\s*$", line)
                        if m and "播放状态" in line:
                            played, total = int(m.group(1)), int(m.group(2))
                            if total > played:
                                eta = f"（剩余约 {max(1, (total - played) // 60)} 分钟）"
                            break
                    self.current_video_var.set("当前视频：" + current + eta)
            except Exception:
                pass
        pids = self.find_auto_pids()
        if self.video_engine.pid:
            pids.add(self.video_engine.pid)
        if pids:
            self.video_status_var.set("状态：运行中（PID：" + ", ".join(map(str, pids)) + "）")
        else:
            self.video_status_var.set("状态：未运行 / 已结束")
        self.video_progress_var.set("课程：" + self.cfg.get("course_name", ""))
        self._tick += 1
        if self._tick % 5 == 1:
            self.conflict_var.set(self.detect_conflicts())
        self.after(2000, self.refresh_video_status)

    def detect_conflicts(self):
        names = set()
        if psutil is not None:
            for proc in psutil.process_iter(["name", "cmdline"]):
                try:
                    name = (proc.info.get("name") or "").lower()
                    cmd = " ".join(proc.info.get("cmdline") or []).lower()
                    if "ocs desktop" in name or "ocs desktop" in cmd:
                        names.add("OCS Desktop")
                    if "honghue" in name or "honghueasystudy" in cmd or "鸿鹄" in cmd:
                        names.add("鸿鹄易学")
                except Exception:
                    continue
        if names:
            return "其他自动化：" + "、".join(sorted(names)) + " 运行中（如已分工不同部分可忽略）"
        return "其他自动化：未检测到"

    # ---------------- rainclass ----------------
    def start_rainclass(self):
        path = Path(self.cfg["rainclass_dir"])
        main = path / "main.py"
        if not main.exists():
            messagebox.showerror("找不到项目", "找不到：" + str(main))
            return
        if self.rainclass_engine.is_running():
            messagebox.showinfo("已在运行", "随堂测试助手已经在运行")
            return
        try:
            pid = self.rainclass_engine.start()
            self.status_var.set("已启动雨课堂自动助手，PID=" + str(pid))
        except Exception as e:
            try:
                env = os.environ.copy()
                env["PYTHONUTF8"] = "1"
                env["PYTHONIOENCODING"] = "utf-8"
                subprocess.Popen(
                    [self.cfg["pythonw"], "main.py"], cwd=str(path), env=env
                )
                self.status_var.set("已启动雨课堂自动助手（兼容模式）")
            except Exception as e2:
                messagebox.showerror("启动失败", f"{e}\n\n兼容模式也失败：{e2}")

    def stop_rainclass(self):
        self.rainclass_engine.stop()
        self.status_var.set("已停止随堂测试助手")

    def check_rainclass_deps(self):
        path = Path(self.cfg["rainclass_dir"])
        code = (
            "import customtkinter, playwright, openai, requests; "
            "print('依赖正常：customtkinter', customtkinter.__version__)"
        )
        try:
            out = subprocess.run(
                [self.python_exe(), "-X", "utf8", "-c", code],
                cwd=str(path), capture_output=True, text=True, timeout=30,
            )
            msg = (out.stdout or "") + (out.stderr or "")
            messagebox.showinfo("依赖检查", msg.strip()[:1500] or "无输出")
        except Exception as e:
            messagebox.showerror("检查失败", str(e))

    # ---------------- settings ----------------
    def save_settings(self):
        for key, var in self.entries.items():
            self.cfg[key] = var.get().strip()
        save_config(self.cfg)
        self.video_engine = VideoEngine(self.cfg["yuketang_dir"])
        self.rainclass_engine = RainclassEngine(self.cfg["rainclass_dir"])
        self.video_progress_var.set("课程：" + self.cfg.get("course_name", ""))
        self.status_var.set("设置已保存，引擎路径已刷新")


def main():
    app = Toolbox()
    app.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        error_log = BASE_DIR / "工具箱错误.log"
        try:
            error_log.write_text(traceback.format_exc(), encoding="utf-8")
        except Exception:
            pass
        raise
