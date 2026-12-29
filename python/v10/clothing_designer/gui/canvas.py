"""gui.canvas (split from the single-file script)."""
import copy
from typing import Any, Dict, List, Optional, Tuple

from PyQt6.QtCore import QPointF, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QGraphicsEllipseItem, QGraphicsItem, QGraphicsPolygonItem, QGraphicsRectItem, QGraphicsScene, QGraphicsView
from shapely import affinity
from shapely.geometry import Polygon

from ..drapexd import apply_pleats_or_scallops_to_piece, generate_flounce_or_ruffle_for_piece, rotate_bodice_dart
from ..export import layout_pieces
from ..generators import recompute_result_tables_and_manifest
from ..geometry import build_piece_shapely_polygon, compute_live_seam_deltas, cubic_bezier, deform_piece_smooth, extract_control_indices, generate_hardware_geometry, mirror_piece_to_shapely, polyline_length, recompute_piece_geometry, solve_catenary_curve
from ..gui.render import FIBER_COLORS, WEAVE_OVERRIDE_MAP, build_density_tile_brush
from ..models import BodyMeasurements, CatenaryDrape, CutoutFeature, GenerationResult, HardwareAnchor, PatternPiece, Point2D


class SelectablePiecePolygon(QGraphicsPolygonItem):
    def __init__(self, poly: QPolygonF, piece_idx: int, canvas_view: "PatternCanvasView"):
        super().__init__(poly)
        self.piece_idx, self.canvas_view = piece_idx, canvas_view
        self.setAcceptHoverEvents(True)

    def mousePressEvent(self, event):
        if self.canvas_view.edit_mode and event.button() == Qt.MouseButton.LeftButton:
            event.accept()
            idx = self.piece_idx
            QTimer.singleShot(0, lambda: self.canvas_view.select_piece(idx))
            return
        super().mousePressEvent(event)


class EditableNodeHandle(QGraphicsEllipseItem):
    def __init__(self, canvas_view: "PatternCanvasView", piece: PatternPiece, ox_cm: float, oy_cm: float, scale: float, control_indices: List[int], ctrl_pos: int):
        r = 5.5
        super().__init__(-r, -r, 2 * r, 2 * r)
        self.canvas_view, self.piece, self.ox_cm, self.oy_cm, self.scale = canvas_view, piece, ox_cm, oy_cm, scale
        self.control_indices, self.ctrl_pos, self.v_idx = control_indices, ctrl_pos, control_indices[ctrl_pos]
        vx, vy = piece.sew_outline[self.v_idx]
        self.fold_locked = piece.on_fold and abs(vx) < 0.05
        self.start_pt_cm, self.base_outline_snapshot, self._dragging = (vx, vy), [], False
        self.setPos((vx + ox_cm) * scale, (vy + oy_cm) * scale); self.setZValue(50); self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setBrush(QBrush(QColor("#ffd166" if self.fold_locked else "#38bdf8"))); self.setPen(QPen(QColor("#0f172a"), 1.6))
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True); self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True; self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.base_outline_snapshot = list(self.piece.sew_outline)
            self.start_pt_cm = self.piece.sew_outline[self.v_idx]
            self.canvas_view.push_undo_snapshot()
        super().mousePressEvent(event)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self._dragging:
            nx_cm, ny_cm = value.x() / self.scale - self.ox_cm, value.y() / self.scale - self.oy_cm
            if self.canvas_view.snap_grid: nx_cm, ny_cm = round(nx_cm * 2.0) / 2.0, round(ny_cm * 2.0) / 2.0
            if self.fold_locked: nx_cm = 0.0
            elif self.piece.on_fold: nx_cm = max(0.0, nx_cm)
            dx, dy = nx_cm - self.start_pt_cm[0], ny_cm - self.start_pt_cm[1]
            self.piece.sew_outline = deform_piece_smooth(self.base_outline_snapshot, self.control_indices, self.ctrl_pos, dx, dy, self.piece.on_fold)
            self.canvas_view.on_live_node_drag(self.piece, (nx_cm, ny_cm), (dx, dy))
            return QPointF((nx_cm + self.ox_cm) * self.scale, (ny_cm + self.oy_cm) * self.scale)
        return super().itemChange(change, value)

    def mouseReleaseEvent(self, event):
        was_dragging = self._dragging
        if was_dragging: self._dragging = False; self.setCursor(Qt.CursorShape.OpenHandCursor)
        super().mouseReleaseEvent(event)
        if was_dragging:
            piece, canvas = self.piece, self.canvas_view
            QTimer.singleShot(0, lambda: canvas.on_node_drag_committed(piece))


class DraggableFeatureHandle(QGraphicsRectItem):
    def __init__(self, canvas_view: "PatternCanvasView", piece: PatternPiece, feature: Any, is_cutout: bool, ox_cm: float, oy_cm: float, scale: float):
        sz = 12.0
        super().__init__(-sz * 0.5, -sz * 0.5, sz, sz)
        self.canvas_view, self.piece, self.feature, self.is_cutout = canvas_view, piece, feature, is_cutout
        self.ox_cm, self.oy_cm, self.scale, self._dragging = ox_cm, oy_cm, scale, False
        self.setPos((feature.cx_cm + ox_cm) * scale, (feature.cy_cm + oy_cm) * scale); self.setZValue(60); self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setBrush(QBrush(QColor("#f43f5e" if is_cutout else "#f59e0b"))); self.setPen(QPen(QColor("#ffffff" if is_cutout else "#0f172a"), 1.6))
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True); self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True; self.canvas_view.push_undo_snapshot()
        super().mousePressEvent(event)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self._dragging:
            nx_cm, ny_cm = value.x() / self.scale - self.ox_cm, value.y() / self.scale - self.oy_cm
            if self.canvas_view.snap_grid: nx_cm, ny_cm = round(nx_cm * 2.0) / 2.0, round(ny_cm * 2.0) / 2.0
            self.feature.cx_cm, self.feature.cy_cm = nx_cm, ny_cm
            self.canvas_view._emit_hud(f"Moving {'Cutout' if self.is_cutout else 'Hardware'} → ({nx_cm:.1f}, {ny_cm:.1f}) cm")
            return QPointF((nx_cm + self.ox_cm) * self.scale, (ny_cm + self.oy_cm) * self.scale)
        return super().itemChange(change, value)

    def mouseReleaseEvent(self, event):
        was_dragging = self._dragging
        if was_dragging: self._dragging = False
        super().mouseReleaseEvent(event)
        if was_dragging:
            piece, canvas = self.piece, self.canvas_view
            QTimer.singleShot(0, lambda: canvas.on_node_drag_committed(piece))


