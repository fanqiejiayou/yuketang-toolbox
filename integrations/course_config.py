# -*- coding: utf-8 -*-
"""统一课程名配置：优先级 CLI/环境变量 YT_COURSE > 默认值。"""
import os

DEFAULT_COURSE = "Web前端开发技术与实践"


def get_course_name(explicit=None):
    value = (explicit or "").strip()
    if value:
        return value
    value = (os.environ.get("YT_COURSE") or "").strip()
    return value or DEFAULT_COURSE