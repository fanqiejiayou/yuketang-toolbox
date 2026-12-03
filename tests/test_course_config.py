# -*- coding: utf-8 -*-
import course_config


def test_default(monkeypatch):
    monkeypatch.delenv("YT_COURSE", raising=False)
    assert course_config.get_course_name() == course_config.DEFAULT_COURSE


def test_env(monkeypatch):
    monkeypatch.setenv("YT_COURSE", "测试课程")
    assert course_config.get_course_name() == "测试课程"


def test_explicit_wins(monkeypatch):
    monkeypatch.setenv("YT_COURSE", "环境课程")
    assert course_config.get_course_name("显式课程") == "显式课程"