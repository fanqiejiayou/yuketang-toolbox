# 网课工具箱（开源版）

雨课堂主站自动化控制台：视频、课件、作业、讨论、账号 Profile，以及 OCS / 鸿鹄易学的启动与 Cookie 联动。

## 目录结构

```text
app/                 # 控制台 GUI 和 core 适配层（本项目自己的代码）
integrations/        # 雨课堂自动化适配脚本（本项目自己的代码）
docs/                # 使用说明
setup_upstream.py    # 克隆上游项目并覆盖集成脚本
config.example.json  # 配置模板
```

## 快速开始

1. 安装 Python 3.10+ 和系统 Edge；
2. 安装依赖：

```bash
pip install -r requirements.txt
```

3. 克隆上游并部署集成脚本：

```bash
python setup_upstream.py
```

4. 复制配置并修改：

```text
app/config.example.json -> app/config.json
```

主要改 `yuketang_dir`、`rainclass_dir` 和课程名。

5. 启动：

```bat
启动工具箱.bat
```

或：

```bash
python app/工具箱.pyw
```

首次使用会打开 Edge 登录页，扫码登录雨课堂。

## 功能

- **雨课堂视频**：自动刷未完成视频；
- **作业 / AI**：截图作业匹配上传、AI 文本作业；
- **全流程**：视频 → 课件 → 讨论 → 作业；
- **课件**：自动翻页，处理课件主观题/填空题；
- **账号管理**：按名字隔离 profile、进度、作业记录；
- **第三方联动**：启动 OCS / 鸿鹄，导出/导入 Cookie，自动停启应用。

## 重要说明

- 本项目只包含控制台和适配层，不包含 `yuketang-auto`、`Rainclass_Assistant`、OCS、鸿鹄易学的源码或安装包；
- `setup_upstream.py` 会从 GitHub 克隆上游项目，请遵守各上游项目的许可证和使用条款；
- 不要提交 `edge_profile*`、`accounts/`、`ai_config.json`、作业答案记录或任何 Cookie；
- 自动化提交可能违反平台规则，使用风险自行承担。

## 许可证

本项目自己的代码采用 MIT License，详见 `LICENSE`。第三方项目许可见 `THIRD_PARTY.md`。

## 鸣谢

上游仓库、工具和 AI 协作说明见 [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md)。
