from __future__ import annotations

import json
from pathlib import Path

from .tray import TrayCalibration

_CONFIG_DIR  = Path.home() / ".config" / "disc-printer"
_CONFIG_FILE = _CONFIG_DIR / "settings.json"


def load() -> dict:
    try:
        return json.loads(_CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save(data: dict) -> None:
    _CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    _CONFIG_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def load_tray_calibration() -> TrayCalibration:
    raw = load().get("tray_calibration") or {}
    try:
        dx = float(raw.get("dx_mm", 0.0))
        dy = float(raw.get("dy_mm", 0.0))
    except (TypeError, ValueError):
        dx = dy = 0.0
    return TrayCalibration(dx_mm=dx, dy_mm=dy)


def save_tray_calibration(cal: TrayCalibration) -> None:
    data = load()
    data["tray_calibration"] = {"dx_mm": cal.dx_mm, "dy_mm": cal.dy_mm}
    save(data)
