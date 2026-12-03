# 字体解密扩展点

本仓库默认不携带任何字体解密实现或映射数据。

如果用户自行拥有合法授权的实现，可覆盖：

- `integrations/decrypt_problem.py`
- `integrations/mapping_file.json`

接口约定：

```python
class Decrypt_problem:
    def __init__(self, header=None): ...
    def decrypt_font(self, obfuscated_font_path: str, mapping_file_path: str) -> dict:
        """返回 原 Unicode 码点 -> 目标 Unicode 码点 的映射。"""
```

`homework_ai.font_mapping()` 会捕获异常并返回空映射；缺少实现时作业题目可能乱码，但模块仍能正常导入。

请只使用有明确授权/许可的实现，并在 `THIRD_PARTY.md` 中如实登记来源。
