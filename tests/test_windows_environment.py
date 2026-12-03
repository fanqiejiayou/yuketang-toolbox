# -*- coding: utf-8 -*-
import os
import shutil
import sys

import pytest


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_edge_installed():
    candidates = [
        os.path.join(os.environ.get("PROGRAMFILES(X86)", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(os.environ.get("PROGRAMFILES", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
    ]
    assert any(os.path.exists(p) for p in candidates)
    assert os.path.exists(sys.executable)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_tkinter_available():
    import tkinter  # noqa: F401

    assert tkinter.TkVersion >= 8