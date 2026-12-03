# -*- coding: utf-8 -*-
"""轻量日志轮转：超过 max_bytes 时依次保留 .1/.2/.3。"""
import os
from pathlib import Path


def rotate_log(path, max_bytes=5 * 1024 * 1024, backups=3):
    path = Path(path)
    if not path.exists() or path.stat().st_size < max_bytes:
        return False
    for i in range(backups - 1, 0, -1):
        src = path.with_name(path.name + f".{i}")
        dst = path.with_name(path.name + f".{i + 1}")
        if src.exists():
            os.replace(src, dst)
    os.replace(path, path.with_name(path.name + ".1"))
    return True