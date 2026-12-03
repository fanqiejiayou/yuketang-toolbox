# -*- coding: utf-8 -*-
from pathlib import Path

from log_utils import rotate_log


def test_rotate_creates_backup(tmp_path):
    log = tmp_path / "log.txt"
    log.write_bytes(b"x" * 20)
    assert rotate_log(log, max_bytes=5, backups=3) is True
    assert not log.exists()
    assert (tmp_path / "log.txt.1").exists()


def test_small_log_not_rotated(tmp_path):
    log = tmp_path / "log.txt"
    log.write_bytes(b"x")
    assert rotate_log(log, max_bytes=5) is False
    assert log.exists()