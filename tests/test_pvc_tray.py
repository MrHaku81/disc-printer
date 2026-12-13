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
        loaded, state_b, edit = fmt.load(p)
        self.assertEqual(loaded.media, MEDIA_PVC)
        self.assertEqual(loaded.pvc_slots, "A")
        self.assertFalse(loaded.show_nfc_guide)
        self.assertTrue(loaded.is_pvc)
        self.assertEqual(edit, "A")
        self.assertEqual(state_b.media, MEDIA_PVC)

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
        loaded, _, _ = fmt.load(p)
        self.assertAlmostEqual(loaded.bg_img_rotation, 90.0)

    def test_dual_card_round_trip(self):
        a = DesignState()
        a.media = MEDIA_PVC
        a.pvc_slots = "both"
        a.set_bg_color(1.0, 0.0, 0.0, 1.0)
        b = DesignState()
        b.media = MEDIA_PVC
        b.set_bg_color(0.0, 0.0, 1.0, 1.0)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 4, 4)
        cairo.Context(surf).paint()
        b.set_bg_image(surf, "blue.png")
        b.bg_img_scale = 1.5
        p = Path(self._tmp.name) / "dual.discprint"
        fmt.save(p, a, state_b=b, edit_slot="B")
        data = json.loads(zipfile.ZipFile(p).read("design.json"))
        self.assertIn("card_b", data)
        self.assertEqual(data["edit_slot"], "B")
        la, lb, edit = fmt.load(p)
        self.assertEqual(edit, "B")
        self.assertAlmostEqual(la.bg_color[0], 1.0)
        self.assertAlmostEqual(lb.bg_color[2], 1.0)
        self.assertIsNotNone(lb.bg_surface)
        self.assertAlmostEqual(lb.bg_img_scale, 1.5)

    def test_old_files_default_to_disc(self):
        p = Path(self._tmp.name) / "old.discprint"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("design.json", json.dumps({"version": 2, "hub_size": 50}))
        st, state_b, edit = fmt.load(p)
        self.assertEqual(st.media, MEDIA_DISC)
        self.assertFalse(st.is_pvc)
        self.assertEqual(edit, "A")
        self.assertEqual(state_b.media, MEDIA_DISC)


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

    def test_dual_designs_print_different_slots(self):
        a = DesignState()
        a.media = MEDIA_PVC
        a.pvc_slots = "both"
        a.set_bg_color(1.0, 0.0, 0.0, 1.0)
        b = DesignState()
        b.media = MEDIA_PVC
        b.set_bg_color(0.0, 0.0, 1.0, 1.0)
        page = DiscCanvas.render_for_print(a, state_b=b)
        ppm = PRINT_PPM

        def sample(slot):
            cx = int((slot.x_mm + slot.w_mm / 2) * ppm)
            cy = int((slot.y_mm + slot.h_mm / 2) * ppm)
            probe = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1)
            cr = cairo.Context(probe)
            cr.set_source_surface(page, -cx, -cy)
            cr.paint()
            probe.flush()
            return bytes(probe.get_data()[:4])

        ba, ga, ra, _ = sample(CANON_MP_SLOTS[0])
        bb, gb, rb, _ = sample(CANON_MP_SLOTS[1])
        self.assertGreater(ra, 100)
        self.assertLess(ba, 80)
        self.assertGreater(bb, 100)
        self.assertLess(rb, 80)


class FitTests(unittest.TestCase):
    def test_fit_background_contains_in_disc(self):
        from disc_printer.fit import fit_background
        from disc_printer.constants import BG_FIT_MM, PRINT_PPM
        st = DesignState()
        # Querformat: Default-Zoom 1.0 = Cover; Einpassen = Contain < 1
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 800, 600)
        st.set_bg_image(surf, "t.png")
        st.bg_img_x_mm = 3.0
        st.bg_img_y_mm = -2.0
        st.bg_img_scale = 2.5
        fit_background(st)
        self.assertEqual((st.bg_img_x_mm, st.bg_img_y_mm), (0.0, 0.0))
        # Contain-Faktor = min/max der Seiten = 600/800
        self.assertAlmostEqual(st.bg_img_scale, 600 / 800, places=4)
        self.assertLess(st.bg_img_scale, 1.0)

    def test_fit_image_contains_in_card(self):
        from disc_printer.fit import fit_image_cover
        from disc_printer.model import ImageElement
        st = DesignState()
        st.media = MEDIA_PVC
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 800, 600)
        img = ImageElement(surface=surf, file_path="t.png",
                           x=5.0, y=5.0, scale_x=0.1, scale_y=0.1)
        fit_image_cover(img, st)
        self.assertEqual((img.x, img.y), (0.0, 0.0))
        self.assertAlmostEqual(img.scale_x, img.scale_y)
        # Contain: ganze Breite der Karte, Höhe bleibt innerhalb
        tw = CARD_W_MM * PRINT_PPM
        th = CARD_H_MM * PRINT_PPM
        self.assertAlmostEqual(img.scale_x, min(tw / 800, th / 600), places=4)
        self.assertLessEqual(800 * img.scale_x, tw + 0.01)
        self.assertLessEqual(600 * img.scale_y, th + 0.01)


if __name__ == "__main__":
    unittest.main()
