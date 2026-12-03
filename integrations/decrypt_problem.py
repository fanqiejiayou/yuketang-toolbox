# -*- coding: utf-8 -*-
"""可选字体解密适配占位（本仓库不携带第三方字体解密实现）。

如果使用者自行拥有合法授权的 decrypt_problem.py，可覆盖本文件。
没有实现时，作业题目文本可能保持乱码，但作业模块仍可正常导入。
"""


class Decrypt_problem:
    def __init__(self, header=None):
        self.header = header or {}

    def decrypt_font(self, obfuscated_font_path, mapping_file_path):
        raise RuntimeError("未配置合法的字体解密实现（请自行提供有授权的 decrypt_problem）")
