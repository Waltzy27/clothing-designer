"""gui.render (split from the single-file script)."""
from typing import Any, Dict, Tuple

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPixmap


FIBER_COLORS = {
    "Natural Cream / Ecru": QColor("#ede0cc"), "Ocean Teal": QColor("#2a9d8f"),
    "Crimson Red": QColor("#d62828"), "Jet Black": QColor("#22262c"),
    "Sage Green": QColor("#84a98c"), "Terracotta": QColor("#e07a5f"),
    "Navy Blue": QColor("#2b4570"), "Blush Pink": QColor("#f2b5c4"),
    "Gold / Champagne": QColor("#d4af37"), "Plum / Wine": QColor("#6d2e46"),
}


WEAVE_OVERRIDE_MAP = {
    "Sheer Power Mesh": "sheer_mesh",
    "Opaque Knit / Spandex": "knit",
    "Crisp Woven": "woven",
    "Rib Knit": "rib",
    "Open Linen": "open_woven",
    "Twill / Denim": "twill",
}


def build_density_tile_brush(viz_params: Dict[str, Any], fiber_color: QColor, scale_px_per_cm: float = 6.0) -> Tuple[QBrush, float]:
    disc = viz_params.get("discipline", "Woven & Knit")
    dark_shade, light_shade = fiber_color.darker(130), fiber_color.lighter(118)

    if disc == "Macramé":
        cord_mm, pair_spacing_cm = viz_params.get("cord_mm", 3.0), max(0.5, viz_params.get("pair_spacing_cm", 1.5))
        knot_spacing, knot_type = viz_params.get("knot_spacing", 1.0), viz_params.get("knot_type", "Alternating Square Knot Mesh (Open)")
        cell_w = max(8, min(96, int(round(pair_spacing_cm * scale_px_per_cm * 2.0))))
        cell_h = max(8, min(96, int(round(cell_w * (0.68 if "Dense" in knot_type else 1.15) * knot_spacing))))
        stroke_px = max(1.1, (cord_mm / 10.0) * scale_px_per_cm * 1.15)
        img = QImage(cell_w, cell_h, QImage.Format.Format_ARGB32_Premultiplied); img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen_cord = QPen(fiber_color, stroke_px, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        pen_knot = QPen(dark_shade, stroke_px * 1.45, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        pen_hi = QPen(light_shade, max(0.6, stroke_px * 0.45), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        if "Double Half Hitch" in knot_type:
            p.setPen(pen_cord); p.drawLine(0, int(cell_h * 0.25), cell_w, int(cell_h * 0.25)); p.drawLine(0, int(cell_h * 0.75), cell_w, int(cell_h * 0.75))
            p.setPen(pen_knot)
            for x in range(0, cell_w, max(4, int(stroke_px * 2.2))): p.drawLine(x, 0, x, cell_h)
        elif "Spiral" in knot_type:
            cx = cell_w * 0.5
            p.setPen(pen_cord); p.drawLine(QPointF(cx - stroke_px * 0.6, 0), QPointF(cx + stroke_px * 0.6, cell_h * 0.5)); p.drawLine(QPointF(cx + stroke_px * 0.6, cell_h * 0.5), QPointF(cx - stroke_px * 0.6, cell_h))
            p.setPen(pen_knot); p.drawLine(QPointF(cx + stroke_px * 0.6, 0), QPointF(cx - stroke_px * 0.6, cell_h * 0.5)); p.drawLine(QPointF(cx - stroke_px * 0.6, cell_h * 0.5), QPointF(cx + stroke_px * 0.6, cell_h))
        else:
            p.setPen(pen_cord); p.drawLine(0, 0, cell_w, cell_h); p.drawLine(cell_w, 0, 0, cell_h)
            p.setPen(pen_hi); p.drawLine(0, 0, cell_w, cell_h)
            p.setPen(pen_knot); bar_w = max(2.0, stroke_px * 1.4)
            p.drawLine(QPointF(cell_w * 0.5 - bar_w, cell_h * 0.5), QPointF(cell_w * 0.5 + bar_w, cell_h * 0.5))
            p.drawLine(QPointF(0, 0), QPointF(bar_w, 0)); p.drawLine(QPointF(cell_w - bar_w, 0), QPointF(cell_w, 0))
            p.drawLine(QPointF(0, cell_h), QPointF(bar_w, cell_h)); p.drawLine(QPointF(cell_w - bar_w, cell_h), QPointF(cell_w, cell_h))
        p.end()

    elif disc == "Crochet":
        sts_10, rows_10 = max(4.0, viz_params.get("sts_per_10", 16.0)), max(3.0, viz_params.get("rows_per_10", 12.0))
        hook_mm, strands, pattern = viz_params.get("hook_mm", 4.0), viz_params.get("yarn_strands", 1), viz_params.get("stitch_pattern", "Half-Double Crochet")
        cell_w, cell_h = max(7, min(64, int(round((10.0 / sts_10) * scale_px_per_cm * 1.8)))), max(7, min(64, int(round((10.0 / rows_10) * scale_px_per_cm * 1.8))))
        fiber_px = max(1.0, (hook_mm * 0.36 + (strands - 1) * 0.75) * (scale_px_per_cm / 6.0))
        img = QImage(cell_w, cell_h, QImage.Format.Format_ARGB32_Premultiplied); img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen_main = QPen(fiber_color, fiber_px, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        pen_sh = QPen(dark_shade, max(0.8, fiber_px * 0.85), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        if "Open Mesh" in pattern:
            p.setPen(pen_main); p.drawLine(0, int(fiber_px), cell_w, int(fiber_px)); p.drawLine(int(cell_w * 0.5), 0, int(cell_w * 0.5), cell_h)
        elif "Double Crochet" in pattern:
            p.setPen(pen_main); p.drawLine(0, int(fiber_px), cell_w, int(fiber_px)); p.drawLine(QPointF(cell_w * 0.42, 0), QPointF(cell_w * 0.58, cell_h))
            p.setPen(pen_sh); p.drawLine(QPointF(cell_w * 0.58, 0), QPointF(cell_w * 0.42, cell_h))
        elif "Single Crochet" in pattern:
            bg = QColor(fiber_color); bg.setAlpha(185); p.fillRect(0, 0, cell_w, cell_h, bg)
            p.setPen(pen_sh); p.drawLine(QPointF(1, cell_h * 0.2), QPointF(cell_w * 0.5, cell_h * 0.9)); p.drawLine(QPointF(cell_w - 1, cell_h * 0.2), QPointF(cell_w * 0.5, cell_h * 0.9))
            p.setPen(QPen(light_shade, max(0.8, fiber_px * 0.6))); p.drawLine(0, int(cell_h * 0.15), cell_w, int(cell_h * 0.15))
        else:
            p.setPen(pen_main); p.drawLine(0, int(cell_h * 0.18), cell_w, int(cell_h * 0.18)); p.drawLine(QPointF(cell_w * 0.22, cell_h * 0.2), QPointF(cell_w * 0.5, cell_h)); p.drawLine(QPointF(cell_w * 0.78, cell_h * 0.2), QPointF(cell_w * 0.5, cell_h))
            p.setPen(pen_sh); p.drawLine(QPointF(cell_w * 0.5, cell_h * 0.2), QPointF(cell_w * 0.5, cell_h))
        p.end()

    else:
        weave, cell = viz_params.get("weave", "woven"), 16
        img = QImage(cell, cell, QImage.Format.Format_ARGB32_Premultiplied); img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if weave == "sheer_mesh":
            sheer_col = QColor(fiber_color); sheer_col.setAlpha(135)
            p.setPen(QPen(sheer_col, 1.2)); p.drawLine(0, 0, cell, cell); p.drawLine(cell, 0, 0, cell)
        elif weave == "open_woven":
            bg = QColor(fiber_color); bg.setAlpha(215); p.fillRect(0, 0, cell, cell, bg)
            p.setPen(QPen(dark_shade, 1.0)); p.drawLine(0, 4, cell, 4); p.drawLine(4, 0, 4, cell)
        elif weave == "rib":
            bg = QColor(fiber_color); bg.setAlpha(245); p.fillRect(0, 0, cell, cell, bg)
            p.setPen(QPen(dark_shade, 2.0)); p.drawLine(4, 0, 4, cell); p.drawLine(12, 0, 12, cell)
        elif weave == "twill":
            bg = QColor(fiber_color); bg.setAlpha(252); p.fillRect(0, 0, cell, cell, bg)
            p.setPen(QPen(dark_shade, 1.4)); p.drawLine(0, cell, cell, 0)
        else:
            bg = QColor(fiber_color); bg.setAlpha(245); p.fillRect(0, 0, cell, cell, bg)
            p.setPen(QPen(dark_shade, 0.7)); p.drawLine(0, cell // 2, cell, cell // 2); p.drawLine(cell // 2, 0, cell // 2, cell)
        p.end()

    w, h = img.width(), img.height()
    stride = 2 if (w * h > 900) else 1
    alpha_sum, sample_count = 0.0, 0
    for yy in range(0, h, stride):
        for xx in range(0, w, stride):
            alpha_sum += img.pixelColor(xx, yy).alpha() / 255.0; sample_count += 1
    return QBrush(QPixmap.fromImage(img)), (alpha_sum / max(1, sample_count)) * 100.0
