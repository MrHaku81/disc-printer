"""PVC CR80 / Canon MP-Tray: Geometrie, Dateiformat, Druckraster."""
import os
os.environ["DISC_PRINTER_LOG_FILE"] = ""

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import cairo

from disc_printer import file_format as fmt
from disc_printer.constants import (
    CARD_H_MM, CARD_W_MM, DISC_MM, MEDIA_DISC, MEDIA_PVC, PRINT_PPM, PRINT_PX,
)
from disc_printer.gui.canvas import DiscCanvas
from disc_printer.model import DesignState
from disc_printer.tray import CANON_MP_SLOTS, TrayCalibration, slot_rect


class TrayGeometryTests(unittest.TestCase):
    def test_slots_fit_on_page(self):
        for slot in CANON_MP_SLOTS:
            x, y, w, h = slot_rect(slot)
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(x + w, DISC_MM + 0.01)
            self.assertLessEqual(y + h, DISC_MM + 0.01)
            self.assertAlmostEqual(w, CARD_W_MM, places=2)
            self.assertAlmostEqual(h, CARD_H_MM, places=2)

    def test_calibration_shifts_slots(self):
        cal = TrayCalibration(dx_mm=0.5, dy_mm=-0.25)
        x0, y0, _, _ = slot_rect(CANON_MP_SLOTS[0])
        x1, y1, _, _ = slot_rect(CANON_MP_SLOTS[0], cal)
        self.assertAlmostEqual(x1 - x0, 0.5, places=3)
        self.assertAlmostEqual(y1 - y0, -0.25, places=3)

    def test_asymmetric_layout(self):
        """Gemessene Slots sitzen leicht rechts der Mitte und oben."""
        a = CANON_MP_SLOTS[0]
        centre_x = a.x_mm + a.w_mm / 2
        self.assertGreater(centre_x, DISC_MM / 2)
        self.assertLess(a.y_mm, 5.0)


class PvcFileFormatTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def test_round_trip_media(self):
        s = DesignState()
        s.media = MEDIA_PVC
        s.pvc_slots = "A"
        s.show_nfc_guide = False
        p = Path(self._tmp.name) / "card.discprint"
        fmt.save(p, s)
        data = json.loads(zipfile.ZipFile(p).read("design.json"))
        self.assertEqual(data["media"], MEDIA_PVC)
        self.assertEqual(data["pvc_slots"], "A")
        loaded = fmt.load(p)
        self.assertEqual(loaded.media, MEDIA_PVC)
        self.assertEqual(loaded.pvc_slots, "A")
        self.assertFalse(loaded.show_nfc_guide)
        self.assertTrue(loaded.is_pvc)

    def test_bg_rotation_round_trip(self):
        s = DesignState()
        s.media = MEDIA_PVC
        # 1×1 PNG als Hintergrund
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 8, 8)
        cr = cairo.Context(surf)
        cr.set_source_rgb(1, 0, 0)
        cr.paint()
        s.set_bg_image(surf, "red.png")
        s.bg_img_rotation = 90.0
        p = Path(self._tmp.name) / "rot.discprint"
        fmt.save(p, s)
        data = json.loads(zipfile.ZipFile(p).read("design.json"))
        self.assertEqual(data["bg_image"]["rotation"], 90.0)
        loaded = fmt.load(p)
        self.assertAlmostEqual(loaded.bg_img_rotation, 90.0)

    def test_old_files_default_to_disc(self):
        p = Path(self._tmp.name) / "old.discprint"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("design.json", json.dumps({"version": 2, "hub_size": 50}))
        st = fmt.load(p)
        self.assertEqual(st.media, MEDIA_DISC)
        self.assertFalse(st.is_pvc)


class PvcRenderTests(unittest.TestCase):
    def test_card_surface_size(self):
        st = DesignState()
        st.media = MEDIA_PVC
        st.set_bg_color(0.1, 0.2, 0.8, 1.0)
        card = DiscCanvas.render_card_surface(st)
        self.assertEqual(card.get_width(), round(CARD_W_MM * PRINT_PPM))
        self.assertEqual(card.get_height(), round(CARD_H_MM * PRINT_PPM))

    def test_tray_page_size_and_ink_in_slots(self):
        st = DesignState()
        st.media = MEDIA_PVC
        st.pvc_slots = "both"
        st.set_bg_color(1.0, 0.0, 0.0, 1.0)  # kräftiges Rot
        page = DiscCanvas.render_for_print(st)
        self.assertEqual(page.get_width(), PRINT_PX)
        self.assertEqual(page.get_height(), PRINT_PX)

        # Pixel in Slot A Mitte sollte nicht weiß sein
        ppm = PRINT_PPM
        slot = CANON_MP_SLOTS[0]
        cx = int((slot.x_mm + slot.w_mm / 2) * ppm)
        cy = int((slot.y_mm + slot.h_mm / 2) * ppm)
        page.flush()
        # RGB24 Cairo: stride may pad; sample via another surface paint
        probe = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1)
        cr = cairo.Context(probe)
        cr.set_source_surface(page, -cx, -cy)
        cr.paint()
        probe.flush()
        data = bytes(probe.get_data()[:4])
        # BGRA little-endian; rot → non-zero R channel after unpremultiply-ish check
        b, g, r, a = data[0], data[1], data[2], data[3]
        self.assertGreater(r, 100, f"expected red ink at slot centre, got BGRA={data!r}")
        self.assertLess(b, 80)
        self.assertLess(g, 80)

    def test_slot_a_only_leaves_bottom_white(self):
        st = DesignState()
        st.media = MEDIA_PVC
        st.pvc_slots = "A"
        st.set_bg_color(0.0, 0.0, 0.0, 1.0)
        page = DiscCanvas.render_for_print(st)
        ppm = PRINT_PPM
        slot_b = CANON_MP_SLOTS[1]
        cx = int((slot_b.x_mm + slot_b.w_mm / 2) * ppm)
        cy = int((slot_b.y_mm + slot_b.h_mm / 2) * ppm)
        probe = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1)
        cr = cairo.Context(probe)
        cr.set_source_surface(page, -cx, -cy)
        cr.paint()
        probe.flush()
        b, g, r, _a = bytes(probe.get_data()[:4])
        # Weiß ≈ 255
        self.assertGreater(r, 240)
        self.assertGreater(g, 240)
        self.assertGreater(b, 240)


if __name__ == "__main__":
    unittest.main()
