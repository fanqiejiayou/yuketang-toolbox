# -*- coding: utf-8 -*-
import homework_upload


def test_match_item_uses_title_rules(tmp_path, monkeypatch):
    shot = tmp_path / "第4章_HTML多媒体__第1题_DIY视频播放器带弹幕__s1.png"
    shot.write_bytes(b"x")
    monkeypatch.setattr(homework_upload, "SCREENSHOT_DIR", tmp_path)
    found, note = homework_upload.match_item("动手实践4 HTML5 多媒体与弹幕效果")
    assert found == shot
    assert "第4章" in note


def test_unmatched_returns_none(monkeypatch):
    monkeypatch.setattr(homework_upload, "SCREENSHOT_DIR", __import__("pathlib").Path("/nonexistent"))
    assert homework_upload.match_item("课后作业")[0] is None