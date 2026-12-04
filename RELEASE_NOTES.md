# Release Notes

## 2026-12-04

- 作业页改为“作业”：截图匹配优先，未匹配的作业自动转 AI 补答；
- 新增 `homework_upload.py --fallback-ai`；
- 全流程页改为 2×3：全流程 / 课件 / 图文 / 作业 / 讨论 / 停止；
- 课件顺序翻页修复已纳入公开仓库和 Release 包（4 轮顺序翻页 + 定点补扫）。

版本：个人开源工具版（main）

## 可以发布

- 视频 / 课件 / 图文 / 讨论 / 作业 / 账号 Profile / 第三方联动均已接入；
- 公开仓库不携带无授权的字体解密实现；
- Ubuntu + Windows CI 均存在；
- 依赖与上游 commit 已固定。

## 已知限制

- **字体解密默认未配置**：`decrypt_problem.py` 为空壳、`mapping_file.json` 为 `{}`；没有合法授权实现时，作业题目可能乱码，AI 作业效果受限。
- 没有真实页面端到端测试；页面改版时需要手工验证。
- 第三方 Cookie 注入是实验性功能，失败时依赖备份恢复。
- 自动刷课/代交作业可能存在学校纪律、平台封号和学术诚信风险，请勿用于计分作业、考试或需要本人独立完成的场景。

## 发布包检查

发布前确认压缩包/仓库不包含：

- `ai_config.json`
- `accounts/`
- `edge_profile*`
- `third_party_cookies/`
- `homework_answers.json` / `discussion_answers.json`
- `config.json`（使用 `app/config.example.json` 代替）