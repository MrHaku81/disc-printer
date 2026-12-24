"""Canon MP / Disc-Tray-Geometrie für PVC CR80-Karten (2 Slots).

Das PVC-Karten-Tray ersetzt das CD/DVD-Mehrzweckfach und wird vom Drucker
über dieselben CUPS-Optionen angesprochen wie eine Disc (120×120 mm, InputSlot
Disc, MediaType Disc). Verifiziert u. a. für Canon PIXMA TS70x inkl. TS705a.

Slot-Koordinaten (mm, Ursprung oben links der Druckseite) stammen aus mehreren
unabhängigen Canon-MP-Tray-Vorlagen, die auf < 0,001 mm übereinstimmen.
Drittanbieter-Trays (z. B. Amazon B0DBVNPGJR) können um ~1 mm abweichen —
daher Kalibrierungs-Offsets in den Einstellungen.
"""
from __future__ import annotations

from dataclasses import dataclass

from .constants import (
    CARD_H_MM, CARD_W_MM, DISC_MM,
    TRAY_SLOT_A, TRAY_SLOT_B,
)


@dataclass(frozen=True)
class TraySlot:
    name: str
    label: str
    x_mm: float
    y_mm: float
    w_mm: float = CARD_W_MM
    h_mm: float = CARD_H_MM


# Gemessene Slot-Positionen für Canon MP Tray (2 Karten), Seite 120×120 mm
CANON_MP_SLOTS: tuple[TraySlot, ...] = (
    TraySlot("A", "Oberer Slot", TRAY_SLOT_A[0], TRAY_SLOT_A[1]),
    TraySlot("B", "Unterer Slot", TRAY_SLOT_B[0], TRAY_SLOT_B[1]),
)


@dataclass
class TrayCalibration:
    """Maschinen-Offsets in mm (positiv = nach rechts / unten)."""
    dx_mm: float = 0.0
    dy_mm: float = 0.0


def slot_rect(slot: TraySlot, cal: TrayCalibration | None = None
              ) -> tuple[float, float, float, float]:
    """(x, y, w, h) in mm mit Kalibrierung."""
    cal = cal or TrayCalibration()
    return (slot.x_mm + cal.dx_mm, slot.y_mm + cal.dy_mm, slot.w_mm, slot.h_mm)


def page_mm() -> tuple[float, float]:
    return (DISC_MM, DISC_MM)


def card_corner_radius_mm() -> float:
    # ISO/IEC 7810 ID-1: typisch 3,18 mm
    return 3.18
