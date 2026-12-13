"""Einpassen von Hintergrund- und Bildelementen in den Druckbereich."""
from __future__ import annotations

import math

from .constants import CARD_H_MM, CARD_W_MM, PRINT_PPM
from .model import DesignState, ImageElement

_SCALE_MIN = 0.20
_SCALE_MAX = 8.0


def fit_background(state: DesignState) -> None:
    """Hintergrund zentrieren und auf Cover-Zoom 1.0 (füllt den Fit-Durchmesser)."""
    state.bg_img_x_mm = 0.0
    state.bg_img_y_mm = 0.0
    state.bg_img_scale = 1.0


def fit_image_cover(img: ImageElement, state: DesignState) -> None:
    """Bild zentrieren und so skalieren, dass der Druckbereich voll ausgefüllt wird.

    Rotation wird berücksichtigt (Cover über die axis-aligned Bounding Box).
    """
    if img.surface is None:
        return
    iw = float(img.surface.get_width())
    ih = float(img.surface.get_height())
    if iw < 1 or ih < 1:
        return

    if state.is_pvc:
        tw = CARD_W_MM * PRINT_PPM
        th = CARD_H_MM * PRINT_PPM
    else:
        d = state.outer_mm * PRINT_PPM
        tw = th = d

    rot = math.radians(img.rotation)
    c, s = abs(math.cos(rot)), abs(math.sin(rot))
    # AABB der unskalierten Bildfläche in Druckpixeln
    wp = iw * c + ih * s
    hp = iw * s + ih * c
    scale = max(tw / max(wp, 1.0), th / max(hp, 1.0))
    scale = max(_SCALE_MIN, min(_SCALE_MAX, scale))
    img.x = 0.0
    img.y = 0.0
    img.scale_x = scale
    img.scale_y = scale
