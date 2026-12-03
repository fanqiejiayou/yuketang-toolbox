# -*- coding: utf-8 -*-
import os
import account_paths


def test_named_account_paths():
    p = account_paths.account_dir("测试账号")
    assert p.parent.name == "accounts"
    assert p.name == "测试账号"


def test_safe_name_no_separator():
    name = account_paths.safe_name("../evil")
    assert os.sep not in name
    assert "/" not in name