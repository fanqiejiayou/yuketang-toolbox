# -*- coding: utf-8 -*-
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import smoke_imports


def test_all_integration_modules_import():
    assert smoke_imports.main() == 0