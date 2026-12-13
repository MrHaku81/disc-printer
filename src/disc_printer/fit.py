"""Einpassen von Hintergrund- und Bildelementen in den Druckbereich."""
from __future__ import annotations

import math

from .constants import BG_FIT_MM, CARD_H_MM, CARD_W_MM, PRINT_PPM
from .model import DesignState, ImageElement

_SCALE_MIN = 0.20
_SCALE_MAX = 8.0


def _target_size_px(state: DesignState) -> tuple[float, float]:
    """Verfügbarer Druckbereich in Druckpixeln (Breite, Höhe)."""
    if state.is_pvc:
        return CARD_W_MM * PRINT_PPM, CARD_H_MM * PRINT_PPM
    d = state.outer_mm * PRINT_PPM
    return d, d


def _bg_base_scale(state: DesignState, iw: float, ih: float) -> float:
    """Basis-Zoom wie in ``DiscCanvas._draw_bg_image`` (Cover auf Fit-Quadrat)."""
    if state.is_pvc:
        diam = CARD_W_MM * PRINT_PPM
    else:
        diam = BG_FIT_MM * PRINT_PPM
    return max(diam / max(iw, 1.0), diam / max(ih, 1.0))


def _contain_scale(iw: float, ih: float, tw: float, th: float,
                   rotation_deg: float = 0.0) -> float:
    """Skalierung, damit das (ggf. rotierte) Bild vollständig in tw×th passt."""
    rot = math.radians(rotation_deg)
    c, s = abs(math.cos(rot)), abs(math.sin(rot))
    wp = iw * c + ih * s
    hp = iw * s + ih * c
    scale = min(tw / max(wp, 1.0), th / max(hp, 1.0))
    return max(_SCALE_MIN, min(_SCALE_MAX, scale))


def fit_background(state: DesignState) -> None:
    """Hintergrund zentrieren und so skalieren, dass er vollständig sichtbar ist."""
    if state.bg_surface is None:
        return
    iw = float(state.bg_surface.get_width())
    ih = float(state.bg_surface.get_height())
    if iw < 1 or ih < 1:
        return

    tw, th = _target_size_px(state)
    # Zeichen-Pipeline: sc = base * bg_img_scale
    base = _bg_base_scale(state, iw, ih)
    sc = _contain_scale(iw, ih, tw, th, state.bg_img_rotation)
    state.bg_img_x_mm = 0.0
    state.bg_img_y_mm = 0.0
    state.bg_img_scale = max(_SCALE_MIN, min(_SCALE_MAX, sc / base))


def fit_image_cover(img: ImageElement, state: DesignState) -> None:
    """Bild zentrieren und in den Druckbereich einpassen (vollständig sichtbar).

    Name historisch („cover“); Verhalten ist Contain/Einpassen.
    Rotation wird über die axis-aligned Bounding Box berücksichtigt.
    """
    if img.surface is None:
        return
    iw = float(img.surface.get_width())
    ih = float(img.surface.get_height())
    if iw < 1 or ih < 1:
        return

    tw, th = _target_size_px(state)
    scale = _contain_scale(iw, ih, tw, th, img.rotation)
    img.x = 0.0
    img.y = 0.0
    img.scale_x = scale
    img.scale_y = scale
