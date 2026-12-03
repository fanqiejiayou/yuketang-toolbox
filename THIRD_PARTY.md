# 第三方项目与许可证

本仓库不包含以下项目的源码或安装包，`setup_upstream.py` 只负责从官方仓库克隆/引用。请遵守各项目自己的许可证：

| 项目 | 用途 | 许可证/状态 | 处理方式 |
|---|---|---|---|
| `xyUUoo/yuketang-auto` | 雨课堂视频自动化 | 仓库未提供 LICENSE | 仅由用户自行克隆，不随本仓库分发 |
| `CodingAQ/Rainclass_Assistant` | 雨课堂随堂测试/签到 | MIT | 可选克隆，保留版权声明 |
| `None-wu/courseauto` | 油猴脚本 | NOASSERTION（个人非商业） | 只放链接，不打包 |
| `HONGHUTECHNOLOGY/honghueasystudy` | 鸿鹄易学 | MIT | 只提供启动/下载入口 |
| `ocsjs/ocsjs` | OCS 网课助手 | MIT | 只提供启动/下载入口 |
| `MuWinds/yuketangHelperBUU` | 早期实验项目 | 无 LICENSE | 不纳入本项目 |

本仓库的 `decrypt_problem.py` 仅保留自写的空壳占位，`mapping_file.json` 仅保留空对象；不包含 `MuWinds/yuketangHelperBUU` 的字体解密代码或映射数据。

如果你要分发本仓库，请不要把上述第三方源码、安装包、账号 Cookie 或登录 profile 一起提交。
