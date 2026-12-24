from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import cairo
from gi.repository import Pango

from ._log import log
from .constants import (
    DEFAULT_INNER_MM, DEFAULT_OUTER_MM, DEFAULT_MEDIA,
    INNER_MIN_MM, INNER_MAX_MM, MEDIA_DISC, MEDIA_PVC,
    OUTER_MIN_MM, OUTER_MAX_MM,
)
from .model import DesignState, TextElement, ImageElement
from .units import clamp


DESIGN_JSON    = "design.json"
# Version 2 seit 0.1.0. „outer_diameter“ (seit 0.2.0) ist ein zusätzlicher
# Schlüssel: ältere Versionen ignorieren ihn und lesen die Datei weiter.
# „card_b“ / „edit_slot“ (PVC, zwei unabhängige Kartendesigns) sind optional.
FORMAT_VERSION = 2


def _rgb_to_hex(r: float, g: float, b: float) -> str:
    return "#{:02x}{:02x}{:02x}".format(
        round(r * 255), round(g * 255), round(b * 255)
    )


def _hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0


def _serialize_card_content(state: DesignState, prefix: str,
                            img_files: dict[str, bytes]) -> dict:
    """Elemente + Hintergrund eines Designs; Dateinamen mit prefix."""
    elements: list[dict] = []

    for i, img in enumerate(state.images):
        fname = f"{prefix}img_{i}.png"
        buf = io.BytesIO()
        img.surface.write_to_png(buf)
        img_files[fname] = buf.getvalue()
        elements.append({
            "type":     "image",
            "file":     fname,
            "x":        img.x,
            "y":        img.y,
            "scale_x":  img.scale_x,
            "scale_y":  img.scale_y,
            "rotation": img.rotation,
            "z":        img.z,
            "opacity":  img.opacity,
            "flip_h":     img.flip_h,
            "flip_v":     img.flip_v,
            "locked":     img.locked,
            "visible":    img.visible,
            "brightness": img.brightness,
            "contrast":   img.contrast,
        })

    for elem in state.elements:
        r, g, b, _a = elem.color
        elements.append({
            "type":     "text",
            "content":  elem.text,
            "x":        elem.x_mm,
            "y":        elem.y_mm,
            "font":     elem.font_desc_str,
            "color":    _rgb_to_hex(r, g, b),
            "rotation": 0.0,
            "z":        elem.z,
            "locked":   elem.locked,
            "visible":  elem.visible,
        })

    bg_r, bg_g, bg_b, _ = state.bg_color
    out: dict = {
        "hub_size":         state.inner_mm,
        "outer_diameter":   state.outer_mm,
        "background_color": _rgb_to_hex(bg_r, bg_g, bg_b),
        "elements":         elements,
    }
    if state.bg_surface is not None:
        fname = f"{prefix}bg.png"
        buf = io.BytesIO()
        state.bg_surface.write_to_png(buf)
        img_files[fname] = buf.getvalue()
        out["bg_image"] = {
            "file":     fname,
            "x":        state.bg_img_x_mm,
            "y":        state.bg_img_y_mm,
            "scale":    state.bg_img_scale,
            "rotation": state.bg_img_rotation,
        }
    return out


def save(path: str | Path, state: DesignState,
         state_b: DesignState | None = None,
         edit_slot: str = "A") -> None:
    """Speichert DesignState als .discprint ZIP-Datei (Format v2).

    Bei PVC optional zweites Kartendesign ``state_b`` (Slot B).
    """
    img_files: dict[str, bytes] = {}
    card_a = _serialize_card_content(state, "", img_files)

    design: dict = {
        "version":          FORMAT_VERSION,
        "media":            state.media,
        "pvc_slots":        state.pvc_slots,
        "show_nfc_guide":   state.show_nfc_guide,
        "edit_slot":        edit_slot if edit_slot in ("A", "B") else "A",
        **card_a,
    }

    if state.is_pvc and state_b is not None:
        design["card_b"] = _serialize_card_content(state_b, "b_", img_files)

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(DESIGN_JSON, json.dumps(design, indent=2, ensure_ascii=False))
        for name, data in img_files.items():
            zf.writestr(name, data)

    log.info(f"Design saved: {path}")


def _diameter(design: dict, key: str, default: float,
              lo: float, hi: float) -> float:
    """Durchmesser aus der Datei, auf den einstellbaren Bereich begrenzt."""
    raw = design.get(key, default)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        value = float("nan")
    if value != value or value in (float("inf"), float("-inf")):
        log.warning(f"Design file: invalid {key}={raw!r}, using {default}")
        return default
    limited = round(clamp(value, lo, hi), 1)
    if limited != value:
        log.warning(f"Design file: {key}={value} outside {lo}–{hi} mm, using {limited}")
    return limited


