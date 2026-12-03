# -*- coding: utf-8 -*-
"""雨课堂页面选择器集中定义，页面改版时只改这里。"""

INDEX_URL = "https://www.yuketang.cn/v2/web/index"

# 首页 / 课程
TAB_MY_COURSES = "我听的课"
COURSE_CARD = "div.lesson-cardS"
UNFINISHED_TEXT = "未完成"
UNFINISHED_ITEM = "li.unfinished-study__item"

# 课件 / 图文
PAGE_THUMB = ".page"
SWIPER = ".pptSwiper"
SHORT_ANSWER_LAYER = ".slide_layer.ShortAnswer"
FILL_BLANK_LAYER = ".slide_layer.FillBlank"
MULTIPLE_CHOICE_LAYER = ".slide_layer.MultipleChoice"
MULTIPLE_CHOICE_MA_LAYER = ".slide_layer.MultipleChoiceMA"
QUIZ_SUBMIT = ".label.submit"

# 作业 / 讨论
SUBJECT_ITEM = ".subject-item"
PROBLEM_BODY = ".problem-body"
ITEM_TYPE = ".item-type"
SUBMIT_BUTTON = ".student-problem-footer__action .rain-btn"
UEDITOR_IFRAME = "#ueditor_0"
ATTACHMENT_INPUT = 'input[type="file"]'
ATTACHMENT_ITEMS = (
    ".homework-attachment-list__item",
    ".el-upload-list__item",
    ".attachment-list-item",
    "[class*=attachment] .name",
)