class PatternCanvasView(QGraphicsView):
    pattern_edited = pyqtSignal()
    piece_selected = pyqtSignal(object)
    hud_updated = pyqtSignal(str, bool)

    def __init__(self):
        super().__init__()
        self.scene = QGraphicsScene(self); self.setScene(self.scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing); self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setBackgroundBrush(QBrush(QColor("#181c22")))
        self.scale_px, self.edit_mode, self.snap_grid, self.show_sa, self.show_support = 6.0, True, True, True, True
        self.current_result: Optional[GenerationResult] = None
        self.placed_cache: List[Tuple[PatternPiece, float, float]] = []
        self.selected_piece_idx, self.live_sew_item = 0, None
        self.undo_stack, self.redo_stack = [], []

    def wheelEvent(self, event):
        f = 1.15 if event.angleDelta().y() > 0 else 1.0 / 1.15
        self.scale(f, f)

    def set_edit_mode(self, enabled: bool):
        self.edit_mode = enabled
        self.setDragMode(QGraphicsView.DragMode.NoDrag if enabled else QGraphicsView.DragMode.ScrollHandDrag)
        self._redraw_scene(fit_view=False)

    def set_snap_grid(self, enabled: bool): self.snap_grid = enabled

    def get_selected_piece(self) -> Optional[PatternPiece]:
        return self.placed_cache[min(self.selected_piece_idx, len(self.placed_cache) - 1)][0] if self.placed_cache else None

    def select_piece(self, idx: int):
        if self.selected_piece_idx != idx:
            self.selected_piece_idx = idx
            self._redraw_scene(fit_view=False)
        self.piece_selected.emit(self.get_selected_piece())

    def _capture_snapshot(self):
        return copy.deepcopy(self.current_result.pieces)

    def _restore_snapshot(self, snap):
        self.current_result.pieces = copy.deepcopy(snap)
        for p in self.current_result.pieces:
            recompute_piece_geometry(p)
        recompute_result_tables_and_manifest(self.current_result)
        self._redraw_scene(fit_view=False)
        self.piece_selected.emit(self.get_selected_piece())
        self.pattern_edited.emit()

    def push_undo_snapshot(self):
        if self.current_result:
            self.undo_stack.append(self._capture_snapshot())
            if len(self.undo_stack) > 35: self.undo_stack.pop(0)
            self.redo_stack.clear()

    def undo(self):
        if self.undo_stack and self.current_result:
            self.redo_stack.append(self._capture_snapshot()); self._restore_snapshot(self.undo_stack.pop())

    def redo(self):
        if self.redo_stack and self.current_result:
            self.undo_stack.append(self._capture_snapshot()); self._restore_snapshot(self.redo_stack.pop())

    def reset_selected_piece(self):
        piece = self.get_selected_piece()
        if piece and piece.original_sew_outline:
            self.push_undo_snapshot()
            piece.sew_outline = list(piece.original_sew_outline)
            piece.cutouts.clear(); piece.hardware.clear(); piece.catenaries.clear(); piece.pleat_lines.clear()
            piece.color_override = None; piece.weave_override = None
            recompute_piece_geometry(piece); recompute_result_tables_and_manifest(self.current_result)
            self._redraw_scene(fit_view=False); self.piece_selected.emit(piece); self.pattern_edited.emit()

    # --- Phase 6 Customization Actions ---
    def set_piece_color_override(self, color_label: str):
        piece = self.get_selected_piece()
        if not piece or not self.current_result: return
        val = None if color_label == "Default (Global)" else color_label
        if piece.color_override == val: return
        self.push_undo_snapshot()
        piece.color_override = val
        recompute_result_tables_and_manifest(self.current_result)
        self.pattern_edited.emit()

    def set_piece_weave_override(self, weave_label: str):
        piece = self.get_selected_piece()
        if not piece or not self.current_result: return
        val = None if weave_label == "Default (Global)" else weave_label
        if piece.weave_override == val: return
        self.push_undo_snapshot()
        piece.weave_override = val
        recompute_result_tables_and_manifest(self.current_result)
        self.pattern_edited.emit()

    def add_catenary_to_selected(self, sag_cm: float, material: str):
        piece = self.get_selected_piece()
        if not piece or not self.current_result: return
        self.push_undo_snapshot()
        # If piece has 2+ hardware anchors, drape between the last two; else span upper bodice/waist width
        if len(piece.hardware) >= 2:
            h1, h2 = piece.hardware[-2], piece.hardware[-1]
            p1, p2 = (h1.cx_cm, h1.cy_cm), (h2.cx_cm, h2.cy_cm)
        else:
            xs, ys = [pt[0] for pt in piece.sew_outline], [pt[1] for pt in piece.sew_outline]
            min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
            y_anc = min_y + (max_y - min_y) * 0.25
            p1 = (min_x + (max_x - min_x) * 0.15, y_anc)
            p2 = (max_x - (max_x - min_x) * 0.15, y_anc)
        piece.catenaries.append(CatenaryDrape(p1[0], p1[1], p2[0], p2[1], sag_cm, material))
        recompute_result_tables_and_manifest(self.current_result)
        self._redraw_scene(fit_view=False); self.pattern_edited.emit()

    def clear_catenaries_on_selected(self):
        piece = self.get_selected_piece()
        if piece and piece.catenaries and self.current_result:
            self.push_undo_snapshot(); piece.catenaries.clear()
            recompute_result_tables_and_manifest(self.current_result)
            self._redraw_scene(fit_view=False); self.pattern_edited.emit()

    def rotate_dart_on_selected(self, target: str):
        piece = self.get_selected_piece()
        if not piece or not self.current_result: return
        self.push_undo_snapshot()
        rotate_bodice_dart(piece, target)
        recompute_piece_geometry(piece); recompute_result_tables_and_manifest(self.current_result)
        self._redraw_scene(fit_view=False); self.pattern_edited.emit()

    def apply_trim_to_selected(self, mode: str):
        piece = self.get_selected_piece()
        if not piece or not self.current_result: return
        self.push_undo_snapshot()
        if "Flounce" in mode or "Ruffle" in mode:
            new_trim = generate_flounce_or_ruffle_for_piece(piece, mode)
            if new_trim:
                self.current_result.pieces.append(new_trim)
        else:
            apply_pleats_or_scallops_to_piece(piece, mode)
            recompute_piece_geometry(piece)
        recompute_result_tables_and_manifest(self.current_result)
        self._redraw_scene(fit_view=False); self.pattern_edited.emit()

    def add_cutout_to_selected(self, shape: str, w_cm: float, h_cm: float, angle_deg: float, finish: str):
        piece = self.get_selected_piece()
        if not piece or not self.current_result: return
        self.push_undo_snapshot()
        xs, ys = [pt[0] for pt in piece.sew_outline], [pt[1] for pt in piece.sew_outline]
        cx, cy = (min(xs) + max(xs)) * 0.45, (min(ys) + max(ys)) * 0.45
        if shape == "Side-Waist / Rib": cx, cy = max(xs) * 0.92, (min(ys) + max(ys)) * 0.55
        elif shape == "Keyhole": cx, cy = (0.0 if piece.on_fold else (min(xs) + max(xs)) * 0.5), min(ys) + (max(ys) - min(ys)) * 0.28
        piece.cutouts.append(CutoutFeature(shape, cx, cy, w_cm, h_cm, angle_deg, finish))
        recompute_piece_geometry(piece); recompute_result_tables_and_manifest(self.current_result)
        self._redraw_scene(fit_view=False); self.pattern_edited.emit()

    def clear_cutouts_on_selected(self):
        piece = self.get_selected_piece()
        if piece and piece.cutouts and self.current_result:
            self.push_undo_snapshot(); piece.cutouts.clear()
            recompute_piece_geometry(piece); recompute_result_tables_and_manifest(self.current_result)
            self._redraw_scene(fit_view=False); self.pattern_edited.emit()

    def add_hardware_to_selected(self, hw_type: str, w_cm: float, h_cm: float, angle_deg: float, count: int, attach_mode: str):
        piece = self.get_selected_piece()
        if not piece or not self.current_result: return
        self.push_undo_snapshot()
        xs, ys = [pt[0] for pt in piece.sew_outline], [pt[1] for pt in piece.sew_outline]
        cx, cy = (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5
        if "Metal Neckpiece" in hw_type: cx, cy = (0.0 if piece.on_fold else cx), min(ys) + 3.0
        elif "U-Bar" in hw_type: cx, cy = (0.0 if piece.on_fold else min(xs) + 1.5), min(ys) + (max(ys) - min(ys)) * 0.35
        elif "Underwire" in hw_type: cy = max(ys) - 2.5
        elif "Grommet" in hw_type: cx = min(xs) + 1.5
        piece.hardware.append(HardwareAnchor(hw_type, cx, cy, w_cm, h_cm, angle_deg, count, attach_mode))
        recompute_piece_geometry(piece); recompute_result_tables_and_manifest(self.current_result)
        self._redraw_scene(fit_view=False); self.pattern_edited.emit()

    def clear_hardware_on_selected(self):
        piece = self.get_selected_piece()
        if piece and piece.hardware and self.current_result:
            self.push_undo_snapshot(); piece.hardware.clear()
            recompute_piece_geometry(piece); recompute_result_tables_and_manifest(self.current_result)
            self._redraw_scene(fit_view=False); self.pattern_edited.emit()

    def render_result(self, result: GenerationResult, show_sa: bool = True, show_support: bool = True, reset_history: bool = False):
        self.current_result, self.show_sa, self.show_support = result, show_sa, show_support
        if reset_history: self.undo_stack.clear(); self.redo_stack.clear(); self.selected_piece_idx = 0
        self._redraw_scene(fit_view=reset_history)
        self.piece_selected.emit(self.get_selected_piece())

    def _redraw_scene(self, fit_view: bool = False):
        self.scene.clear(); self.live_sew_item = None
        if not self.current_result: return
        scale = self.scale_px
        pieces = [p for p in self.current_result.pieces if self.show_support or p.category == "Main"]
        self.placed_cache = layout_pieces(pieces, gap_cm=6.0, max_row_w=135.0)
        if self.selected_piece_idx >= len(self.placed_cache): self.selected_piece_idx = 0

        pen_cut, pen_sew, pen_sel = QPen(QColor("#f0f4f8"), 1.6), QPen(QColor("#4cc9f0"), 1.3, Qt.PenStyle.DashLine), QPen(QColor("#38bdf8"), 2.4)
        pen_hole, pen_hole_sa, pen_dart = QPen(QColor("#f43f5e"), 1.8), QPen(QColor("#fda4af"), 1.1, Qt.PenStyle.DashLine), QPen(QColor("#f72585"), 1.4)
        pen_grain, pen_fold, pen_notch, pen_int, pen_hw = QPen(QColor("#80ed99"), 1.3), QPen(QColor("#ffd166"), 1.8, Qt.PenStyle.DashDotLine), QPen(QColor("#ff9f1c"), 1.8), QPen(QColor("#c084fc"), 1.2, Qt.PenStyle.DotLine), QPen(QColor("#fbbf24"), 2.2)
        pen_pm, pen_pv = QPen(QColor("#a855f7"), 1.4), QPen(QColor("#22d3ee"), 1.3, Qt.PenStyle.DashLine)
        pen_cat = QPen(QColor("#fde047"), 2.0, Qt.PenStyle.DotLine)

        for idx, (p, ox, oy) in enumerate(self.placed_cache):
            is_sel = self.edit_mode and (idx == self.selected_piece_idx)

            def sp(pt: Point2D) -> QPointF:
                return QPointF((pt[0] + ox) * scale, (pt[1] + oy) * scale)

            fill_col = QColor(45, 65, 92, 185) if is_sel else (QColor(45, 58, 75, 150) if p.category == "Main" else QColor(70, 52, 85, 140))
            sew_eff = p.effective_sew_outline or p.sew_outline
            if self.show_sa and p.cut_outline:
                ci = SelectablePiecePolygon(QPolygonF([sp(pt) for pt in p.cut_outline]), idx, self); ci.setPen(pen_cut); ci.setBrush(QBrush(fill_col)); self.scene.addItem(ci)
                si = SelectablePiecePolygon(QPolygonF([sp(pt) for pt in sew_eff]), idx, self); si.setPen(pen_sel if is_sel else pen_sew); si.setBrush(QBrush(Qt.BrushStyle.NoBrush)); self.scene.addItem(si)
            else:
                si = SelectablePiecePolygon(QPolygonF([sp(pt) for pt in sew_eff]), idx, self); si.setPen(pen_sel if is_sel else pen_cut); si.setBrush(QBrush(fill_col)); self.scene.addItem(si)
            if is_sel: self.live_sew_item = si

            for h_ring in p.computed_holes: self.scene.addPolygon(QPolygonF([sp(pt) for pt in h_ring]), pen_hole, QBrush(QColor("#181c22")))
            if self.show_sa:
                for ch_ring in p.computed_cut_holes: self.scene.addPolygon(QPolygonF([sp(pt) for pt in ch_ring]), pen_hole_sa, QBrush(Qt.BrushStyle.NoBrush))
            for d in p.darts:
                path = QPainterPath(sp(d[0]))
                for pt in d[1:]: path.lineTo(sp(pt))
                self.scene.addPath(path, pen_dart)
            for il in p.internal_lines:
                path = QPainterPath(sp(il[0]))
                for pt in il[1:]: path.lineTo(sp(pt))
                self.scene.addPath(path, pen_int)
            for p0, p1, mv in p.pleat_lines:
                a0, a1 = sp(p0), sp(p1)
                self.scene.addLine(a0.x(), a0.y(), a1.x(), a1.y(), pen_pm if mv == "M" else pen_pv)
                t_mv = self.scene.addText(mv, QFont("Segoe UI", 7, QFont.Weight.Bold))
                t_mv.setDefaultTextColor(QColor("#c084fc" if mv == "M" else "#22d3ee"))
                t_mv.setPos(a0.x() - 4, a0.y() + 2)
            for cat in p.catenaries:
                c_pts, _ = solve_catenary_curve((cat.x1_cm, cat.y1_cm), (cat.x2_cm, cat.y2_cm), cat.sag_cm)
                path = QPainterPath(sp(c_pts[0]))
                for pt in c_pts[1:]: path.lineTo(sp(pt))
                self.scene.addPath(path, pen_cat)
            for hl in p.hw_internal_lines:
                path = QPainterPath(sp(hl[0]))
                for pt in hl[1:]: path.lineTo(sp(pt))
                self.scene.addPath(path, pen_hw)
            for dh in p.hw_drill_holes: c = sp(dh); self.scene.addEllipse(c.x() - 3.2, c.y() - 3.2, 6.4, 6.4, pen_hw, QBrush(QColor("#181c22")))
            for dh in p.drill_holes: c = sp(dh); self.scene.addEllipse(c.x() - 2.5, c.y() - 2.5, 5, 5, pen_dart)
            for nx, ny, dx, dy in p.notches: p1, p2 = sp((nx, ny)), sp((nx + dx * 0.9, ny + dy * 0.9)); self.scene.addLine(p1.x(), p1.y(), p2.x(), p2.y(), pen_notch)
            if p.grainline: g1, g2 = sp(p.grainline[0]), sp(p.grainline[1]); self.scene.addLine(g1.x(), g1.y(), g2.x(), g2.y(), pen_grain)
            if p.fold_line: f1, f2 = sp(p.fold_line[0]), sp(p.fold_line[1]); self.scene.addLine(f1.x(), f1.y(), f2.x(), f2.y(), pen_fold)

            xs, ys = [pt[0] for pt in sew_eff], [pt[1] for pt in sew_eff]
            cx, cy = ((min(xs) + max(xs)) * 0.5 + ox) * scale, ((min(ys) + max(ys)) * 0.5 + oy) * scale
            lbl = self.scene.addText(f"{p.name}\n{p.cut_qty}", QFont("Segoe UI", 8, QFont.Weight.Bold))
            lbl.setDefaultTextColor(QColor("#e2e8f0")); lbl.setPos(cx - lbl.boundingRect().width() * 0.5, cy - lbl.boundingRect().height() * 0.5)

            if is_sel:
                ctrl_indices = extract_control_indices(p.sew_outline)
                for c_pos in range(len(ctrl_indices)): self.scene.addItem(EditableNodeHandle(self, p, ox, oy, scale, ctrl_indices, c_pos))
                for c_feat in p.cutouts: self.scene.addItem(DraggableFeatureHandle(self, p, c_feat, True, ox, oy, scale))
                for hw_feat in p.hardware: self.scene.addItem(DraggableFeatureHandle(self, p, hw_feat, False, ox, oy, scale))

        self._emit_hud()
        if fit_view and not self.scene.itemsBoundingRect().isNull():
            self.fitInView(self.scene.itemsBoundingRect().adjusted(-40, -40, 40, 40), Qt.AspectRatioMode.KeepAspectRatio)

    def on_live_node_drag(self, piece: PatternPiece, pt_cm: Point2D, delta_cm: Point2D):
        if self.live_sew_item and self.selected_piece_idx < len(self.placed_cache):
            _, ox, oy = self.placed_cache[self.selected_piece_idx]
            self.live_sew_item.setPolygon(QPolygonF([QPointF((x + ox) * self.scale_px, (y + oy) * self.scale_px) for x, y in piece.sew_outline]))
        for label, (i0, i1) in piece.seam_index_ranges.items():
            if 0 <= i0 < i1 < len(piece.sew_outline):
                piece.seam_lengths[label] = polyline_length(piece.sew_outline[i0 : i1 + 1])
        self._emit_hud(f"Dragging [{piece.name}] → ({pt_cm[0]:.1f}, {pt_cm[1]:.1f}) cm | Δ({delta_cm[0]:+.1f}, {delta_cm[1]:+.1f}) cm")

    def on_node_drag_committed(self, piece: PatternPiece):
        if self.current_result:
            recompute_piece_geometry(piece); recompute_result_tables_and_manifest(self.current_result)
            self._redraw_scene(fit_view=False); self.pattern_edited.emit()

    def _emit_hud(self, active_info: str = ""):
        if not self.current_result: return
        deltas, warn, parts = compute_live_seam_deltas(self.current_result), False, []
        if active_info: parts.append(active_info)
        elif self.edit_mode and self.placed_cache:
            parts.append(f"Selected: {self.get_selected_piece().name} (Blue=Node • Gold=Fold/Hardware • Red=Cutout)")
        for name, a, b in deltas[:3]:
            diff = a - b
            if abs(diff) > 0.6 and "Sleeve" not in name: warn = True
            parts.append(f"{name}: {a:.1f}/{b:.1f} cm (Δ{diff:+.1f})")
        self.hud_updated.emit("   |   ".join(parts), warn)


class AssembledVisualizerView(QGraphicsView):
    def __init__(self):
        super().__init__()
        self.scene = QGraphicsScene(self); self.setScene(self.scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing); self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.set_backdrop("Transparency Checkerboard")

    def wheelEvent(self, event):
        f = 1.15 if event.angleDelta().y() > 0 else 1.0 / 1.15
        self.scale(f, f)

    def set_backdrop(self, mode: str):
        if mode == "Transparency Checkerboard":
            tile = QPixmap(24, 24); tile.fill(QColor("#2c323b")); p = QPainter(tile)
            p.fillRect(0, 0, 12, 12, QColor("#3a424e")); p.fillRect(12, 12, 12, 12, QColor("#3a424e")); p.end()
            self.setBackgroundBrush(QBrush(tile))
        elif mode == "Contrast Backing (Warm Tan)": self.setBackgroundBrush(QBrush(QColor("#b89578")))
        elif mode == "Light Studio": self.setBackgroundBrush(QBrush(QColor("#e9edf2")))
        else: self.setBackgroundBrush(QBrush(QColor("#14181f")))

    def _draw_parametric_body_croquis(self, m: BodyMeasurements, cx_cm: float, y_hps_cm: float, scale: float, is_back: bool = False):
        """
        Draws a clean, proportional anatomical mannequin silhouette scaled directly to the user's
        BodyMeasurements (shoulder, bust, waist, hip, crotch, knee) behind the assembled garment.
        """
        sh_x = m.shoulder_width * 0.5
        neck_x = m.neck_base / 6.0
        bust_x = m.full_bust * 0.165
        waist_x = m.waist * 0.155
        hip_x = m.full_hip * 0.168
        thigh_x = hip_x * 0.52
        knee_x = thigh_x * 0.65

        y_sh = y_hps_cm + 3.2
        y_bust = y_hps_cm + m.bust_depth
        y_waist = y_hps_cm + m.front_waist_len
        y_hip = y_waist + m.waist_to_hip
        y_crotch = y_waist + m.crotch_length * 0.44
        y_knee = y_waist + m.waist_to_knee
        y_ankle = y_waist + m.waist_to_floor - 5.0

        # Build right-half body profile from neck top down to outer ankle, up inner leg to crotch
        right_side = (
            [(neck_x * 0.85, y_hps_cm - 7.0), (neck_x, y_hps_cm), (sh_x, y_sh)]
            + cubic_bezier((sh_x, y_sh), (bust_x + 1.0, y_bust * 0.72), (bust_x, y_bust), (waist_x, y_waist), 14)[1:]
            + cubic_bezier((waist_x, y_waist), (waist_x + 1.5, y_waist + 7.0), (hip_x, y_hip - 4.0), (hip_x, y_hip), 12)[1:]
            + cubic_bezier((hip_x, y_hip), (hip_x * 0.96, y_crotch + 4.0), (knee_x + 3.5, y_knee), (knee_x + 1.5, y_ankle), 14)[1:]
            + [(2.2, y_ankle)]
            + cubic_bezier((2.2, y_ankle), (3.0, y_knee), (2.2, y_crotch + 6.0), (0.0, y_crotch), 12)[1:]
        )
        left_side = [(-x, y) for x, y in reversed(right_side[:-1])]
        full_body = right_side + left_side

        croquis_fill = QBrush(QColor(216, 184, 158, 115))
        croquis_pen = QPen(QColor(235, 205, 180, 170), 1.4)
        poly_item = self.scene.addPolygon(QPolygonF([QPointF((x + cx_cm) * scale, y * scale) for x, y in full_body]), croquis_pen, croquis_fill)
        poly_item.setZValue(-10)

        # Subtle mannequin head oval
        head = self.scene.addEllipse((cx_cm - 6.5) * scale, (y_hps_cm - 24.5) * scale, 13.0 * scale, 17.5 * scale, croquis_pen, croquis_fill)
        head.setZValue(-10)

        # Subtle anatomical landmark guides (Bust Apex, Waistline, Hipline)
        guide_pen = QPen(QColor(245, 222, 198, 120), 0.9, Qt.PenStyle.DashLine)
        for gy, gx in [(y_waist, waist_x), (y_hip, hip_x)]:
            ln = self.scene.addLine((cx_cm - gx) * scale, gy * scale, (cx_cm + gx) * scale, gy * scale, guide_pen)
            ln.setZValue(-9)
        if not is_back:
            ax = m.apex_to_apex * 0.5
            for sgn in (-1.0, 1.0):
                mk = self.scene.addEllipse((cx_cm + sgn * ax - 0.7) * scale, (y_bust - 0.7) * scale, 1.4 * scale, 1.4 * scale, guide_pen)
                mk.setZValue(-9)

    def render_assembled(self, result: GenerationResult, fiber_color: QColor, backdrop_mode: str, body_m: Optional[BodyMeasurements] = None, show_croquis: bool = True) -> float:
        self.set_backdrop(backdrop_mode); self.scene.clear()
        scale, vp = 6.2, result.viz_params
        default_brush, coverage_pct = build_density_tile_brush(vp, fiber_color, scale_px_per_cm=scale)
        edge_col = fiber_color.darker(155) if fiber_color.lightness() > 80 else QColor("#94a3b8")
        pen_outline = QPen(edge_col, 1.8)
        pen_tie = QPen(fiber_color, max(1.6, min(5.0, vp.get("tie_strands", 1) * 1.1)), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        pen_metal, pen_metal_hi = QPen(QColor("#eab308"), 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap), QPen(QColor("#fef08a"), 1.2)
        pen_pleat = QPen(edge_col, 0.9, Qt.PenStyle.DashLine)

        by_role: Dict[str, PatternPiece] = {p.role: p for p in result.pieces if p.role}
        corset_panels = sorted([p for p in result.pieces if p.role.startswith("corset_p")], key=lambda x: x.role)

        max_half_w = max((max(pt[0] for pt in (p.effective_sew_outline or p.sew_outline)) for p in result.pieces if p.category == "Main"), default=25.0)
        slv_extra = 0.0
        if "sleeve" in by_role:
            sp_b = build_piece_shapely_polygon(by_role["sleeve"]).bounds
            slv_extra = (sp_b[2] - sp_b[0]) * 1.5 + 35.0
        front_cx, back_cx = 0.0, max(110.0, max_half_w * 2.5 + slv_extra)

        def brush_for_piece(piece: PatternPiece) -> QBrush:
            col = FIBER_COLORS.get(piece.color_override, fiber_color) if piece.color_override else fiber_color
            p_vp = dict(piece.viz_override) if piece.viz_override else dict(vp)
            if piece.weave_override and piece.weave_override in WEAVE_OVERRIDE_MAP:
                p_vp["discipline"] = "Woven & Knit"
                p_vp["weave"] = WEAVE_OVERRIDE_MAP[piece.weave_override]
            if piece.color_override or piece.weave_override or piece.viz_override:
                return build_density_tile_brush(p_vp, col, scale_px_per_cm=scale)[0]
            return default_brush

        def add_shapely_piece(poly: Polygon, cx_cm: float, oy_cm: float, brush: QBrush):
            if poly.is_empty: return
            for g in (list(poly.geoms) if poly.geom_type == "MultiPolygon" else [poly]):
                path = QPainterPath(); path.setFillRule(Qt.FillRule.OddEvenFill)
                ext = list(g.exterior.coords)
                if len(ext) >= 3: path.addPolygon(QPolygonF([QPointF((x + cx_cm) * scale, (y + oy_cm) * scale) for x, y in ext]))
                for interior in g.interiors:
                    ic = list(interior.coords)
                    if len(ic) >= 3: path.addPolygon(QPolygonF([QPointF((x + cx_cm) * scale, (y + oy_cm) * scale) for x, y in ic]))
                self.scene.addPath(path, pen_outline, brush)

        def add_piece_details(piece: PatternPiece, cx_cm: float, oy_cm: float, mirror_x: bool = True, x_shift: float = 0.0):
            signs = (1.0, -1.0) if (mirror_x and piece.on_fold and not piece.is_full_width) else (1.0,)
            for hw in piece.hardware:
                for sgn in ((1.0,) if (piece.on_fold and abs(hw.cx_cm) < 1.2) else signs):
                    for hl in generate_hardware_geometry(hw)[0]:
                        path = QPainterPath(QPointF((sgn * (hl[0][0] + x_shift) + cx_cm) * scale, (hl[0][1] + oy_cm) * scale))
                        for pt in hl[1:]: path.lineTo(QPointF((sgn * (pt[0] + x_shift) + cx_cm) * scale, (pt[1] + oy_cm) * scale))
                        self.scene.addPath(path, pen_metal); self.scene.addPath(path, pen_metal_hi)
                    for dh in generate_hardware_geometry(hw)[1]:
                        px, py = (sgn * (dh[0] + x_shift) + cx_cm) * scale, (dh[1] + oy_cm) * scale
                        self.scene.addEllipse(px - 3.0, py - 3.0, 6.0, 6.0, pen_metal, QBrush(QColor("#1e293b")))
            for cat in piece.catenaries:
                c_pts, _ = solve_catenary_curve((cat.x1_cm, cat.y1_cm), (cat.x2_cm, cat.y2_cm), cat.sag_cm)
                pen_c = QPen(QColor("#f8fafc" if "Pearl" in cat.material else ("#eab308" if "Chain" in cat.material else "#ede0cc")), 2.6, Qt.PenStyle.DotLine if "Pearl" in cat.material else Qt.PenStyle.SolidLine)
                for sgn in signs:
                    path = QPainterPath(QPointF((sgn * (c_pts[0][0] + x_shift) + cx_cm) * scale, (c_pts[0][1] + oy_cm) * scale))
                    for pt in c_pts[1:]: path.lineTo(QPointF((sgn * (pt[0] + x_shift) + cx_cm) * scale, (pt[1] + oy_cm) * scale))
                    self.scene.addPath(path, pen_c)
            for p0, p1, _ in piece.pleat_lines:
                for sgn in signs:
                    self.scene.addLine((sgn * (p0[0] + x_shift) + cx_cm) * scale, (p0[1] + oy_cm) * scale, (sgn * (p1[0] + x_shift) + cx_cm) * scale, (p1[1] + oy_cm) * scale, pen_pleat)

        def add_fringe(poly: Polygon, piece: PatternPiece, cx_cm: float, oy_cm: float):
            p_vp = piece.viz_override if piece.viz_override else vp
            fringe_cm = p_vp.get("fringe_cm", 0.0)
            if fringe_cm <= 0.5 or p_vp.get("discipline") != "Macramé" or poly.is_empty: return
            min_x, _, max_x, max_y = poly.bounds
            cords = max(8, p_vp.get("working_cords", 16) * 2)
            pen_fr = QPen(fiber_color, max(1.0, (p_vp.get("cord_mm", 3.0) / 10.0) * scale * 0.9), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            for i in range(cords + 1):
                fx = min_x + (max_x - min_x) * (i / cords)
                self.scene.addLine((fx + cx_cm) * scale, (max_y + oy_cm) * scale, (fx + cx_cm) * scale, (max_y + fringe_cm + oy_cm) * scale, pen_fr)

        def add_title(text: str, cx_cm: float, y_cm: float):
            lbl = self.scene.addText(text, QFont("Segoe UI", 11, QFont.Weight.Bold))
            lbl.setDefaultTextColor(QColor("#1e293b") if backdrop_mode == "Light Studio" else QColor("#f1f5f9"))
            lbl.setPos(cx_cm * scale - lbl.boundingRect().width() * 0.5, y_cm * scale)

        if corset_panels:
            add_title("CORSET FLAT-LAY PANEL ASSEMBLY (CENTER FRONT TO BACK)", 0.0, -10.0)
            cur_r, cur_l = 0.3, -0.3
            for cp in corset_panels:
                poly = build_piece_shapely_polygon(cp); w = poly.bounds[2] - poly.bounds[0]
                add_shapely_piece(affinity.translate(poly, xoff=cur_r - poly.bounds[0]), 0.0, 0.0, brush_for_piece(cp))
                add_shapely_piece(affinity.translate(affinity.scale(poly, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0)), xoff=cur_l - (-poly.bounds[0])), 0.0, 0.0, brush_for_piece(cp))
                cur_r += w + 0.4; cur_l -= (w + 0.4)
            self.fitInView(self.scene.itemsBoundingRect().adjusted(-50, -50, 50, 50), Qt.AspectRatioMode.KeepAspectRatio)
            return coverage_pct

        if any(k in by_role for k in ("accessory_main", "accessory_front")):
            add_title("PRIMARY ASSEMBLY", front_cx, -10.0)
            if "accessory_front" in by_role:
                af = by_role["accessory_front"]
                add_shapely_piece(mirror_piece_to_shapely(af), front_cx, 0.0, brush_for_piece(af)); add_piece_details(af, front_cx, 0.0)
                if "accessory_back" in by_role:
                    add_title("BACK ASSEMBLY", back_cx, -10.0)
                    ab = by_role["accessory_back"]; add_shapely_piece(mirror_piece_to_shapely(ab), back_cx, 0.0, brush_for_piece(ab))
            else:
                am = by_role["accessory_main"]
                poly_m = mirror_piece_to_shapely(am) if am.on_fold else build_piece_shapely_polygon(am)
                cx_s = (poly_m.bounds[0] + poly_m.bounds[2]) * 0.5
                poly_m = affinity.translate(poly_m, xoff=-cx_s)
                add_shapely_piece(poly_m, front_cx, 0.0, brush_for_piece(am)); add_piece_details(am, front_cx - cx_s, 0.0, mirror_x=am.on_fold); add_fringe(poly_m, am, front_cx, 0.0)
                if "accessory_support" in by_role:
                    asup = by_role["accessory_support"]; add_title(asup.name.upper(), back_cx, -10.0)
                    psup = mirror_piece_to_shapely(asup) if asup.on_fold else build_piece_shapely_polygon(asup)
                    add_shapely_piece(affinity.translate(psup, xoff=-(psup.bounds[0] + psup.bounds[2]) * 0.5), back_cx, 0.0, brush_for_piece(asup))
            self.fitInView(self.scene.itemsBoundingRect().adjusted(-50, -50, 50, 50), Qt.AspectRatioMode.KeepAspectRatio)
            return coverage_pct

        # Draw Parametric Body Croquis Underlay behind full-body / torso / lower-body garments
        has_upper = any(k in by_role for k in ("front_bodice", "front_center_princess", "front_onepiece", "cup", "bandeau"))
        if show_croquis and body_m:
            y_hps = 0.0 if has_upper else -body_m.front_waist_len
            self._draw_parametric_body_croquis(body_m, front_cx, y_hps, scale, is_back=False)
            self._draw_parametric_body_croquis(body_m, back_cx, y_hps, scale, is_back=True)

        title_y = -28.0 if (show_croquis and body_m and has_upper) else -10.0
        add_title("FRONT ASSEMBLY", front_cx, title_y)
        add_title("BACK ASSEMBLY", back_cx, title_y)

        if "front_onepiece" in by_role:
            fp = by_role["front_onepiece"]; f_full = mirror_piece_to_shapely(fp)
            add_shapely_piece(f_full, front_cx, 0.0, brush_for_piece(fp)); add_piece_details(fp, front_cx, 0.0); add_fringe(f_full, fp, front_cx, 0.0)
            if "front_mesh_yoke" in by_role:
                yk = by_role["front_mesh_yoke"]; add_shapely_piece(mirror_piece_to_shapely(yk), front_cx, 0.0, brush_for_piece(yk))
            if "back_onepiece" in by_role:
                bp = by_role["back_onepiece"]; add_shapely_piece(mirror_piece_to_shapely(bp), back_cx, 0.0, brush_for_piece(bp)); add_piece_details(bp, back_cx, 0.0)
            if "front_skirt" in by_role:
                waist_y = f_full.bounds[3] * 0.56
                fs = by_role["front_skirt"]; add_shapely_piece(mirror_piece_to_shapely(fs), front_cx, waist_y, brush_for_piece(fs))
            if "back_skirt" in by_role:
                waist_y = f_full.bounds[3] * 0.56
                bs = by_role["back_skirt"]; add_shapely_piece(mirror_piece_to_shapely(bs), back_cx, waist_y, brush_for_piece(bs))
        else:
            f_waist_y, b_waist_y, bodice_half_w = 0.0, 0.0, 20.0
            if "cup" in by_role:
                cup = by_role["cup"]; c_poly = build_piece_shapely_polygon(cup); cb = brush_for_piece(cup)
                cw, ch = c_poly.bounds[2] - c_poly.bounds[0], c_poly.bounds[3] - c_poly.bounds[1]
                y_cup = (body_m.bust_depth - ch * 0.55) if (show_croquis and body_m) else 6.0
                r_poly = affinity.translate(c_poly, xoff=1.2)
                l_poly = affinity.translate(affinity.scale(c_poly, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0)), xoff=-1.2)
                add_shapely_piece(r_poly, front_cx, y_cup, cb); add_shapely_piece(l_poly, front_cx, y_cup, cb)
                add_piece_details(cup, front_cx, y_cup, mirror_x=False, x_shift=1.2)
                add_fringe(r_poly, cup, front_cx, y_cup); add_fringe(l_poly, cup, front_cx, y_cup)
                f_waist_y = b_waist_y = body_m.front_waist_len if (show_croquis and body_m) else (y_cup + ch + 8.0)
                if "Strapless" not in vp.get("strap", ""):
                    ax = 1.2 + cw * 0.48
                    self.scene.addLine((front_cx + ax) * scale, y_cup * scale, (front_cx + 3.5) * scale, 0.0, pen_tie)
                    self.scene.addLine((front_cx - ax) * scale, y_cup * scale, (front_cx - 3.5) * scale, 0.0, pen_tie)
                by_band = y_cup + ch - 0.8
                self.scene.addLine((front_cx - cw - 3.5) * scale, by_band * scale, (front_cx + cw + 3.5) * scale, by_band * scale, pen_tie)
                self.scene.addLine((back_cx - 16.0) * scale, by_band * scale, (back_cx + 16.0) * scale, by_band * scale, pen_tie)
            elif "bandeau" in by_role:
                bd = by_role["bandeau"]; b_full = mirror_piece_to_shapely(bd)
                y_bd = (body_m.bust_depth - 6.0) if (show_croquis and body_m) else 8.0
                add_shapely_piece(b_full, front_cx, y_bd, brush_for_piece(bd))
                f_waist_y = b_waist_y = body_m.front_waist_len if (show_croquis and body_m) else (y_bd + b_full.bounds[3] + 8.0)

            if "front_center_princess" in by_role:
                fc, fs = by_role["front_center_princess"], by_role["front_side_princess"]
                fc_full = mirror_piece_to_shapely(fc); add_shapely_piece(fc_full, front_cx, 0.0, brush_for_piece(fc)); add_piece_details(fc, front_cx, 0.0)
                fs_poly = build_piece_shapely_polygon(fs)
                r_side = affinity.translate(fs_poly, xoff=fc_full.bounds[2] - fs_poly.bounds[0])
                add_shapely_piece(r_side, front_cx, 0.0, brush_for_piece(fs)); add_shapely_piece(affinity.scale(r_side, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0)), front_cx, 0.0, brush_for_piece(fs))
                f_waist_y, bodice_half_w = fc_full.bounds[3], r_side.bounds[2]
            if "back_center_princess" in by_role:
                bc, bs = by_role["back_center_princess"], by_role["back_side_princess"]
                bc_full = mirror_piece_to_shapely(bc); add_shapely_piece(bc_full, back_cx, 0.0, brush_for_piece(bc))
                bs_poly = build_piece_shapely_polygon(bs)
                rb_side = affinity.translate(bs_poly, xoff=bc_full.bounds[2] - bs_poly.bounds[0])
                add_shapely_piece(rb_side, back_cx, 0.0, brush_for_piece(bs)); add_shapely_piece(affinity.scale(rb_side, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0)), back_cx, 0.0, brush_for_piece(bs))
                b_waist_y = bc_full.bounds[3]

            if "front_bodice" in by_role:
                fb = by_role["front_bodice"]; fb_full = mirror_piece_to_shapely(fb)
                add_shapely_piece(fb_full, front_cx, 0.0, brush_for_piece(fb)); add_piece_details(fb, front_cx, 0.0)
                f_waist_y, bodice_half_w = fb_full.bounds[3], fb_full.bounds[2]
                if "front_skirt" not in by_role and "front_pant" not in by_role and "front_bottom" not in by_role: add_fringe(fb_full, fb, front_cx, 0.0)
            if "back_bodice" in by_role:
                bb = by_role["back_bodice"]; bb_full = mirror_piece_to_shapely(bb)
                add_shapely_piece(bb_full, back_cx, 0.0, brush_for_piece(bb)); add_piece_details(bb, back_cx, 0.0)
                b_waist_y = bb_full.bounds[3]

            if "sleeve" in by_role and (f_waist_y > 0.0):
                slv = by_role["sleeve"]; slv_poly = build_piece_shapely_polygon(slv)
                slv_w = slv_poly.bounds[2] - slv_poly.bounds[0]
                slv_c = affinity.translate(slv_poly, xoff=-(slv_poly.bounds[0] + slv_poly.bounds[2]) * 0.5)
                sb = brush_for_piece(slv)
                for cx_v in (front_cx, back_cx):
                    for sgn, ang in [(1.0, -32.0), (-1.0, 32.0)]:
                        add_shapely_piece(affinity.translate(affinity.rotate(slv_c, ang, origin=(0.0, 0.0)), xoff=sgn * (bodice_half_w + 9.0), yoff=4.5), cx_v, 0.0, sb)

            if "front_bottom" in by_role:
                bot_y = (f_waist_y + 4.0) if f_waist_y > 0 else 4.0
                fb = by_role["front_bottom"]; fb_full = mirror_piece_to_shapely(fb)
                add_shapely_piece(fb_full, front_cx, bot_y, brush_for_piece(fb)); add_piece_details(fb, front_cx, bot_y); add_fringe(fb_full, fb, front_cx, bot_y)
                if "back_bottom" in by_role:
                    bb = by_role["back_bottom"]; add_shapely_piece(mirror_piece_to_shapely(bb), back_cx, bot_y, brush_for_piece(bb)); add_piece_details(bb, back_cx, bot_y)

            if "front_skirt" in by_role:
                fs = by_role["front_skirt"]; fs_full = mirror_piece_to_shapely(fs)
                add_shapely_piece(fs_full, front_cx, f_waist_y, brush_for_piece(fs)); add_piece_details(fs, front_cx, f_waist_y); add_fringe(fs_full, fs, front_cx, f_waist_y)
            if "back_skirt" in by_role:
                bs = by_role["back_skirt"]; bs_full = mirror_piece_to_shapely(bs)
                add_shapely_piece(bs_full, back_cx, b_waist_y, brush_for_piece(bs)); add_piece_details(bs, back_cx, b_waist_y)

            if "front_pant" in by_role and "front_skirt" not in by_role:
                fp = by_role["front_pant"]; fp_poly = build_piece_shapely_polygon(fp); pb = brush_for_piece(fp)
                r_leg = affinity.translate(fp_poly, xoff=-fp_poly.bounds[0] + 0.2)
                add_shapely_piece(r_leg, front_cx, f_waist_y, pb); add_shapely_piece(affinity.scale(r_leg, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0)), front_cx, f_waist_y, pb)
            if "back_pant" in by_role:
                bp = by_role["back_pant"]; bp_poly = build_piece_shapely_polygon(bp); pb = brush_for_piece(bp)
                r_leg = affinity.translate(bp_poly, xoff=-bp_poly.bounds[0] + 0.2)
                add_shapely_piece(r_leg, back_cx, b_waist_y, pb); add_shapely_piece(affinity.scale(r_leg, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0)), back_cx, b_waist_y, pb)

        self.fitInView(self.scene.itemsBoundingRect().adjusted(-50, -50, 50, 50), Qt.AspectRatioMode.KeepAspectRatio)
        return coverage_pct