def _load_card_into(state: DesignState, card: dict, img_data: dict[str, bytes],
                    version: int) -> None:
    """Füllt state mit Karteninhalt aus card-Dict (ohne media/pvc_slots)."""
    bg_r, bg_g, bg_b = _hex_to_rgb(card.get("background_color", "#ffffff"))
    state.inner_mm = _diameter(card, "hub_size", DEFAULT_INNER_MM,
                               INNER_MIN_MM, INNER_MAX_MM)
    state.outer_mm = _diameter(card, "outer_diameter", DEFAULT_OUTER_MM,
                               OUTER_MIN_MM, OUTER_MAX_MM)
    state.set_bg_color(bg_r, bg_g, bg_b, 1.0)
    state.images.clear()
    state.elements.clear()
    state.selected_element = None
    state.selected_image = None
    state.clear_bg_image()

    if version >= 2 and "bg_image" in card:
        info  = card["bg_image"]
        fname = info.get("file", "bg.png")
        if fname in img_data:
            state.set_bg_image(
                cairo.ImageSurface.create_from_png(io.BytesIO(img_data[fname])), "")
            state.bg_img_x_mm  = float(info.get("x", 0.0))
            state.bg_img_y_mm  = float(info.get("y", 0.0))
            state.bg_img_scale = float(info.get("scale", 1.0))
            state.bg_img_rotation = float(info.get("rotation", 0.0))

    for elem_d in sorted(card.get("elements", []), key=lambda e: e.get("z", 0)):
        etype = elem_d.get("type")

        if etype == "image":
            fname = elem_d.get("file", "")
            if fname not in img_data:
                continue
            surface = cairo.ImageSurface.create_from_png(io.BytesIO(img_data[fname]))

            if version == 1:
                state.set_bg_image(surface, "")
                state.bg_img_x_mm  = float(elem_d.get("x", 0.0))
                state.bg_img_y_mm  = float(elem_d.get("y", 0.0))
                state.bg_img_scale = float(elem_d.get("scale_x", 1.0))
            else:
                state.images.append(ImageElement(
                    surface   = surface,
                    file_path = fname,
                    x         = float(elem_d.get("x", 0.0)),
                    y         = float(elem_d.get("y", 0.0)),
                    scale_x   = float(elem_d.get("scale_x", 1.0)),
                    scale_y   = float(elem_d.get("scale_y", 1.0)),
                    rotation  = float(elem_d.get("rotation", 0.0)),
                    opacity   = float(elem_d.get("opacity", 1.0)),
                    z         = int(elem_d.get("z", 0)),
                    flip_h    = bool(elem_d.get("flip_h", False)),
                    flip_v    = bool(elem_d.get("flip_v", False)),
                    locked     = bool(elem_d.get("locked",     False)),
                    visible    = bool(elem_d.get("visible",    True)),
                    brightness = float(elem_d.get("brightness", 1.0)),
                    contrast   = float(elem_d.get("contrast",   1.0)),
                ))

        elif etype == "text":
            desc     = Pango.FontDescription.from_string(elem_d.get("font", "Sans 24"))
            family   = desc.get_family() or "Sans"
            raw_size = desc.get_size()
            size_pt  = (raw_size / Pango.SCALE) if raw_size > 0 else 24.0
            bold     = desc.get_weight() >= Pango.Weight.BOLD
            italic   = desc.get_style() == Pango.Style.ITALIC
            cr, cg, cb = _hex_to_rgb(elem_d.get("color", "#000000"))
            t = TextElement(
                text         = elem_d.get("content", ""),
                font_family  = family,
                font_size_pt = size_pt,
                bold         = bold,
                italic       = italic,
                color        = (cr, cg, cb, 1.0),
                x_mm         = float(elem_d.get("x", 0.0)),
                y_mm         = float(elem_d.get("y", 0.0)),
                z            = int(elem_d.get("z", 100)),
            )
            t.locked  = bool(elem_d.get("locked", False))
            t.visible = bool(elem_d.get("visible", True))
            state.elements.append(t)


def load(path: str | Path
         ) -> tuple[DesignState, DesignState, str]:
    """Lädt eine .discprint Datei.

    Rückgabe: (Slot A / Disc-Design, Slot B, edit_slot).
    Ohne ``card_b`` ist Slot B ein leeres Design mit denselben Media-Feldern.
    """
    with zipfile.ZipFile(path, "r") as zf:
        design: dict = json.loads(zf.read(DESIGN_JSON))
        img_data: dict[str, bytes] = {
            name: zf.read(name)
            for name in zf.namelist()
            if name != DESIGN_JSON
        }

    version  = int(design.get("version", 1))
    state_a = DesignState()
    media = design.get("media", DEFAULT_MEDIA)
    state_a.media = media if media in (MEDIA_DISC, MEDIA_PVC) else DEFAULT_MEDIA
    slots = design.get("pvc_slots", "both")
    state_a.pvc_slots = slots if slots in ("both", "A", "B") else "both"
    state_a.show_nfc_guide = bool(design.get("show_nfc_guide", True))
    edit_slot = design.get("edit_slot", "A")
    if edit_slot not in ("A", "B"):
        edit_slot = "A"

    _load_card_into(state_a, design, img_data, version)

    state_b = DesignState()
    state_b.media = state_a.media
    state_b.pvc_slots = state_a.pvc_slots
    state_b.show_nfc_guide = state_a.show_nfc_guide
    if isinstance(design.get("card_b"), dict):
        _load_card_into(state_b, design["card_b"], img_data, version)

    n_img = len(state_a.images) + len(state_b.images)
    n_txt = len(state_a.elements) + len(state_b.elements)
    log.info(
        f"Design loaded: {path} "
        f"(v{version}, media={state_a.media}, "
        f"inner={state_a.inner_mm}mm, outer={state_a.outer_mm}mm, "
        f"{n_img} image(s), {n_txt} text(s), edit={edit_slot})"
    )
    return state_a, state_b, edit_slot
