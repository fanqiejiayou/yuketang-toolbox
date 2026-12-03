# 雨课堂网课工具箱（开源版）

雨课堂主站自动化控制台：视频、课件、图文、作业、讨论、账号 Profile，以及 OCS / 鸿鹄易学的启动与 Cookie 联动。

经测试确认昆明理工大学津桥学院可用，其他学校未测试。

## 重要限制

- **字体解密默认未配置**：本仓库只带空壳 `decrypt_problem.py` 和空映射；没有合法授权实现时，作业题目可能是乱码，AI 作业不能保证稳定工作。
- 学校/平台可能禁止自动刷课、代交作业；请勿用于计分作业、考试或需要本人独立完成的场景。
- AI Key、Cookie 和账号 Profile 等同敏感凭证，不要提交到仓库或发给他人。

## 界面预览

| 主界面 | 作业 / AI |
|---|---|
| ![主界面](docs/images/ui-main.png) | ![作业 / AI](docs/images/ui-homework-ai.png) |

| 全流程 | 第三方联动 / 多平台 |
|---|---|
| ![全流程](docs/images/ui-workflow.png) | ![第三方联动](docs/images/ui-multiplatform.png) |

## 目录结构

```text
app/                 # 控制台 GUI 和 core 适配层（本项目自己的代码）
integrations/        # 雨课堂自动化适配脚本（本项目自己的代码）
docs/                # 使用说明和界面截图
docs/images/         # README 使用的界面预览图
setup_upstream.py    # 克隆上游项目并覆盖集成脚本
app/config.example.json  # 配置模板
```

## 快速开始

1. 安装 Python 3.10+ 和系统 Edge；
2. 安装依赖：

```bash
pip install -r requirements.txt
```

3. 克隆上游并部署集成脚本（会复制集成脚本、把 AI 模板生成到 upstream；本仓库不携带无授权的字体解密实现）：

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
- **全流程**：视频 → 课件 → 图文 → 讨论 → 作业；
- **课件**：自动翻页，处理课件主观题/填空题；
- **图文**：自动打开图文任务、标记已读；
- **账号管理**：按名字隔离 profile、进度、作业记录；
- **第三方联动**：启动 OCS / 鸿鹄，导出/导入 Cookie，自动停启应用。

## 重要说明

- 本项目只包含控制台和适配层，不包含 `yuketang-auto`、`Rainclass_Assistant`、OCS、鸿鹄易学的源码或安装包；
- `setup_upstream.py` 会从 GitHub 克隆上游项目，请遵守各上游项目的许可证和使用条款；
- 不要提交 `edge_profile*`、`accounts/`、`ai_config.json`、作业答案记录或任何 Cookie；
- 自动化提交可能违反平台规则，使用风险自行承担。
- 仅供学习交流使用

## 许可证

本项目自己的代码采用 MIT License，详见 `LICENSE`。第三方项目许可见 `THIRD_PARTY.md`。

## 鸣谢

本项目能跑起来，离不开下面这些上游项目和工具。

### 上游项目

| 项目 | 用途 | 许可证 | 说明 |
|---|---|---|---|
| [xyUUoo/yuketang-auto](https://github.com/xyUUoo/yuketang-auto) | 雨课堂视频自动化基础 | 仓库未提供 LICENSE | 本项目不复制其源码，由使用者通过 `setup_upstream.py` 自行克隆 |
| [CodingAQ/Rainclass_Assistant](https://github.com/CodingAQ/Rainclass_Assistant) | 雨课堂随堂测试 / 签到 | MIT | 可选克隆，保留其版权声明 |
| [None-wu/courseauto](https://github.com/None-wu/courseauto) | 油猴脚本参考 | NOASSERTION（个人非商业） | 仅提供链接，不打包 |
| [HONGHUTECHNOLOGY/honghueasystudy](https://github.com/HONGHUTECHNOLOGY/honghueasystudy) | 鸿鹄易学 | MIT | 只提供启动 / 下载入口 |
| [ocsjs/ocsjs](https://github.com/ocsjs/ocsjs) | OCS 网课助手 | MIT | 只提供启动 / 下载入口 |
| [MuWinds/yuketangHelperBUU](https://github.com/MuWinds/yuketangHelperBUU) | 早期雨课堂实验项目 | 仓库未提供 LICENSE | 仅作为研究参考，不纳入本项目 |

### 工具与协作

- **Python / Playwright / Microsoft Edge**：自动化运行时；
- **DeepSeek Harness（AI 助手，基于 deepseek-v4.1-flash）**：参与代码梳理、调试、界面整理、文档编写与便携版打包；
- **fanqiejiayou**（[GitHub](https://github.com/fanqiejiayou)）：项目维护与需求整理；
- **fanqiejiayou1024**（[GitHub](https://github.com/fanqiejiayou1024)）：参与测试。

本仓库只包含控制台和适配层代码，不包含上表中的第三方源码、安装包、账号 Cookie 或登录 profile。使用上游项目时请遵守各自许可证与平台规则。


## AI 配置

`setup_upstream.py` 会从 `integrations/ai_config.example.json` 生成 `upstream/yuketang-auto/ai_config.json`。建议把 API Key 放在环境变量 `AI_API_KEY`（或 `OPENAI_API_KEY`），不要写进仓库；`base_url`、`model` 必填，`student_name` 可选。

## 外部 AI 数据

AI 作业/讨论会把题目文本发送到你配置的 `base_url`。请只使用可信服务；不要使用来源不明的第三方中转。

## Cookie 安全

`third_party_bridge.py` 导出的 Cookie 使用 Windows DPAPI 加密为 `third_party_cookies/*.dpapi`；Cookie 等同于账号密码，使用后请自行清理，不要发给他人。

## CI

- Ubuntu：编译、冒烟导入、pytest；
- Windows：额外验证 Edge 存在、Tkinter 可用和 GUI 编译。

## 冒烟测试

```bash
python tests/smoke_imports.py
```

确认 11 个集成模块都能导入（P0 修复验证）。

发布说明见 [RELEASE_NOTES.md](RELEASE_NOTES.md)。
