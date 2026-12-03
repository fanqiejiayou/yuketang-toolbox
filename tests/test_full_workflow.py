# -*- coding: utf-8 -*-
import sys

import full_workflow


def test_failure_returns_nonzero(monkeypatch):
    monkeypatch.setattr(full_workflow, "run", lambda cmd, stage: 1)
    monkeypatch.setattr(sys, "argv", ["full_workflow.py", "--stage", "courseware"])
    assert full_workflow.main() == 1


def test_success_returns_zero(monkeypatch):
    monkeypatch.setattr(full_workflow, "run", lambda cmd, stage: 0)
    monkeypatch.setattr(sys, "argv", ["full_workflow.py", "--stage", "courseware"])
    assert full_workflow.main() == 0