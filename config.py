"""Рабочие данные хранятся отдельно от исходного кода."""

import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("TROYA_KP_HOME") or Path.home() / "TROYA-KP").expanduser().resolve()
if HOME.is_relative_to(HERE):
    raise ValueError("Укажите TROYA_KP_HOME вне каталога с программой.")
DEMO_ROOT = HOME / "Демо"
LIVE_ROOT = HOME / "Работа"
ROOT = LIVE_ROOT if os.environ.get("TROYA_KP_MODE") == "work" else DEMO_ROOT
