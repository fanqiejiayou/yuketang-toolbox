# -*- coding: utf-8 -*-
import yt_selectors


def test_selector_constants_nonempty():
    names = [
        "COURSE_CARD", "UNFINISHED_TEXT", "UNFINISHED_ITEM", "SUBJECT_ITEM",
        "PROBLEM_BODY", "SUBMIT_BUTTON", "UEDITOR_IFRAME", "ATTACHMENT_INPUT",
    ]
    for name in names:
        assert getattr(yt_selectors, name)