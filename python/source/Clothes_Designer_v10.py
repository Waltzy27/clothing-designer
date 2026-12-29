import sys
import os
import json
import math
import copy
import subprocess
from dataclasses import dataclass, field, asdict
from typing import List, Tuple, Optional, Dict, Any

# ==============================================================================
# 1. AUTO-DEPENDENCY CHECK & INSTALLER
# ==============================================================================
REQUIRED_PACKAGES = {
    "PyQt6": "PyQt6",
    "numpy": "numpy",
    "ezdxf": "ezdxf",
    "shapely": "shapely",
    "reportlab": "reportlab",
}


def ensure_dependencies():
    missing = []
    for import_name, pip_name in REQUIRED_PACKAGES.items():
        try:
            __import__(import_name)
        except ImportError:
            missing.append(pip_name)
    if missing:
        print(f"[Setup] Installing missing dependencies: {', '.join(missing)} ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", *missing])
        print("[Setup] Dependencies installed successfully.")


ensure_dependencies()

import numpy as np
import ezdxf
from shapely.geometry import Polygon, LineString, box as shapely_box
from shapely import affinity
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.units import mm as RL_MM

from PyQt6.QtCore import Qt, QPointF, pyqtSignal, QTimer
from PyQt6.QtGui import (
    QPen, QBrush, QColor, QPainter, QFont, QPolygonF,
    QPainterPath, QImage, QPixmap, QKeySequence, QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLabel, QDoubleSpinBox, QSpinBox, QComboBox, QCheckBox,
    QPushButton, QTabWidget, QSplitter, QScrollArea, QGroupBox,
    QGraphicsView, QGraphicsScene, QGraphicsItem, QGraphicsEllipseItem,
    QGraphicsRectItem, QGraphicsPolygonItem, QTextEdit, QTableWidget,
    QTableWidgetItem, QFileDialog, QMessageBox, QHeaderView,
)


# ==============================================================================
# 2. DATA MODELS
# ==============================================================================
Point2D = Tuple[float, float]


@dataclass
class CutoutFeature:
    shape: str
    cx_cm: float
    cy_cm: float
    width_cm: float = 6.0
    height_cm: float = 9.0
    angle_deg: float = 0.0
    edge_finish: str = "Bias Binding"


@dataclass
class HardwareAnchor:
    hw_type: str
    cx_cm: float
    cy_cm: float
    width_cm: float = 12.0
    height_cm: float = 3.0
    angle_deg: float = 0.0
    count: int = 6
    attachment_mode: str = "Loop / Casing Tab (+2.5 cm)"


@dataclass
class CatenaryDrape:
    x1_cm: float
    y1_cm: float
    x2_cm: float
    y2_cm: float
    sag_cm: float = 6.0
    material: str = "Metal Chain"  # Metal Chain, Pearl Swag, Macramé Cord


@dataclass
class BodyMeasurements:
    bust_mode: str = "High + Full Bust (Recommended)"
    high_bust: float = 86.0
    full_bust: float = 92.0
    underbust: float = 76.0
    waist: float = 70.0
    high_hip: float = 88.0
    full_hip: float = 98.0
    shoulder_width: float = 39.0
    across_front: float = 34.0
    across_back: float = 35.5
    apex_to_apex: float = 19.0
    bust_depth: float = 26.5
    front_waist_len: float = 43.0
    back_waist_len: float = 41.0
    waist_to_hip: float = 21.0
    waist_to_knee: float = 58.0
    waist_to_floor: float = 104.0
    arm_len: float = 59.0
    bicep: float = 29.0
    wrist: float = 16.0
    neck_base: float = 37.0
    torso_girth: float = 152.0
    crotch_length: float = 64.0
    gusset_width: float = 6.5

    @property
    def frame_bust(self) -> float:
        return self.high_bust if self.bust_mode.startswith("High") else self.full_bust

    @property
    def cup_diff_cm(self) -> float:
        return max(0.0, self.full_bust - self.high_bust) if self.bust_mode.startswith("High") else 5.0

    @property
    def estimated_cup_label(self) -> str:
        diff_in = self.cup_diff_cm / 2.54
        if diff_in < 1.0: return "AA/A"
        if diff_in < 2.0: return "A/B"
        if diff_in < 3.0: return "B/C"
        if diff_in < 4.0: return "C/D"
        if diff_in < 5.0: return "DD/E"
        if diff_in < 6.0: return "F/G"
        return "G+"


@dataclass
class AccessoryMeasurements:
    palm_girth: float = 18.5
    middle_finger_len: float = 7.8
    forearm_girth: float = 24.0
    glove_len_from_wrist: float = 42.0
    thigh_girth: float = 56.0
    knee_girth: float = 36.0
    calf_girth: float = 35.0
    ankle_girth: float = 22.0
    inseam_len: float = 78.0
    crotch_depth: float = 27.0
    head_circ: float = 56.0
    crown_depth: float = 18.5
    brim_width: float = 10.0
    cape_len: float = 110.0
    veil_len: float = 180.0
    waist_reduction: float = 8.0
    corset_panels: int = 10


@dataclass
class PatternPiece:
    name: str
    category: str  # "Main" or "Support"
    cut_qty: str
    on_fold: bool
    sew_outline: List[Point2D]
    cut_outline: List[Point2D] = field(default_factory=list)
    darts: List[List[Point2D]] = field(default_factory=list)
    internal_lines: List[List[Point2D]] = field(default_factory=list)
    notches: List[Tuple[float, float, float, float]] = field(default_factory=list)
    drill_holes: List[Point2D] = field(default_factory=list)
    grainline: Optional[Tuple[Point2D, Point2D]] = None
    fold_line: Optional[Tuple[Point2D, Point2D]] = None
    notes: str = ""
    seam_lengths: Dict[str, float] = field(default_factory=dict)
    seam_index_ranges: Dict[str, Tuple[int, int]] = field(default_factory=dict)
    role: str = ""
    sa_cm: float = 1.5
    grain_angle: float = 0.0
    original_sew_outline: List[Point2D] = field(default_factory=list)
    cutouts: List[CutoutFeature] = field(default_factory=list)
    hardware: List[HardwareAnchor] = field(default_factory=list)
    effective_sew_outline: List[Point2D] = field(default_factory=list)
    computed_holes: List[List[Point2D]] = field(default_factory=list)
    computed_cut_holes: List[List[Point2D]] = field(default_factory=list)
    hw_internal_lines: List[List[Point2D]] = field(default_factory=list)
    hw_drill_holes: List[Point2D] = field(default_factory=list)
    is_full_width: bool = False
    craft_override: Optional[str] = None
    viz_override: Optional[Dict[str, Any]] = None
    # Phase 6: Per-Piece Color/Sheer, Catenary Drapes & Pleats
    color_override: Optional[str] = None
    weave_override: Optional[str] = None
    catenaries: List[CatenaryDrape] = field(default_factory=list)
    pleat_lines: List[Tuple[Point2D, Point2D, str]] = field(default_factory=list)  # (p0, p1, "M" or "V")

    def __post_init__(self):
        if not self.original_sew_outline and self.sew_outline:
            self.original_sew_outline = list(self.sew_outline)
        if not self.effective_sew_outline and self.sew_outline:
            self.effective_sew_outline = list(self.sew_outline)


@dataclass
class GenerationResult:
    discipline: str
    style_title: str
    pieces: List[PatternPiece]
    seam_map_text: str
    craft_table_headers: List[str] = field(default_factory=list)
    craft_table_rows: List[List[str]] = field(default_factory=list)
    craft_summary: str = ""
    viz_params: Dict[str, Any] = field(default_factory=dict)


# ==============================================================================
# 3. GEOMETRY, CUTOUTS, HARDWARE, CATENARY, DART ROTATION, TRIMS & NESTING
# ==============================================================================
CUTOUT_SHAPES = ["Keyhole", "Teardrop", "Diamond", "Oval", "Arch / Bridge", "Side-Waist / Rib"]
HARDWARE_TYPES = [
    "Metal Neckpiece / Collar Bar", "O-Ring Connector", "D-Ring Anchor",
    "U-Bar / V-Wire Separator", "Chain Strap Anchor",
    "Grommet / Eyelet Lacing Row", "Boning Channel", "Underwire Channel",
]
ATTACHMENT_MODES = [
    "Loop / Casing Tab (+2.5 cm)", "Gathered Edge (1.6x Width)",
    "Direct Cord Mount (Lark's Head)", "Surface Mount / Sew-In",
]
PRINCESS_MODES = [
    "Standard Darts (No Split)",
    "Armhole Princess Seams (Corset / Gown)",
    "Shoulder Princess Seams (Tailored)",
]
ADVANCED_SLEEVES = [
    "Sleeveless", "Cap", "Short", "Elbow", "3/4", "Long",
    "Puff", "Bell", "Bishop (With Cuff)", "Flutter",
    "Raglan", "Dolman / Batwing", "Cold-Shoulder",
]
SKIRT_MODIFIERS = [
    "Standard Hem", "High-Low Hem", "Handkerchief Hem",
    "Asymmetrical Side Slit", "Godet Flare Inserts (4x)",
]
DART_ROTATION_TARGETS = [
    "French Dart (Diagonal Side-Waist)",
    "Shoulder Dart",
    "Center-Front Bust Dart",
    "Convert to Neckline / Waist Gathers",
]
TRIM_MODIFIERS = [
    "Add Circular Spiral Flounce",
    "Add Gathered Ruffle Strip (2.0x)",
    "Expand Into Knife Pleats (2.2x)",
    "Expand Into Box Pleats (2.5x)",
    "Apply Scalloped Hem Edge",
]
CATENARY_MATERIALS = ["Metal Chain", "Pearl Swag", "Macramé Cord"]
PIECE_WEAVE_OVERRIDES = [
    "Default (Global)", "Sheer Power Mesh", "Opaque Knit / Spandex",
    "Crisp Woven", "Rib Knit", "Open Linen", "Twill / Denim",
]
BOLT_WIDTHS_CM = {
    '45" Bolt (114 cm)': 114.0,
    '54" Bolt (137 cm)': 137.0,
    '60" Bolt (152 cm)': 152.0,
}


def cubic_bezier(p0: Point2D, p1: Point2D, p2: Point2D, p3: Point2D, n: int = 18) -> List[Point2D]:
    t = np.linspace(0.0, 1.0, n)
    pts = []
    for ti in t:
        u = 1.0 - ti
        x = u**3 * p0[0] + 3 * u**2 * ti * p1[0] + 3 * u * ti**2 * p2[0] + ti**3 * p3[0]
        y = u**3 * p0[1] + 3 * u**2 * ti * p1[1] + 3 * u * ti**2 * p2[1] + ti**3 * p3[1]
        pts.append((float(x), float(y)))
    return pts


def polyline_length(pts: List[Point2D]) -> float:
    return sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))


def offset_polygon(pts: List[Point2D], allowance_cm: float, on_fold: bool = False) -> List[Point2D]:
    if allowance_cm <= 0.001 or len(pts) < 3:
        return list(pts)
    try:
        poly = Polygon(pts)
        if not poly.is_valid: poly = poly.buffer(0)
        buffered = poly.buffer(allowance_cm, join_style=2, mitre_limit=2.5)
        if on_fold:
            minx, miny, maxx, maxy = buffered.bounds
            buffered = buffered.intersection(shapely_box(0.0, miny - 5.0, maxx + 5.0, maxy + 5.0))
        if buffered.geom_type == "MultiPolygon":
            buffered = max(buffered.geoms, key=lambda g: g.area)
        return [(float(x), float(y)) for x, y in buffered.exterior.coords]
    except Exception:
        return list(pts)


def solve_catenary_curve(p1: Point2D, p2: Point2D, sag_cm: float, n: int = 24) -> Tuple[List[Point2D], float]:
    """
    Solves a gravity-hung catenary curve y(u) = chord_y + sag * (1 - (cosh(k*(2u-1)) - 1)/(cosh(k) - 1))
    passing cleanly through p1 and p2 with exact vertical drop `sag_cm` (+Y is downward in CAD).
    Returns sampled 2D points and exact arc length in cm.
    """
    span = max(0.5, abs(p2[0] - p1[0]))
    sag = max(0.5, sag_cm)
    # Approximate catenary stiffness k from sag/span ratio via hyperbolic cosine relation
    ratio = sag / (span * 0.5)
    k = max(0.25, min(4.5, math.asinh(ratio * 1.45) * 1.35))
    denom = max(1e-6, math.cosh(k) - 1.0)
    pts: List[Point2D] = []
    for i in range(n):
        u = i / (n - 1)
        x = p1[0] + (p2[0] - p1[0]) * u
        y_chord = p1[1] + (p2[1] - p1[1]) * u
        # 0 at endpoints (u=0,1), +sag at midpoint (u=0.5)
        drop = sag * (1.0 - (math.cosh(k * (2.0 * u - 1.0)) - 1.0) / denom)
        pts.append((float(x), float(y_chord + drop)))
    return pts, polyline_length(pts)


def generate_cutout_polygon(c: CutoutFeature) -> Polygon:
    rx, ry = max(0.6, c.width_cm * 0.5), max(0.6, c.height_cm * 0.5)
    if c.shape == "Diamond":
        pts = [(0.0, -ry), (rx, 0.0), (0.0, ry), (-rx, 0.0)]
    elif c.shape == "Oval":
        pts = [(rx * math.cos(a), ry * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 32, endpoint=False)]
    elif c.shape == "Teardrop":
        pts = cubic_bezier((0.0, -ry), (rx * 0.45, -ry * 0.35), (rx * 1.15, ry * 0.55), (0.0, ry), 16) + cubic_bezier((0.0, ry), (-rx * 1.15, ry * 0.55), (-rx * 0.45, -ry * 0.35), (0.0, -ry), 16)[1:-1]
    elif c.shape == "Keyhole":
        pts = cubic_bezier((rx * 0.22, -ry), (rx * 0.25, -ry * 0.25), (rx * 1.12, ry * 0.35), (0.0, ry), 18) + cubic_bezier((0.0, ry), (-rx * 1.12, ry * 0.35), (-rx * 0.25, -ry * 0.25), (-rx * 0.22, -ry), 18)[1:]
    elif c.shape == "Arch / Bridge":
        pts = [(rx * math.cos(a), -ry * 0.1 + ry * 0.9 * math.sin(a)) for a in np.linspace(math.pi, 2 * math.pi, 20)] + [(rx, ry), (-rx, ry)]
    else:
        pts = cubic_bezier((-rx, 0.0), (-rx * 0.4, -ry * 1.15), (rx * 0.4, -ry * 1.15), (rx, 0.0), 16) + cubic_bezier((rx, 0.0), (rx * 0.4, ry * 1.15), (-rx * 0.4, ry * 1.15), (-rx, 0.0), 16)[1:-1]
    poly = Polygon(pts).buffer(0)
    if abs(c.angle_deg) > 0.1: poly = affinity.rotate(poly, c.angle_deg, origin=(0.0, 0.0))
    return affinity.translate(poly, xoff=c.cx_cm, yoff=c.cy_cm)


def generate_hardware_geometry(hw: HardwareAnchor) -> Tuple[List[List[Point2D]], List[Point2D]]:
    lines, drills = [], []
    rad = math.radians(hw.angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def xform(x: float, y: float) -> Point2D:
        return (hw.cx_cm + x * ca - y * sa, hw.cy_cm + x * sa + y * ca)

    if "Metal Neckpiece" in hw.hw_type:
        hw_w, hw_h = max(4.0, hw.width_cm), max(1.5, hw.height_cm)
        curve = cubic_bezier((-hw_w * 0.5, -hw_h * 0.4), (-hw_w * 0.25, hw_h * 0.55), (hw_w * 0.25, hw_h * 0.55), (hw_w * 0.5, -hw_h * 0.4), 16)
        lines.extend([[xform(x, y) for x, y in curve], [xform(x, y + 2.2) for x, y in curve]])
        drills.extend([xform(-hw_w * 0.5, -hw_h * 0.4), xform(hw_w * 0.5, -hw_h * 0.4)])
    elif "O-Ring" in hw.hw_type:
        r = max(0.8, hw.width_cm * 0.5)
        ring = [xform(r * math.cos(a), r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 24)]
        ring.append(ring[0]); lines.append(ring); drills.append(xform(0.0, 0.0))
    elif "D-Ring" in hw.hw_type:
        r = max(0.8, hw.width_cm * 0.5)
        arc = [xform(r * math.cos(a), r * math.sin(a)) for a in np.linspace(-math.pi * 0.5, math.pi * 0.5, 14)]
        arc.append(arc[0]); lines.append(arc); drills.append(xform(0.0, 0.0))
    elif "U-Bar" in hw.hw_type:
        uw, uh = max(2.0, hw.width_cm * 0.5), max(3.0, hw.height_cm)
        lines.append([xform(-uw, -uh * 0.5)] + [xform(uw * math.cos(a), uh * 0.2 + uw * 0.9 * math.sin(a)) for a in np.linspace(math.pi, 0.0, 14)] + [xform(uw, -uh * 0.5)])
        drills.extend([xform(-uw, -uh * 0.5), xform(uw, -uh * 0.5)])
    elif "Chain Strap" in hw.hw_type:
        drills.append(xform(0.0, 0.0))
        lines.extend([[xform(-0.8, 0.0), xform(0.8, 0.0)], [xform(0.0, -0.8), xform(0.0, 0.8)]])
    elif "Grommet" in hw.hw_type:
        span, cnt = max(4.0, hw.height_cm), max(2, hw.count)
        lines.append([xform(0.0, -span * 0.5), xform(0.0, span * 0.5)])
        for i in range(cnt): drills.append(xform(0.0, -span * 0.5 + span * (i / max(1, cnt - 1))))
    elif "Boning Channel" in hw.hw_type:
        blen = max(6.0, hw.height_cm)
        lines.extend([[xform(-0.55, -blen * 0.5), xform(-0.55, blen * 0.5)], [xform(0.55, -blen * 0.5), xform(0.55, blen * 0.5)]])
        drills.extend([xform(0.0, -blen * 0.5), xform(0.0, blen * 0.5)])
    elif "Underwire Channel" in hw.hw_type:
        rw, rh = max(5.0, hw.width_cm * 0.5), max(3.0, hw.height_cm)
        lines.append([xform(x, y) for x, y in cubic_bezier((-rw, -rh * 0.4), (-rw * 0.65, rh * 0.65), (rw * 0.65, rh * 0.65), (rw, -rh * 0.4), 18)])
        drills.extend([xform(-rw, -rh * 0.4), xform(rw, -rh * 0.4)])
    return lines, drills


def build_piece_shapely_polygon(p: PatternPiece) -> Polygon:
    ext = p.effective_sew_outline if p.effective_sew_outline else p.sew_outline
    try:
        poly = Polygon(ext, p.computed_holes)
        return poly if poly.is_valid else poly.buffer(0)
    except Exception:
        return Polygon(p.sew_outline).buffer(0)


def mirror_piece_to_shapely(p: PatternPiece) -> Polygon:
    poly_r = build_piece_shapely_polygon(p)
    if p.is_full_width:
        cx = (poly_r.bounds[0] + poly_r.bounds[2]) * 0.5
        return affinity.translate(poly_r, xoff=-cx)
    ext_l = [(-x, y) for x, y in (p.effective_sew_outline or p.sew_outline)]
    holes_l = [[(-x, y) for x, y in h] for h in p.computed_holes]
    try:
        poly_l = Polygon(ext_l, holes_l)
        if not poly_l.is_valid: poly_l = poly_l.buffer(0)
        merged = poly_r.union(poly_l)
        return max(merged.geoms, key=lambda g: g.area) if merged.geom_type == "MultiPolygon" else merged
    except Exception:
        return poly_r


def notch_darts_into_perimeter(ext_pts: List[Point2D], darts: List[List[Point2D]]) -> List[Point2D]:
    """Boolean-carves V-dart triangles cleanly out of the outer perimeter for 2-click DrapeXD sewing."""
    if not darts or len(ext_pts) < 3:
        return list(ext_pts)
    poly = Polygon(ext_pts).buffer(0)
    for d in darts:
        if len(d) != 3:
            continue
        p0, apex, p2 = d[0], d[1], d[2]
        # Extend base legs slightly outward (0.4 cm) so Shapely boolean cut slices cleanly through the boundary
        vx0, vy0 = p0[0] - apex[0], p0[1] - apex[1]
        vx2, vy2 = p2[0] - apex[0], p2[1] - apex[1]
        l0, l2 = max(1e-3, math.hypot(vx0, vy0)), max(1e-3, math.hypot(vx2, vy2))
        e0 = (p0[0] + (vx0 / l0) * 0.45, p0[1] + (vy0 / l0) * 0.45)
        e2 = (p2[0] + (vx2 / l2) * 0.45, p2[1] + (vy2 / l2) * 0.45)
        try:
            tri = Polygon([e0, apex, e2]).buffer(0)
            diff = poly.difference(tri)
            if diff.geom_type == "MultiPolygon":
                diff = max(diff.geoms, key=lambda g: g.area)
            if not diff.is_empty and diff.geom_type == "Polygon":
                poly = diff
        except Exception:
            pass
    return [(float(x), float(y)) for x, y in poly.exterior.coords]


def auto_matched_arc_notches(p: PatternPiece) -> List[Tuple[float, float, float, float]]:
    """Generates matched alignment notches along long seams (every 12 cm) for smooth DrapeXD segment sewing."""
    extra: List[Tuple[float, float, float, float]] = []
    for label, (i0, i1) in p.seam_index_ranges.items():
        if 0 <= i0 < i1 < len(p.sew_outline):
            seg = p.sew_outline[i0 : i1 + 1]
            length = polyline_length(seg)
            if length < 16.0:
                continue
            ls = LineString(seg)
            n_marks = max(1, min(3, int(length // 14.0)))
            for k in range(1, n_marks + 1):
                frac = k / (n_marks + 1)
                pt = ls.interpolate(frac, normalized=True)
                pt_b = ls.interpolate(min(1.0, frac + 0.02), normalized=True)
                tx, ty = pt_b.x - pt.x, pt_b.y - pt.y
                tl = max(1e-4, math.hypot(tx, ty))
                # Inward normal
                nx, ny = -ty / tl, tx / tl
                extra.append((float(pt.x), float(pt.y), float(nx), float(ny)))
    return extra


def unfold_piece_for_3d(p: PatternPiece, v_cut_darts: bool = False) -> PatternPiece:
    """
    Creates a full left+right unfolded PatternPiece ready for DrapeXD 3D draping:
    mirrors exterior, cutouts, darts, internal lines, notches, drills, hardware, and pleat lines.
    Optionally notches darts directly into the outer perimeter (True V-Cut Darts).
    """
    base = copy.deepcopy(p)
    base.notches = list(base.notches) + auto_matched_arc_notches(base)

    if not base.on_fold or base.is_full_width:
        ext = list(base.effective_sew_outline or base.sew_outline)
        if v_cut_darts and base.darts:
            ext = notch_darts_into_perimeter(ext, base.darts)
            base.darts = []
        base.sew_outline = ext
        base.effective_sew_outline = ext
        base.cut_outline = []
        return base

    full_poly = mirror_piece_to_shapely(base)
    ext = [(float(x), float(y)) for x, y in full_poly.exterior.coords]
    holes = [[(float(x), float(y)) for x, y in ring.coords] for ring in full_poly.interiors]
    min_y, max_y = full_poly.bounds[1], full_poly.bounds[3]

    darts = list(base.darts) + [[(-x, y) for x, y in d] for d in base.darts]
    if v_cut_darts and darts:
        ext = notch_darts_into_perimeter(ext, darts)
        darts = []

    int_lines = list(base.internal_lines) + [[(-x, y) for x, y in il] for il in base.internal_lines]
    pleats = list(base.pleat_lines) + [((-p0[0], p0[1]), (-p1[0], p1[1]), mv) for p0, p1, mv in base.pleat_lines]
    notches = list(base.notches) + [(-nx, ny, -dx, dy) for nx, ny, dx, dy in base.notches if abs(nx) > 0.05]
    drills = list(base.drill_holes) + [(-x, y) for x, y in base.drill_holes if abs(x) > 0.05]

    hw_lines, hw_drills = [], []
    for hw in base.hardware:
        hl, hd = generate_hardware_geometry(hw)
        hw_lines.extend(hl); hw_drills.extend(hd)
        if abs(hw.cx_cm) >= 1.2:
            hw_lines.extend([[(-x, y) for x, y in line] for line in hl])
            hw_drills.extend([(-x, y) for x, y in hd])

    base.on_fold = False
    base.is_full_width = True
    base.sew_outline = ext
    base.effective_sew_outline = ext
    base.cut_outline = []
    base.computed_holes = holes
    base.computed_cut_holes = []
    base.darts = darts
    base.internal_lines = int_lines
    base.pleat_lines = pleats
    base.hw_internal_lines = hw_lines
    base.notches = notches
    base.drill_holes = drills
    base.hw_drill_holes = hw_drills
    base.fold_line = ((0.0, min_y), (0.0, max_y))
    base.grainline = make_grainline(ext, base.grain_angle)
    base.cut_qty = base.cut_qty.replace("on Fold", "(Unfolded 3D Shell)")
    return base


# --- PHASE 6: INTERACTIVE DART ROTATION, EDGE/TRIM GENERATORS & BOLT NESTING ---
def rotate_bodice_dart(p: PatternPiece, target: str) -> str:
    """Pivots bust/waist dart intake into French, Shoulder, Center-Front, or Gather volume."""
    xs, ys = [pt[0] for pt in p.sew_outline], [pt[1] for pt in p.sew_outline]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    w, h = max_x - min_x, max_y - min_y
    apex = (min_x + w * 0.44, min_y + h * 0.56)

    if "French" in target:
        p.darts = [[(max_x, max_y - 3.5), (apex[0] + 1.5, apex[1] + 0.5), (max_x, max_y - 0.5)]]
        p.drill_holes = [(apex[0] + 2.2, apex[1] + 1.0)]
        p.notes = "Rotated to French Dart (diagonal side-waist to bust apex)"
    elif "Shoulder" in target:
        sh_x = min_x + w * 0.52
        p.darts = [[(sh_x - 1.5, min_y + 1.5), (apex[0], apex[1] - 2.0), (sh_x + 1.5, min_y + 1.5)]]
        p.drill_holes = [(apex[0], apex[1] - 1.0)]
        p.notes = "Rotated to Shoulder Dart"
    elif "Center-Front" in target:
        p.darts = [[(min_x, apex[1] - 1.5), (apex[0] - 2.0, apex[1]), (min_x, apex[1] + 1.5)]]
        p.drill_holes = [(apex[0] - 2.8, apex[1])]
        p.notes = "Rotated to Center-Front Bust Dart"
    else:
        p.darts = []
        p.drill_holes = []
        p.internal_lines.append([(min_x + 1.0, max_y - 1.5), (max_x - 1.0, max_y - 1.5)])
        p.notes = "Dart intake converted to Neckline / Waist Gathers (baste & pull to fit)"
    return p.notes


def generate_flounce_or_ruffle_for_piece(p: PatternPiece, mode: str) -> Optional[PatternPiece]:
    """Generates a matched Circular Spiral Flounce or Gathered Ruffle Strip for the selected piece's hem."""
    xs, ys = [pt[0] for pt in p.sew_outline], [pt[1] for pt in p.sew_outline]
    hem_span = (max(xs) - min(xs)) * (2.0 if p.on_fold else 1.0)
    if "Flounce" in mode:
        r_in = max(4.0, hem_span / (2.0 * math.pi))
        fl_w = 12.0
        r_out = r_in + fl_w
        in_arc = [(r_out + r_in * math.cos(t), r_out + r_in * math.sin(t)) for t in np.linspace(0.0, math.pi * 1.5, 22)]
        out_arc = [(r_out + r_out * math.cos(t), r_out + r_out * math.sin(t)) for t in np.linspace(math.pi * 1.5, 0.0, 26)]
        pts = in_arc + out_arc + [in_arc[0]]
        return PatternPiece(
            name=f"{p.name} Circular Flounce", category="Support", cut_qty="Cut 2 (Join into Spiral Flounce)",
            on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, 0.8),
            grainline=make_grainline(pts, 45.0), notes=f"Inner arc matched to {hem_span:.1f} cm edge | Flounce width: 12 cm",
            sa_cm=0.8, grain_angle=45.0,
        )
    if "Ruffle" in mode:
        r_len = hem_span * 2.0
        pts = [(0.0, 0.0), (r_len, 0.0), (r_len, 11.0), (0.0, 11.0), (0.0, 0.0)]
        return PatternPiece(
            name=f"{p.name} Gathered Ruffle (2.0x)", category="Support", cut_qty="Cut 1 Strip (Gather 2:1)",
            on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, 0.8),
            internal_lines=[[(0.0, 1.0), (r_len, 1.0)]], grainline=make_grainline(pts, 0.0),
            notes=f"2.0x gather ratio for {hem_span:.1f} cm edge (cut length {r_len:.1f} cm)", sa_cm=0.8,
        )
    return None


def apply_pleats_or_scallops_to_piece(p: PatternPiece, mode: str):
    """Expands a piece into Knife/Box Pleats (with M/V fold lines on Layer 8) or carves a Scalloped Hem."""
    xs, ys = [pt[0] for pt in p.sew_outline], [pt[1] for pt in p.sew_outline]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    if "Pleats" in mode:
        is_box = "Box" in mode
        factor = 2.5 if is_box else 2.2
        p.sew_outline = [(min_x + (x - min_x) * factor, y) for x, y in p.sew_outline]
        new_max_x = min_x + (max_x - min_x) * factor
        n_pleats = 5 if is_box else 6
        step = (new_max_x - min_x) / n_pleats
        p.pleat_lines = []
        for i in range(1, n_pleats):
            px = min_x + i * step
            p.pleat_lines.append(((px, min_y + 0.8), (px, max_y - 0.8), "M"))
            vx = px + step * (0.35 if is_box else 0.45)
            if vx < new_max_x - 0.5:
                p.pleat_lines.append(((vx, min_y + 0.8), (vx, max_y - 0.8), "V"))
        p.notes = f"{'Box' if is_box else 'Knife'} Pleat Expansion ({factor:.1f}x) | M=Mountain, V=Valley fold lines"
    elif "Scallop" in mode:
        # Carve soft scalloped arches along the bottom hem (y near max_y)
        sc_w = max(2.8, (max_x - min_x) / 6.0)
        sc_pts = []
        n_sc = max(3, int(round((max_x - min_x) / sc_w)))
        actual_w = (max_x - min_x) / n_sc
        for i in range(n_sc):
            x0, x1 = max_x - i * actual_w, max_x - (i + 1) * actual_w
            xm = (x0 + x1) * 0.5
            sc_pts.extend(cubic_bezier((x0, max_y), (x0 - actual_w * 0.15, max_y + 1.8), (xm + actual_w * 0.15, max_y + 1.8), (xm, max_y + 1.8), 5))
            sc_pts.extend(cubic_bezier((xm, max_y + 1.8), (xm - actual_w * 0.15, max_y + 1.8), (x1 + actual_w * 0.15, max_y), (x1, max_y), 5)[1:])
        # Replace bottom segment points near max_y
        new_ring = [pt for pt in p.sew_outline[:-1] if pt[1] < max_y - 1.5]
        new_ring.extend(sc_pts)
        if new_ring:
            new_ring.append(new_ring[0])
            p.sew_outline = new_ring
        p.notes = f"Scalloped Hem Edge ({n_sc} arches × {actual_w:.1f} cm)"


def calculate_bolt_nesting(result: GenerationResult, bolt_width_cm: float = 152.0, gap_cm: float = 1.8) -> str:
    """
    Packs all pattern pieces (expanding Cut 2 pieces into 2 instances, keeping on_fold at selvedge)
    into a standard fabric bolt width to calculate exact linear yardage/meters and waste %.
    """
    items: List[Tuple[str, float, float, float, bool]] = []  # (name, w, h, area, on_fold)
    for p in result.pieces:
        if "Reference Note" in p.name:
            continue
        pts = p.cut_outline if p.cut_outline else (p.effective_sew_outline or p.sew_outline)
        poly = Polygon(pts).buffer(0)
        min_x, min_y, max_x, max_y = poly.bounds
        w, h = max_x - min_x, max_y - min_y
        qty = 2 if ("Cut 2" in p.cut_qty or "2 Cups" in p.cut_qty) else (4 if "Cut 4" in p.cut_qty else 1)
        for q in range(qty):
            # If piece is wider than bolt, allow 90 deg rotation only if cross-grain permitted
            pw, ph = (w, h) if w <= bolt_width_cm - 2.0 else (h, w)
            items.append((f"{p.name} #{q+1}" if qty > 1 else p.name, pw, ph, poly.area, p.on_fold))

    # First-Fit Decreasing Height (FFDH) shelf packing along bolt length (Y = fabric length, X = bolt width)
    items.sort(key=lambda x: (-int(x[4]), -x[2], -x[1]))
    shelves: List[Tuple[float, float, List[str]]] = []  # (used_x, shelf_h, names)
    total_piece_area = 0.0

    for name, w, h, area, on_fold in items:
        total_piece_area += area
        placed = False
        for idx, (ux, sh, names) in enumerate(shelves):
            if ux + w + gap_cm <= bolt_width_cm and h <= sh * 1.15:
                shelves[idx] = (ux + w + gap_cm, max(sh, h), names + [name])
                placed = True
                break
        if not placed:
            shelves.append((w + gap_cm, h, [name]))

    total_len_cm = sum(sh + gap_cm for _, sh, _ in shelves) + 10.0  # +10 cm shrinkage/squaring buffer
    total_len_m = total_len_cm / 100.0
    total_len_yd = total_len_m * 1.09361
    bolt_area = max(1.0, bolt_width_cm * total_len_cm)
    eff_pct = min(98.0, (total_piece_area / bolt_area) * 100.0)
    waste_pct = max(2.0, 100.0 - eff_pct)

    lines = [
        f"=== FABRIC BOLT NESTING & YARDAGE REPORT ({bolt_width_cm:.0f} cm / {bolt_width_cm/2.54:.0f}\" Bolt) ===",
        f"Total Cut Instances Packed: {len(items)} | Grain-Locked Shelves: {len(shelves)}",
        f"REQUIRED FABRIC LENGTH: {total_len_m:.2f} meters ({total_len_yd:.2f} yards) [includes 10 cm squaring buffer]",
        f"Marker Efficiency: {eff_pct:.1f}%  |  Estimated Offcut Waste: {waste_pct:.1f}%",
        "",
        "SHELF CUTTING LAYOUT (Selvedge to Selvedge):",
    ]
    for i, (ux, sh, names) in enumerate(shelves, start=1):
        lines.append(f"  Row {i} (Height {sh:.1f} cm, Width {ux:.1f}/{bolt_width_cm:.0f} cm): {', '.join(names)}")
    return "\n".join(lines)


def drapexd_physics_cheat_sheet(result: GenerationResult) -> str:
    """Outputs recommended DrapeXD / CLO3D cloth simulation physics presets based on craft & weave."""
    vp = result.viz_params
    disc = result.discipline
    weave = vp.get("weave", "woven")
    if disc == "Macramé":
        preset = "Weight: 320–450 GSM | Stretch (Warp/Weft): 2% / 8% | Bending: Medium-High (55) | Friction: 0.75 (cotton cord)"
    elif disc == "Crochet":
        preset = "Weight: 240–360 GSM | Stretch (Warp/Weft): 8% / 14% | Bending: Medium (40) | Friction: 0.65 (yarn grip)"
    elif disc == "Performance & Activewear" or weave == "knit":
        preset = "Weight: 210–260 GSM | Stretch (Warp/Weft): 55% / 60% | Bending: Low (18) | Recovery: High | Friction: 0.45"
    elif weave == "sheer_mesh":
        preset = "Weight: 75–110 GSM | Stretch (Warp/Weft): 45% / 45% | Bending: Very Low (10) | Friction: 0.35"
    elif weave == "satin":
        preset = "Weight: 95–135 GSM | Stretch (Warp/Weft): 1% / 3% (Bias: 22%) | Bending: Very Low (12) | Friction: 0.22"
    elif weave == "twill":
        preset = "Weight: 310–420 GSM | Stretch (Warp/Weft): 0% / 1% | Bending: High (78) | Friction: 0.65 (coutil/denim)"
    else:
        preset = "Weight: 145–190 GSM | Stretch (Warp/Weft): 1% / 2% | Bending: Medium (42) | Friction: 0.45"
    return f"\n=== DRAPEXD / CLO3D RECOMMENDED FABRIC PHYSICS ===\n  • {preset}"


def extract_corner_points(pts: List[Point2D], angle_thresh_deg: float = 24.0) -> List[Point2D]:
    ring = _dedupe_closed_ring(pts)
    n = len(ring)
    if n < 3: return ring
    corners: List[Point2D] = []
    for i in range(n):
        p0, p1, p2 = ring[(i - 1) % n], ring[i], ring[(i + 1) % n]
        v1, v2 = (p1[0] - p0[0], p1[1] - p0[1]), (p2[0] - p1[0], p2[1] - p1[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        if l1 < 1e-4 or l2 < 1e-4: continue
        cos_a = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
        if math.degrees(math.acos(cos_a)) >= angle_thresh_deg:
            corners.append(p1)
    return corners


def make_grainline(pts: List[Point2D], angle_deg: float = 0.0) -> Tuple[Point2D, Point2D]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5
    span = max(1.5, min(min(max(xs) - min(xs), max(ys) - min(ys)) * 0.30, 14.0))
    rad = math.radians(angle_deg)
    return ((cx - math.sin(rad) * span, cy - math.cos(rad) * span), (cx + math.sin(rad) * span, cy + math.cos(rad) * span))


def _dedupe_closed_ring(pts: List[Point2D], tol: float = 1e-4) -> List[Point2D]:
    if not pts: return []
    cleaned = [pts[0]]
    for pt in pts[1:]:
        if math.hypot(pt[0] - cleaned[-1][0], pt[1] - cleaned[-1][1]) > tol: cleaned.append(pt)
    if len(cleaned) > 1 and math.hypot(cleaned[0][0] - cleaned[-1][0], cleaned[0][1] - cleaned[-1][1]) <= tol: cleaned.pop()
    return cleaned


def extract_control_indices(sew_outline: List[Point2D], min_dist_cm: float = 5.5) -> List[int]:
    if len(sew_outline) < 4: return list(range(len(sew_outline)))
    n = len(sew_outline) - 1 if sew_outline[0] == sew_outline[-1] else len(sew_outline)
    if n <= 8: return list(range(n))
    corners = []
    for i in range(n):
        p_prev, p_curr, p_next = sew_outline[(i - 1) % n], sew_outline[i], sew_outline[(i + 1) % n]
        v1, v2 = (p_curr[0] - p_prev[0], p_curr[1] - p_prev[1]), (p_next[0] - p_curr[0], p_next[1] - p_curr[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        if l1 < 1e-4 or l2 < 1e-4: continue
        cos_a = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
        if math.degrees(math.acos(cos_a)) > 18.0 or i == 0: corners.append(i)
    if not corners: corners = [0]
    result_idx = []
    for k in range(len(corners)):
        a, b = corners[k], corners[(k + 1) % len(corners)]
        result_idx.append(a)
        between, idx = [], (a + 1) % n
        while idx != b: between.append(idx); idx = (idx + 1) % n
        if between:
            arc_len = polyline_length([sew_outline[a]] + [sew_outline[j] for j in between] + [sew_outline[b]])
            if arc_len >= min_dist_cm * 1.5:
                sub_count = min(3, max(1, int(arc_len // (min_dist_cm * 1.6))))
                for s in range(1, sub_count + 1):
                    pos = max(0, min(len(between) - 1, int(round(s * len(between) / (sub_count + 1)))))
                    if between[pos] not in result_idx: result_idx.append(between[pos])
    return sorted(set(result_idx))


def deform_piece_smooth(base_outline: List[Point2D], control_indices: List[int], ctrl_pos: int, dx: float, dy: float, on_fold: bool) -> List[Point2D]:
    closed = len(base_outline) > 1 and base_outline[0] == base_outline[-1]
    ring = list(base_outline[:-1]) if closed else list(base_outline)
    n = len(ring)
    if n < 3 or not control_indices: return list(base_outline)
    c_idx, prev_c, next_c = control_indices[ctrl_pos], control_indices[(ctrl_pos - 1) % len(control_indices)], control_indices[(ctrl_pos + 1) % len(control_indices)]

    def ring_steps(start: int, end: int) -> List[int]:
        steps, i = [], start
        while i != end: steps.append(i); i = (i + 1) % n
        return steps

    fwd, bwd = ring_steps(c_idx, next_c), list(reversed(ring_steps(prev_c, c_idx)))
    new_ring = list(ring)

    def apply_delta(v_idx: int, weight: float):
        ox, oy = ring[v_idx]
        nx, ny = ox + dx * weight, oy + dy * weight
        if on_fold: nx = 0.0 if abs(ox) < 1e-3 else max(0.0, nx)
        new_ring[v_idx] = (nx, ny)

    apply_delta(c_idx, 1.0)
    for step_i, v_idx in enumerate(fwd[1:], start=1): apply_delta(v_idx, 0.5 * (1.0 + math.cos(math.pi * (step_i / len(fwd)))))
    for step_i, v_idx in enumerate(bwd, start=1):
        if v_idx != prev_c: apply_delta(v_idx, 0.5 * (1.0 + math.cos(math.pi * (step_i / (len(bwd) + 1)))))
    return new_ring + [new_ring[0]] if closed else new_ring


def recompute_piece_geometry(p: PatternPiece):
    base_poly = Polygon(p.sew_outline).buffer(0)
    orig_area = max(1e-3, base_poly.area)
    eff_poly = base_poly
    for c in p.cutouts:
        try:
            diff = eff_poly.difference(generate_cutout_polygon(c))
            if diff.geom_type == "MultiPolygon": diff = max(diff.geoms, key=lambda g: g.area)
            if not diff.is_empty and diff.area > orig_area * 0.08: eff_poly = diff
        except Exception:
            pass
    if eff_poly.geom_type == "Polygon" and not eff_poly.is_empty:
        p.effective_sew_outline = [(float(x), float(y)) for x, y in eff_poly.exterior.coords]
        p.computed_holes = [[(float(x), float(y)) for x, y in ring.coords] for ring in eff_poly.interiors]
    else:
        p.effective_sew_outline, p.computed_holes = list(p.sew_outline), []

    p.cut_outline = offset_polygon(p.effective_sew_outline, p.sa_cm, on_fold=p.on_fold)
    p.computed_cut_holes = []
    if p.sa_cm > 0.05:
        inward_sa = min(p.sa_cm, 0.8)
        for h_ring in p.computed_holes:
            try:
                hp = Polygon(h_ring).buffer(-inward_sa, join_style=2)
                if hp.geom_type == "MultiPolygon": hp = max(hp.geoms, key=lambda g: g.area)
                if not hp.is_empty and hp.geom_type == "Polygon":
                    p.computed_cut_holes.append([(float(x), float(y)) for x, y in hp.exterior.coords])
            except Exception:
                pass
    p.hw_internal_lines, p.hw_drill_holes = [], []
    for hw in p.hardware:
        h_lines, h_drills = generate_hardware_geometry(hw)
        p.hw_internal_lines.extend(h_lines); p.hw_drill_holes.extend(h_drills)
    p.grainline = make_grainline(p.effective_sew_outline, p.grain_angle)
    if p.on_fold:
        fold_ys = [pt[1] for pt in p.effective_sew_outline if abs(pt[0]) < 0.05]
        if len(fold_ys) >= 2: p.fold_line = ((0.0, min(fold_ys)), (0.0, max(fold_ys)))
    for label, (i0, i1) in p.seam_index_ranges.items():
        if 0 <= i0 < i1 < len(p.sew_outline):
            p.seam_lengths[label] = polyline_length(p.sew_outline[i0 : i1 + 1])


def compute_live_seam_deltas(result: GenerationResult) -> List[Tuple[str, float, float]]:
    by_role = {p.role: p for p in result.pieces if p.role}
    pairs = []
    if "front_bodice" in by_role and "back_bodice" in by_role:
        fb, bb = by_role["front_bodice"], by_role["back_bodice"]
        if "Front Side Seam" in fb.seam_lengths and "Back Side Seam" in bb.seam_lengths:
            pairs.append(("Bodice Side (F vs B)", fb.seam_lengths["Front Side Seam"], bb.seam_lengths["Back Side Seam"]))
        if "sleeve" in by_role:
            slv = by_role["sleeve"]
            arm_tot = fb.seam_lengths.get("Front Armhole", 0.0) + bb.seam_lengths.get("Back Armhole", 0.0)
            if "Sleeve Cap" in slv.seam_lengths and arm_tot > 1.0:
                pairs.append(("Sleeve Cap vs Armhole", slv.seam_lengths["Sleeve Cap"], arm_tot))
    if "front_center_princess" in by_role and "front_side_princess" in by_role:
        fc, fs = by_role["front_center_princess"], by_role["front_side_princess"]
        pairs.append(("Princess Seam (CF vs SF)", fc.seam_lengths.get("Princess Seam", 0.0), fs.seam_lengths.get("Princess Seam", 0.0)))
    if "front_skirt" in by_role and "back_skirt" in by_role:
        fs, bs = by_role["front_skirt"], by_role["back_skirt"]
        if "Front Skirt Side Seam" in fs.seam_lengths and "Back Skirt Side Seam" in bs.seam_lengths:
            pairs.append(("Skirt Side (F vs B)", fs.seam_lengths["Front Skirt Side Seam"], bs.seam_lengths["Back Skirt Side Seam"]))
    if "front_pant" in by_role and "back_pant" in by_role:
        fp, bp = by_role["front_pant"], by_role["back_pant"]
        if "Front Inseam" in fp.seam_lengths and "Back Inseam" in bp.seam_lengths:
            pairs.append(("Leg Inseam (F vs B)", fp.seam_lengths["Front Inseam"], bp.seam_lengths["Back Inseam"]))
    return pairs


def format_hardware_and_cutout_bom(result: GenerationResult) -> str:
    hw_lines, cut_lines, cat_lines = [], [], []
    for p in result.pieces:
        mult = 2 if ("Cut 2" in p.cut_qty or "2 Cups" in p.cut_qty) else 1
        for hw in p.hardware:
            sym_mult = 2 if (p.on_fold and hw.cx_cm > 1.5) else mult
            if "Grommet" in hw.hw_type: spec = f"{hw.count * sym_mult} grommets (spacing {hw.height_cm / max(1, hw.count - 1):.1f} cm)"
            elif "Metal Neckpiece" in hw.hw_type: spec = f"{sym_mult}x Curved Bar ({hw.width_cm:.1f} cm span) | {hw.attachment_mode}"
            elif "O-Ring" in hw.hw_type or "D-Ring" in hw.hw_type: spec = f"{sym_mult}x {hw.width_cm * 10:.0f} mm Ring | {hw.attachment_mode}"
            elif "Chain Strap" in hw.hw_type: spec = f"{sym_mult}x Chain ({max(25.0, hw.width_cm):.0f} cm + {sym_mult * 2} jump rings)"
            elif "Boning" in hw.hw_type or "Underwire" in hw.hw_type: spec = f"{sym_mult}x {max(hw.width_cm, hw.height_cm):.1f} cm Rigging + Channel Tape"
            else: spec = f"{sym_mult}x ({hw.width_cm:.1f} × {hw.height_cm:.1f} cm) | {hw.attachment_mode}"
            hw_lines.append(f"  • [{p.name}] {hw.hw_type}: {spec}")
        for c in p.cutouts:
            perim = generate_cutout_polygon(c).length
            sym_mult = 2 if (p.on_fold and c.cx_cm > c.width_cm * 0.45) else mult
            cut_lines.append(f"  • [{p.name}] {c.shape} Cutout ({c.width_cm:.1f}×{c.height_cm:.1f} cm): {sym_mult}x | Binding: {perim + 3.0:.1f} cm")
        for cat in p.catenaries:
            _, arc_len = solve_catenary_curve((cat.x1_cm, cat.y1_cm), (cat.x2_cm, cat.y2_cm), cat.sag_cm)
            cat_lines.append(f"  • [{p.name}] Catenary {cat.material} (Sag {cat.sag_cm:.1f} cm): Cut Length = {arc_len + 2.0:.1f} cm (+2 cm clasp allowance)")
    if not (hw_lines or cut_lines or cat_lines): return ""
    out = ["", "=== NON-FIBER HARDWARE, CUTOUT & CATENARY BOM ==="]
    if hw_lines: out.append("HARDWARE ITEMS:"); out.extend(hw_lines)
    if cut_lines: out.append("CUTOUTS & BINDING STRIPS:"); out.extend(cut_lines)
    if cat_lines: out.append("CATENARY DRAPED CHAINS / CORDS:"); out.extend(cat_lines)
    return "\n".join(out)


# ==============================================================================
# 4A. CORE APPAREL SLOPER ENGINE
# ==============================================================================
class SloperEngine:
    @staticmethod
    def apply_bias_physics(ease_w: float, length_cm: float, grain_angle: float) -> Tuple[float, float]:
        return (ease_w * 0.85 - 1.0, length_cm * 1.02) if abs(grain_angle - 45.0) < 1.0 else (ease_w, length_cm)

    @staticmethod
    def draft_bodice_front(m: BodyMeasurements, ease_bust: float, ease_waist: float, neckline: str = "Scoop", sleeveless: bool = False, grain_angle: float = 0.0, sa_cm: float = 1.5, on_fold: bool = True, length_offset: float = 0.0) -> PatternPiece:
        if neckline == "Cowl (Bias Drape)": grain_angle = 45.0
        ease_bust, f_len = SloperEngine.apply_bias_physics(ease_bust, m.front_waist_len + length_offset, grain_angle)
        q_frame, q_full = (m.frame_bust + ease_bust) / 4.0 + 0.5, (m.full_bust + ease_bust) / 4.0 + 0.5
        bust_dart_intake = max(0.0, (q_full - q_frame) * 1.6)
        q_bust, q_waist = max(q_frame, q_full), (m.waist + ease_waist) / 4.0 + 0.5
        neck_w = m.neck_base / 6.0 + 0.5 + (3.5 if neckline == "Boat" else 0.0)
        neck_d = {"Crew": neck_w + 1.0, "Scoop": neck_w + 5.0, "V-Neck": neck_w + 8.5, "Sweetheart": neck_w + 7.5, "Square": neck_w + 6.0, "Boat": neck_w - 1.5, "Halter": neck_w + 3.0, "Strapless / Bandeau": m.bust_depth * 0.65, "Cowl (Bias Drape)": -6.5}.get(neckline, neck_w + 4.0)
        sh_x = neck_w + 2.0 if neckline == "Halter" else min(m.shoulder_width / 2.0, q_bust - 1.0)
        sh_drop, armhole_d = 3.8, m.bust_depth - (3.0 if sleeveless else 2.0)
        waist_dart_w = max(0.0, min(3.5, (q_bust - q_waist) * 0.55)) if ease_bust >= 0 else 0.0
        side_waist_x = q_waist + waist_dart_w

        pts: List[Point2D] = []
        if neckline == "V-Neck": neck_curve = [(0.0, neck_d), (neck_w, 0.0)]
        elif neckline == "Square": neck_curve = [(0.0, neck_d), (neck_w, neck_d), (neck_w, 0.0)]
        elif neckline == "Cowl (Bias Drape)": neck_curve = [(0.0, neck_d), (neck_w * 0.75, neck_d), (neck_w, 0.0)]
        elif neckline == "Strapless / Bandeau": neck_curve = cubic_bezier((0.0, neck_d), (q_bust * 0.35, neck_d - 2.5), (q_bust * 0.7, neck_d - 1.0), (q_bust, armhole_d), 14)
        else: neck_curve = cubic_bezier((0.0, neck_d), (neck_w * 0.55, neck_d), (neck_w, neck_d * 0.45), (neck_w, 0.0), 14)
        pts.extend(neck_curve)

        ranges: Dict[str, Tuple[int, int]] = {}
        if neckline != "Strapless / Bandeau":
            sh_start = len(pts) - 1
            pts.append((sh_x, sh_drop)); arm_start = len(pts) - 1
            ranges["Front Shoulder"] = (sh_start, arm_start)
            arm_curve = cubic_bezier((sh_x, sh_drop), (sh_x - 0.8, sh_drop + (armhole_d - sh_drop) * 0.55), (m.across_front / 2.0, armhole_d), (q_bust, armhole_d), 16)
            pts.extend(arm_curve[1:]); arm_end = len(pts) - 1
            ranges["Front Armhole"] = (arm_start, arm_end); arm_len = polyline_length(arm_curve)
        else:
            arm_end, arm_len = len(pts) - 1, 0.0

        pts.append((side_waist_x, f_len)); side_end = len(pts) - 1
        ranges["Front Side Seam"] = (arm_end, side_end)
        pts.append((0.0, f_len)); ranges["Front Waist (net)"] = (side_end, len(pts) - 1); pts.append(pts[0])

        darts, drill_holes = [], []
        apex_x, apex_y = m.apex_to_apex / 2.0, m.bust_depth
        if waist_dart_w > 0.6 and neckline != "Cowl (Bias Drape)":
            darts.append([(apex_x - waist_dart_w / 2.0, f_len), (apex_x, apex_y + 2.5), (apex_x + waist_dart_w / 2.0, f_len)])
            drill_holes.append((apex_x, apex_y + 3.5))
        if bust_dart_intake > 0.8 and ease_bust >= -1.0 and neckline != "Cowl (Bias Drape)":
            side_y_mid, half_d = armhole_d + 5.5, min(3.0, bust_dart_intake / 2.0)
            darts.append([(q_bust, side_y_mid - half_d), (apex_x + 2.0, apex_y), (q_bust, side_y_mid + half_d)])
            drill_holes.append((apex_x + 3.0, apex_y))

        return PatternPiece(
            name="Front Bodice", category="Main", cut_qty="Cut 1 on Fold" if on_fold else "Cut 2 (Mirrored)",
            on_fold=on_fold, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=on_fold),
            darts=darts, internal_lines=[[(0.0, 0.0), (neck_w, 0.0)]] if neckline == "Cowl (Bias Drape)" else [],
            notches=[(q_bust, armhole_d + 2.5, -1.0, 0.0)], drill_holes=drill_holes,
            grainline=make_grainline(pts, grain_angle), fold_line=((0.0, neck_d), (0.0, f_len)) if on_fold else None,
            notes=f"Cup: {m.estimated_cup_label} | Grain: {grain_angle:.0f}°",
            seam_lengths={"Front Armhole": arm_len, "Front Side Seam": math.hypot(side_waist_x - q_bust, f_len - armhole_d), "Front Waist (net)": side_waist_x},
            seam_index_ranges=ranges, role="front_bodice", sa_cm=sa_cm, grain_angle=grain_angle,
        )

    @staticmethod
    def draft_bodice_back(m: BodyMeasurements, ease_bust: float, ease_waist: float, neckline: str = "Scoop", sleeveless: bool = False, grain_angle: float = 0.0, sa_cm: float = 1.5, on_fold: bool = False, length_offset: float = 0.0) -> PatternPiece:
        ease_bust, b_len = SloperEngine.apply_bias_physics(ease_bust, m.back_waist_len + length_offset, grain_angle)
        q_bust, q_waist = (m.frame_bust + ease_bust) / 4.0 - 0.5, (m.waist + ease_waist) / 4.0 - 0.5
        neck_w = m.neck_base / 6.0 + 0.5 + (3.5 if neckline == "Boat" else 0.0)
        neck_d = 2.2 if neckline != "Strapless / Bandeau" else m.bust_depth * 0.62
        sh_x, sh_drop, armhole_d = min(m.shoulder_width / 2.0, q_bust - 0.8), 3.2, m.bust_depth - (4.5 if sleeveless else 3.5)
        waist_dart_w = max(0.0, min(3.0, (q_bust - q_waist) * 0.5)) if ease_bust >= 0 else 0.0
        side_waist_x = q_waist + waist_dart_w

        pts: List[Point2D] = []
        ranges: Dict[str, Tuple[int, int]] = {}
        if neckline == "Strapless / Bandeau":
            pts.extend([(0.0, neck_d), (q_bust, armhole_d)]); arm_end, arm_len = len(pts) - 1, 0.0
        else:
            pts.extend(cubic_bezier((0.0, neck_d), (neck_w * 0.5, neck_d), (neck_w, neck_d * 0.35), (neck_w, 0.0), 12))
            sh_start = len(pts) - 1
            pts.append((sh_x, sh_drop)); arm_start = len(pts) - 1
            ranges["Back Shoulder"] = (sh_start, arm_start)
            arm_curve = cubic_bezier((sh_x, sh_drop), (sh_x - 0.5, sh_drop + (armhole_d - sh_drop) * 0.5), (m.across_back / 2.0, armhole_d), (q_bust, armhole_d), 16)
            pts.extend(arm_curve[1:]); arm_end = len(pts) - 1
            ranges["Back Armhole"] = (arm_start, arm_end); arm_len = polyline_length(arm_curve)
        pts.append((side_waist_x, b_len)); side_end = len(pts) - 1
        ranges["Back Side Seam"] = (arm_end, side_end)
        pts.append((0.0, b_len)); ranges["Back Waist (net)"] = (side_end, len(pts) - 1); pts.append(pts[0])

        darts, drill_holes = [], []
        if waist_dart_w > 0.6:
            dx = q_waist * 0.45
            darts.append([(dx - waist_dart_w / 2.0, b_len), (dx, armhole_d + 2.0), (dx + waist_dart_w / 2.0, b_len)])
            drill_holes.append((dx, armhole_d + 3.0))

        return PatternPiece(
            name="Back Bodice", category="Main", cut_qty="Cut 1 on Fold" if on_fold else "Cut 2 (CB Seam/Zip)",
            on_fold=on_fold, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=on_fold),
            darts=darts, notches=[(q_bust, armhole_d + 2.5, -1.0, 0.0), (q_bust, armhole_d + 3.8, -1.0, 0.0)],
            drill_holes=drill_holes, grainline=make_grainline(pts, grain_angle),
            fold_line=((0.0, neck_d), (0.0, b_len)) if on_fold else None, notes=f"Back Block | Grain: {grain_angle:.0f}°",
            seam_lengths={"Back Armhole": arm_len, "Back Side Seam": math.hypot(side_waist_x - q_bust, b_len - armhole_d), "Back Waist (net)": side_waist_x},
            seam_index_ranges=ranges, role="back_bodice", sa_cm=sa_cm, grain_angle=grain_angle,
        )

    @staticmethod
    def convert_bodice_to_princess_seams(m: BodyMeasurements, ease_bust: float, ease_waist: float, mode: str, neckline: str, sa_cm: float, grain_angle: float = 0.0, length_offset: float = 0.0) -> List[PatternPiece]:
        is_armhole = "Armhole" in mode
        f_len, b_len = m.front_waist_len + length_offset, m.back_waist_len + length_offset
        q_bust, q_waist = (m.full_bust + ease_bust) / 4.0 + 0.5, (m.waist + ease_waist) / 4.0 + 0.5
        apex_x, apex_y = max(6.5, m.apex_to_apex / 2.0), m.bust_depth
        neck_w = m.neck_base / 6.0 + 0.5
        neck_d = neck_w + 6.0 if neckline != "Strapless / Bandeau" else apex_y * 0.65
        sh_x, sh_drop, arm_d = min(m.shoulder_width / 2.0, q_bust - 1.0), 3.8, m.bust_depth - 2.5
        waist_intake, cup_curve = max(1.2, min(4.2, (q_bust - q_waist) * 0.65)), max(1.0, m.cup_diff_cm * 0.28)
        p_top = (q_bust * 0.88, arm_d * 0.68) if is_armhole else ((neck_w + sh_x) * 0.52, sh_drop * 0.52)

        cf_neck = cubic_bezier((0.0, neck_d), (neck_w * 0.5, neck_d), (neck_w, neck_d * 0.4), (neck_w, 0.0), 12)
        cf_top = list(cf_neck) + ([(sh_x, sh_drop)] + cubic_bezier((sh_x, sh_drop), (sh_x - 0.5, sh_drop + 4.0), (p_top[0] - 0.5, p_top[1] - 2.0), p_top, 8)[1:] if is_armhole else [p_top])
        cf_seam = cubic_bezier(p_top, (apex_x + cup_curve * 0.6, apex_y - 4.0), (apex_x + cup_curve * 0.9, apex_y + 2.0), (apex_x - waist_intake * 0.45, f_len), 18)
        cf_pts = cf_top + cf_seam[1:] + [(0.0, f_len), cf_top[0]]
        cf_p = PatternPiece(name="Center Front Princess", category="Main", cut_qty="Cut 1 on Fold", on_fold=True, sew_outline=cf_pts, cut_outline=offset_polygon(cf_pts, sa_cm, on_fold=True), notches=[(apex_x + cup_curve * 0.5, apex_y, -1.0, 0.0)], grainline=make_grainline(cf_pts, grain_angle), fold_line=((0.0, neck_d), (0.0, f_len)), seam_lengths={"Princess Seam": polyline_length(cf_seam)}, role="front_center_princess", sa_cm=sa_cm, grain_angle=grain_angle)

        sf_seam = cubic_bezier(p_top, (apex_x - cup_curve * 0.15, apex_y - 3.5), (apex_x + cup_curve * 0.75, apex_y + 2.5), (apex_x + waist_intake * 0.55, f_len), 18)
        sf_arm = cubic_bezier(p_top, (q_bust * 0.94, arm_d * 0.88), (q_bust, arm_d), (q_bust, arm_d), 10) if is_armhole else [p_top, (sh_x, sh_drop)] + cubic_bezier((sh_x, sh_drop), (sh_x - 0.8, arm_d * 0.6), (q_bust * 0.9, arm_d), (q_bust, arm_d), 12)[1:]
        sf_pts = list(sf_arm) + [(q_waist + waist_intake * 0.55, f_len)] + list(reversed(sf_seam))
        sf_min_x = min(pt[0] for pt in sf_pts)
        sf_pts_n = [(x - sf_min_x, y) for x, y in sf_pts]
        sf_p = PatternPiece(name="Side Front Princess", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, sew_outline=sf_pts_n, cut_outline=offset_polygon(sf_pts_n, sa_cm, on_fold=False), notches=[(apex_x + cup_curve * 0.35 - sf_min_x, apex_y, 1.0, 0.0)], grainline=make_grainline(sf_pts_n, grain_angle), seam_lengths={"Princess Seam": polyline_length(sf_seam)}, role="front_side_princess", sa_cm=sa_cm, grain_angle=grain_angle)

        b_bust, b_waist = (m.frame_bust + ease_bust) / 4.0 - 0.5, (m.waist + ease_waist) / 4.0 - 0.5
        bx = b_waist * 0.48
        bp_top = (b_bust * 0.88, arm_d * 0.65) if is_armhole else ((neck_w + sh_x) * 0.5, 3.0)
        cb_top = list(cubic_bezier((0.0, 2.2), (neck_w * 0.5, 2.2), (neck_w, 0.8), (neck_w, 0.0), 10)) + ([(sh_x, 3.2), bp_top] if is_armhole else [bp_top])
        cb_seam = cubic_bezier(bp_top, (bx + 1.0, arm_d + 2.0), (bx + 0.4, b_len * 0.72), (bx - 0.9, b_len), 16)
        cb_pts = cb_top + cb_seam[1:] + [(0.0, b_len), cb_top[0]]
        cb_p = PatternPiece(name="Center Back Princess", category="Main", cut_qty="Cut 2 (CB Zip / Lacing)", on_fold=False, sew_outline=cb_pts, cut_outline=offset_polygon(cb_pts, sa_cm, on_fold=False), grainline=make_grainline(cb_pts, grain_angle), seam_lengths={"Back Princess Seam": polyline_length(cb_seam)}, role="back_center_princess", sa_cm=sa_cm, grain_angle=grain_angle)

        sb_seam = cubic_bezier(bp_top, (bx + 1.2, arm_d + 2.0), (bx + 1.0, b_len * 0.72), (bx + 0.9, b_len), 16)
        sb_pts = [bp_top, (b_bust, arm_d), (b_waist + 0.9, b_len)] + list(reversed(sb_seam))
        sb_min_x = min(pt[0] for pt in sb_pts)
        sb_pts_n = [(x - sb_min_x, y) for x, y in sb_pts]
        sb_p = PatternPiece(name="Side Back Princess", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, sew_outline=sb_pts_n, cut_outline=offset_polygon(sb_pts_n, sa_cm, on_fold=False), grainline=make_grainline(sb_pts_n, grain_angle), seam_lengths={"Back Princess Seam": polyline_length(sb_seam)}, role="back_side_princess", sa_cm=sa_cm, grain_angle=grain_angle)
        return [cf_p, sf_p, cb_p, sb_p]

    @staticmethod
    def draft_asymmetric_bodice_front(m: BodyMeasurements, ease_bust: float, ease_waist: float, asym_type: str, sa_cm: float = 1.5, grain_angle: float = 0.0, length_offset: float = 0.0) -> PatternPiece:
        f_len = m.front_waist_len + length_offset
        q_bust, q_waist, neck_w = (m.full_bust + ease_bust) / 4.0 + 0.5, (m.waist + ease_waist) / 4.0 + 0.5, m.neck_base / 6.0 + 0.5
        sh_x, sh_drop, arm_d = min(m.shoulder_width / 2.0, q_bust - 1.0), 3.8, m.bust_depth - 2.5
        r_arm = cubic_bezier((sh_x, sh_drop), (sh_x - 0.8, arm_d * 0.6), (q_bust * 0.9, arm_d), (q_bust, arm_d), 14)
        if "One-Shoulder" in asym_type:
            diag = cubic_bezier((-q_bust, arm_d), (-q_bust * 0.3, arm_d * 0.72), (neck_w * 0.4, arm_d * 0.32), (neck_w, 0.0), 18)
            raw_pts = list(diag) + [(sh_x, sh_drop)] + list(r_arm[1:]) + [(q_waist, f_len), (-q_waist, f_len), (-q_bust, arm_d)]
            min_x = min(pt[0] for pt in raw_pts)
            pts = [(x - min_x, y) for x, y in raw_pts]
            return PatternPiece(name="One-Shoulder Front Bodice (Full)", category="Main", cut_qty="Cut 1 (Do NOT Fold)", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), grainline=make_grainline(pts, grain_angle), role="front_bodice", sa_cm=sa_cm, grain_angle=grain_angle)
        wrap_ext = q_waist * 0.58
        surplice = cubic_bezier((-wrap_ext, f_len), (-wrap_ext * 0.25, f_len * 0.55), (neck_w * 0.45, f_len * 0.22), (neck_w, 0.0), 18)
        raw_pts = list(surplice) + [(sh_x, sh_drop)] + list(r_arm[1:]) + [(q_waist, f_len), (-wrap_ext, f_len)]
        min_x = min(pt[0] for pt in raw_pts)
        pts = [(x - min_x, y) for x, y in raw_pts]
        return PatternPiece(name="Wrap / Surplice Bodice Front", category="Main", cut_qty="Cut 2 (Left & Right Overlap)", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), internal_lines=[[(-min_x, f_len * 0.35), (-min_x, f_len)]], grainline=make_grainline(pts, grain_angle), role="front_bodice", sa_cm=sa_cm, grain_angle=grain_angle)

    @staticmethod
    def draft_skirt_panel(m: BodyMeasurements, side: str, ease_waist: float, ease_hip: float, skirt_len: float, silhouette: str = "A-Line", grain_angle: float = 0.0, sa_cm: float = 1.5, on_fold: bool = True, skirt_mod: str = "Standard Hem") -> PatternPiece:
        ease_hip, skirt_len = SloperEngine.apply_bias_physics(ease_hip, skirt_len, grain_angle)
        bias_adj = 0.5 if side == "Front" else -0.5
        q_waist, q_hip, hip_d = (m.waist + ease_waist) / 4.0 + bias_adj, (m.full_hip + ease_hip) / 4.0 + bias_adj, m.waist_to_hip
        dart_w = max(0.0, min(3.2, (q_hip - q_waist) * 0.45)) if ease_hip >= 0 else 0.0
        waist_x = q_waist + dart_w
        flare = {"Pencil": -2.0, "Straight": 0.0, "Bodycon": -2.5, "Sheath": -1.0, "A-Line": skirt_len * 0.16, "Fit-and-Flare": skirt_len * 0.28, "Half-Circle": skirt_len * 0.55, "Full-Circle": skirt_len * 0.85, "Ballgown": skirt_len * 0.95, "Gathered / Dirndl": q_hip * 0.6, "Pleated": q_hip * 0.75, "Mermaid": skirt_len * 0.35, "Wrap": 8.0, "Tiered": q_hip * 0.45}.get(silhouette, skirt_len * 0.12)
        if silhouette in ("Gathered / Dirndl", "Pleated"):
            waist_x, dart_w, hem_x = q_waist * 1.75, 0.0, q_waist * 1.75 + 4.0
        else:
            hem_x = max(q_hip * 0.78, q_hip + flare)
        if skirt_mod == "High-Low Hem": cf_len, side_hem_y = skirt_len * (0.68 if side == "Front" else 1.24), skirt_len * 0.96
        elif skirt_mod == "Handkerchief Hem": cf_len, side_hem_y = skirt_len * 0.82, skirt_len * 1.18
        else: cf_len, side_hem_y = skirt_len + 1.0, skirt_len

        if skirt_mod == "Asymmetrical Side Slit" and side == "Front":
            slit_y, slit_x = max(hip_d + 6.0, skirt_len * 0.42), q_hip * 0.62
            raw_pts = cubic_bezier((-waist_x, 0.0), (-waist_x * 0.4, 1.0), (waist_x * 0.4, 1.0), (waist_x, 0.0), 16) + [(q_hip, hip_d), (hem_x, skirt_len), (slit_x + 2.5, skirt_len), (slit_x, slit_y), (slit_x - 2.5, skirt_len), (-hem_x, skirt_len), (-q_hip, hip_d), (-waist_x, 0.0)]
            min_x = min(pt[0] for pt in raw_pts)
            pts = [(x - min_x, y) for x, y in raw_pts]
            return PatternPiece(name="Front Skirt (Side Slit, Full)", category="Main", cut_qty="Cut 1 (Do NOT Fold)", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), grainline=make_grainline(pts, grain_angle), role="front_skirt", sa_cm=sa_cm, grain_angle=grain_angle)

        waist_drop = 1.0 if side == "Front" else 1.2
        pts = list(cubic_bezier((0.0, waist_drop), (waist_x * 0.45, waist_drop), (waist_x * 0.8, 0.2), (waist_x, 0.0), 12))
        waist_end = len(pts) - 1
        pts.extend(cubic_bezier((waist_x, 0.0), (q_hip, hip_d * 0.35), (q_hip, hip_d * 0.75), (q_hip, hip_d), 14)[1:])
        if silhouette == "Mermaid": pts.append((q_hip - 3.0, min(side_hem_y - 10.0, m.waist_to_knee)))
        pts.append((hem_x, side_hem_y)); side_end = len(pts) - 1
        pts.extend(cubic_bezier((hem_x, side_hem_y), (hem_x * 0.55, (side_hem_y + cf_len) * 0.52), (hem_x * 0.22, cf_len), (0.0, cf_len), 14)[1:])
        pts.append(pts[0])
        darts, drill_holes = [], []
        if dart_w > 0.6:
            dx, d_len = q_waist * 0.45, (10.0 if side == "Front" else 13.0)
            darts.append([(dx - dart_w / 2.0, 0.5), (dx, d_len), (dx + dart_w / 2.0, 0.5)]); drill_holes.append((dx, d_len + 1.0))
        return PatternPiece(name=f"{side} Skirt", category="Main", cut_qty="Cut 1 on Fold" if on_fold else "Cut 2", on_fold=on_fold, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=on_fold), darts=darts, notches=[(q_hip, hip_d, -1.0, 0.0)], drill_holes=drill_holes, grainline=make_grainline(pts, grain_angle), fold_line=((0.0, waist_drop), (0.0, cf_len)) if on_fold else None, notes=f"{silhouette} | {skirt_mod}", seam_lengths={f"{side} Skirt Waist": polyline_length(pts[: waist_end + 1]), f"{side} Skirt Side Seam": polyline_length(pts[waist_end : side_end + 1])}, seam_index_ranges={f"{side} Skirt Waist": (0, waist_end), f"{side} Skirt Side Seam": (waist_end, side_end)}, role="front_skirt" if side == "Front" else "back_skirt", sa_cm=sa_cm, grain_angle=grain_angle)

    @staticmethod
    def draft_godet_insert(skirt_len: float, sa_cm: float = 1.5) -> PatternPiece:
        g_h, g_w = max(24.0, skirt_len * 0.55), max(14.0, skirt_len * 0.26)
        hw = g_w * 0.5
        hem = cubic_bezier((hw, g_h), (hw * 0.4, g_h + 2.5), (-hw * 0.4, g_h + 2.5), (-hw, g_h), 12)
        pts = [(hw, 0.0), (g_w, g_h)] + [(x + hw, y) for x, y in hem[1:]] + [(hw, 0.0)]
        return PatternPiece(name="Skirt Godet Flare Insert", category="Support", cut_qty="Cut 4 to 6 Panels", on_fold=False, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), grainline=make_grainline(pts, 0.0), role="godet", sa_cm=sa_cm)

    @staticmethod
    def draft_sleeve(m: BodyMeasurements, armscye_circ: float, sleeve_style: str, ease_bicep: float, sa_cm: float = 1.5) -> List[PatternPiece]:
        s_len = {"Cap": 11.0, "Short": 22.0, "Elbow": m.arm_len * 0.52, "3/4": m.arm_len * 0.72, "Long": m.arm_len, "Puff": 26.0, "Bell": m.arm_len * 0.78, "Bishop (With Cuff)": m.arm_len + 3.0, "Flutter": 20.0, "Raglan": m.arm_len * 0.82, "Dolman / Batwing": m.arm_len * 0.65, "Cold-Shoulder": m.arm_len * 0.62}.get(sleeve_style, 22.0)
        cap_h, bicep_w, support = max(10.0, armscye_circ * 0.30), m.bicep + max(2.0, ease_bicep), []
        if sleeve_style == "Puff": bicep_w *= 1.38; cap_h += 3.5; wrist_w = bicep_w * 0.72
        elif sleeve_style == "Bell": wrist_w = bicep_w * 1.50
        elif sleeve_style == "Bishop (With Cuff)":
            bicep_w *= 1.15; wrist_w = bicep_w * 1.65
            support.append(SloperEngine.make_rect_support_piece("Bishop Sleeve Cuff", m.wrist + 4.5, 9.0, "Cut 2 (+ Interfacing)", sa_cm))
        elif sleeve_style == "Flutter": bicep_w *= 1.25; wrist_w = bicep_w * 1.90
        elif sleeve_style == "Dolman / Batwing": bicep_w *= 1.75; cap_h *= 0.65; wrist_w = m.wrist + 5.0
        elif sleeve_style == "Raglan": cap_h += 9.5; wrist_w = m.wrist + 4.0
        else: wrist_w = m.wrist + 3.0 if s_len > m.arm_len * 0.6 else bicep_w * 0.88

        hw, ww = bicep_w / 2.0, wrist_w / 2.0
        if sleeve_style == "Raglan":
            cap_pts = list(cubic_bezier((-hw, cap_h), (-hw * 0.55, cap_h * 0.55), (-3.5, 2.0), (-2.2, 0.0), 14)) + list(cubic_bezier((2.2, 0.0), (3.5, 2.0), (hw * 0.55, cap_h * 0.55), (hw, cap_h), 14))
        elif sleeve_style == "Cold-Shoulder":
            cap_pts = list(cubic_bezier((-hw, cap_h), (-hw * 0.75, cap_h * 0.45), (-hw * 0.42, 4.5), (-hw * 0.32, 6.5), 10)) + list(cubic_bezier((-hw * 0.32, 6.5), (0.0, 12.5), (0.0, 12.5), (hw * 0.32, 6.5), 10))[1:] + list(cubic_bezier((hw * 0.32, 6.5), (hw * 0.42, 4.5), (hw * 0.75, cap_h * 0.45), (hw, cap_h), 10))[1:]
        else:
            cap_pts = list(cubic_bezier((-hw, cap_h), (-hw * 0.65, cap_h), (-hw * 0.45, 0.0), (0.0, 0.0), 14)) + list(cubic_bezier((0.0, 0.0), (hw * 0.45, 0.0), (hw * 0.65, cap_h), (hw, cap_h), 14))[1:]
        cap_end = len(cap_pts) - 1
        pts = [(x + hw, y) for x, y in (cap_pts + [(ww, s_len), (-ww, s_len), (-hw, cap_h)])]
        cap_len = polyline_length(pts[: cap_end + 1])
        slv = PatternPiece(name=f"{sleeve_style} Sleeve", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), grainline=make_grainline(pts, 0.0), seam_lengths={"Sleeve Cap": cap_len, "Armscye Target": armscye_circ}, seam_index_ranges={"Sleeve Cap": (0, cap_end)}, role="sleeve", sa_cm=sa_cm)
        return [slv] + support

    @staticmethod
    def draft_bikini_cup(m: BodyMeasurements, cup_style: str, neg_ease_pct: float = -0.10, sa_cm: float = 0.8) -> PatternPiece:
        cup_w = max(12.0, (m.full_bust * 0.195 + m.cup_diff_cm * 0.42) * (1.0 + neg_ease_pct * 0.35))
        cup_h = max(12.0, cup_w * 0.96 + m.cup_diff_cm * 0.28)
        darts, internal_lines = [], []
        if "Bandeau" in cup_style:
            half_w, band_h = (m.full_bust * (1.0 + neg_ease_pct)) / 4.0 + 1.5, max(11.0, cup_h * 0.78)
            pts = cubic_bezier((0.0, 1.5), (half_w * 0.35, 0.0), (half_w * 0.75, 0.0), (half_w, 2.0), 12) + [(half_w, band_h - 1.5)] + cubic_bezier((half_w, band_h - 1.5), (half_w * 0.6, band_h), (half_w * 0.3, band_h), (0.0, band_h), 12)[1:] + [(0.0, 1.5)]
            return PatternPiece(name="Bandeau Front Top", category="Main", cut_qty="Cut 1 on Fold (+1 Lining)", on_fold=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=True), grainline=make_grainline(pts, 0.0), fold_line=((0.0, 1.5), (0.0, band_h)), role="bandeau", sa_cm=sa_cm)
        if "Balconette" in cup_style or "Underwire" in cup_style:
            pts = cubic_bezier((0.0, cup_h * 0.32), (cup_w * 0.35, 0.0), (cup_w * 0.75, 0.0), (cup_w, cup_h * 0.25), 12) + cubic_bezier((cup_w, cup_h * 0.25), (cup_w * 1.02, cup_h * 0.75), (cup_w * 0.72, cup_h), (cup_w * 0.5, cup_h), 12)[1:] + cubic_bezier((cup_w * 0.5, cup_h), (cup_w * 0.22, cup_h), (-0.4, cup_h * 0.75), (0.0, cup_h * 0.32), 12)[1:]
            dart_w = max(1.8, m.cup_diff_cm * 0.45)
            darts.append([(cup_w * 0.5 - dart_w * 0.5, cup_h), (cup_w * 0.5, cup_h * 0.48), (cup_w * 0.5 + dart_w * 0.5, cup_h)])
            return PatternPiece(name="Balconette / Underwire Cup", category="Main", cut_qty="Cut 2 Main + 2 Lining", on_fold=False, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), darts=darts, grainline=make_grainline(pts, 0.0), role="cup", sa_cm=sa_cm)
        apex_x = cup_w * 0.48
        pts = cubic_bezier((apex_x, 0.0), (cup_w * 0.72, cup_h * 0.38), (cup_w * 0.94, cup_h * 0.72), (cup_w, cup_h), 14) + [(0.0, cup_h)] + cubic_bezier((0.0, cup_h), (cup_w * 0.10, cup_h * 0.65), (cup_w * 0.28, cup_h * 0.32), (apex_x, 0.0), 14)[1:]
        if "Triangle" in cup_style and "Bralette" not in cup_style: internal_lines.append([(0.5, cup_h - 1.8), (cup_w - 0.5, cup_h - 1.8)])
        else:
            dart_w = max(1.4, m.cup_diff_cm * 0.35)
            darts.append([(apex_x - dart_w * 0.5, cup_h), (apex_x, cup_h * 0.52), (apex_x + dart_w * 0.5, cup_h)])
        return PatternPiece(name=f"{cup_style} Cup", category="Main", cut_qty="Cut 2 Main + 2 Lining", on_fold=False, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), darts=darts, internal_lines=internal_lines, grainline=make_grainline(pts, 0.0), role="cup", sa_cm=sa_cm)

    @staticmethod
    def draft_underwear_bottoms(m: BodyMeasurements, style_name: str, coverage: str, fastening: str, neg_ease_pct: float = -0.14, sa_cm: float = 0.7) -> List[PatternPiece]:
        is_hw, is_bs, is_th, is_ch, is_hc = "High-Waisted" in style_name or "High-Waist" in style_name, ("Boyshort" in style_name or coverage == "Boyshort"), ("Thong" in style_name or coverage == "Thong / G-String"), ("Cheeky" in style_name or coverage == "Cheeky / Brazilian"), (coverage == "High-Cut Leg (80s)")
        is_tie = "Tie-Side" in style_name or "Tie-Sides" in fastening or "O-Ring" in fastening
        q_hip, q_waist, half_gus = (m.full_hip * (1.0 + neg_ease_pct)) / 4.0, (m.waist * (1.0 + neg_ease_pct)) / 4.0, m.gusset_width / 2.0
        if is_hw: fr, br, top_x, side_len = m.crotch_length * 0.44, m.crotch_length * 0.46, q_waist, m.waist_to_hip * 0.58
        elif is_bs: fr, br, top_x, side_len = m.crotch_length * 0.34, m.crotch_length * 0.37, q_hip * 0.94, m.waist_to_hip * 0.78
        elif is_tie: fr, br, top_x, side_len = m.crotch_length * 0.29, m.crotch_length * 0.32, q_hip * 0.86, 2.0
        else: fr, br, top_x, side_len = m.crotch_length * 0.32, m.crotch_length * 0.35, q_hip * 0.92, (4.5 if not is_hc else 2.8)

        f_top = cubic_bezier((0.0, 1.5 if not is_hw else 0.8), (top_x * 0.45, 1.5 if not is_hw else 0.8), (top_x * 0.8, 0.2), (top_x, 0.0), 12)
        f_sb = (top_x + (1.2 if is_hw else 0.0), side_len)
        f_leg = cubic_bezier(f_sb, (f_sb[0] - 1.0, fr + 2.0), (half_gus + 3.0, fr + 1.0), (half_gus, fr), 14) if is_bs else cubic_bezier(f_sb, (f_sb[0] * 0.72, side_len + 2.5), (half_gus + (top_x - half_gus) * (0.28 if is_hc else 0.42), side_len + (fr - side_len) * (0.45 if is_hc else 0.62)), (half_gus, fr), 16)
        f_pts = list(f_top) + [f_sb] + list(f_leg[1:]) + [(0.0, fr), f_top[0]]
        fp = PatternPiece(name="Bottoms Front Panel", category="Main", cut_qty="Cut 1 on Fold (+ Lining)", on_fold=True, sew_outline=f_pts, cut_outline=offset_polygon(f_pts, sa_cm, on_fold=True), grainline=make_grainline(f_pts, 0.0), fold_line=((0.0, 1.2), (0.0, fr)), seam_lengths={"Front Leg Opening (half)": polyline_length(f_leg), "Front Waist (half)": polyline_length(f_top)}, role="front_bottom", sa_cm=sa_cm)

        b_top = cubic_bezier((0.0, 0.8), (top_x * 0.45, 0.8), (top_x * 0.8, 0.2), (top_x, 0.0), 12)
        b_sb = (top_x + (1.2 if is_hw else 0.0), side_len)
        if is_th: b_leg = cubic_bezier(b_sb, (top_x * 0.35, side_len + 2.0), (half_gus * 0.65, br * 0.55), (half_gus * 0.75, br), 16)
        elif is_ch: b_leg = cubic_bezier(b_sb, (b_sb[0] * 0.75, side_len + 4.0), (half_gus + 2.5, br * 0.75), (half_gus, br), 16)
        elif is_bs: b_leg = cubic_bezier(b_sb, (b_sb[0] - 0.5, br + 3.0), (half_gus + 4.0, br + 2.0), (half_gus, br), 16)
        else: b_leg = cubic_bezier(b_sb, (b_sb[0] * 0.96, side_len + (br - side_len) * 0.55), (half_gus + 6.5, br + 0.5), (half_gus, br), 16)
        b_gus = half_gus * 0.75 if is_th else half_gus
        b_pts = list(b_top) + [b_sb] + list(b_leg[1:]) + [(0.0, br), b_top[0]]
        bp = PatternPiece(name="Bottoms Back Panel", category="Main", cut_qty="Cut 1 on Fold (+ Lining)", on_fold=True, sew_outline=b_pts, cut_outline=offset_polygon(b_pts, sa_cm, on_fold=True), grainline=make_grainline(b_pts, 0.0), fold_line=((0.0, 0.8), (0.0, br)), seam_lengths={"Back Leg Opening (half)": polyline_length(b_leg), "Back Waist (half)": polyline_length(b_top)}, role="back_bottom", sa_cm=sa_cm)

        gus_len = 12.0 if not is_th else 11.0
        g_pts = [(0.0, 0.0), (half_gus, 0.0)] + cubic_bezier((half_gus, 0.0), (half_gus * 0.85, gus_len * 0.45), (half_gus * 0.85, gus_len * 0.65), (b_gus, gus_len), 12)[1:] + [(0.0, gus_len), (0.0, 0.0)]
        gp = PatternPiece(name="Crotch Gusset", category="Support", cut_qty="Cut 1 Main + 1 Lining (On Fold)", on_fold=True, sew_outline=g_pts, cut_outline=offset_polygon(g_pts, sa_cm, on_fold=True), grainline=make_grainline(g_pts, 0.0), fold_line=((0.0, 0.0), (0.0, gus_len)), role="gusset", sa_cm=sa_cm)
        return [fp, bp, gp]

    @staticmethod
    def draft_one_piece_swimsuit(m: BodyMeasurements, style_name: str, coverage: str, neg_ease_pct: float = -0.16, sa_cm: float = 0.8) -> List[PatternPiece]:
        half_torso = (m.torso_girth * 0.5) * 0.90
        q_bust, q_waist, q_hip, half_gus = (m.full_bust * (1.0 + neg_ease_pct)) / 4.0, (m.waist * (1.0 + neg_ease_pct)) / 4.0, (m.full_hip * (1.0 + neg_ease_pct)) / 4.0, m.gusset_width / 2.0
        neck_w, neck_d = m.neck_base / 6.0 + 1.5, (14.0 if "Plunge" in style_name or "Monokini" in style_name else 9.0)
        sh_x, arm_d, waist_y = min(m.shoulder_width / 2.0 - 2.0, q_bust - 1.5), m.bust_depth - 2.5, half_torso * 0.56
        leg_y = half_torso * (0.68 if "High-Leg" in style_name or coverage == "High-Cut Leg (80s)" else 0.76)
        sw_x = q_waist * (0.72 if "Monokini" in style_name else 1.0)

        f_leg = cubic_bezier((q_hip, leg_y), (q_hip * 0.62, leg_y + 4.0), (half_gus + 3.5, half_torso - 4.0), (half_gus, half_torso), 16)
        f_pts = cubic_bezier((0.0, neck_d), (neck_w * 0.5, neck_d), (neck_w, neck_d * 0.4), (neck_w, 0.0), 12) + [(sh_x, 2.5)] + cubic_bezier((sh_x, 2.5), (sh_x - 1.5, arm_d * 0.65), (q_bust * 0.85, arm_d), (q_bust, arm_d), 14)[1:] + cubic_bezier((q_bust, arm_d), (sw_x, waist_y * 0.85), (sw_x, waist_y), (q_hip, leg_y), 14)[1:] + f_leg[1:] + [(0.0, half_torso), (0.0, neck_d)]
        front = PatternPiece(name="One-Piece Front Panel", category="Main", cut_qty="Cut 1 on Fold (+ Lining)", on_fold=True, sew_outline=f_pts, cut_outline=offset_polygon(f_pts, sa_cm, on_fold=True), grainline=make_grainline(f_pts, 0.0), fold_line=((0.0, neck_d), (0.0, half_torso)), seam_lengths={"Front Leg Opening (half)": polyline_length(f_leg)}, role="front_onepiece", sa_cm=sa_cm)

        b_nd = arm_d + 7.5
        is_ch = coverage in ("Cheeky / Brazilian", "Thong / G-String")
        b_leg = cubic_bezier((q_hip, leg_y), (q_hip * (0.70 if is_ch else 0.94), leg_y + (half_torso - leg_y) * 0.55), (half_gus + (2.5 if is_ch else 6.0), half_torso + 0.5), (half_gus, half_torso), 16)
        b_pts = cubic_bezier((0.0, b_nd), (neck_w * 0.6, b_nd), (sh_x - 1.0, b_nd * 0.55), (sh_x, 2.5), 14) + cubic_bezier((sh_x, 2.5), (sh_x, arm_d * 0.65), (q_bust * 0.9, arm_d), (q_bust, arm_d), 14)[1:] + cubic_bezier((q_bust, arm_d), (sw_x, waist_y), (q_hip, leg_y), (q_hip, leg_y), 10)[1:] + b_leg[1:] + [(0.0, half_torso), (0.0, b_nd)]
        back = PatternPiece(name="One-Piece Back Panel", category="Main", cut_qty="Cut 1 on Fold (+ Lining)", on_fold=True, sew_outline=b_pts, cut_outline=offset_polygon(b_pts, sa_cm, on_fold=True), grainline=make_grainline(b_pts, 0.0), fold_line=((0.0, b_nd), (0.0, half_torso)), seam_lengths={"Back Leg Opening (half)": polyline_length(b_leg), "Elastic Cut: Each Leg Opening (86%)": (polyline_length(f_leg) + polyline_length(b_leg)) * 0.86}, role="back_onepiece", sa_cm=sa_cm)
        return [front, back, SloperEngine.make_rect_support_piece("Crotch Gusset Liner", half_gus, 12.0, "Cut 1 on Fold", sa_cm, on_fold=True)]

    @staticmethod
    def generate_fastening_and_strap_pieces(m: BodyMeasurements, strap_style: str, fastening: str, has_top: bool, has_bottom: bool, sa_cm: float = 0.7) -> List[PatternPiece]:
        support, ub_len = [], m.underbust * 0.88
        if has_top:
            if "Spaghetti" in strap_style: support.append(SloperEngine.make_rect_support_piece("Halter String Ties", 52.0, 3.0, "Cut 2 (Tube-Turn)", 0.0))
            elif "Adjustable" in strap_style: support.append(SloperEngine.make_rect_support_piece("Adjustable Straps", 44.0, 2.8, "Cut 2 (+Rings/Sliders)", 0.0))
            elif "Cross-Back" in strap_style: support.append(SloperEngine.make_rect_support_piece("Cross-Back Straps", 54.0, 3.2, "Cut 2", 0.0))
            elif "Fixed Wide" in strap_style: support.append(SloperEngine.make_rect_support_piece("Fixed Wide Straps", 36.0, 5.0, "Cut 2 (+ Elastic)", sa_cm))
            elif "One-Shoulder" in strap_style: support.append(SloperEngine.make_rect_support_piece("One-Shoulder Strap", 38.0, 6.0, "Cut 1 (+ Elastic)", sa_cm))
            elif "Multi-Way" in strap_style: support.append(SloperEngine.make_rect_support_piece("Multi-Way Wrap Ties", 115.0, 3.5, "Cut 2 Long Ties", 0.0))
            if "String Tie-Back" in fastening: support.append(SloperEngine.make_rect_support_piece("Underbust Back Tie", ub_len + 55.0, 3.2, "Cut 1 Continuous Tie", 0.0))
            elif "G-Hook" in fastening: support.append(SloperEngine.make_rect_support_piece("Underbust Band (G-Hook)", ub_len + 3.0, 6.0, "Cut 2 (+ G-Hook)", sa_cm))
            elif "Hook-and-Eye" in fastening: support.append(SloperEngine.make_rect_support_piece("Underbust Band (Hook-Eye)", ub_len - 3.0, 6.5, "Cut 1 (+ Tape)", sa_cm))
            elif "Front Tie" in fastening: support.append(SloperEngine.make_rect_support_piece("Center-Front Tie Cords", 45.0, 3.0, "Cut 2 Ties", 0.0))
            elif "Pullover" in fastening: support.append(SloperEngine.make_rect_support_piece("Pull-On Underbust Band", ub_len, 6.5, "Cut 1 on Fold", sa_cm, on_fold=True))
        if has_bottom:
            if "Tie-Sides" in fastening: support.append(SloperEngine.make_rect_support_piece("Bottoms Side Ties", 42.0, 2.8, "Cut 4 Tie Cords", 0.0))
            elif "O-Ring" in fastening: support.append(SloperEngine.make_rect_support_piece("O-Ring Side Tabs", 8.0, 4.0, "Cut 4 Tabs (+2 O-Rings)", sa_cm))
        return support

    @staticmethod
    def make_rect_support_piece(name: str, width_cm: float, height_cm: float, cut_qty: str, sa_cm: float, on_fold: bool = False, grain_angle: float = 0.0, notes: str = "") -> PatternPiece:
        pts = [(0.0, 0.0), (width_cm, 0.0), (width_cm, height_cm), (0.0, height_cm), (0.0, 0.0)]
        return PatternPiece(name=name, category="Support", cut_qty=cut_qty, on_fold=on_fold, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=on_fold), grainline=make_grainline(pts, grain_angle), fold_line=((0.0, 0.0), (0.0, height_cm)) if on_fold else None, notes=notes, sa_cm=sa_cm, grain_angle=grain_angle)

    @staticmethod
    def make_neck_facing(bodice: PatternPiece, width_cm: float = 4.5, sa_cm: float = 1.0) -> PatternPiece:
        neck_pts = []
        for pt in bodice.sew_outline:
            neck_pts.append(pt)
            if abs(pt[1]) < 1e-3 and len(neck_pts) >= 2: break
        if len(neck_pts) < 2: neck_pts = bodice.sew_outline[:4]
        pts = list(neck_pts) + [(x, y + width_cm) for x, y in reversed(neck_pts)] + [neck_pts[0]]
        return PatternPiece(name=f"{bodice.name} Neck Facing", category="Support", cut_qty=f"{bodice.cut_qty} (+ Interfacing)", on_fold=bodice.on_fold, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=bodice.on_fold), grainline=make_grainline(pts, 0.0), fold_line=((0.0, neck_pts[0][1]), (0.0, neck_pts[0][1] + width_cm)) if bodice.on_fold else None, sa_cm=sa_cm)
    # ==============================================================================
# 4B. PHASE 4 ACCESSORIES ENGINE (6 CATEGORIES)
# ==============================================================================
class AccessoriesEngine:
    @staticmethod
    def draft_hand_armwear(m: BodyMeasurements, a: AccessoryMeasurements, style: str, neg_ease: float = -0.10, sa_cm: float = 0.6) -> List[PatternPiece]:
        scale_e = 1.0 + neg_ease
        if "Detachable" in style:
            slvs = SloperEngine.draft_sleeve(m, m.bicep * 1.35, "Bishop (With Cuff)" if "Bishop" in style else "Puff", 4.0, sa_cm=1.0)
            slvs.append(SloperEngine.make_rect_support_piece("Upper-Arm Silicone Gripper Band", m.bicep * 0.90, 3.0, "Cut 2 (+ Silicone Elastic)", 0.0))
            return slvs
        if "Arm Warmers" in style:
            top_w, wrist_w, arm_h = m.bicep * scale_e, m.wrist * scale_e, a.glove_len_from_wrist
            hw, ww = top_w * 0.5, wrist_w * 0.5
            pts = [(x + hw, y) for x, y in [(-ww, 0.0), (ww, 0.0), (hw, arm_h), (-hw, arm_h), (-ww, 0.0)]]
            return [PatternPiece(name="Arm Warmer Sleeve", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm), internal_lines=[[(hw - ww * 0.3, 4.0), (hw - ww * 0.3, 7.5)]], grainline=make_grainline(pts, 0.0), role="accessory_main", sa_cm=sa_cm), SloperEngine.make_rect_support_piece("Top Gripper Cuff", top_w * 0.92, 5.0, "Cut 2", sa_cm)]

        is_fingerless, is_mousquetaire = ("Fingerless" in style or "Gauntlet" in style), ("Mousquetaire" in style)
        palm_w, wrist_w, forearm_w = a.palm_girth * scale_e, m.wrist * scale_e, a.forearm_girth * scale_e
        top_girth = (m.bicep if a.glove_len_from_wrist > 30 else a.forearm_girth) * scale_e
        glove_len = 48.0 if "20-Button" in style else (a.glove_len_from_wrist if "Opera" in style else 28.0)
        mid_f, palm_h = a.middle_finger_len, a.middle_finger_len * 1.15
        f_lens = [1.8, 1.8, 1.8, 1.6] if is_fingerless else [mid_f * 0.90, mid_f, mid_f * 0.93, mid_f * 0.74]
        half_w, fw, y_base = palm_w * 0.5, (palm_w * 0.5) / 4.0, mid_f + 1.0
        pts: List[Point2D] = [(0.0, y_base)]
        for i, fl in enumerate(f_lens + list(reversed(f_lens))):
            x0, x1, xc, tip_y = i * fw, (i + 1) * fw, (i + 0.5) * fw, y_base - fl
            pts.extend(cubic_bezier((x0 + 0.15, y_base), (x0 + 0.1, tip_y + 1.2), (x0 + 0.25, tip_y), (xc, tip_y), 6))
            pts.extend(cubic_bezier((xc, tip_y), (x1 - 0.25, tip_y), (x1 - 0.1, tip_y + 1.2), (x1 - 0.15, y_base), 6)[1:])
        wrist_y, forearm_y, top_y = y_base + palm_h, y_base + palm_h + glove_len * 0.48, y_base + palm_h + glove_len
        dx_w, dx_f, dx_t = (palm_w - wrist_w) * 0.5, (palm_w - forearm_w) * 0.5, (palm_w - top_girth) * 0.5
        pts.extend(cubic_bezier((palm_w, y_base), (palm_w - dx_w * 0.5, wrist_y * 0.75), (palm_w - dx_w, wrist_y), (palm_w - dx_w, wrist_y), 8)[1:])
        pts.extend(cubic_bezier((palm_w - dx_w, wrist_y), (palm_w - dx_f, forearm_y), (palm_w - dx_t, top_y * 0.85), (palm_w - dx_t, top_y), 10)[1:])
        pts.append((dx_t, top_y))
        pts.extend(cubic_bezier((dx_t, top_y), (dx_t, top_y * 0.85), (dx_f, forearm_y), (dx_w, wrist_y), 10)[1:])
        pts.extend(cubic_bezier((dx_w, wrist_y), (dx_w * 0.5, wrist_y * 0.75), (0.0, y_base), (0.0, y_base), 8)[1:])
        min_x = min(pt[0] for pt in pts)
        pts = [(x - min_x, y) for x, y in pts]

        th_cx, th_cy = fw * 1.4 - min_x, y_base + palm_h * 0.52
        thumb_hole = [(th_cx + 1.6 * math.cos(a_), th_cy + 2.6 * math.sin(a_)) for a_ in np.linspace(0, 2 * math.pi, 20)]
        internal_lines = [thumb_hole + [thumb_hole[0]]] + ([[(half_w * 0.5 - min_x, wrist_y - 2.0), (half_w * 0.5 - min_x, wrist_y + 5.5)]] if is_mousquetaire else [])
        trank = PatternPiece(name=f"{style} Main Trank", category="Main", cut_qty="Cut 2 (Left & Right Mirrored)", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm), internal_lines=internal_lines, grainline=make_grainline(pts, 0.0), seam_lengths={"Upper Arm Hem": top_girth, "Wrist Girth": wrist_w}, role="accessory_main", sa_cm=sa_cm)
        pieces = [trank]
        if not is_fingerless:
            th_h, th_w = mid_f * 1.05, fw * 2.1
            th_pts = cubic_bezier((0.0, th_h * 0.65), (0.0, 0.8), (th_w * 0.25, 0.0), (th_w * 0.5, 0.0), 10) + cubic_bezier((th_w * 0.5, 0.0), (th_w * 0.75, 0.0), (th_w, 0.8), (th_w, th_h * 0.65), 10)[1:] + cubic_bezier((th_w, th_h * 0.65), (th_w * 1.15, th_h * 1.15), (th_w * 0.45, th_h * 1.35), (0.0, th_h * 0.95), 10)[1:] + [(0.0, th_h * 0.65)]
            pieces.append(PatternPiece(name="Bolton Thumb Piece", category="Support", cut_qty="Cut 2 (Mirrored)", on_fold=False, sew_outline=th_pts, cut_outline=offset_polygon(th_pts, sa_cm), grainline=make_grainline(th_pts, 0.0), role="accessory_support", sa_cm=sa_cm))
            pieces.append(SloperEngine.make_rect_support_piece("Finger Fourchettes", 1.6, mid_f * 1.05, "Cut 12 (6/Glove)", 0.4))
        pieces.append(SloperEngine.make_rect_support_piece("Silicone Gripper Band", top_girth * 0.92, 2.2, "Cut 2 (+ Silicone Elastic)", 0.0))
        return pieces

    @staticmethod
    def draft_legwear(m: BodyMeasurements, a: AccessoryMeasurements, style: str, neg_ease: float = -0.14, sa_cm: float = 0.7) -> List[PatternPiece]:
        sc = 1.0 + neg_ease
        if "Garter Belt" in style:
            q_w, q_h = (m.waist * (1.0 + neg_ease * 0.5)) / 4.0, (m.high_hip * (1.0 + neg_ease * 0.5)) / 4.0
            f_pts = [(0.0, 0.0), (q_w, 0.0), (q_h, 13.0)] + cubic_bezier((q_h, 13.0), (q_h * 0.5, 16.0), (q_w * 0.3, 18.0), (0.0, 18.0), 12)[1:] + [(0.0, 0.0)]
            b_pts = [(0.0, 0.0), (q_w, 0.0), (q_h, 13.0), (0.0, 9.5), (0.0, 0.0)]
            return [PatternPiece(name="Garter Belt Front", category="Main", cut_qty="Cut 1 on Fold", on_fold=True, sew_outline=f_pts, cut_outline=offset_polygon(f_pts, sa_cm, on_fold=True), grainline=make_grainline(f_pts, 0.0), fold_line=((0.0, 0.0), (0.0, 18.0)), role="accessory_front", sa_cm=sa_cm), PatternPiece(name="Garter Belt Back", category="Main", cut_qty="Cut 2 (Hook & Eye)", on_fold=False, sew_outline=b_pts, cut_outline=offset_polygon(b_pts, sa_cm), grainline=make_grainline(b_pts, 0.0), role="accessory_back", sa_cm=sa_cm), SloperEngine.make_rect_support_piece("Garter Suspender Straps", 26.0, 1.8, "Cut 6 (+ Clips/Sliders)", 0.0)]
        if "Barefoot Sandals" in style:
            pts = [(5.0, 0.0), (10.0, 13.0), (0.0, 13.0), (5.0, 0.0)]
            return [PatternPiece(name="Barefoot Sandal Motif", category="Main", cut_qty="Make 2", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=pts, grainline=make_grainline(pts, 0.0), role="accessory_main", sa_cm=0.0), SloperEngine.make_rect_support_piece("Ankle Wrap Ties", a.ankle_girth + 38.0, 1.5, "Make 2 Pairs", 0.0)]
        is_spat, is_warmer = "Spats" in style, "Leg Warmers" in style
        leg_h = 22.0 if is_spat else (44.0 if is_warmer else a.inseam_len * 0.90)
        top_w = (a.calf_girth if is_spat else (a.knee_girth * 1.05 if is_warmer else a.thigh_girth)) * sc * 0.5
        mid_w, bot_w = (a.ankle_girth * 1.1 if is_spat else a.calf_girth) * sc * 0.5, a.ankle_girth * sc * 0.5
        pts = [(x + top_w, y) for x, y in ([(-top_w, 0.0), (top_w, 0.0)] + cubic_bezier((top_w, 0.0), (top_w * 0.9, leg_h * 0.42), (mid_w, leg_h * 0.65), (bot_w, leg_h), 16)[1:] + [(-bot_w, leg_h)] + cubic_bezier((-bot_w, leg_h), (-mid_w, leg_h * 0.65), (-top_w * 0.9, leg_h * 0.42), (-top_w, 0.0), 16)[1:])]
        pieces = [PatternPiece(name=f"{style} Leg Panel", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm), grainline=make_grainline(pts, 0.0), role="accessory_main", sa_cm=sa_cm)]
        if "Thigh-High" in style:
            pieces.extend([SloperEngine.make_rect_support_piece("Silicone Lace Top Band", top_w * 1.88, 6.5, "Cut 2", 0.0), SloperEngine.make_rect_support_piece("Foot Sole Gusset", 9.0, 23.0, "Cut 2", sa_cm)])
        elif "Stirrup" in style or is_spat:
            pieces.append(SloperEngine.make_rect_support_piece("Under-Foot Elastic Stirrup", 16.0, 3.2, "Cut 2", 0.0))
        return pieces

    @staticmethod
    def draft_outerwear_cape(m: BodyMeasurements, a: AccessoryMeasurements, style: str, sa_cm: float = 1.5) -> List[PatternPiece]:
        if "Bolero" in style:
            fb = SloperEngine.draft_bodice_front(m, 8.0, 8.0, "Scoop", False, 0.0, sa_cm, on_fold=False, length_offset=-14.0)
            bb = SloperEngine.draft_bodice_back(m, 8.0, 8.0, "Scoop", False, 0.0, sa_cm, on_fold=True, length_offset=-14.0)
            fb.name, bb.name = "Bolero Front", "Bolero Back"
            return [fb, bb] + SloperEngine.draft_sleeve(m, fb.seam_lengths.get("Front Armhole", 21.0) + bb.seam_lengths.get("Back Armhole", 21.0), "3/4", 5.0, sa_cm)
        if "Kimono" in style:
            k_len, wb = a.cape_len * 0.88, (m.full_hip + 22.0) / 4.0
            rect = [(0.0, 0.0), (wb, 0.0), (wb, k_len), (0.0, k_len), (0.0, 0.0)]
            fb = PatternPiece(name="Kimono Front", category="Main", cut_qty="Cut 2", on_fold=False, sew_outline=rect, cut_outline=offset_polygon(rect, sa_cm), grainline=make_grainline(rect, 0.0), role="front_bodice", sa_cm=sa_cm)
            bb = PatternPiece(name="Kimono Back", category="Main", cut_qty="Cut 1 on Fold", on_fold=True, sew_outline=rect, cut_outline=offset_polygon(rect, sa_cm, on_fold=True), grainline=make_grainline(rect, 0.0), fold_line=((0.0, 0.0), (0.0, k_len)), role="back_bodice", sa_cm=sa_cm)
            slv = SloperEngine.make_rect_support_piece("Kimono Wide Sleeve", 46.0, 42.0, "Cut 2", sa_cm); slv.category, slv.role = "Main", "sleeve"
            return [fb, bb, slv, SloperEngine.make_rect_support_piece("Kimono Neck Band", k_len * 2.0 + 35.0, 12.0, "Cut 1", sa_cm)]
        if "Detachable Overskirt" in style:
            fs = SloperEngine.draft_skirt_panel(m, "Back", 6.0, 14.0, a.cape_len, "Full-Circle", 0.0, sa_cm, on_fold=True, skirt_mod="High-Low Hem")
            fs.name = "Detachable Train / Overskirt"
            return [fs, SloperEngine.make_rect_support_piece("Detachable Waist Belt", m.waist + 10.0, 7.0, "Cut 1", sa_cm)]
        is_capelet, is_full = "Capelet" in style, "Full-Circle" in style
        c_len = 38.0 if is_capelet else a.cape_len
        r_neck = (m.neck_base + 4.0) / (2.0 * math.pi if is_full else math.pi)
        r_hem, arc_angle = r_neck + c_len, math.pi * (0.5 if is_full else 0.42)
        neck_arc = [(r_neck * math.sin(t), r_neck * math.cos(t) - r_neck) for t in np.linspace(0.0, arc_angle, 16)]
        hem_arc = [(r_hem * math.sin(t), r_hem * math.cos(t) - r_neck) for t in np.linspace(arc_angle, 0.0, 24)]
        cape_pts = neck_arc + hem_arc + [neck_arc[0]]
        pieces = [PatternPiece(name=f"{style} Main Panel", category="Main", cut_qty="Cut 2 on Fold" if is_full else "Cut 1 Back + 2 Front", on_fold=True, sew_outline=cape_pts, cut_outline=offset_polygon(cape_pts, sa_cm, on_fold=True), grainline=make_grainline(cape_pts, 0.0), fold_line=((0.0, 0.0), (0.0, c_len)), role="accessory_main", sa_cm=sa_cm)]
        if "Hooded" in style:
            h_d, h_h = a.crown_depth + 9.0, a.head_circ * 0.58 + 5.0
            h_pts = [(0.0, 0.0)] + cubic_bezier((0.0, 0.0), (h_d * 0.75, -1.5), (h_d, h_h * 0.25), (h_d, h_h * 0.65), 14)[1:] + cubic_bezier((h_d, h_h * 0.65), (h_d * 0.85, h_h), (h_d * 0.35, h_h), (0.0, h_h * 0.92), 12)[1:] + [(0.0, 0.0)]
            pieces.extend([PatternPiece(name="3-Piece Hood Side", category="Support", cut_qty="Cut 2 + 2 Lining", on_fold=False, sew_outline=h_pts, cut_outline=offset_polygon(h_pts, sa_cm), grainline=make_grainline(h_pts, 0.0), role="accessory_support", sa_cm=sa_cm), SloperEngine.make_rect_support_piece("Hood Center Gusset", 10.0, h_h * 1.15, "Cut 1 + 1 Lining", sa_cm)])
        return pieces

    @staticmethod
    def draft_corset_and_harness(m: BodyMeasurements, a: AccessoryMeasurements, style: str, sa_cm: float = 1.2) -> List[PatternPiece]:
        if "Obi Belt" in style:
            wl = m.waist + 6.0
            pts = [(0.0, 0.0)] + cubic_bezier((0.0, 0.0), (wl * 0.25, 0.0), (wl * 0.42, 2.0), (wl * 0.5, 4.0), 12)[1:] + [(wl * 0.5, 11.0)] + cubic_bezier((wl * 0.5, 11.0), (wl * 0.42, 13.0), (wl * 0.25, 15.0), (0.0, 15.0), 12)[1:] + [(0.0, 0.0)]
            return [PatternPiece(name="Obi Belt Sash", category="Main", cut_qty="Cut 2 on Fold", on_fold=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=True), grainline=make_grainline(pts, 0.0), fold_line=((0.0, 0.0), (0.0, 15.0)), role="accessory_main", sa_cm=sa_cm), SloperEngine.make_rect_support_piece("Obi Wrap Ties", 105.0, 7.5, "Cut 4", sa_cm)]
        if "Harness" in style:
            sw = 2.4
            pieces = [SloperEngine.make_rect_support_piece("Harness Waist Belt", m.waist + 12.0, sw, "Cut 1 (+ Buckle)", 0.0), SloperEngine.make_rect_support_piece("Harness Underbust Strap", m.underbust + 10.0, sw, "Cut 1", 0.0), SloperEngine.make_rect_support_piece("Harness Chest Straps", m.front_waist_len * 1.85, sw, "Cut 2 (+ O-Rings)", 0.0)]
            if "Thigh" in style or "Full-Body" in style:
                pieces.extend([SloperEngine.make_rect_support_piece("Harness Thigh Garters", a.thigh_girth + 8.0, sw, "Cut 2 (+ Buckles)", 0.0), SloperEngine.make_rect_support_piece("Thigh Connectors", 28.0, sw, "Cut 4 (+ O-Rings)", 0.0)])
            pieces[0].category, pieces[0].role = "Main", "accessory_main"
            return pieces

        is_ob, is_cin = "Overbust" in style, "Cincher" in style
        n_half = max(3, min(6, a.corset_panels // 2))
        target_w = max(48.0, m.waist - a.waist_reduction)
        half_top, half_w, half_bot = ((m.full_bust - 2.0 if is_ob else m.underbust - 1.5) - 5.0) * 0.5, (target_w - 5.0) * 0.5, ((m.high_hip - 1.0 if is_cin else m.full_hip - 2.0) - 5.0) * 0.5
        above_w, below_w = (m.front_waist_len * 0.52 if is_ob else (11.0 if is_cin else 15.0)), (10.0 if is_cin else 15.5)
        tot_h, pieces = above_w + below_w, []
        for i in range(n_half):
            wt_w, tp_w, bt_w = half_w / n_half, (half_top / n_half) * (1.18 if is_ob and i == 1 else 1.0), (half_bot / n_half) * (1.15 if i == n_half - 2 else 1.0)
            ytl, ytr = (1.5 if i == 0 and is_ob else (0.0 if i == 1 else 2.2)), (0.0 if i == 0 and is_ob else 2.2)
            ybl, ybr = tot_h + (2.5 if i == 0 else 0.0), tot_h + (1.0 if i == 0 else 0.0)
            hwt, hww, hwb = tp_w * 0.5, wt_w * 0.5, bt_w * 0.5
            raw_pts = [(-hwt, ytl), (hwt, ytr)] + cubic_bezier((hwt, ytr), (hww, above_w * 0.65), (hww, above_w + below_w * 0.35), (hwb, ybr), 14)[1:] + [(-hwb, ybl)] + cubic_bezier((-hwb, ybl), (-hww, above_w + below_w * 0.35), (-hww, above_w * 0.65), (-hwt, ytl), 14)[1:]
            mx = min(pt[0] for pt in raw_pts)
            pts = [(x - mx, y) for x, y in raw_pts]
            drills = [(max(pt[0] for pt in pts) - 1.2, ytr + 1.5 + (ybr - ytr - 3.0) * (k / 11.0)) for k in range(12)] if i == n_half - 1 else []
            pieces.append(PatternPiece(name=f"Corset Panel {i+1}", category="Main", cut_qty="Cut 2 Shell + 2 Coutil", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm), internal_lines=[[(0.0, above_w), (max(pt[0] for pt in pts), above_w)], [(-mx, ytl + 1.5), (-mx, ybl - 1.5)]], drill_holes=drills, grainline=make_grainline(pts, 0.0), role=f"corset_p{i+1}", sa_cm=sa_cm))
        pieces.extend([SloperEngine.make_rect_support_piece("CB Modesty Panel", 12.0, tot_h - 1.0, "Cut 2", sa_cm), SloperEngine.make_rect_support_piece("Internal Waist Stay", target_w, 2.5, "Cut 1 Grosgrain", 0.0)])
        return pieces

    @staticmethod
    def draft_headwear_neckwear(m: BodyMeasurements, a: AccessoryMeasurements, style: str, sa_cm: float = 1.0) -> List[PatternPiece]:
        if "Collar" in style or "Choker" in style:
            hn = m.neck_base * 0.5 + 1.0
            if "Choker" in style:
                r = [(0.0, 0.0), (hn, 0.0), (hn, 3.8), (0.0, 3.8), (0.0, 0.0)]
                return [PatternPiece(name="Contoured Choker", category="Main", cut_qty="Cut 2 (+ Clasp)", on_fold=True, sew_outline=r, cut_outline=offset_polygon(r, sa_cm, on_fold=True), grainline=make_grainline(r, 0.0), fold_line=((0.0, 0.0), (0.0, 3.8)), role="accessory_main", sa_cm=sa_cm)]
            cw = 10.5 if "Medici" in style else 7.5
            ri = hn / (math.pi * 0.65); ro = ri + cw
            pts = [(ri * math.sin(t), ri * (1.0 - math.cos(t))) for t in np.linspace(0.0, math.pi * 0.65, 16)] + [(ro * math.sin(t), ro * (1.0 - math.cos(t)) + cw * 0.35) for t in np.linspace(math.pi * 0.65, 0.0, 18)] + [(0.0, 0.0)]
            return [PatternPiece(name=style, category="Main", cut_qty="Cut 2 on Fold (+ Interfacing)", on_fold=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=True), grainline=make_grainline(pts, 0.0), fold_line=((0.0, 0.0), (0.0, cw * 1.35)), role="accessory_main", sa_cm=sa_cm)]
        if "Veil" in style:
            vl = 260.0 if "Cathedral" in style else (45.0 if "Birdcage" in style else (75.0 if "Blusher" in style else a.veil_len))
            hw = 30.0 if "Birdcage" in style else 74.0
            pts = [(0.0, 0.0), (hw, 0.0)] + cubic_bezier((hw, 0.0), (hw, vl * 0.72), (hw * 0.65, vl), (0.0, vl), 20)[1:] + [(0.0, 0.0)]
            return [PatternPiece(name=style, category="Main", cut_qty="Cut 1 on Fold (Tulle)", on_fold=True, sew_outline=pts, cut_outline=pts, grainline=make_grainline(pts, 0.0), fold_line=((0.0, 0.0), (0.0, vl)), role="accessory_main", sa_cm=0.0)]
        rc = (a.head_circ + 1.5) / (2.0 * math.pi)
        c_pts = [(rc + rc * math.cos(t), rc + rc * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 32)] + [(2 * rc, rc)]
        crown = PatternPiece(name=f"{style} Crown", category="Main", cut_qty="Cut 1 + 1 Lining", on_fold=False, is_full_width=True, sew_outline=c_pts, cut_outline=offset_polygon(c_pts, sa_cm), grainline=make_grainline(c_pts, 0.0), role="accessory_main", sa_cm=sa_cm)
        band = SloperEngine.make_rect_support_piece("Hat Side Band", a.head_circ + 1.5, 9.5, "Cut 1 + 1 Lining", sa_cm)
        if "Beret" in style: return [crown, band, SloperEngine.make_rect_support_piece("Beret Headband", a.head_circ, 4.5, "Cut 1 Bias", sa_cm, grain_angle=45.0)]
        ri, ro = rc * 1.05, rc * 1.05 + a.brim_width
        b_pts = [(ri * math.sin(t), ro - ri * math.cos(t)) for t in np.linspace(0.0, math.pi, 20)] + [(ro * math.sin(t), ro - ro * math.cos(t)) for t in np.linspace(math.pi, 0.0, 24)] + [(0.0, ro - ri)]
        return [crown, band, PatternPiece(name="Sun Hat Brim", category="Main", cut_qty="Cut 2 on Fold (+ Wire)", on_fold=True, sew_outline=b_pts, cut_outline=offset_polygon(b_pts, sa_cm, on_fold=True), grainline=make_grainline(b_pts, 0.0), role="accessory_support", sa_cm=sa_cm)]

    @staticmethod
    def draft_pants_jumpsuit(m: BodyMeasurements, a: AccessoryMeasurements, style: str, ease_hip: float = 4.0, sa_cm: float = 1.5) -> List[PatternPiece]:
        is_short, is_pal, is_fl, is_tight = ("Shorts" in style or "Romper" in style), ("Palazzo" in style), ("Flare" in style), ("Catsuit" in style or "Leotard" in style)
        if is_tight: ease_hip = -m.full_hip * 0.14
        if "Leotard" in style: return SloperEngine.draft_one_piece_swimsuit(m, "Classic One-Piece Maillot", "Full Coverage", -0.14, 0.8)
        q_w, q_h, cd = (m.waist + ease_hip * 0.5) / 4.0, (m.full_hip + ease_hip) / 4.0, a.crotch_depth
        out_len, knee_y = (cd + 11.0 if is_short else cd + a.inseam_len), cd + a.inseam_len * 0.45
        fce, bce = max(3.5, (m.full_hip / 20.0) * (0.85 if is_tight else 1.0)), max(6.5, (m.full_hip / 10.0 + 1.5) * (0.85 if is_tight else 1.0))
        if is_pal: khw, hhw = q_h * 0.72, q_h * 0.88
        elif is_fl: khw, hhw = a.knee_girth * 0.27, q_h * 0.80
        elif is_tight: khw, hhw = a.knee_girth * 0.22, a.ankle_girth * 0.22
        elif is_short: khw, hhw = (q_h + fce) * 0.52, (q_h + fce) * 0.54
        else: khw, hhw = a.knee_girth * 0.29, a.ankle_girth * 0.34

        fhs = (q_h + fce) * 0.5; fix, fox = -fhs, fhs; fwi, fwo = fix + fce, fix + fce + q_w + (0.0 if is_tight else 2.2)
        fj = cubic_bezier((fwi, 1.0), (fwi, cd * 0.72), (fwi - fce * 0.35, cd), (fix, cd), 14)
        fin = [(fix, cd), (-hhw, out_len)] if is_short else cubic_bezier((fix, cd), (-khw, knee_y), (-khw, knee_y), (-hhw, out_len), 12)
        fout = [(hhw, out_len), (fox, cd), (fwo, 0.0)] if is_short else list(cubic_bezier((hhw, out_len), (khw, knee_y), (fox, cd), (fox, cd), 12)) + list(cubic_bezier((fox, cd), (fox, cd * 0.45), (fwo, 0.0), (fwo, 0.0), 10))[1:]
        f_raw = list(fj) + list(fin[1:]) + [(hhw, out_len)] + list(fout[1:]) + [(fwi, 1.0)]
        fmx = min(pt[0] for pt in f_raw); f_pts = [(x - fmx, y) for x, y in f_raw]
        fp = PatternPiece(name=f"{style} Front Leg", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, is_full_width=True, sew_outline=f_pts, cut_outline=offset_polygon(f_pts, sa_cm), grainline=make_grainline(f_pts, 0.0), seam_lengths={"Front Inseam": polyline_length(fin)}, seam_index_ranges={"Front Inseam": (len(fj) - 1, len(fj) + len(fin) - 2)}, role="front_pant", sa_cm=sa_cm)

        bhs = (q_h + bce) * 0.5 + 0.8; bix, box = -bhs, bhs; bwi, bwo, bry = bix + bce + 2.0, bix + bce + 2.0 + q_w + (0.0 if is_tight else 3.0), -3.2
        bj = cubic_bezier((bwi, bry), (bwi - 1.2, cd * 0.65), (bwi - bce * 0.55, cd + 1.0), (bix, cd + 0.8), 14)
        bin_ = [(bix, cd + 0.8), (-hhw - 1.0, out_len)] if is_short else cubic_bezier((bix, cd + 0.8), (-khw - 1.0, knee_y), (-khw - 1.0, knee_y), (-hhw - 1.0, out_len), 12)
        bout = [(hhw + 1.0, out_len), (box, cd), (bwo, 0.0)] if is_short else list(cubic_bezier((hhw + 1.0, out_len), (khw + 1.0, knee_y), (box, cd), (box, cd), 12)) + list(cubic_bezier((box, cd), (box, cd * 0.45), (bwo, 0.0), (bwo, 0.0), 10))[1:]
        b_raw = list(bj) + list(bin_[1:]) + [(hhw + 1.0, out_len)] + list(bout[1:]) + [(bwi, bry)]
        bmx = min(pt[0] for pt in b_raw); b_pts = [(x - bmx, y - bry) for x, y in b_raw]
        bp = PatternPiece(name=f"{style} Back Leg", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, is_full_width=True, sew_outline=b_pts, cut_outline=offset_polygon(b_pts, sa_cm), grainline=make_grainline(b_pts, 0.0), seam_lengths={"Back Inseam": polyline_length(bin_)}, seam_index_ranges={"Back Inseam": (len(bj) - 1, len(bj) + len(bin_) - 2)}, role="back_pant", sa_cm=sa_cm)

        pieces = [fp, bp]
        if any(k in style for k in ("Jumpsuit", "Romper", "Catsuit")):
            eb, ew = (-m.full_bust * 0.14 if is_tight else 4.0), (-m.waist * 0.14 if is_tight else 3.0)
            fb = SloperEngine.draft_bodice_front(m, eb, ew, "V-Neck" if not is_tight else "Crew", not is_tight, 0.0, sa_cm, on_fold=True)
            bb = SloperEngine.draft_bodice_back(m, eb, ew, "V-Neck" if not is_tight else "Crew", not is_tight, 0.0, sa_cm, on_fold=False)
            pieces = [fb, bb] + pieces
            if is_tight: pieces.extend(SloperEngine.draft_sleeve(m, fb.seam_lengths.get("Front Armhole", 20.0) + bb.seam_lengths.get("Back Armhole", 20.0), "Long", -2.0, sa_cm))
        else:
            pieces.extend([SloperEngine.make_rect_support_piece("Trouser Waistband", m.waist + 8.0, 8.5, "Cut 1", sa_cm), SloperEngine.make_rect_support_piece("Front Fly Facing", 6.5, 19.0, "Cut 2", sa_cm)])
        return pieces


# ==============================================================================
# 4C. PHASE 5 POLE, DANCE, AERIAL & ACTIVEWEAR ENGINE
# ==============================================================================
class PerformanceEngine:
    @staticmethod
    def draft_diamond_gusset(name: str, length_cm: float, width_cm: float, cut_qty: str, sa_cm: float = 0.6, notes: str = "") -> PatternPiece:
        hl, hw = length_cm * 0.5, width_cm * 0.5
        pts = (
            cubic_bezier((hw, 0.0), (width_cm * 0.78, hl * 0.45), (width_cm, hl * 0.8), (width_cm, hl), 10)
            + cubic_bezier((width_cm, hl), (width_cm, hl * 1.2), (width_cm * 0.78, hl * 1.55), (hw, length_cm), 10)[1:]
            + cubic_bezier((hw, length_cm), (width_cm * 0.22, hl * 1.55), (0.0, hl * 1.2), (0.0, hl), 10)[1:]
            + cubic_bezier((0.0, hl), (0.0, hl * 0.8), (width_cm * 0.22, hl * 0.45), (hw, 0.0), 10)[1:]
        )
        return PatternPiece(
            name=name, category="Support", cut_qty=cut_qty, on_fold=False, is_full_width=True,
            sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm), grainline=make_grainline(pts, 0.0),
            notes=notes, seam_lengths={"Gusset Side Edge": math.hypot(hw, hl)}, role="gusset", sa_cm=sa_cm,
        )

    @staticmethod
    def draft_sports_bra_or_pole_top(m: BodyMeasurements, style: str, comp_pct: float, sa_cm: float = 0.6) -> List[PatternPiece]:
        eb, ew = m.full_bust * comp_pct, m.underbust * comp_pct
        is_racer, is_cage = ("Racerback" in style or "Sports Bra" in style), ("Strappy" in style or "Pole" in style)
        crop_off = -(m.front_waist_len - m.bust_depth - 6.5)
        fb = SloperEngine.draft_bodice_front(m, eb, ew, "Sweetheart" if is_cage else "Scoop", True, 0.0, sa_cm, on_fold=True, length_offset=crop_off)
        fb.name = f"{style} Front"
        fb.cut_qty = "Cut 1 on Fold Main + 1 Power-Mesh Lining"
        fb.notes = f"Compression: {comp_pct*100:.0f}% | 6 mm flatlock/serger seams"

        q_ub, b_len, neck_w, arm_d = (m.underbust * (1.0 + comp_pct)) / 4.0, m.back_waist_len + crop_off, m.neck_base / 6.0 + 1.0, m.bust_depth - 4.0
        if is_racer:
            b_pts = cubic_bezier((0.0, 4.5), (neck_w * 0.5, 4.5), (neck_w, 1.5), (neck_w, 0.0), 10) + [(neck_w + 3.2, 2.0)] + cubic_bezier((neck_w + 3.2, 2.0), (neck_w * 0.45, arm_d * 0.52), (q_ub * 0.85, arm_d), (q_ub + 1.0, arm_d), 14)[1:] + [(q_ub, b_len), (0.0, b_len), (0.0, 4.5)]
            bb = PatternPiece(name="Racerback Top Back", category="Main", cut_qty="Cut 1 on Fold (+ Lining)", on_fold=True, sew_outline=b_pts, cut_outline=offset_polygon(b_pts, sa_cm, on_fold=True), grainline=make_grainline(b_pts, 0.0), fold_line=((0.0, 4.5), (0.0, b_len)), role="back_bodice", sa_cm=sa_cm)
        else:
            bb = SloperEngine.draft_bodice_back(m, eb, ew, "Strapless / Bandeau", True, 0.0, sa_cm, on_fold=True, length_offset=crop_off)
            bb.name = "Pole Top Low Band Back"

        pieces = [fb, bb, SloperEngine.make_rect_support_piece("Compression Underbust Band", m.underbust * 0.86, 7.0, "Cut 1 on Fold (+ 3.5 cm Plush Elastic)", sa_cm, on_fold=True)]
        if is_cage:
            pieces.extend([
                SloperEngine.make_rect_support_piece("Cage / Cross-Front Elastic Straps", 46.0, 2.2, "Cut 4 Straps (+ 10 mm Clear Elastic)", 0.0),
                SloperEngine.make_rect_support_piece("Silicone Gripper Trim (Pole Hold)", m.underbust * 0.88, 1.5, "Cut 1 (Sew Inside Underband)", 0.0),
            ])
        return pieces

    @staticmethod
    def draft_compression_leggings(m: BodyMeasurements, a: AccessoryMeasurements, style: str, comp_pct: float, include_pockets: bool, sa_cm: float = 0.6) -> List[PatternPiece]:
        is_biker, is_stirrup = ("Biker" in style or "Skort" in style), ("Stirrup" in style)
        sc = 1.0 + comp_pct
        q_w, q_h, cd = (m.waist * sc) / 4.0, (m.full_hip * sc) / 4.0, a.crotch_depth * 0.94
        leg_len = 22.0 if is_biker else a.inseam_len * 0.94
        out_len, knee_y = cd + leg_len, cd + a.inseam_len * 0.44
        f_ce, b_ce = max(2.8, m.full_hip * 0.042), max(5.2, m.full_hip * 0.075)
        fw_w, bw_w, fh_w, bh_w = q_w, q_w + 0.8, q_h + f_ce, q_h + b_ce
        fk_w, bk_w = (a.knee_girth * sc) * 0.24, (a.knee_girth * sc) * 0.26
        fa_w = (a.thigh_girth * sc) * 0.24 if is_biker else (a.ankle_girth * sc) * 0.24
        ba_w = (a.thigh_girth * sc) * 0.26 if is_biker else (a.ankle_girth * sc) * 0.26

        f_j = cubic_bezier((-fw_w, 1.0), (-fw_w, cd * 0.68), (-fh_w * 0.88, cd), (-fh_w, cd), 12)
        f_in = [(-fh_w, cd), (-fa_w, out_len)] if is_biker else cubic_bezier((-fh_w, cd), (-fk_w, knee_y), (-fk_w, knee_y), (-fa_w, out_len), 12)
        b_in = [(ba_w, out_len), (bh_w, cd)] if is_biker else cubic_bezier((ba_w, out_len), (bk_w, knee_y), (bk_w, knee_y), (bh_w, cd), 12)
        b_j = cubic_bezier((bh_w, cd), (bh_w * 0.85, cd * 0.95), (bw_w + 1.0, cd * 0.55), (bw_w, -2.5), 14)

        raw = list(f_j) + list(f_in[1:]) + [(ba_w, out_len)] + list(b_in[1:]) + list(b_j[1:]) + [(-fw_w, 1.0)]
        mx = min(pt[0] for pt in raw)
        pts = [(x - mx, y + 2.5) for x, y in raw]
        leg_p = PatternPiece(
            name=f"{style} One-Piece Leg (Zero Outseam)", category="Main", cut_qty="Cut 2 (Mirrored, 4-Way Stretch)",
            on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm),
            internal_lines=[[(-mx, 2.5), (-mx, out_len + 2.5)]], grainline=make_grainline(pts, 0.0),
            notes=f"Compression: {comp_pct*100:.0f}% | Outseam fold line marked",
            seam_lengths={"Front Inseam": polyline_length(f_in), "Back Inseam": polyline_length(b_in)},
            role="front_pant", sa_cm=sa_cm,
        )
        pieces = [
            leg_p,
            SloperEngine.make_rect_support_piece("High-Waist Folded Yoga Waistband", m.waist * (sc + 0.02), 18.0, "Cut 1 (Folded to 9 cm)", sa_cm),
            PerformanceEngine.draft_diamond_gusset("Diamond Mobility Crotch Gusset", 16.0, 9.5, "Cut 1 Main + 1 Cotton Liner", sa_cm),
        ]
        if include_pockets: pieces.append(SloperEngine.make_rect_support_piece("Side Thigh Compression Phone Pocket", 11.5, 20.0, "Cut 2", sa_cm))
        if is_stirrup: pieces.append(SloperEngine.make_rect_support_piece("Heel Foot Stirrup Band", 15.0, 4.0, "Cut 2", sa_cm))
        return pieces

    @staticmethod
    def draft_performance_garment(m: BodyMeasurements, a: AccessoryMeasurements, cat: str, style: str, comp_pct: float, mesh_yoke: bool, scrunch_back: bool, pockets: bool, sa_cm: float = 0.6) -> List[PatternPiece]:
        sheer_viz, opaque_viz = {"discipline": "Woven & Knit", "weave": "sheer_mesh"}, {"discipline": "Woven & Knit", "weave": "knit"}
        if cat == "Pole Wear":
            if "Monokini" in style:
                pieces = SloperEngine.draft_one_piece_swimsuit(m, "Cut-Out Monokini", "High-Cut Leg (80s)", neg_ease_pct=comp_pct, sa_cm=sa_cm)
                pieces[0].cutouts.append(CutoutFeature("Side-Waist / Rib", 14.0, 34.0, 9.0, 12.0, 0.0, "10 mm Swim Elastic"))
                recompute_piece_geometry(pieces[0])
                pieces.append(PerformanceEngine.draft_diamond_gusset("Pole Inversion Crotch Gusset", 13.0, 7.5, "Cut 1 Main + 1 Liner", sa_cm))
                return pieces
            if "Garters" in style:
                return [
                    SloperEngine.make_rect_support_piece("Silicone-Grip Pole Thigh Garter", a.thigh_girth * 0.88, 4.5, "Cut 2 (+ Silicone Gripper)", sa_cm),
                    SloperEngine.make_rect_support_piece("Adjustable Leg Harness Straps", 34.0, 2.0, "Cut 4 (+ O-Rings & Sliders)", 0.0),
                ]
            pieces = []
            if "Top" in style or "Set" in style: pieces.extend(PerformanceEngine.draft_sports_bra_or_pole_top(m, style, comp_pct, sa_cm))
            if "Shorts" in style or "Set" in style:
                bots = SloperEngine.draft_underwear_bottoms(m, "High-Waisted Retro Bikini Set", "Cheeky / Brazilian", "Pullover / Pull-On (Elasticated)", neg_ease_pct=comp_pct, sa_cm=sa_cm)
                if scrunch_back or "Scrunch" in style:
                    bots[1].on_fold = False; bots[1].cut_qty = "Cut 2 (CB Scrunch Seam + 10 cm Elastic)"
                pieces.extend(bots)
            return pieces

        if cat == "Aerial & Acro":
            if "Unitard" in style:
                eb, ew = m.full_bust * comp_pct, m.waist * comp_pct
                fb = SloperEngine.draft_bodice_front(m, eb, ew, "Crew", False, 0.0, sa_cm, on_fold=True)
                bb = SloperEngine.draft_bodice_back(m, eb, ew, "Crew", False, 0.0, sa_cm, on_fold=False)
                fb.name, bb.name = "Aerial Unitard Front Bodice", "Aerial Unitard Back Bodice"
                slvs = SloperEngine.draft_sleeve(m, fb.seam_lengths.get("Front Armhole", 20.0) + bb.seam_lengths.get("Back Armhole", 20.0), "Long", -3.0, sa_cm)
                legs = PerformanceEngine.draft_compression_leggings(m, a, "Aerial Unitard Stirrup Leg", comp_pct, False, sa_cm)
                arm_gus = PerformanceEngine.draft_diamond_gusset("Underarm Aerial Reach Gusset", 14.0, 7.5, "Cut 2", sa_cm)
                return [fb, bb] + slvs + legs + [arm_gus]
            pieces = SloperEngine.draft_one_piece_swimsuit(m, "Classic One-Piece Maillot", "Full Coverage", neg_ease_pct=comp_pct, sa_cm=sa_cm)
            pieces[0].viz_override, pieces[1].viz_override = opaque_viz, opaque_viz
            if "Illusion-Mesh" in style or mesh_yoke:
                pieces[0].name = "Leotard Front Lower (Opaque Spandex)"
                q_b = (m.full_bust * (1.0 + comp_pct)) / 4.0
                y_pts = [(0.0, 4.0), (7.0, 0.0), (14.5, 2.5), (q_b, 16.5), (0.0, 19.5), (0.0, 4.0)]
                pieces.insert(1, PatternPiece(name="Illusion Power-Mesh Chest Yoke", category="Main", cut_qty="Cut 1 on Fold (Power Mesh)", on_fold=True, sew_outline=y_pts, cut_outline=offset_polygon(y_pts, sa_cm, on_fold=True), grainline=make_grainline(y_pts, 0.0), fold_line=((0.0, 4.0), (0.0, 19.5)), role="front_mesh_yoke", viz_override=sheer_viz, sa_cm=sa_cm))
            if "Back-Protection" in style:
                pieces[1].cut_qty = "Cut 2 on Fold (Double-Layer Silks Burn Protection)"
            pieces.append(PerformanceEngine.draft_diamond_gusset("Aerial Split Mobility Gusset", 14.0, 8.0, "Cut 1 Main + 1 Liner", sa_cm))
            return pieces

        if cat == "Dance & Lyrical":
            if "Lyrical" in style:
                leo = SloperEngine.draft_one_piece_swimsuit(m, "Classic One-Piece Maillot", "Full Coverage", neg_ease_pct=comp_pct, sa_cm=sa_cm)
                leo[0].viz_override, leo[1].viz_override = opaque_viz, opaque_viz
                fs = SloperEngine.draft_skirt_panel(m, "Front", 0.0, 8.0, 42.0, "Half-Circle", 45.0, sa_cm, on_fold=True, skirt_mod="High-Low Hem")
                bs = SloperEngine.draft_skirt_panel(m, "Back", 0.0, 8.0, 42.0, "Half-Circle", 45.0, sa_cm, on_fold=True, skirt_mod="High-Low Hem")
                fs.name, bs.name, fs.viz_override, bs.viz_override = "Lyrical Sheer Skirt Front", "Lyrical Sheer Skirt Back", sheer_viz, sheer_viz
                return leo + [fs, bs]
            if "Contemporary" in style:
                fb = SloperEngine.draft_bodice_front(m, 6.0, 6.0, "Cowl (Bias Drape)", True, 45.0, sa_cm, on_fold=True, length_offset=-6.0)
                bb = SloperEngine.draft_bodice_back(m, 6.0, 6.0, "Scoop", True, 0.0, sa_cm, on_fold=True, length_offset=-6.0)
                return [fb, bb] + SloperEngine.draft_underwear_bottoms(m, "Boyshorts", "Boyshort", "Pullover / Pull-On (Elasticated)", neg_ease_pct=comp_pct, sa_cm=sa_cm)
            leo = SloperEngine.draft_one_piece_swimsuit(m, "Classic One-Piece Maillot", "Full Coverage", neg_ease_pct=comp_pct, sa_cm=sa_cm)
            leo[0].name = "Ballet Pinch-Front Leotard"
            leo.append(SloperEngine.make_rect_support_piece("Ballet Camisole Straps", 38.0, 1.8, "Cut 2 (+ 6 mm Elastic)", 0.0))
            return leo

        if "Sports Bra" in style: return PerformanceEngine.draft_sports_bra_or_pole_top(m, style, comp_pct, sa_cm)
        if "Tennis Skort" in style:
            fs = SloperEngine.draft_skirt_panel(m, "Front", 0.0, 6.0, 36.0, "Pleated", 0.0, sa_cm, on_fold=True)
            bs = SloperEngine.draft_skirt_panel(m, "Back", 0.0, 6.0, 36.0, "Pleated", 0.0, sa_cm, on_fold=True)
            fs.name, bs.name = "Tennis Skort Front", "Tennis Skort Back"
            return [fs, bs] + PerformanceEngine.draft_compression_leggings(m, a, "Skort Inner Biker Shorts", comp_pct, pockets, sa_cm)
        return PerformanceEngine.draft_compression_leggings(m, a, style, comp_pct, pockets, sa_cm)


# ==============================================================================
# 5. TAXONOMY & DISCIPLINE GENERATORS
# ==============================================================================
WOVEN_OCCASIONS = {
    "Casual / Everyday": {"ease_b": 6.0, "ease_w": 5.0, "ease_h": 6.0, "lined": False},
    "Beach / Resort / Swim": {"ease_b": 10.0, "ease_w": 12.0, "ease_h": 12.0, "lined": False},
    "Activewear / Athleisure": {"ease_b": -10.0, "ease_w": -8.0, "ease_h": -10.0, "lined": False},
    "Loungewear / Intimates": {"ease_b": -6.0, "ease_w": -5.0, "ease_h": -7.0, "lined": False},
    "Smart / Business Casual": {"ease_b": 5.0, "ease_w": 3.5, "ease_h": 5.0, "lined": False},
    "Business Formal / Tailored": {"ease_b": 4.0, "ease_w": 2.5, "ease_h": 4.0, "lined": True},
    "Cocktail / Semi-Formal": {"ease_b": 2.0, "ease_w": 1.5, "ease_h": 3.0, "lined": True},
    "Evening / Black Tie Gala": {"ease_b": 1.5, "ease_w": 1.0, "ease_h": 2.5, "lined": True},
    "Bridal": {"ease_b": 1.0, "ease_w": 0.5, "ease_h": 2.5, "lined": True},
}

FABRIC_PROFILES = {
    "Swimwear Tricot / Nylon-Spandex (4-Way, -18% Ease)": {"stretch_pct": 65.0, "ease_mod": -16.0, "neg_pct": -0.18, "weave": "knit"},
    "Spandex / Lycra (4-Way, -16% Ease)": {"stretch_pct": 60.0, "ease_mod": -14.0, "neg_pct": -0.16, "weave": "knit"},
    "Stretch Lace / Power Mesh (-12% Ease)": {"stretch_pct": 45.0, "ease_mod": -10.0, "neg_pct": -0.12, "weave": "sheer_mesh"},
    "Cotton Jersey (2-Way Knit, -8% Ease)": {"stretch_pct": 25.0, "ease_mod": -5.0, "neg_pct": -0.09, "weave": "knit"},
    "Rib Knit (Medium Stretch, -10% Ease)": {"stretch_pct": 40.0, "ease_mod": -9.0, "neg_pct": -0.10, "weave": "rib"},
    "Cotton Poplin (Crisp Woven)": {"stretch_pct": 0.0, "ease_mod": 2.0, "neg_pct": 0.02, "weave": "woven"},
    "Linen / Chambray (Relaxed Woven)": {"stretch_pct": 0.0, "ease_mod": 4.0, "neg_pct": 0.04, "weave": "open_woven"},
    "Silk Charmeuse / Satin (Drapey)": {"stretch_pct": 2.0, "ease_mod": 1.5, "neg_pct": 0.01, "weave": "satin"},
    "Wool Suiting / Crepe (Structured)": {"stretch_pct": 0.0, "ease_mod": 1.0, "neg_pct": 0.01, "weave": "woven"},
    "Denim / Canvas / Coutil (Heavy Woven)": {"stretch_pct": 0.0, "ease_mod": 3.0, "neg_pct": 0.03, "weave": "twill"},
}

WOVEN_STYLES = {
    "Dresses": ["Sheath Dress", "Shift Dress", "A-Line Dress", "Empire Waist Dress", "Fit-and-Flare Dress", "Bodycon Dress", "Wrap / Surplice Dress", "One-Shoulder Dress", "Bias-Cut Slip Dress", "Ballgown", "Shirtdress", "Mermaid Evening Gown", "Corset Evening Dress", "Sundress"],
    "Tops": ["Fitted Blouse", "Button-Down Shirt", "Classic Tee", "Camisole / Tank", "Halter Top", "Crop Top", "Corset / Bustier", "Wrap / Surplice Top", "One-Shoulder Top", "Tunic Top"],
    "Skirts": ["Pencil Skirt", "Straight Skirt", "A-Line Skirt", "Half-Circle Skirt", "Full-Circle Skirt", "Pleated Skirt", "Gathered / Dirndl Skirt", "Tiered Skirt", "Mermaid Skirt", "Wrap Skirt"],
    "Swimwear & Bikinis": ["Triangle Bikini Set", "Bandeau Bikini Set", "Halter Bikini Set", "Balconette / Underwire Bikini Set", "High-Waisted Retro Bikini Set", "Sporty Crop Bikini Set", "Classic One-Piece Maillot", "High-Leg / Plunge One-Piece", "Cut-Out Monokini", "Tankini Set", "Swim Bottoms Only (Tie-Side)", "Swim Bottoms Only (Pull-On)"],
    "Underwear & Intimates": ["Bikini Briefs", "Classic Full Briefs", "High-Waisted Briefs", "Hipster / Low-Rise Briefs", "Cheeky / Brazilian Cut", "Thong / G-String", "Boyshorts", "Triangle Bralette", "Balconette Bra / Bralette", "Bralette & Briefs Set"],
}

CROCHET_STYLES = {
    "Dresses": ["Beach Cover-Up Mesh Dress", "Openwork Sundress", "Granny-Panel Midi Dress", "Resort Halter Maxi Dress"],
    "Tops": ["Bralette / Festival Halter Top", "Cropped Mesh Top", "Boho Tunic Top", "Sleeveless Shell Tank"],
    "Skirts": ["Lace Beach Mini Skirt", "Resort Wrap Skirt", "Openwork Midi Skirt"],
    "Swimwear & Bikinis": ["Triangle String Bikini Set", "Halter Scallop Bikini Set", "Bandeau Tie-Front Bikini Set", "High-Waisted Crochet Bikini", "Cut-Out Crochet Monokini"],
    "Underwear & Intimates": ["Boho Triangle Bralette", "Longline Lace Bralette", "Bralette & Tie-Side Set"],
}

MACRAME_STYLES = {
    "Dresses": ["Beach Cover-Up Knot Dress", "Festival Fringe Mini Dress"],
    "Tops": ["Halter Crop Top", "Bandeau / Bralette Top", "Boho Fringe Vest / Tunic"],
    "Skirts": ["Beach Fringe Mini Skirt", "Boho Wrap Skirt"],
    "Swimwear & Bikinis": ["Triangle String Bikini Top", "Halter Fringe Bikini Set", "Tie-Side Festival Bikini Bottoms", "Cut-Out Beach Monokini"],
}

HYBRID_GARMENT_BASES = ["Mixed-Craft Dress (Bodice + Skirt + Sleeves)", "Mixed-Craft Top (Bodice + Sleeves)", "Mixed-Craft Bikini Set (Top + Bottoms)"]

ACCESSORY_STYLES = {
    "Hand & Armwear": ["16-Button Opera Gloves", "20-Button Opera Gloves", "Mousquetaire Opera Gloves (Wrist Slit)", "Evening Gauntlets", "Fingerless Lace/Mesh Gloves", "Detachable Puff Sleeves", "Detachable Bishop Sleeves", "Arm Warmers"],
    "Legwear & Hosiery": ["Thigh-High Stockings", "6-Strap Garter Belt Set", "Stirrup Tights", "Leg Warmers", "Spats / Gaiters", "Barefoot Sandals (Crochet/Macramé)"],
    "Outerwear & Capes": ["Half-Circle Cloak", "Full-Circle Cloak", "Hooded Cape (3-Piece Hood)", "Capelet", "Cropped Bolero / Shrug", "Kimono / Duster Coat", "Detachable Overskirt / Bridal Train"],
    "Corsetry & Waist": ["Overbust Victorian Corset", "Underbust Corset", "Waist Cincher / Waspie", "Obi Belt", "Chest & Waist Body Harness", "Full-Body & Thigh Harness"],
    "Headwear & Bridal": ["Peter Pan Detachable Collar", "Standing Medici Collar", "Velvet / Lace Choker", "Sun Hat (Flared Brim)", "Classic Beret", "Cathedral Bridal Veil", "Mantilla / Fingertip Veil", "Blusher Veil", "Birdcage Veil"],
    "Pants & Full-Body": ["Tailored Trousers", "Wide-Leg Palazzo Pants", "Flare Trousers", "Tailored Shorts", "Structured Jumpsuit", "Romper", "Full-Body Catsuit", "Classic Leotard"],
}

PERFORMANCE_STYLES = {
    "Pole Wear": ["Strappy Cage Pole Top & Scrunch Shorts Set", "Strappy Cage Pole Top", "High-Waist Scrunch Pole Shorts", "Pole Cut-Out Monokini", "Silicone-Grip Pole Garters"],
    "Aerial & Acro": ["Full-Body Compression Unitard", "Illusion-Mesh Aerial Leotard", "Aerial Silks Back-Protection Bodysuit"],
    "Dance & Lyrical": ["Lyrical Asymmetrical Mesh-Skirted Leotard", "Ballet Pinch-Front / Camisole Leotard", "Contemporary Draped Top & Shorts Set"],
    "Activewear & Athleisure": ["High-Impact Racerback Sports Bra", "High-Waist Compression Leggings", "Stirrup Compression Leggings", "Compression Biker Shorts", "Pleated Tennis Skort"],
}

COMPRESSION_LEVELS = {"Light / Dance Comfort (-12%)": -0.12, "Medium / Studio Standard (-16%)": -0.16, "High / Pole & Aerial Lock (-20%)": -0.20, "Extreme / Competition (-24%)": -0.24}
STRAP_OPTIONS = ["Spaghetti String Ties (Halter)", "Adjustable Bra Straps (Ring & Slider)", "Fixed Wide Straps", "Cross-Back / Racerback Straps", "Strapless / Removable", "One-Shoulder Strap", "Multi-Way Wrap Ties"]
SWIM_INTIMATE_FASTENINGS = ["String Tie-Back + Tie-Sides", "String Tie-Back (Pull-On Bottom)", "Swim G-Hook / Clasp", "Hook-and-Eye (2x3 / 3x3)", "Front Tie / Lace-Up", "O-Ring / Hardware Side Connectors", "Pullover / Pull-On (Elasticated)"]
GARMENT_CLOSURES = ["Center-Back Zip", "Invisible Side Zip", "Button Placket", "Pullover / Pull-On (Elasticated)"]
BOTTOM_COVERAGES = ["Moderate / Bikini", "Full Coverage", "Cheeky / Brazilian", "Thong / G-String", "High-Cut Leg (80s)", "Boyshort"]
CROCHET_STITCH_PATTERNS = ["Single Crochet (Tight / Opaque)", "Half-Double Crochet (Medium Density)", "Double Crochet (Vertical Post Gaps)", "Open Mesh / Filet (Sheer Windows)"]


def resolve_length_cm(m: BodyMeasurements, length_name: str, is_top: bool = False) -> float:
    if is_top:
        return {"Bralette / Crop": -10.0, "Natural Waist": 0.0, "High-Hip": 10.0, "Low-Hip": m.waist_to_hip, "Tunic": m.waist_to_hip + 15.0}.get(length_name, 10.0)
    return {"Micro-Mini": m.waist_to_knee * 0.58, "Mini": m.waist_to_knee * 0.74, "Knee": m.waist_to_knee, "Midi": m.waist_to_knee + 18.0, "Maxi": m.waist_to_floor - 6.0, "Floor / Gala": m.waist_to_floor + 2.0}.get(length_name, m.waist_to_knee)


def recompute_result_tables_and_manifest(result: GenerationResult):
    vp, disc = result.viz_params, result.discipline
    bom_txt = format_hardware_and_cutout_bom(result)
    phys_txt = drapexd_physics_cheat_sheet(result)

    if disc == "Crochet" and result.pieces:
        main_panel = result.pieces[0]
        sts_10, rows_10, hook_mm, yarn_strands = vp.get("sts_per_10", 14.0), vp.get("rows_per_10", 10.0), vp.get("hook_mm", 4.0), vp.get("yarn_strands", 1)
        sts_per_cm, rows_per_cm = sts_10 / 10.0, rows_10 / 10.0
        full_poly = mirror_piece_to_shapely(main_panel) if main_panel.on_fold else build_piece_shapely_polygon(main_panel)
        min_x, min_y, max_x, max_y = full_poly.bounds
        total_h = max(1.0, max_y - min_y)
        total_rows = max(4, int(round(total_h * rows_per_cm)))
        rows_out, prev_sts, total_stitches = [], None, 0
        step = max(1, total_rows // 24)
        for r in range(1, total_rows + 1):
            y_curr = max_y - (r / total_rows) * total_h
            inter = full_poly.intersection(shapely_box(min_x - 10, y_curr - 0.12, max_x + 10, y_curr + 0.12))
            if inter.is_empty: continue
            segs = list(inter.geoms) if inter.geom_type == "MultiPolygon" else ([inter] if inter.geom_type == "Polygon" else [])
            segs = sorted([s for s in segs if (s.bounds[2] - s.bounds[0]) > 0.3], key=lambda s: s.bounds[0])
            if not segs: continue
            span_w = sum(s.bounds[2] - s.bounds[0] for s in segs)
            sts = max(3, int(round(span_w * sts_per_cm)))
            total_stitches += sts
            if r == 1 or r == total_rows or r % step == 0 or len(segs) > 1:
                if len(segs) >= 2:
                    l_sts = max(2, int(round((segs[0].bounds[2] - segs[0].bounds[0]) * sts_per_cm)))
                    gap_ch = max(2, int(round(max(0.5, segs[1].bounds[0] - segs[0].bounds[2]) * sts_per_cm)))
                    r_sts = max(2, int(round((segs[-1].bounds[2] - segs[-1].bounds[0]) * sts_per_cm)))
                    action = f"CUTOUT SPLIT: Left {l_sts} sts | Ch {gap_ch} (skip) | Right {r_sts} sts"
                elif prev_sts is None: action = f"Foundation Chain {sts + 2}, work {sts} sts"
                elif sts > prev_sts: action = f"Increase +{sts - prev_sts} sts evenly"
                elif sts < prev_sts: action = f"Decrease -{prev_sts - sts} sts evenly"
                else: action = "Work even"
                if r == 1 or r == total_rows or r % step == 0 or (len(segs) > 1 and r % max(1, step // 2) == 0):
                    rows_out.append([str(r), f"{(r / rows_per_cm):.1f}", f"{span_w:.1f}", str(sts), action])
                prev_sts = sts
        yarn_m = (total_stitches * yarn_strands * max(2.0, len(result.pieces) * 0.7) * (hook_mm / 4.0) * 2.6) / 100.0
        result.craft_table_headers = ["Row #", "Height (cm)", "Panel Width (cm)", "Stitch Count", "Shaping / Cutout Action"]
        result.craft_table_rows = rows_out
        result.seam_map_text = f"CROCHET GAUGE & YARN PLAN — {result.style_title}\nGauge: {sts_10:.1f} sts × {rows_10:.1f} rows / 10 cm | Hook: {hook_mm:.1f} mm\nEstimated Total Yarn: {yarn_m:.0f} m ({yarn_m * 1.0936:.0f} yd)" + bom_txt + phys_txt

    elif disc == "Macramé" and result.pieces:
        cord_mm, knot_spacing, takeup, fringe_cm = vp.get("cord_mm", 3.0), vp.get("knot_spacing", 1.1), vp.get("takeup", 4.2), vp.get("fringe_cm", 10.0)
        auto_cords, manual_cords, tie_cords = vp.get("auto_cords", True), vp.get("manual_cords", 24), vp.get("tie_strands", 4)
        base_spacing_cm = max(0.8, (cord_mm / 10.0) * 4.0 * knot_spacing)
        rows_out, grand_total_m = [], 0.0
        for idx_p, p in enumerate(result.pieces):
            if p.category != "Main": continue
            ext = p.effective_sew_outline or p.sew_outline
            xs, ys = [pt[0] for pt in ext], [pt[1] for pt in ext]
            span_w, fin_len = (max(xs) - min(xs)) * (2.0 if p.on_fold else 1.0), max(ys) - min(ys)
            num_cords = max(6, int(round(span_w / base_spacing_cm))) if auto_cords else max(4, manual_cords)
            if num_cords % 2 != 0: num_cords += 1
            if idx_p == 0: vp["pair_spacing_cm"], vp["working_cords"] = span_w / max(1, num_cords), num_cords
            cut_len_cm = 2.0 * (fin_len * takeup + fringe_cm)
            sec_total_m = (num_cords * cut_len_cm) / 100.0 * (2.0 if "Cup" in p.name or "Cut 2" in p.cut_qty else 1.0)
            grand_total_m += sec_total_m
            rows_out.append([p.name, f"{span_w:.1f}", f"{fin_len:.1f}", f"{num_cords} folded ({num_cords * 2} strands)", f"{cut_len_cm:.0f}", f"{sec_total_m:.1f}"])
        grand_total_m += tie_cords * 1.4
        result.craft_table_headers = ["Section", "Span Width (cm)", "Finished Len (cm)", "Working Cords (Lark's Head)", "Cut Len / Cord (cm)", "Total Cord (m)"]
        result.craft_table_rows = rows_out
        result.seam_map_text = f"MACRAMÉ CORD & KNOT ENGINEERING — {result.style_title}\nCord: {cord_mm:.1f} mm | Knot: {vp.get('knot_type', '')} (Take-Up: {takeup:.1f}x)\nTotal Cord Required (+10%): {grand_total_m * 1.1:.1f} m ({grand_total_m * 1.1 * 1.0936:.1f} yd)" + bom_txt + phys_txt

    else:
        lines = [f"=== DRAPEXD / CLO3D LIVE SEAM MANIFEST — {result.style_title} ===", f"Total Pieces: {len(result.pieces)} | DXF Export Units: Millimeters (mm)", "", "PIECE ZONES, OVERRIDES & SEAM LENGTHS:"]
        for p in result.pieces:
            tags = [t for t in (p.craft_override, p.color_override, p.weave_override) if t and t != "Default (Global)"]
            tag_str = f" [{' | '.join(tags)}]" if tags else ""
            if p.seam_lengths:
                for k, v in p.seam_lengths.items(): lines.append(f"  • {p.name}{tag_str} — {k}: {v:.2f} cm")
            elif p.notes: lines.append(f"  • {p.name}{tag_str} — {p.cut_qty} ({p.notes})")
        deltas = compute_live_seam_deltas(result)
        if deltas:
            lines.append(""); lines.append("MATING SEAM CHECK:")
            for name, a, b in deltas: lines.append(f"  • {name}: {a:.2f} cm vs {b:.2f} cm (Δ {a - b:+.2f} cm)")
        result.seam_map_text = "\n".join(lines) + bom_txt + phys_txt


def generate_woven_knit(m: BodyMeasurements, cfg: dict) -> GenerationResult:
    occ, fab = WOVEN_OCCASIONS[cfg["occasion"]], FABRIC_PROFILES[cfg["fabric"]]
    cat, style, sa_cm, closure, strap, coverage = cfg["category"], cfg["style"], cfg["sa_cm"], cfg["closure"], cfg["strap"], cfg["coverage"]
    princess_mode, skirt_mod = cfg.get("princess_mode", "Standard Darts (No Split)"), cfg.get("skirt_mod", "Standard Hem")
    pieces: List[PatternPiece] = []

    if cat in ("Swimwear & Bikinis", "Underwear & Intimates"):
        neg_pct = fab["neg_pct"] if fab["neg_pct"] < 0 else (-0.16 if cat == "Swimwear & Bikinis" else -0.10)
        swim_sa = min(sa_cm, 0.8)
        is_one_piece = any(k in style for k in ("One-Piece", "Monokini"))
        has_top = (not is_one_piece) and any(k in style for k in ("Bikini Set", "Tankini", "Bralette", "Bra", "Top"))
        has_bottom = (not is_one_piece) and any(k in style for k in ("Set", "Bottoms", "Briefs", "Cheeky", "Thong", "Boyshorts", "Hipster"))
        if is_one_piece:
            pieces.extend(SloperEngine.draft_one_piece_swimsuit(m, style, coverage, neg_ease_pct=neg_pct, sa_cm=swim_sa))
            pieces.extend(SloperEngine.generate_fastening_and_strap_pieces(m, strap, closure, True, False, swim_sa))
        else:
            if has_top:
                if "Tankini" in style or "Sporty Crop" in style:
                    len_off = -8.0 if "Crop" in style else 8.0
                    fb = SloperEngine.draft_bodice_front(m, m.full_bust * neg_pct, m.waist * neg_pct, "Scoop", True, 0.0, swim_sa, on_fold=True, length_offset=len_off)
                    bb = SloperEngine.draft_bodice_back(m, m.full_bust * neg_pct, m.waist * neg_pct, "Scoop", True, 0.0, swim_sa, on_fold=True, length_offset=len_off)
                    fb.name, bb.name = f"{style} Front", f"{style} Back"; pieces.extend([fb, bb])
                else:
                    pieces.append(SloperEngine.draft_bikini_cup(m, style, neg_ease_pct=neg_pct, sa_cm=swim_sa))
            if has_bottom: pieces.extend(SloperEngine.draft_underwear_bottoms(m, style, coverage, closure, neg_ease_pct=neg_pct, sa_cm=swim_sa))
            pieces.extend(SloperEngine.generate_fastening_and_strap_pieces(m, strap, closure, has_top, has_bottom, swim_sa))
        res = GenerationResult(discipline="Woven & Knit", style_title=f"{style} ({cat})", pieces=pieces, seam_map_text="", viz_params={"discipline": "Woven & Knit", "weave": fab["weave"], "category": cat, "strap": strap, "fastening": closure, "closure": closure, "apex_to_apex": m.apex_to_apex, "fringe_cm": 0.0, "tie_strands": 1})
        recompute_result_tables_and_manifest(res)
        return res

    neckline, sleeve, grain_angle = cfg["neckline"], cfg["sleeve"], cfg["grain_angle"]
    ease_b, ease_w, ease_h = occ["ease_b"] + fab["ease_mod"] + cfg["custom_ease"], occ["ease_w"] + fab["ease_mod"] + cfg["custom_ease"], occ["ease_h"] + fab["ease_mod"] + cfg["custom_ease"]
    if "Bias-Cut" in style or neckline == "Cowl (Bias Drape)": grain_angle = 45.0
    if "Bodycon" in style: ease_b, ease_w, ease_h = min(ease_b, -6.0), min(ease_w, -5.0), min(ease_h, -6.0)
    if "Corset" in style and princess_mode.startswith("Standard"): princess_mode = "Armhole Princess Seams (Corset / Gown)"

    sleeveless = sleeve == "Sleeveless"
    back_on_fold, front_on_fold = closure in ("Pullover / Pull-On (Elasticated)", "Invisible Side Zip"), closure != "Button Placket"
    has_bodice, has_skirt = cat in ("Dresses", "Tops"), cat in ("Dresses", "Skirts")
    sil_key = next((k for k in ("Pencil", "Straight", "A-Line", "Half-Circle", "Full-Circle", "Pleated", "Gathered / Dirndl", "Tiered", "Mermaid", "Wrap", "Ballgown", "Bodycon", "Sheath", "Fit-and-Flare") if k in style), "A-Line")

    if has_bodice:
        len_off, armscye_circ = (resolve_length_cm(m, cfg["length"], is_top=True) if cat == "Tops" else 0.0), 42.0
        if "One-Shoulder" in style or "Wrap / Surplice" in style:
            fb = SloperEngine.draft_asymmetric_bodice_front(m, ease_b, ease_w, style, sa_cm, grain_angle, len_off)
            bb = SloperEngine.draft_bodice_back(m, ease_b, ease_w, neckline, sleeveless, grain_angle, sa_cm, on_fold=back_on_fold, length_offset=len_off)
            pieces.extend([fb, bb]); armscye_circ = bb.seam_lengths.get("Back Armhole", 21.0) * 2.0
        elif not princess_mode.startswith("Standard"):
            pieces.extend(SloperEngine.convert_bodice_to_princess_seams(m, ease_b, ease_w, princess_mode, neckline, sa_cm, grain_angle, len_off))
        else:
            fb = SloperEngine.draft_bodice_front(m, ease_b, ease_w, neckline, sleeveless, grain_angle, sa_cm, on_fold=front_on_fold, length_offset=len_off)
            bb = SloperEngine.draft_bodice_back(m, ease_b, ease_w, neckline, sleeveless, grain_angle, sa_cm, on_fold=back_on_fold, length_offset=len_off)
            pieces.extend([fb, bb]); armscye_circ = fb.seam_lengths.get("Front Armhole", 0.0) + bb.seam_lengths.get("Back Armhole", 0.0)
            if neckline not in ("Strapless / Bandeau", "Cowl (Bias Drape)"):
                pieces.extend([SloperEngine.make_neck_facing(fb, 4.5, sa_cm), SloperEngine.make_neck_facing(bb, 4.5, sa_cm)])
        if sleeveless and armscye_circ > 5.0: pieces.append(SloperEngine.make_rect_support_piece("Armhole Bias Binding", armscye_circ + 4.0, 3.8, "Cut 2 on True Bias", 0.0, grain_angle=45.0))
        if not sleeveless and armscye_circ > 5.0: pieces.extend(SloperEngine.draft_sleeve(m, armscye_circ, sleeve, max(2.0, ease_b * 0.5), sa_cm))
        if closure == "Button Placket": pieces.append(SloperEngine.make_rect_support_piece("Center Front Button Placket", 6.5, m.front_waist_len + len_off, "Cut 2 (+ Interfacing)", sa_cm))

    if has_skirt:
        s_len = resolve_length_cm(m, cfg["length"], is_top=False)
        pieces.append(SloperEngine.draft_skirt_panel(m, "Front", ease_w, ease_h, s_len, sil_key, grain_angle, sa_cm, on_fold=(sil_key != "Wrap"), skirt_mod=skirt_mod))
        pieces.append(SloperEngine.draft_skirt_panel(m, "Back", ease_w, ease_h, s_len, sil_key, grain_angle, sa_cm, on_fold=back_on_fold, skirt_mod=skirt_mod))
        if skirt_mod == "Godet Flare Inserts (4x)": pieces.append(SloperEngine.draft_godet_insert(s_len, sa_cm))
        pieces.append(SloperEngine.make_rect_support_piece("Waistband", m.waist + ease_w + (4.0 if "Pullover" not in closure else 0.0), 8.0, "Cut 1 (+ Interfacing)", sa_cm))
        if cfg["pockets"]: pieces.append(SloperEngine.make_rect_support_piece("In-Seam Pocket Bag", 16.0, 24.0, "Cut 4 (2 Pairs)", sa_cm))
    if occ["lined"]: pieces.append(SloperEngine.make_rect_support_piece("Lining Reference Note", 22.0, 10.0, "Cut Main Blocks in Lining", 0.0, notes="Shorten hem by 2.5 cm"))

    res = GenerationResult(discipline="Woven & Knit", style_title=f"{style} ({cfg['occasion']})", pieces=pieces, seam_map_text="", viz_params={"discipline": "Woven & Knit", "weave": fab["weave"], "category": cat, "strap": "", "fastening": closure, "closure": closure, "apex_to_apex": m.apex_to_apex, "fringe_cm": 0.0, "tie_strands": 1})
    recompute_result_tables_and_manifest(res)
    return res


def generate_crochet(m: BodyMeasurements, cfg: dict) -> GenerationResult:
    cat, style, sts_per_cm = cfg["category"], cfg["style"], cfg["sts_per_10"] / 10.0
    ease, strap, fastening, coverage, yarn_strands, tie_strands = cfg["ease_cm"], cfg["strap"], cfg["fastening"], cfg["coverage"], cfg["yarn_strands"], cfg["tie_strands"]
    pieces: List[PatternPiece] = []
    if cat in ("Swimwear & Bikinis", "Underwear & Intimates"):
        is_monokini = "Monokini" in style
        has_bottom = (("Set" in style or "Bikini" in style) and not is_monokini and "Bralette" not in style) or "Tie-Side Set" in style
        if is_monokini: pieces.extend(SloperEngine.draft_one_piece_swimsuit(m, style, coverage, neg_ease_pct=-0.06, sa_cm=0.0))
        else:
            cup = SloperEngine.draft_bikini_cup(m, style, neg_ease_pct=-0.04, sa_cm=0.0)
            cup.name, cup.cut_qty = f"Crochet {style} Cup", f"Crochet 2 Cups ({yarn_strands}-strand)"; pieces.append(cup)
            if has_bottom:
                for b in SloperEngine.draft_underwear_bottoms(m, style, coverage, fastening, neg_ease_pct=-0.06, sa_cm=0.0):
                    b.name, b.cut_qty = f"Crochet {b.name}", f"Crochet 1 Panel ({yarn_strands}-strand)"; pieces.append(b)
        tie_len = 52.0 if "Halter" in strap or "Spaghetti" in strap else 44.0
        pieces.append(SloperEngine.make_rect_support_piece(f"Crochet Straps ({strap})", tie_len, 2.0, f"2 Straps ({tie_strands}-strand, Ch {int(tie_len * sts_per_cm)})", 0.0))
    else:
        if cat in ("Dresses", "Tops"):
            len_off = resolve_length_cm(m, cfg["length"], is_top=True) if cat == "Tops" else 0.0
            fb = SloperEngine.draft_bodice_front(m, ease, ease + 2.0, "Scoop", True, 0.0, sa_cm=0.0, on_fold=True, length_offset=len_off)
            bb = SloperEngine.draft_bodice_back(m, ease, ease + 2.0, "Scoop", True, 0.0, sa_cm=0.0, on_fold=True, length_offset=len_off)
            fb.name, fb.cut_qty, bb.name, bb.cut_qty = "Crochet Front Panel", f"Crochet 1 Panel ({yarn_strands}-strand)", "Crochet Back Panel", f"Crochet 1 Panel ({yarn_strands}-strand)"
            pieces.extend([fb, bb, SloperEngine.make_rect_support_piece("Crochet Shoulder / Halter Ties", 45.0, 2.5, f"2 Straps ({tie_strands}-strand, Ch {int(45 * sts_per_cm)})", 0.0)])
        if cat in ("Dresses", "Skirts"):
            s_len = resolve_length_cm(m, cfg["length"], is_top=False)
            fs = SloperEngine.draft_skirt_panel(m, "Front", ease + 2.0, ease + 4.0, s_len, "A-Line", 0.0, sa_cm=0.0, on_fold=True)
            bs = SloperEngine.draft_skirt_panel(m, "Back", ease + 2.0, ease + 4.0, s_len, "A-Line", 0.0, sa_cm=0.0, on_fold=True)
            fs.name, fs.cut_qty, bs.name, bs.cut_qty = "Crochet Front Skirt", f"Crochet 1 ({yarn_strands}-strand)", "Crochet Back Skirt", f"Crochet 1 ({yarn_strands}-strand)"
            pieces.extend([fs, bs, SloperEngine.make_rect_support_piece("Crochet Waistband & Drawstring", m.waist + 35.0, 3.0, f"{tie_strands}-Strand Cord", 0.0)])
    res = GenerationResult(discipline="Crochet", style_title=f"Crochet {style}", pieces=pieces, seam_map_text="", viz_params={"discipline": "Crochet", "category": cat, "stitch_pattern": cfg["stitch_pattern"], "sts_per_10": cfg["sts_per_10"], "rows_per_10": cfg["rows_per_10"], "hook_mm": cfg["hook_mm"], "yarn_strands": yarn_strands, "tie_strands": tie_strands, "strap": strap, "fastening": fastening, "apex_to_apex": m.apex_to_apex, "fringe_cm": 0.0})
    recompute_result_tables_and_manifest(res)
    return res


def generate_macrame(m: BodyMeasurements, cfg: dict) -> GenerationResult:
    cat, style, strap, fastening, coverage = cfg["category"], cfg["style"], cfg["strap"], cfg["fastening"], cfg["coverage"]
    takeup = {"Alternating Square Knot Mesh (Open)": 3.8, "Dense Square Knot": 5.0, "Double Half Hitch (Clove Hitch)": 5.5, "Spiral / Half-Knot Sinnet": 4.5}.get(cfg["knot_type"], 4.2)
    pieces: List[PatternPiece] = []
    if cat == "Swimwear & Bikinis":
        if "Monokini" in style: pieces.extend(SloperEngine.draft_one_piece_swimsuit(m, style, coverage, neg_ease_pct=-0.04, sa_cm=0.0))
        else:
            if "Top" in style or "Set" in style:
                cup = SloperEngine.draft_bikini_cup(m, style, neg_ease_pct=-0.02, sa_cm=0.0); cup.name, cup.cut_qty = f"Macramé {style} Cup", "Knot 2 Cups"; pieces.append(cup)
            if "Bottoms" in style or "Set" in style:
                for b in SloperEngine.draft_underwear_bottoms(m, style, coverage, fastening, neg_ease_pct=-0.04, sa_cm=0.0):
                    b.name, b.cut_qty = f"Macramé {b.name}", "Knot Panel (+ Swim Lining)"; pieces.append(b)
        pieces.append(SloperEngine.make_rect_support_piece(f"Macramé Straps & Ties ({strap})", 110.0, 2.0, f"{cfg['tie_cords']} Cords/Tie ({fastening})", 0.0))
    else:
        if cat in ("Dresses", "Tops"):
            len_off = resolve_length_cm(m, cfg["length"], is_top=True) if cat == "Tops" else 0.0
            fb = SloperEngine.draft_bodice_front(m, 4.0, 6.0, "Halter", True, 0.0, sa_cm=0.0, on_fold=True, length_offset=len_off)
            bb = SloperEngine.draft_bodice_back(m, 4.0, 6.0, "Halter", True, 0.0, sa_cm=0.0, on_fold=True, length_offset=len_off)
            fb.name, fb.cut_qty, bb.name, bb.cut_qty = "Macramé Front Zone", "Knot 1 Front", "Macramé Back Zone", "Knot 1 Back"
            pieces.extend([fb, bb])
        if cat in ("Dresses", "Skirts"):
            fs = SloperEngine.draft_skirt_panel(m, "Front", 4.0, 6.0, resolve_length_cm(m, cfg["length"], is_top=False), "A-Line", 0.0, sa_cm=0.0, on_fold=True)
            fs.name, fs.cut_qty = "Macramé Skirt Zone", "Knot in the Round / Wrap"; pieces.append(fs)
        pieces.append(SloperEngine.make_rect_support_piece("Anchor Holding Cord", m.waist + 50.0 if cat == "Skirts" else m.neck_base + 60.0, 2.0, f"{cfg['tie_cords']} Anchor/Tie Cords", 0.0))
    res = GenerationResult(discipline="Macramé", style_title=f"Macramé {style}", pieces=pieces, seam_map_text="", viz_params={"discipline": "Macramé", "category": cat, "cord_mm": cfg["cord_mm"], "knot_type": cfg["knot_type"], "takeup": takeup, "fringe_cm": cfg["fringe_cm"], "auto_cords": cfg["auto_cords"], "manual_cords": cfg["manual_cords"], "knot_spacing": cfg["knot_spacing"], "tie_strands": cfg["tie_cords"], "strap": strap, "fastening": fastening, "apex_to_apex": m.apex_to_apex})
    recompute_result_tables_and_manifest(res)
    return res


def generate_hybrid_garment(m: BodyMeasurements, cfg: dict) -> GenerationResult:
    base, z_top, z_bot, z_slv = cfg["base"], cfg["zone_top"], cfg["zone_bot"], cfg["zone_slv"]
    fab = FABRIC_PROFILES[cfg["fabric"]]

    def make_zone_viz(craft_name: str) -> Dict[str, Any]:
        if craft_name == "Crochet": return {"discipline": "Crochet", "stitch_pattern": cfg["crochet_pattern"], "sts_per_10": 14.0, "rows_per_10": 10.0, "hook_mm": 4.0, "yarn_strands": 1}
        if craft_name == "Macramé": return {"discipline": "Macramé", "cord_mm": 3.0, "pair_spacing_cm": 1.6, "knot_spacing": 1.1, "knot_type": "Alternating Square Knot Mesh (Open)", "fringe_cm": 10.0, "working_cords": 22}
        return {"discipline": "Woven & Knit", "weave": fab["weave"]}

    def tag_zone(piece: PatternPiece, craft_name: str):
        piece.craft_override, piece.viz_override = craft_name, make_zone_viz(craft_name)
        if craft_name in ("Crochet", "Macramé"): piece.sa_cm, piece.cut_outline, piece.cut_qty = 0.0, list(piece.sew_outline), f"{craft_name} Zone Panel"
        piece.name = f"{piece.name} [{craft_name}]"

    pieces: List[PatternPiece] = []
    if "Bikini" in base:
        cup = SloperEngine.draft_bikini_cup(m, "Triangle Bikini", -0.10, 0.7); tag_zone(cup, z_top); pieces.append(cup)
        for b in SloperEngine.draft_underwear_bottoms(m, "Triangle Bikini Set", "Moderate / Bikini", "String Tie-Back + Tie-Sides", -0.12, 0.7):
            tag_zone(b, z_bot); pieces.append(b)
        pieces.extend(SloperEngine.generate_fastening_and_strap_pieces(m, "Spaghetti String Ties (Halter)", "String Tie-Back + Tie-Sides", True, True, 0.7))
    else:
        sa_top = 0.0 if z_top != "Woven & Knit" else 1.5
        fb = SloperEngine.draft_bodice_front(m, 4.0, 3.0, cfg["neckline"], cfg["sleeve"] == "Sleeveless", 0.0, sa_top, on_fold=True)
        bb = SloperEngine.draft_bodice_back(m, 4.0, 3.0, cfg["neckline"], cfg["sleeve"] == "Sleeveless", 0.0, sa_top, on_fold=False)
        for p in (fb, bb): tag_zone(p, z_top)
        pieces.extend([fb, bb])
        if cfg["sleeve"] != "Sleeveless":
            for s in SloperEngine.draft_sleeve(m, fb.seam_lengths.get("Front Armhole", 21.0) + bb.seam_lengths.get("Back Armhole", 21.0), cfg["sleeve"], 3.0, 0.0 if z_slv != "Woven & Knit" else 1.5):
                tag_zone(s, z_slv); pieces.append(s)
        if "Dress" in base:
            sa_bot = 0.0 if z_bot != "Woven & Knit" else 1.5
            s_len = resolve_length_cm(m, cfg["length"], is_top=False)
            for side, fold in [("Front", True), ("Back", False)]:
                sk = SloperEngine.draft_skirt_panel(m, side, 3.0, 6.0, s_len, cfg["silhouette"], 0.0, sa_bot, on_fold=fold, skirt_mod=cfg["skirt_mod"])
                tag_zone(sk, z_bot); pieces.append(sk)
    res = GenerationResult(discipline="Hybrid Multi-Craft", style_title=f"Hybrid {base} (Top:{z_top} / Bot:{z_bot})", pieces=pieces, seam_map_text="", viz_params={"discipline": "Hybrid Multi-Craft", "weave": fab["weave"], "strap": "Spaghetti String Ties (Halter)", "fastening": "String Tie-Back + Tie-Sides", "apex_to_apex": m.apex_to_apex, "fringe_cm": 10.0, "tie_strands": 2})
    recompute_result_tables_and_manifest(res)
    return res


def generate_accessory_garment(m: BodyMeasurements, a: AccessoryMeasurements, cfg: dict) -> GenerationResult:
    cat, style, craft = cfg["category"], cfg["style"], cfg["craft"]
    fab = FABRIC_PROFILES[cfg["fabric"]]
    sa_cm = 0.0 if craft in ("Crochet", "Macramé") else cfg["sa_cm"]
    neg_e = fab["neg_pct"] if fab["neg_pct"] < 0 else -0.10
    if cat == "Hand & Armwear": pieces = AccessoriesEngine.draft_hand_armwear(m, a, style, neg_ease=neg_e, sa_cm=min(sa_cm, 0.7))
    elif cat == "Legwear & Hosiery": pieces = AccessoriesEngine.draft_legwear(m, a, style, neg_ease=neg_e, sa_cm=min(sa_cm, 0.7))
    elif cat == "Outerwear & Capes": pieces = AccessoriesEngine.draft_outerwear_cape(m, a, style, sa_cm=sa_cm)
    elif cat == "Corsetry & Waist": pieces = AccessoriesEngine.draft_corset_and_harness(m, a, style, sa_cm=min(sa_cm, 1.2))
    elif cat == "Headwear & Bridal": pieces = AccessoriesEngine.draft_headwear_neckwear(m, a, style, sa_cm=min(sa_cm, 1.0))
    else: pieces = AccessoriesEngine.draft_pants_jumpsuit(m, a, style, ease_hip=4.0, sa_cm=sa_cm)

    if craft == "Crochet": vp = {"discipline": "Crochet", "stitch_pattern": cfg["crochet_pattern"], "sts_per_10": 16.0, "rows_per_10": 12.0, "hook_mm": 3.5, "yarn_strands": 1, "tie_strands": 2}
    elif craft == "Macramé": vp = {"discipline": "Macramé", "cord_mm": 2.5, "knot_type": "Alternating Square Knot Mesh (Open)", "takeup": 3.8, "fringe_cm": 6.0, "auto_cords": True, "manual_cords": 16, "knot_spacing": 1.0, "tie_strands": 4}
    else: vp = {"discipline": "Woven & Knit", "weave": fab["weave"], "fringe_cm": 0.0, "tie_strands": 1}

    res = GenerationResult(discipline=craft, style_title=f"{style} ({cat} — {craft})", pieces=pieces, seam_map_text="", viz_params=vp)
    recompute_result_tables_and_manifest(res)
    return res


def generate_performance_garment(m: BodyMeasurements, a: AccessoryMeasurements, cfg: dict) -> GenerationResult:
    cat, style, comp_pct, fab = cfg["category"], cfg["style"], COMPRESSION_LEVELS[cfg["compression"]], FABRIC_PROFILES[cfg["fabric"]]
    pieces = PerformanceEngine.draft_performance_garment(m, a, cat, style, comp_pct, cfg["mesh_yoke"], cfg["scrunch_back"], cfg["pockets"], cfg["sa_cm"])
    if pieces and not any(p.role for p in pieces): pieces[0].category, pieces[0].role = "Main", "accessory_main"
    res = GenerationResult(discipline="Performance & Activewear", style_title=f"{style} ({cat} | {cfg['compression']})", pieces=pieces, seam_map_text="", viz_params={"discipline": "Woven & Knit", "weave": fab["weave"], "fringe_cm": 0.0, "tie_strands": 1})
    recompute_result_tables_and_manifest(res)
    return res


# ==============================================================================
# 6. HYBRID PROCEDURAL ALPHA-TILE GENERATOR (WITH PER-PIECE COLOR/WEAVE OVERRIDE)
# ==============================================================================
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


# ==============================================================================
# 7A. EXPORTERS: DRAPEXD 3D-READY DXF (SEAM BADGES + V-DARTS), PRE-WRAPPED OBJ & PDF
# ==============================================================================
SEAM_BADGE_MAP = {
    "Front Shoulder": "[1] SHOULDER", "Back Shoulder": "[1] SHOULDER",
    "Front Side Seam": "[2] SIDE", "Back Side Seam": "[2] SIDE",
    "Front Skirt Side Seam": "[2B] SKIRT SIDE", "Back Skirt Side Seam": "[2B] SKIRT SIDE",
    "Front Waist (net)": "[3] WAIST", "Front Skirt Waist": "[3] WAIST",
    "Back Waist (net)": "[3B] BACK WAIST", "Back Skirt Waist": "[3B] BACK WAIST",
    "Front Armhole": "[4] ARMHOLE", "Back Armhole": "[4] ARMHOLE", "Sleeve Cap": "[4] CAP",
    "Princess Seam": "[5] PRINCESS", "Back Princess Seam": "[5B] BACK PRINCESS",
    "Front Inseam": "[6] INSEAM", "Back Inseam": "[6] INSEAM",
}


def layout_pieces(pieces: List[PatternPiece], gap_cm: float = 6.0, max_row_w: float = 140.0) -> List[Tuple[PatternPiece, float, float]]:
    placed, cur_x, cur_y, row_h = [], 2.0, 2.0, 0.0
    for p in pieces:
        pts = p.cut_outline if p.cut_outline else (p.effective_sew_outline or p.sew_outline)
        xs, ys = [pt[0] for pt in pts], [pt[1] for pt in pts]
        min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
        w, h = max_x - min_x, max_y - min_y
        if cur_x + w > max_row_w and cur_x > 2.0:
            cur_x, cur_y, row_h = 2.0, cur_y + row_h + gap_cm, 0.0
        placed.append((p, cur_x - min_x, cur_y - min_y))
        cur_x += w + gap_cm; row_h = max(row_h, h)
    return placed


def layout_pieces_drapexd_anatomical(pieces: List[PatternPiece], gap_cm: float = 8.0) -> List[Tuple[PatternPiece, float, float]]:
    front_top, front_bot, back_top, back_bot, extras = [], [], [], [], []
    for p in pieces:
        r = p.role or ""
        if r in ("front_bodice", "front_center_princess", "front_side_princess", "front_onepiece", "front_mesh_yoke", "cup", "bandeau"): front_top.append(p)
        elif r in ("front_skirt", "front_bottom", "front_pant"): front_bot.append(p)
        elif r in ("back_bodice", "back_center_princess", "back_side_princess", "back_onepiece"): back_top.append(p)
        elif r in ("back_skirt", "back_bottom", "back_pant"): back_bot.append(p)
        else: extras.append(p)

    if not (front_top or back_top or front_bot or back_bot):
        return layout_pieces(pieces, gap_cm=gap_cm, max_row_w=160.0)

    def bounds_of(piece: PatternPiece) -> Tuple[float, float, float, float]:
        pts = piece.effective_sew_outline or piece.sew_outline
        xs, ys = [pt[0] for pt in pts], [pt[1] for pt in pts]
        return min(xs), min(ys), max(xs), max(ys)

    def stack_row(plist: List[PatternPiece], start_x: float, start_y: float):
        out, cx, max_h = [], start_x, 0.0
        for pc in plist:
            mnx, mny, mxx, mxy = bounds_of(pc)
            out.append((pc, cx - mnx, start_y - mny))
            cx += (mxx - mnx) + gap_cm * 0.7
            max_h = max(max_h, mxy - mny)
        return out, max(start_x, cx - gap_cm * 0.7), max_h

    placed: List[Tuple[PatternPiece, float, float]] = []
    ft_pl, ft_max_x, ft_h = stack_row(front_top, 4.0, 4.0); placed.extend(ft_pl)
    fb_pl, fb_max_x, _ = stack_row(front_bot, 4.0, (4.0 + ft_h + gap_cm) if front_top else 4.0); placed.extend(fb_pl)
    back_x = max(ft_max_x, fb_max_x, 40.0) + gap_cm * 1.5
    bt_pl, bt_max_x, bt_h = stack_row(back_top, back_x, 4.0); placed.extend(bt_pl)
    bb_pl, bb_max_x, _ = stack_row(back_bot, back_x, (4.0 + bt_h + gap_cm) if back_top else 4.0); placed.extend(bb_pl)
    extra_x = max(bt_max_x, bb_max_x, back_x + 40.0) + gap_cm * 1.5
    placed.extend(stack_row(extras, extra_x, 4.0)[0])
    return placed


def export_dxf_aama(
    result: GenerationResult,
    filepath: str,
    net_for_drapexd: bool = True,
    unfold_for_3d: bool = False,
    shell_only: bool = False,
    anatomical_layout: bool = False,
    v_cut_darts: bool = False,
):
    MM_SCALE = 10.0
    doc = ezdxf.new("R2000")
    doc.header["$INSUNITS"], doc.header["$MEASUREMENT"] = 4, 1
    msp = doc.modelspace()
    for layer_num, color in [(1, 7), (2, 1), (4, 1), (6, 4), (7, 3), (8, 5), (13, 6), (14, 2), (15, 7)]:
        doc.layers.add(str(layer_num), color=color)

    raw_pieces = [p for p in result.pieces if (not shell_only or p.category == "Main")]
    if not raw_pieces: raw_pieces = list(result.pieces)

    # Keep original seam_index_ranges for edge-anchored seam-match badge placement
    export_pairs = [(unfold_piece_for_3d(p, v_cut_darts=v_cut_darts) if unfold_for_3d else p, p) for p in raw_pieces]
    placed = layout_pieces_drapexd_anatomical([ep for ep, _ in export_pairs], gap_cm=8.0) if anatomical_layout else layout_pieces([ep for ep, _ in export_pairs], gap_cm=8.0, max_row_w=160.0)
    orig_by_id = {id(ep): orig for ep, orig in export_pairs}

    for idx, (p, ox, oy) in enumerate(placed):
        orig_p = orig_by_id.get(id(p), p)
        blk_name = f"PIECE_{idx + 1}_{''.join(c for c in p.name if c.isalnum())[:16]}"
        blk = doc.blocks.new(name=blk_name)

        def tx(pt: Point2D) -> Point2D:
            return (pt[0] * MM_SCALE, -pt[1] * MM_SCALE)

        sew_eff = p.effective_sew_outline or p.sew_outline
        boundary = _dedupe_closed_ring(sew_eff if net_for_drapexd or not p.cut_outline else p.cut_outline)
        if len(boundary) >= 3:
            blk.add_lwpolyline([tx(pt) for pt in boundary], close=True, dxfattribs={"layer": "1"})
            for corner_pt in extract_corner_points(boundary, angle_thresh_deg=24.0):
                blk.add_point(tx(corner_pt), dxfattribs={"layer": "2"})

        if not net_for_drapexd and p.cut_outline:
            sew_ring = _dedupe_closed_ring(sew_eff)
            if len(sew_ring) >= 3:
                blk.add_lwpolyline([tx(pt) for pt in sew_ring], close=True, dxfattribs={"layer": "14"})

        for h_ring in p.computed_holes:
            hr = _dedupe_closed_ring(h_ring)
            if len(hr) >= 3: blk.add_lwpolyline([tx(pt) for pt in hr], close=True, dxfattribs={"layer": "1" if net_for_drapexd else "14"})
        if not net_for_drapexd:
            for ch_ring in p.computed_cut_holes:
                chr_clean = _dedupe_closed_ring(ch_ring)
                if len(chr_clean) >= 3: blk.add_lwpolyline([tx(pt) for pt in chr_clean], close=True, dxfattribs={"layer": "1"})

        for d in p.darts: blk.add_lwpolyline([tx(pt) for pt in d], close=False, dxfattribs={"layer": "8"})
        for il in p.internal_lines + p.hw_internal_lines: blk.add_lwpolyline([tx(pt) for pt in il], close=False, dxfattribs={"layer": "8"})
        for p0, p1, mv in p.pleat_lines:
            blk.add_line(tx(p0), tx(p1), dxfattribs={"layer": "8"})
            blk.add_text(mv, dxfattribs={"layer": "15", "height": 5.5, "insert": tx(((p0[0] + p1[0]) * 0.5, p0[1] + 2.0))})
        for cat in p.catenaries:
            c_pts, _ = solve_catenary_curve((cat.x1_cm, cat.y1_cm), (cat.x2_cm, cat.y2_cm), cat.sag_cm)
            blk.add_lwpolyline([tx(pt) for pt in c_pts], close=False, dxfattribs={"layer": "8"})
        for nx, ny, dx, dy in p.notches: blk.add_line(tx((nx, ny)), tx((nx + dx * 0.6, ny + dy * 0.6)), dxfattribs={"layer": "4"})
        for dh in p.drill_holes + p.hw_drill_holes: blk.add_point(tx(dh), dxfattribs={"layer": "13"})
        if p.grainline: blk.add_line(tx(p.grainline[0]), tx(p.grainline[1]), dxfattribs={"layer": "7"})
        if p.fold_line: blk.add_line(tx(p.fold_line[0]), tx(p.fold_line[1]), dxfattribs={"layer": "6"})

        xs, ys = [pt[0] for pt in boundary], [pt[1] for pt in boundary]
        cx, cy = (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5
        blk.add_text(f"{p.name} ({p.cut_qty})", dxfattribs={"layer": "15", "height": 9.5, "insert": tx((cx - 4.0, cy))})
        for hw in p.hardware: blk.add_text(f"HW: {hw.hw_type}", dxfattribs={"layer": "15", "height": 6.0, "insert": tx((hw.cx_cm, hw.cy_cm))})

        # Edge-Anchored Seam-Match Labels (Layer 15) for fast DrapeXD sewing
        if net_for_drapexd:
            for seam_name, (i0, i1) in orig_p.seam_index_ranges.items():
                badge = SEAM_BADGE_MAP.get(seam_name)
                if badge and 0 <= i0 < i1 < len(orig_p.sew_outline):
                    mid_pt = orig_p.sew_outline[(i0 + i1) // 2]
                    # Pull label slightly inward toward piece center
                    ix = mid_pt[0] + (cx - mid_pt[0]) * 0.16
                    iy = mid_pt[1] + (cy - mid_pt[1]) * 0.16
                    blk.add_text(badge, dxfattribs={"layer": "15", "height": 6.5, "insert": tx((ix, iy))})
                    if unfold_for_3d and orig_p.on_fold and abs(mid_pt[0]) > 1.0:
                        blk.add_text(badge, dxfattribs={"layer": "15", "height": 6.5, "insert": tx((-ix, iy))})

        msp.add_blockref(blk_name, (ox * MM_SCALE, -oy * MM_SCALE))

    doc.saveas(filepath)
    with open(os.path.splitext(filepath)[0] + "_seam_map.txt", "w", encoding="utf-8") as f:
        f.write(result.seam_map_text)


def export_companion_obj_wrapped(result: GenerationResult, m: BodyMeasurements, filepath: str):
    """
    Experimental Pre-Wrapped 3D Companion .OBJ Exporter (units: cm):
    Triangulates unfolded Main Shell pieces and wraps Front panels around +Z,
    Back panels around -Z, and Sleeves around ±X at shoulder height, with 2D pattern UVs (vt).
    """
    from shapely.ops import triangulate

    shell_pieces = [unfold_piece_for_3d(p, v_cut_darts=True) for p in result.pieces if p.category == "Main"]
    if not shell_pieces:
        shell_pieces = [unfold_piece_for_3d(p, v_cut_darts=True) for p in result.pieces]

    radius_torso = max(12.0, (m.full_bust / (2.0 * math.pi)) + 1.2)
    hps_y = m.waist_to_floor + m.front_waist_len  # High-point shoulder height from floor (cm)
    waist_y = m.waist_to_floor

    lines = [
        f"# Pre-Wrapped 3D Garment Companion OBJ — {result.style_title}",
        "# Units: Centimeters (cm) | Y-Up | Front = +Z, Back = -Z",
        "# Paired with DrapeXD 3D-Ready DXF for experimental CLO/3D garment import",
    ]
    v_offset = 1

    for p in shell_pieces:
        poly = build_piece_shapely_polygon(p)
        if poly.is_empty:
            continue
        tris = [t for t in triangulate(poly) if poly.contains(t.representative_point())]
        if not tris:
            continue

        role = p.role or ""
        is_back = "back" in role
        is_sleeve = "sleeve" in role
        is_lower = any(k in role for k in ("skirt", "bottom", "pant"))
        min_x, min_y, max_x, max_y = poly.bounds
        cx = (min_x + max_x) * 0.5
        y_top_world = waist_y if is_lower else hps_y

        def wrap_pt(x_cm: float, y_cm: float) -> Tuple[float, float, float]:
            lx = x_cm - cx
            wy = y_top_world - (y_cm - min_y)
            if is_sleeve:
                theta = lx / 6.5
                sx = (radius_torso + 7.0) + 6.5 * math.sin(theta)
                sz = 6.5 * math.cos(theta)
                return (sx, wy, sz)
            theta = lx / radius_torso
            if is_back:
                return (-radius_torso * math.sin(theta), wy, -radius_torso * math.cos(theta))
            return (radius_torso * math.sin(theta), wy, radius_torso * math.cos(theta))

        grp_name = "".join(c if c.isalnum() else "_" for c in p.name)
        lines.append(f"g {grp_name}")

        vert_map: Dict[Tuple[float, float], int] = {}
        local_verts: List[Tuple[float, float]] = []
        faces: List[Tuple[int, int, int]] = []

        for tri in tris:
            coords = list(tri.exterior.coords)[:3]
            f_idx = []
            for vx, vy in coords:
                key = (round(vx, 3), round(vy, 3))
                if key not in vert_map:
                    vert_map[key] = v_offset + len(local_verts)
                    local_verts.append((vx, vy))
                f_idx.append(vert_map[key])
            faces.append((f_idx[0], f_idx[1], f_idx[2]))

        for vx, vy in local_verts:
            wx, wy, wz = wrap_pt(vx, vy)
            lines.append(f"v {wx:.3f} {wy:.3f} {wz:.3f}")
        for vx, vy in local_verts:
            lines.append(f"vt {vx * 0.01:.4f} {-vy * 0.01:.4f}")
        for a_, b_, c_ in faces:
            lines.append(f"f {a_}/{a_} {b_}/{b_} {c_}/{c_}")
        v_offset += len(local_verts)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def _draw_piece_on_pdf(c: rl_canvas.Canvas, p: PatternPiece, ox_cm: float, oy_cm: float, page_h_mm: float, origin_x_mm: float, origin_y_mm: float):
    def to_pdf(pt: Point2D) -> Tuple[float, float]:
        return (((pt[0] + ox_cm) * 10.0 - origin_x_mm) * RL_MM, (page_h_mm - ((pt[1] + oy_cm) * 10.0 - origin_y_mm)) * RL_MM)

    def draw_poly(pts: List[Point2D], closed: bool = True):
        if len(pts) < 2: return
        path = c.beginPath(); path.moveTo(*to_pdf(pts[0]))
        for pt in pts[1:]: path.lineTo(*to_pdf(pt))
        if closed: path.close()
        c.drawPath(path, stroke=1, fill=0)

    sew_eff = p.effective_sew_outline or p.sew_outline
    c.setStrokeColorRGB(0.05, 0.05, 0.05); c.setLineWidth(1.0); c.setDash()
    draw_poly(p.cut_outline if p.cut_outline else sew_eff, True)
    for ch in p.computed_cut_holes: draw_poly(ch, True)
    if p.cut_outline:
        c.setStrokeColorRGB(0.1, 0.35, 0.8); c.setLineWidth(0.6); c.setDash(4, 3)
        draw_poly(sew_eff, True)
        for h in p.computed_holes: draw_poly(h, True)
    c.setStrokeColorRGB(0.8, 0.15, 0.15); c.setDash()
    for d in p.darts: draw_poly(d, False)
    c.setStrokeColorRGB(0.45, 0.2, 0.75)
    for p0, p1, mv in p.pleat_lines:
        c.setDash(3, 2) if mv == "V" else c.setDash()
        draw_poly([p0, p1], False)
    c.setStrokeColorRGB(0.65, 0.45, 0.05); c.setDash()
    for hl in p.hw_internal_lines: draw_poly(hl, False)
    for cat in p.catenaries:
        c_pts, _ = solve_catenary_curve((cat.x1_cm, cat.y1_cm), (cat.x2_cm, cat.y2_cm), cat.sag_cm)
        draw_poly(c_pts, False)
    for dh in p.hw_drill_holes: c.circle(*to_pdf(dh), 2.2, stroke=1, fill=0)
    if p.grainline: c.setStrokeColorRGB(0.1, 0.6, 0.25); draw_poly([p.grainline[0], p.grainline[1]], False)
    cx = (min(pt[0] for pt in sew_eff) + max(pt[0] for pt in sew_eff)) * 0.5
    cy = (min(pt[1] for pt in sew_eff) + max(pt[1] for pt in sew_eff)) * 0.5
    lx, ly = to_pdf((cx - 4.0, cy))
    c.setFillColorRGB(0.1, 0.1, 0.1); c.setFont("Helvetica-Bold", 8); c.drawString(lx, ly, p.name)
    c.setFont("Helvetica", 7); c.drawString(lx, ly - 10, p.cut_qty)


def export_pdf_a0(result: GenerationResult, filepath: str):
    w_mm, h_mm = 841.0, 1189.0
    c = rl_canvas.Canvas(filepath, pagesize=(w_mm * RL_MM, h_mm * RL_MM))
    c.setStrokeColorRGB(0, 0, 0); c.rect(20 * RL_MM, (h_mm - 70) * RL_MM, 50 * RL_MM, 50 * RL_MM)
    c.setFont("Helvetica-Bold", 9); c.drawString(22 * RL_MM, (h_mm - 45) * RL_MM, "5 cm x 5 cm"); c.drawString(22 * RL_MM, (h_mm - 56) * RL_MM, "TEST SQUARE")
    c.drawString(80 * RL_MM, (h_mm - 35) * RL_MM, f"{result.style_title} — 1:1 Scale A0 Plotter Sheet")
    for p, ox, oy in layout_pieces(result.pieces, gap_cm=4.0, max_row_w=78.0):
        _draw_piece_on_pdf(c, p, ox + 2.0, oy + 9.0, h_mm, 0.0, 0.0)
    c.showPage(); c.save()


def export_pdf_tiled(result: GenerationResult, filepath: str, paper: str = "US Letter"):
    w_mm, h_mm = (215.9, 279.4) if paper == "US Letter" else (210.0, 297.0)
    margin_mm = 12.0
    usable_w, usable_h = w_mm - 2 * margin_mm, h_mm - 2 * margin_mm
    placed = layout_pieces(result.pieces, gap_cm=4.0, max_row_w=100.0)
    max_x_mm, max_y_mm = 100.0, 100.0
    for p, ox, oy in placed:
        pts = p.cut_outline if p.cut_outline else (p.effective_sew_outline or p.sew_outline)
        max_x_mm = max(max_x_mm, (max(pt[0] for pt in pts) + ox + 4.0) * 10.0)
        max_y_mm = max(max_y_mm, (max(pt[1] for pt in pts) + oy + 10.0) * 10.0)
    cols, rows = max(1, math.ceil(max_x_mm / usable_w)), max(1, math.ceil(max_y_mm / usable_h))
    c = rl_canvas.Canvas(filepath, pagesize=(w_mm * RL_MM, h_mm * RL_MM))
    for r in range(rows):
        for col in range(cols):
            ox_mm, oy_mm = col * usable_w - margin_mm, r * usable_h - margin_mm
            c.saveState(); clip = c.beginPath(); clip.rect(margin_mm * RL_MM, margin_mm * RL_MM, usable_w * RL_MM, usable_h * RL_MM); c.clipPath(clip, stroke=1, fill=0)
            for p, px, py in placed: _draw_piece_on_pdf(c, p, px + 2.0, py + 8.0, h_mm, ox_mm, oy_mm)
            c.restoreState()
            c.setFont("Helvetica-Bold", 8); c.setFillColorRGB(0.2, 0.2, 0.2)
            c.drawString(margin_mm * RL_MM, 5 * RL_MM, f"{result.style_title} | Tile R{r+1}C{col+1} ({paper} 1:1)")
            if r == 0 and col == 0:
                c.setStrokeColorRGB(0, 0, 0); c.rect((margin_mm + 5) * RL_MM, (h_mm - margin_mm - 55) * RL_MM, 50 * RL_MM, 50 * RL_MM)
                c.drawString((margin_mm + 8) * RL_MM, (h_mm - margin_mm - 32) * RL_MM, "5x5 cm CAL")
            c.showPage()
    c.save()


# ==============================================================================
# 7B. PROJECT SAVE / LOAD JSON SERIALIZATION
# ==============================================================================
def serialize_piece(p: PatternPiece) -> Dict[str, Any]:
    return {
        "name": p.name, "category": p.category, "cut_qty": p.cut_qty, "on_fold": p.on_fold,
        "sew_outline": [[x, y] for x, y in p.sew_outline],
        "original_sew_outline": [[x, y] for x, y in p.original_sew_outline],
        "darts": [[[x, y] for x, y in d] for d in p.darts],
        "internal_lines": [[[x, y] for x, y in il] for il in p.internal_lines],
        "notches": [list(n) for n in p.notches],
        "drill_holes": [[x, y] for x, y in p.drill_holes],
        "notes": p.notes, "seam_lengths": p.seam_lengths,
        "seam_index_ranges": {k: list(v) for k, v in p.seam_index_ranges.items()},
        "role": p.role, "sa_cm": p.sa_cm, "grain_angle": p.grain_angle,
        "is_full_width": p.is_full_width, "craft_override": p.craft_override, "viz_override": p.viz_override,
        "color_override": p.color_override, "weave_override": p.weave_override,
        "cutouts": [asdict(c) for c in p.cutouts],
        "hardware": [asdict(h) for h in p.hardware],
        "catenaries": [asdict(ct) for ct in p.catenaries],
        "pleat_lines": [[list(p0), list(p1), mv] for p0, p1, mv in p.pleat_lines],
    }


def deserialize_piece(d: Dict[str, Any]) -> PatternPiece:
    p = PatternPiece(
        name=d["name"], category=d["category"], cut_qty=d["cut_qty"], on_fold=d["on_fold"],
        sew_outline=[(float(pt[0]), float(pt[1])) for pt in d["sew_outline"]],
        original_sew_outline=[(float(pt[0]), float(pt[1])) for pt in d.get("original_sew_outline", d["sew_outline"])],
        darts=[[(float(pt[0]), float(pt[1])) for pt in dt] for dt in d.get("darts", [])],
        internal_lines=[[(float(pt[0]), float(pt[1])) for pt in il] for il in d.get("internal_lines", [])],
        notches=[(float(n[0]), float(n[1]), float(n[2]), float(n[3])) for n in d.get("notches", [])],
        drill_holes=[(float(pt[0]), float(pt[1])) for pt in d.get("drill_holes", [])],
        notes=d.get("notes", ""), seam_lengths=d.get("seam_lengths", {}),
        seam_index_ranges={k: (int(v[0]), int(v[1])) for k, v in d.get("seam_index_ranges", {}).items()},
        role=d.get("role", ""), sa_cm=float(d.get("sa_cm", 1.5)), grain_angle=float(d.get("grain_angle", 0.0)),
        is_full_width=bool(d.get("is_full_width", False)), craft_override=d.get("craft_override"),
        viz_override=d.get("viz_override"),
        color_override=d.get("color_override"), weave_override=d.get("weave_override"),
        cutouts=[CutoutFeature(**c) for c in d.get("cutouts", [])],
        hardware=[HardwareAnchor(**h) for h in d.get("hardware", [])],
        catenaries=[CatenaryDrape(**ct) for ct in d.get("catenaries", [])],
        pleat_lines=[((float(pl[0][0]), float(pl[0][1])), (float(pl[1][0]), float(pl[1][1])), str(pl[2])) for pl in d.get("pleat_lines", [])],
    )
    recompute_piece_geometry(p)
    return p


def save_project_json(filepath: str, body: BodyMeasurements, acc: AccessoryMeasurements, ui_state: Dict[str, Any], result: GenerationResult):
    payload = {
        "schema_version": 3,
        "body_measurements_cm": asdict(body),
        "accessory_measurements_cm": asdict(acc),
        "ui_state": ui_state,
        "result": {
            "discipline": result.discipline,
            "style_title": result.style_title,
            "viz_params": result.viz_params,
            "pieces": [serialize_piece(p) for p in result.pieces],
        },
    }
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def load_project_json(filepath: str) -> Dict[str, Any]:
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    res_d = data["result"]
    pieces = [deserialize_piece(pd) for pd in res_d["pieces"]]
    res = GenerationResult(
        discipline=res_d["discipline"],
        style_title=res_d["style_title"],
        pieces=pieces,
        seam_map_text="",
        viz_params=res_d.get("viz_params", {}),
    )
    recompute_result_tables_and_manifest(res)
    data["deserialized_result"] = res
    return data
# ==============================================================================
# 8. INTERACTIVE 2D CAD VIEWPORT & PARAMETRIC CROQUIS ASSEMBLED VISUALIZER
# ==============================================================================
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


# ==============================================================================
# 9. MAIN PYQT6 APPLICATION WINDOW (FULL SUITE)
# ==============================================================================
SIZE_PRESETS_CM = {
    "US 2 (XS)": (80, 84, 70, 64, 90, 37, 146, 61),
    "US 6 (S/M)": (86, 92, 76, 70, 98, 39, 152, 64),
    "US 10 (M/L)": (91, 98, 82, 76, 104, 40.5, 158, 67),
    "US 14 (XL)": (98, 107, 89, 85, 113, 42.5, 165, 71),
    "US 18 (XXL)": (106, 117, 98, 96, 123, 44.5, 173, 75),
}


class GarmentCADWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Women's Parametric Garment, Accessories, Pole/Dance/Aerial, Crochet & Macramé CAD Studio")
        self.resize(1640, 980)
        self.current_result: Optional[GenerationResult] = None
        self._apply_dark_theme()
        self._build_ui()
        self._bind_shortcuts()
        self.generate_current_tab()

    def _apply_dark_theme(self):
        self.setStyleSheet("""
            QMainWindow, QWidget { background-color: #1e232a; color: #e2e8f0; font-family: 'Segoe UI'; font-size: 12px; }
            QGroupBox { border: 1px solid #334155; border-radius: 6px; margin-top: 8px; padding-top: 8px; font-weight: bold; color: #93c5fd; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
            QDoubleSpinBox, QSpinBox, QComboBox { background-color: #0f172a; border: 1px solid #475569; border-radius: 4px; padding: 3px; color: #f8fafc; }
            QPushButton { background-color: #2563eb; border: none; border-radius: 5px; padding: 5px 8px; font-weight: bold; color: white; }
            QPushButton:hover { background-color: #3b82f6; }
            QPushButton#primary3d { background-color: #059669; }
            QPushButton#primary3d:hover { background-color: #10b981; }
            QPushButton#secondary { background-color: #334155; }
            QPushButton#secondary:hover { background-color: #475569; }
            QPushButton#cutout { background-color: #be123c; }
            QPushButton#cutout:hover { background-color: #e11d48; }
            QPushButton#hardware { background-color: #b45309; }
            QPushButton#hardware:hover { background-color: #d97706; }
            QPushButton#accent { background-color: #7c3aed; }
            QPushButton#accent:hover { background-color: #8b5cf6; }
            QPushButton#toggle:checked { background-color: #059669; }
            QTabWidget::pane { border: 1px solid #334155; border-radius: 4px; }
            QTabBar::tab { background: #0f172a; padding: 6px 8px; border: 1px solid #334155; border-bottom: none; border-top-left-radius: 4px; border-top-right-radius: 4px; }
            QTabBar::tab:selected { background: #2563eb; color: white; font-weight: bold; }
            QTableWidget, QTextEdit { background-color: #0f172a; border: 1px solid #334155; color: #e2e8f0; }
            QHeaderView::section { background-color: #1e293b; color: #93c5fd; padding: 4px; border: 1px solid #334155; }
        """)

    def _bind_shortcuts(self):
        QShortcut(QKeySequence.StandardKey.Undo, self).activated.connect(self.canvas.undo)
        QShortcut(QKeySequence.StandardKey.Redo, self).activated.connect(self.canvas.redo)
        QShortcut(QKeySequence.StandardKey.Save, self).activated.connect(self.save_project)
        QShortcut(QKeySequence.StandardKey.Open, self).activated.connect(self.load_project)

    def _build_ui(self):
        central = QWidget(); self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)

        top_bar = QHBoxLayout()
        btn_gen = QPushButton("Generate / Reset"); btn_gen.clicked.connect(self.generate_current_tab)
        btn_save = QPushButton("Save Project"); btn_save.setObjectName("secondary"); btn_save.clicked.connect(self.save_project)
        btn_load = QPushButton("Load Project"); btn_load.setObjectName("secondary"); btn_load.clicked.connect(self.load_project)
        btn_dxf_3d = QPushButton("Export DXF (DrapeXD 3D-Ready)"); btn_dxf_3d.setObjectName("primary3d")
        btn_dxf_3d.clicked.connect(self.export_dxf_drapexd_3d)
        self.chk_v_darts = QCheckBox("V-Cut Darts"); self.chk_v_darts.setChecked(True)
        self.chk_v_darts.setToolTip("Notch darts directly out of perimeter for 2-click DrapeXD dart sewing")
        btn_obj_3d = QPushButton("Export 3D OBJ (Exp.)"); btn_obj_3d.setObjectName("accent"); btn_obj_3d.clicked.connect(self.export_obj_companion)
        btn_dxf_cut = QPushButton("DXF (Cut/SA)"); btn_dxf_cut.setObjectName("secondary"); btn_dxf_cut.clicked.connect(self.export_dxf_production)
        btn_pdf_a0 = QPushButton("A0 PDF"); btn_pdf_a0.setObjectName("secondary"); btn_pdf_a0.clicked.connect(self.export_a0)
        btn_pdf_tile = QPushButton("Tiled PDF"); btn_pdf_tile.setObjectName("secondary"); btn_pdf_tile.clicked.connect(self.export_tiled)
        self.chk_show_sa = QCheckBox("SA"); self.chk_show_sa.setChecked(True); self.chk_show_sa.stateChanged.connect(self._refresh_views)
        self.chk_show_support = QCheckBox("Support"); self.chk_show_support.setChecked(True); self.chk_show_support.stateChanged.connect(self._refresh_views)
        for w in (btn_gen, btn_save, btn_load, btn_dxf_3d, self.chk_v_darts, btn_obj_3d, btn_dxf_cut, btn_pdf_a0, btn_pdf_tile, self.chk_show_sa, self.chk_show_support):
            top_bar.addWidget(w)
        top_bar.addStretch(); root_layout.addLayout(top_bar)

        splitter = QSplitter(Qt.Orientation.Horizontal); root_layout.addWidget(splitter, 1)
        splitter.addWidget(self._build_measurements_panel())

        self.craft_tabs = QTabWidget()
        self.craft_tabs.addTab(self._build_woven_tab(), "1. Woven")
        self.craft_tabs.addTab(self._build_crochet_tab(), "2. Crochet")
        self.craft_tabs.addTab(self._build_macrame_tab(), "3. Macramé")
        self.craft_tabs.addTab(self._build_hybrid_tab(), "4. Hybrid")
        self.craft_tabs.addTab(self._build_accessories_tab(), "5. Access.")
        self.craft_tabs.addTab(self._build_performance_tab(), "6. Pole/Active")
        self.craft_tabs.currentChanged.connect(self.generate_current_tab)
        splitter.addWidget(self.craft_tabs)

        right_split = QSplitter(Qt.Orientation.Vertical)
        self.view_tabs = QTabWidget()
        self.view_tabs.addTab(self._build_cad_editor_tab(), "1. 2D Pattern Pieces (Interactive CAD + Customizer)")
        self.view_tabs.addTab(self._build_visualizer_tab(), "2. Assembled Garment Visualizer (Croquis + Density)")
        right_split.addWidget(self.view_tabs)

        self.out_tabs = QTabWidget()
        self.txt_manifest = QTextEdit(); self.txt_manifest.setReadOnly(True)
        self.tbl_craft = QTableWidget()
        self.txt_nesting = QTextEdit(); self.txt_nesting.setReadOnly(True)
        self.out_tabs.addTab(self.txt_manifest, "Seam, Physics & Hardware BOM")
        self.out_tabs.addTab(self.tbl_craft, "Pieces / Crochet / Macramé Table")
        self.out_tabs.addTab(self.txt_nesting, "Fabric Bolt Nesting & Yardage")
        right_split.addWidget(self.out_tabs); right_split.setSizes([640, 220])
        splitter.addWidget(right_split); splitter.setSizes([275, 395, 970])

    def _build_cad_editor_tab(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(4, 4, 4, 4); lay.setSpacing(4)

        # Row 1: Node Edit + Per-Piece Color/Sheer Overrides
        bar = QHBoxLayout()
        self.btn_edit_mode = QPushButton("Edit: ON"); self.btn_edit_mode.setObjectName("toggle"); self.btn_edit_mode.setCheckable(True); self.btn_edit_mode.setChecked(True)
        self.btn_edit_mode.toggled.connect(self._toggle_edit_mode)
        self.chk_snap = QCheckBox("Snap 0.5cm"); self.chk_snap.setChecked(True); self.chk_snap.stateChanged.connect(lambda: self.canvas.set_snap_grid(self.chk_snap.isChecked()))
        btn_undo, btn_redo, btn_reset = QPushButton("Undo"), QPushButton("Redo"), QPushButton("Reset Piece")
        for b in (btn_undo, btn_redo, btn_reset): b.setObjectName("secondary")

        self.cmb_piece_color = QComboBox(); self.cmb_piece_color.addItems(["Default (Global)"] + list(FIBER_COLORS.keys()))
        self.cmb_piece_weave = QComboBox(); self.cmb_piece_weave.addItems(PIECE_WEAVE_OVERRIDES)

        self.canvas = PatternCanvasView()
        btn_undo.clicked.connect(self.canvas.undo); btn_redo.clicked.connect(self.canvas.redo); btn_reset.clicked.connect(self.canvas.reset_selected_piece)
        self.cmb_piece_color.currentTextChanged.connect(self.canvas.set_piece_color_override)
        self.cmb_piece_weave.currentTextChanged.connect(self.canvas.set_piece_weave_override)
        self.canvas.pattern_edited.connect(self._on_canvas_pattern_edited)
        self.canvas.piece_selected.connect(self._sync_piece_override_controls)
        self.canvas.hud_updated.connect(self._on_hud_update); self.canvas.set_edit_mode(True)

        for item in (self.btn_edit_mode, self.chk_snap, btn_undo, btn_redo, btn_reset, QLabel("Piece Color:"), self.cmb_piece_color, QLabel("Weave:"), self.cmb_piece_weave):
            bar.addWidget(item)
        bar.addStretch(); lay.addLayout(bar)

        # Row 2: Cutouts + Catenary Chain/Cord Draping
        studio_bar = QHBoxLayout(); studio_bar.addWidget(QLabel("Cutout:"))
        self.cmb_cut_shape = QComboBox(); self.cmb_cut_shape.addItems(CUTOUT_SHAPES)
        self.sp_cut_w, self.sp_cut_h, self.sp_cut_ang = QDoubleSpinBox(), QDoubleSpinBox(), QDoubleSpinBox()
        self.sp_cut_w.setRange(1.5, 30.0); self.sp_cut_w.setValue(6.0); self.sp_cut_w.setPrefix("W:")
        self.sp_cut_h.setRange(1.5, 40.0); self.sp_cut_h.setValue(9.0); self.sp_cut_h.setPrefix("H:")
        self.sp_cut_ang.setRange(-180, 180); self.sp_cut_ang.setSuffix("°")
        btn_add_cut, btn_clr_cut = QPushButton("+ Cutout"), QPushButton("Clr")
        btn_add_cut.setObjectName("cutout"); btn_clr_cut.setObjectName("secondary")
        btn_add_cut.clicked.connect(lambda: self.canvas.add_cutout_to_selected(self.cmb_cut_shape.currentText(), self.sp_cut_w.value(), self.sp_cut_h.value(), self.sp_cut_ang.value(), "Bias Binding"))
        btn_clr_cut.clicked.connect(self.canvas.clear_cutouts_on_selected)

        self.cmb_cat_mat = QComboBox(); self.cmb_cat_mat.addItems(CATENARY_MATERIALS)
        self.sp_cat_sag = QDoubleSpinBox(); self.sp_cat_sag.setRange(1.0, 35.0); self.sp_cat_sag.setValue(7.0); self.sp_cat_sag.setPrefix("Sag:"); self.sp_cat_sag.setSuffix("cm")
        btn_add_cat, btn_clr_cat = QPushButton("+ Catenary"), QPushButton("Clr")
        btn_add_cat.setObjectName("accent"); btn_clr_cat.setObjectName("secondary")
        btn_add_cat.clicked.connect(lambda: self.canvas.add_catenary_to_selected(self.sp_cat_sag.value(), self.cmb_cat_mat.currentText()))
        btn_clr_cat.clicked.connect(self.canvas.clear_catenaries_on_selected)

        for item in (self.cmb_cut_shape, self.sp_cut_w, self.sp_cut_h, self.sp_cut_ang, btn_add_cut, btn_clr_cut, QLabel("| Drape:"), self.cmb_cat_mat, self.sp_cat_sag, btn_add_cat, btn_clr_cat):
            studio_bar.addWidget(item)
        studio_bar.addStretch(); lay.addLayout(studio_bar)

        # Row 3: Non-Fiber Hardware
        hw_bar = QHBoxLayout(); hw_bar.addWidget(QLabel("Hardware:"))
        self.cmb_hw_type = QComboBox(); self.cmb_hw_type.addItems(HARDWARE_TYPES)
        self.sp_hw_w, self.sp_hw_h, self.sp_hw_cnt = QDoubleSpinBox(), QDoubleSpinBox(), QSpinBox()
        self.sp_hw_w.setRange(1.0, 50.0); self.sp_hw_w.setValue(12.0); self.sp_hw_w.setPrefix("W:")
        self.sp_hw_h.setRange(1.0, 45.0); self.sp_hw_h.setValue(14.0); self.sp_hw_h.setPrefix("H:")
        self.sp_hw_cnt.setRange(2, 24); self.sp_hw_cnt.setValue(6); self.sp_hw_cnt.setPrefix("Qty:")
        self.cmb_hw_att = QComboBox(); self.cmb_hw_att.addItems(ATTACHMENT_MODES)
        btn_add_hw, btn_clr_hw = QPushButton("+ Hardware"), QPushButton("Clr")
        btn_add_hw.setObjectName("hardware"); btn_clr_hw.setObjectName("secondary")
        btn_add_hw.clicked.connect(lambda: self.canvas.add_hardware_to_selected(self.cmb_hw_type.currentText(), self.sp_hw_w.value(), self.sp_hw_h.value(), 0.0, self.sp_hw_cnt.value(), self.cmb_hw_att.currentText()))
        btn_clr_hw.clicked.connect(self.canvas.clear_hardware_on_selected)
        for item in (self.cmb_hw_type, self.sp_hw_w, self.sp_hw_h, self.sp_hw_cnt, self.cmb_hw_att, btn_add_hw, btn_clr_hw): hw_bar.addWidget(item)
        hw_bar.addStretch(); lay.addLayout(hw_bar)

        # Row 4: Dart Rotation + Edge/Trim/Pleat Modifiers + Bolt Yardage
        mod_bar = QHBoxLayout()
        self.cmb_dart_rot = QComboBox(); self.cmb_dart_rot.addItems(DART_ROTATION_TARGETS)
        btn_rot_dart = QPushButton("Rotate Dart"); btn_rot_dart.setObjectName("secondary")
        btn_rot_dart.clicked.connect(lambda: self.canvas.rotate_dart_on_selected(self.cmb_dart_rot.currentText()))

        self.cmb_trim_mod = QComboBox(); self.cmb_trim_mod.addItems(TRIM_MODIFIERS)
        btn_apply_trim = QPushButton("Apply Trim / Pleats"); btn_apply_trim.setObjectName("accent")
        btn_apply_trim.clicked.connect(lambda: self.canvas.apply_trim_to_selected(self.cmb_trim_mod.currentText()))

        self.cmb_bolt_w = QComboBox(); self.cmb_bolt_w.addItems(list(BOLT_WIDTHS_CM.keys())); self.cmb_bolt_w.setCurrentIndex(2)
        self.cmb_bolt_w.currentIndexChanged.connect(self._refresh_nesting_report)
        btn_calc_yard = QPushButton("Yardage Report"); btn_calc_yard.setObjectName("secondary")
        btn_calc_yard.clicked.connect(lambda: (self._refresh_nesting_report(), self.out_tabs.setCurrentIndex(2)))

        for item in (QLabel("Dart:"), self.cmb_dart_rot, btn_rot_dart, QLabel("| Trim:"), self.cmb_trim_mod, btn_apply_trim, QLabel("| Bolt:"), self.cmb_bolt_w, btn_calc_yard):
            mod_bar.addWidget(item)
        mod_bar.addStretch(); lay.addLayout(mod_bar)

        self.lbl_hud = QLabel("Click any piece to select • Drag Blue=Node, Gold=Fold/Hardware, Red=Cutout")
        self.lbl_hud.setStyleSheet("background-color: #0f172a; border: 1px solid #334155; border-radius: 4px; padding: 4px 8px; color: #80ed99; font-weight: bold;")
        lay.addWidget(self.lbl_hud); lay.addWidget(self.canvas, 1)
        return w

    def _sync_piece_override_controls(self, piece: Optional[PatternPiece]):
        if not piece: return
        self.cmb_piece_color.blockSignals(True)
        self.cmb_piece_color.setCurrentText(piece.color_override or "Default (Global)")
        self.cmb_piece_color.blockSignals(False)
        self.cmb_piece_weave.blockSignals(True)
        self.cmb_piece_weave.setCurrentText(piece.weave_override or "Default (Global)")
        self.cmb_piece_weave.blockSignals(False)

    def _toggle_edit_mode(self, checked: bool):
        self.btn_edit_mode.setText("Edit: ON" if checked else "Pan Mode"); self.canvas.set_edit_mode(checked)

    def _on_hud_update(self, text: str, has_warning: bool):
        self.lbl_hud.setStyleSheet(f"background-color: #0f172a; border: 1px solid #334155; border-radius: 4px; padding: 4px 8px; color: {'#fbbf24' if has_warning else '#80ed99'}; font-weight: bold;")
        self.lbl_hud.setText(text)

    def _on_canvas_pattern_edited(self):
        self._refresh_visualizer_only(); self._refresh_outputs()

    def _build_visualizer_tab(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(4, 4, 4, 4)
        bar = QHBoxLayout(); bar.addWidget(QLabel("Backdrop:"))
        self.cmb_backdrop = QComboBox(); self.cmb_backdrop.addItems(["Transparency Checkerboard", "Contrast Backing (Warm Tan)", "High-Contrast Dark Studio", "Light Studio"])
        self.cmb_backdrop.currentIndexChanged.connect(self._refresh_visualizer_only); bar.addWidget(self.cmb_backdrop)
        bar.addWidget(QLabel("Global Color:"))
        self.cmb_color = QComboBox(); self.cmb_color.addItems(list(FIBER_COLORS.keys()))
        self.cmb_color.currentIndexChanged.connect(self._refresh_visualizer_only); bar.addWidget(self.cmb_color)
        self.chk_croquis = QCheckBox("Show Parametric Body Croquis"); self.chk_croquis.setChecked(True)
        self.chk_croquis.stateChanged.connect(self._refresh_visualizer_only); bar.addWidget(self.chk_croquis)
        self.lbl_coverage = QLabel("Fiber Coverage: --%"); self.lbl_coverage.setStyleSheet("color: #80ed99; font-weight: bold; padding-left: 10px;")
        bar.addWidget(self.lbl_coverage); bar.addStretch(); lay.addLayout(bar)
        self.visualizer = AssembledVisualizerView(); lay.addWidget(self.visualizer, 1)
        return w

    def _build_measurements_panel(self) -> QWidget:
        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        container = QWidget(); lay = QVBoxLayout(container)
        grp_preset = QGroupBox("Body Size & Saved Profiles"); pf = QFormLayout(grp_preset)
        self.cmb_units = QComboBox(); self.cmb_units.addItems(["Centimeters (cm)", "Inches (in)"]); self.cmb_units.currentIndexChanged.connect(self._on_unit_change); self._last_unit_cm = True
        self.cmb_size = QComboBox(); self.cmb_size.addItems(list(SIZE_PRESETS_CM.keys())); self.cmb_size.setCurrentText("US 6 (S/M)"); self.cmb_size.currentTextChanged.connect(self._apply_size_preset)
        self.cmb_bust_mode = QComboBox(); self.cmb_bust_mode.addItems(["High + Full Bust (Recommended)", "Full Bust Only (Standard Block)"]); self.cmb_bust_mode.currentIndexChanged.connect(self._update_cup_readout)
        self.lbl_cup_info = QLabel("Cup Diff: 6.0 cm (B/C)"); self.lbl_cup_info.setStyleSheet("color: #80ed99; font-weight: bold;")
        pf.addRow("Units:", self.cmb_units); pf.addRow("Preset:", self.cmb_size); pf.addRow("Bust Fit:", self.cmb_bust_mode); pf.addRow("Cup:", self.lbl_cup_info)
        prof_row = QHBoxLayout()
        btn_sp = QPushButton("Save Profile"); btn_sp.setObjectName("secondary"); btn_sp.clicked.connect(self.save_body_profile)
        btn_lp = QPushButton("Load Profile"); btn_lp.setObjectName("secondary"); btn_lp.clicked.connect(self.load_body_profile)
        prof_row.addWidget(btn_sp); prof_row.addWidget(btn_lp); pf.addRow(prof_row)
        lay.addWidget(grp_preset)

        grp_m = QGroupBox("Women's Tailoring Measurements"); mf = QFormLayout(grp_m); self.m_spins: Dict[str, QDoubleSpinBox] = {}; d = BodyMeasurements()
        for key, label, val in [
            ("high_bust", "High Bust", d.high_bust), ("full_bust", "Full Bust", d.full_bust), ("underbust", "Underbust", d.underbust),
            ("waist", "Natural Waist", d.waist), ("high_hip", "High Hip", d.high_hip), ("full_hip", "Full Hip", d.full_hip),
            ("torso_girth", "Full Torso Girth", d.torso_girth), ("crotch_length", "Crotch Length", d.crotch_length), ("gusset_width", "Gusset Width", d.gusset_width),
            ("shoulder_width", "Shoulder Width", d.shoulder_width), ("across_front", "Across Front", d.across_front), ("across_back", "Across Back", d.across_back),
            ("apex_to_apex", "Apex-to-Apex", d.apex_to_apex), ("bust_depth", "Bust Point Depth", d.bust_depth), ("front_waist_len", "Front Waist Len", d.front_waist_len),
            ("back_waist_len", "Back Waist Len", d.back_waist_len), ("waist_to_hip", "Waist to Hip", d.waist_to_hip), ("waist_to_knee", "Waist to Knee", d.waist_to_knee),
            ("waist_to_floor", "Waist to Floor", d.waist_to_floor), ("arm_len", "Arm Length", d.arm_len), ("bicep", "Bicep", d.bicep), ("wrist", "Wrist", d.wrist), ("neck_base", "Neck Base", d.neck_base),
        ]:
            sp = QDoubleSpinBox(); sp.setRange(3.0, 240.0); sp.setDecimals(1); sp.setValue(val)
            if key in ("high_bust", "full_bust"): sp.valueChanged.connect(self._update_cup_readout)
            self.m_spins[key] = sp; mf.addRow(label + ":", sp)
        lay.addWidget(grp_m); lay.addStretch(); scroll.setWidget(container)
        return scroll

    def _build_woven_tab(self) -> QWidget:
        scroll = QScrollArea(); scroll.setWidgetResizable(True); w = QWidget(); lay = QVBoxLayout(w)
        grp = QGroupBox("Woven, Knit, Swimwear & Tailoring Studio"); f = QFormLayout(grp)
        self.w_cat, self.w_style = QComboBox(), QComboBox(); self.w_cat.addItems(list(WOVEN_STYLES.keys())); self.w_cat.currentTextChanged.connect(self._update_woven_styles)
        self.w_occ, self.w_fab = QComboBox(), QComboBox(); self.w_occ.addItems(list(WOVEN_OCCASIONS.keys())); self.w_fab.addItems(list(FABRIC_PROFILES.keys())); self.w_fab.setCurrentText("Cotton Poplin (Crisp Woven)")
        self.w_princess = QComboBox(); self.w_princess.addItems(PRINCESS_MODES)
        self.w_neck = QComboBox(); self.w_neck.addItems(["Scoop", "Crew", "V-Neck", "Sweetheart", "Square", "Boat", "Halter", "Cowl (Bias Drape)", "Strapless / Bandeau"])
        self.w_sleeve = QComboBox(); self.w_sleeve.addItems(ADVANCED_SLEEVES)
        self.w_len, self.w_skirt_mod, self.w_closure, self.w_strap, self.w_coverage = QComboBox(), QComboBox(), QComboBox(), QComboBox(), QComboBox()
        self.w_skirt_mod.addItems(SKIRT_MODIFIERS); self.w_strap.addItems(STRAP_OPTIONS); self.w_coverage.addItems(BOTTOM_COVERAGES)
        self.w_grain = QComboBox(); self.w_grain.addItems(["Straight Grain (0°)", "Cross-Grain (90°)", "True Bias (45°)"])
        self.w_sa, self.w_ease = QDoubleSpinBox(), QDoubleSpinBox()
        self.w_sa.setRange(0.0, 4.0); self.w_sa.setValue(1.5); self.w_sa.setSuffix(" cm"); self.w_ease.setRange(-15.0, 30.0); self.w_ease.setValue(0.0); self.w_ease.setSuffix(" cm")
        self.w_pockets = QCheckBox("Generate In-Seam Pocket Bags"); self.w_pockets.setChecked(True)
        for lbl, wdg in [("Category:", self.w_cat), ("Style:", self.w_style), ("Occasion:", self.w_occ), ("Fabric:", self.w_fab), ("Seam Structure:", self.w_princess), ("Neckline:", self.w_neck), ("Sleeve:", self.w_sleeve), ("Length:", self.w_len), ("Skirt / Hem Mod:", self.w_skirt_mod), ("Strap / Tie:", self.w_strap), ("Closure:", self.w_closure), ("Coverage:", self.w_coverage), ("Grain Angle:", self.w_grain), ("Seam Allow:", self.w_sa), ("Ease Adj:", self.w_ease), ("", self.w_pockets)]:
            f.addRow(lbl, wdg)
        lay.addWidget(grp); lay.addStretch(); scroll.setWidget(w); self._update_woven_styles("Dresses")
        return scroll

    def _build_crochet_tab(self) -> QWidget:
        scroll = QScrollArea(); scroll.setWidgetResizable(True); w = QWidget(); lay = QVBoxLayout(w)
        grp = QGroupBox("Crochet Stitch, Density & Thread Engine"); f = QFormLayout(grp)
        self.c_cat, self.c_style = QComboBox(), QComboBox(); self.c_cat.addItems(list(CROCHET_STYLES.keys())); self.c_cat.currentTextChanged.connect(self._update_crochet_styles)
        self.c_len, self.c_strap, self.c_fast, self.c_cov = QComboBox(), QComboBox(), QComboBox(), QComboBox()
        self.c_strap.addItems(STRAP_OPTIONS); self.c_fast.addItems(SWIM_INTIMATE_FASTENINGS); self.c_cov.addItems(BOTTOM_COVERAGES)
        self.c_pattern = QComboBox(); self.c_pattern.addItems(CROCHET_STITCH_PATTERNS); self.c_pattern.setCurrentIndex(2)
        self.c_sts, self.c_rows, self.c_hook, self.c_ease = QDoubleSpinBox(), QDoubleSpinBox(), QDoubleSpinBox(), QDoubleSpinBox()
        self.c_sts.setRange(4.0, 50.0); self.c_sts.setValue(14.0); self.c_rows.setRange(3.0, 50.0); self.c_rows.setValue(10.0)
        self.c_hook.setRange(1.5, 15.0); self.c_hook.setValue(4.0); self.c_ease.setRange(-8.0, 20.0); self.c_ease.setValue(4.0)
        self.c_yarn_strands, self.c_tie_strands = QSpinBox(), QSpinBox(); self.c_yarn_strands.setRange(1, 4); self.c_tie_strands.setRange(1, 6); self.c_tie_strands.setValue(2)
        for lbl, wdg in [("Category:", self.c_cat), ("Style:", self.c_style), ("Length:", self.c_len), ("Strap:", self.c_strap), ("Fastening:", self.c_fast), ("Coverage:", self.c_cov), ("Stitch Pattern:", self.c_pattern), ("Sts / 10cm:", self.c_sts), ("Rows / 10cm:", self.c_rows), ("Hook (mm):", self.c_hook), ("Yarn Strands:", self.c_yarn_strands), ("Tie Strands:", self.c_tie_strands), ("Ease (cm):", self.c_ease)]:
            f.addRow(lbl, wdg)
        lay.addWidget(grp); lay.addStretch(); scroll.setWidget(w); self._update_crochet_styles("Dresses")
        return scroll

    def _build_macrame_tab(self) -> QWidget:
        scroll = QScrollArea(); scroll.setWidgetResizable(True); w = QWidget(); lay = QVBoxLayout(w)
        grp = QGroupBox("Macramé Knot, Cord Count & Density Engine"); f = QFormLayout(grp)
        self.mac_cat, self.mac_style = QComboBox(), QComboBox(); self.mac_cat.addItems(list(MACRAME_STYLES.keys())); self.mac_cat.currentTextChanged.connect(self._update_macrame_styles)
        self.mac_len, self.mac_strap, self.mac_fast, self.mac_cov = QComboBox(), QComboBox(), QComboBox(), QComboBox()
        self.mac_strap.addItems(STRAP_OPTIONS); self.mac_fast.addItems(SWIM_INTIMATE_FASTENINGS); self.mac_cov.addItems(BOTTOM_COVERAGES)
        self.mac_cord = QDoubleSpinBox(); self.mac_cord.setRange(1.0, 12.0); self.mac_cord.setValue(3.0); self.mac_cord.setSuffix(" mm")
        self.mac_knot = QComboBox(); self.mac_knot.addItems(["Alternating Square Knot Mesh (Open)", "Dense Square Knot", "Double Half Hitch (Clove Hitch)", "Spiral / Half-Knot Sinnet"])
        self.mac_auto_cords = QCheckBox("Auto Working Cord Count"); self.mac_auto_cords.setChecked(True)
        self.mac_auto_cords.stateChanged.connect(lambda: self.mac_manual_cords.setEnabled(not self.mac_auto_cords.isChecked()))
        self.mac_manual_cords = QSpinBox(); self.mac_manual_cords.setRange(4, 120); self.mac_manual_cords.setSingleStep(2); self.mac_manual_cords.setValue(24); self.mac_manual_cords.setEnabled(False)
        self.mac_spacing = QDoubleSpinBox(); self.mac_spacing.setRange(0.5, 2.5); self.mac_spacing.setSingleStep(0.1); self.mac_spacing.setValue(1.1); self.mac_spacing.setSuffix("x")
        self.mac_tie_cords = QSpinBox(); self.mac_tie_cords.setRange(2, 12); self.mac_tie_cords.setValue(4)
        self.mac_fringe = QDoubleSpinBox(); self.mac_fringe.setRange(0.0, 40.0); self.mac_fringe.setValue(10.0); self.mac_fringe.setSuffix(" cm")
        for lbl, wdg in [("Category:", self.mac_cat), ("Style:", self.mac_style), ("Length:", self.mac_len), ("Strap:", self.mac_strap), ("Fastening:", self.mac_fast), ("Coverage:", self.mac_cov), ("Cord Dia:", self.mac_cord), ("Knot Type:", self.mac_knot), ("", self.mac_auto_cords), ("Manual Cords:", self.mac_manual_cords), ("Knot Spacing:", self.mac_spacing), ("Tie Cords:", self.mac_tie_cords), ("Fringe Len:", self.mac_fringe)]:
            f.addRow(lbl, wdg)
        lay.addWidget(grp); lay.addStretch(); scroll.setWidget(w); self._update_macrame_styles("Dresses")
        return scroll

    def _build_hybrid_tab(self) -> QWidget:
        scroll = QScrollArea(); scroll.setWidgetResizable(True); w = QWidget(); lay = QVBoxLayout(w)
        grp = QGroupBox("Hybrid Multi-Craft Studio (Mix Crafts by Zone)"); f = QFormLayout(grp)
        crafts = ["Woven & Knit", "Crochet", "Macramé"]
        self.h_base = QComboBox(); self.h_base.addItems(HYBRID_GARMENT_BASES)
        self.h_z_top = QComboBox(); self.h_z_top.addItems(crafts); self.h_z_top.setCurrentText("Crochet")
        self.h_z_bot = QComboBox(); self.h_z_bot.addItems(crafts); self.h_z_bot.setCurrentText("Woven & Knit")
        self.h_z_slv = QComboBox(); self.h_z_slv.addItems(crafts); self.h_z_slv.setCurrentText("Macramé")
        self.h_fab = QComboBox(); self.h_fab.addItems(list(FABRIC_PROFILES.keys())); self.h_fab.setCurrentText("Silk Charmeuse / Satin (Drapey)")
        self.h_c_pat = QComboBox(); self.h_c_pat.addItems(CROCHET_STITCH_PATTERNS); self.h_c_pat.setCurrentIndex(2)
        self.h_neck = QComboBox(); self.h_neck.addItems(["Scoop", "V-Neck", "Sweetheart", "Halter", "Cowl (Bias Drape)"])
        self.h_sleeve = QComboBox(); self.h_sleeve.addItems(ADVANCED_SLEEVES); self.h_sleeve.setCurrentText("Bell")
        self.h_len = QComboBox(); self.h_len.addItems(["Mini", "Knee", "Midi", "Maxi"]); self.h_len.setCurrentText("Midi")
        self.h_sil = QComboBox(); self.h_sil.addItems(["A-Line", "Straight", "Half-Circle", "Mermaid", "Gathered / Dirndl"])
        self.h_smod = QComboBox(); self.h_smod.addItems(SKIRT_MODIFIERS)
        for lbl, wdg in [("Base:", self.h_base), ("Top Craft:", self.h_z_top), ("Bottom Craft:", self.h_z_bot), ("Sleeve Craft:", self.h_z_slv), ("Fabric:", self.h_fab), ("Crochet Stitch:", self.h_c_pat), ("Neckline:", self.h_neck), ("Sleeve:", self.h_sleeve), ("Length:", self.h_len), ("Silhouette:", self.h_sil), ("Hem Mod:", self.h_smod)]:
            f.addRow(lbl, wdg)
        lay.addWidget(grp); lay.addStretch(); scroll.setWidget(w)
        return scroll

    def _build_accessories_tab(self) -> QWidget:
        scroll = QScrollArea(); scroll.setWidgetResizable(True); w = QWidget(); lay = QVBoxLayout(w)
        grp_cfg = QGroupBox("Accessories & Full-Body Apparel Studio"); f = QFormLayout(grp_cfg)
        self.a_cat, self.a_style = QComboBox(), QComboBox(); self.a_cat.addItems(list(ACCESSORY_STYLES.keys()))
        self.a_craft = QComboBox(); self.a_craft.addItems(["Woven & Knit", "Crochet", "Macramé"])
        self.a_fab = QComboBox(); self.a_fab.addItems(list(FABRIC_PROFILES.keys())); self.a_fab.setCurrentText("Spandex / Lycra (4-Way, -16% Ease)")
        self.a_c_pat = QComboBox(); self.a_c_pat.addItems(CROCHET_STITCH_PATTERNS); self.a_c_pat.setCurrentIndex(1)
        self.a_sa = QDoubleSpinBox(); self.a_sa.setRange(0.0, 3.0); self.a_sa.setValue(1.0); self.a_sa.setSuffix(" cm")
        f.addRow("Category:", self.a_cat); f.addRow("Style:", self.a_style); f.addRow("Craft Engine:", self.a_craft)
        f.addRow("Fabric / Stretch:", self.a_fab); f.addRow("Crochet Stitch:", self.a_c_pat); f.addRow("Seam Allow:", self.a_sa)
        lay.addWidget(grp_cfg)

        grp_am = QGroupBox("Accessory, Leg & Corset Measurements (cm)"); af = QFormLayout(grp_am)
        self.a_spins: Dict[str, Any] = {}; ad = AccessoryMeasurements()
        for key, label, val, mn, mx in [
            ("palm_girth", "Palm Girth (Gloves)", ad.palm_girth, 12.0, 30.0), ("middle_finger_len", "Middle Finger Len", ad.middle_finger_len, 5.0, 12.0),
            ("forearm_girth", "Forearm Girth", ad.forearm_girth, 16.0, 42.0), ("glove_len_from_wrist", "Glove Len Above Wrist", ad.glove_len_from_wrist, 10.0, 56.0),
            ("thigh_girth", "Thigh Girth", ad.thigh_girth, 36.0, 90.0), ("knee_girth", "Knee Girth", ad.knee_girth, 26.0, 60.0),
            ("calf_girth", "Calf Girth", ad.calf_girth, 24.0, 60.0), ("ankle_girth", "Ankle Girth", ad.ankle_girth, 16.0, 36.0),
            ("inseam_len", "Inseam Length", ad.inseam_len, 50.0, 100.0), ("crotch_depth", "Crotch Depth", ad.crotch_depth, 20.0, 40.0),
            ("head_circ", "Head Circumference", ad.head_circ, 48.0, 66.0), ("crown_depth", "Head Crown Depth", ad.crown_depth, 14.0, 26.0),
            ("brim_width", "Hat Brim Width", ad.brim_width, 4.0, 22.0), ("cape_len", "Cape / Train Len", ad.cape_len, 30.0, 220.0),
            ("veil_len", "Bridal Veil Length", ad.veil_len, 40.0, 320.0), ("waist_reduction", "Corset Reduction", ad.waist_reduction, 0.0, 18.0),
        ]:
            sp = QDoubleSpinBox(); sp.setRange(mn, mx); sp.setDecimals(1); sp.setValue(val)
            self.a_spins[key] = sp; af.addRow(label + ":", sp)
        sp_cp = QSpinBox(); sp_cp.setRange(6, 12); sp_cp.setSingleStep(2); sp_cp.setValue(ad.corset_panels); sp_cp.setSuffix(" panels")
        self.a_spins["corset_panels"] = sp_cp; af.addRow("Corset Panel Count:", sp_cp)
        lay.addWidget(grp_am); lay.addStretch(); scroll.setWidget(w)
        self.a_cat.currentTextChanged.connect(self._update_accessory_styles); self._update_accessory_styles("Hand & Armwear")
        return scroll

    def _build_performance_tab(self) -> QWidget:
        scroll = QScrollArea(); scroll.setWidgetResizable(True); w = QWidget(); lay = QVBoxLayout(w)
        grp = QGroupBox("Pole, Dance, Aerial & Activewear Studio"); f = QFormLayout(grp)
        self.p_cat, self.p_style = QComboBox(), QComboBox(); self.p_cat.addItems(list(PERFORMANCE_STYLES.keys()))
        self.p_comp = QComboBox(); self.p_comp.addItems(list(COMPRESSION_LEVELS.keys())); self.p_comp.setCurrentIndex(2)
        self.p_fab = QComboBox(); self.p_fab.addItems(list(FABRIC_PROFILES.keys())); self.p_fab.setCurrentText("Swimwear Tricot / Nylon-Spandex (4-Way, -18% Ease)")
        self.p_sa = QDoubleSpinBox(); self.p_sa.setRange(0.0, 1.5); self.p_sa.setValue(0.6); self.p_sa.setSuffix(" cm")
        self.p_mesh_yoke = QCheckBox("Split Upper Chest Into Illusion Power-Mesh Yoke"); self.p_mesh_yoke.setChecked(True)
        self.p_scrunch = QCheckBox("Center-Back Scrunch / Ruched Elastic Seam"); self.p_scrunch.setChecked(True)
        self.p_pockets = QCheckBox("Add Side-Thigh Compression Phone Pockets"); self.p_pockets.setChecked(True)
        for lbl, wdg in [("Discipline:", self.p_cat), ("Style:", self.p_style), ("Compression:", self.p_comp), ("Fabric:", self.p_fab), ("Seam Allow:", self.p_sa), ("", self.p_mesh_yoke), ("", self.p_scrunch), ("", self.p_pockets)]:
            f.addRow(lbl, wdg)
        lay.addWidget(grp); lay.addStretch(); scroll.setWidget(w)
        self.p_cat.currentTextChanged.connect(self._update_performance_styles); self._update_performance_styles("Pole Wear")
        return scroll

    # --- UI Helpers ---
    def _update_performance_styles(self, cat: str):
        self.p_style.clear(); self.p_style.addItems(PERFORMANCE_STYLES[cat])
        self.p_comp.setCurrentIndex(2 if cat in ("Pole Wear", "Aerial & Acro") else (0 if cat == "Dance & Lyrical" else 1))

    def _update_accessory_styles(self, cat: str):
        self.a_style.clear(); self.a_style.addItems(ACCESSORY_STYLES[cat])
        if cat == "Hand & Armwear": self.a_fab.setCurrentText("Spandex / Lycra (4-Way, -16% Ease)"); self.a_sa.setValue(0.6)
        elif cat == "Legwear & Hosiery": self.a_fab.setCurrentText("Stretch Lace / Power Mesh (-12% Ease)"); self.a_sa.setValue(0.7)
        elif cat == "Corsetry & Waist": self.a_fab.setCurrentText("Denim / Canvas / Coutil (Heavy Woven)"); self.a_sa.setValue(1.2)
        elif cat in ("Outerwear & Capes", "Pants & Full-Body"): self.a_fab.setCurrentText("Wool Suiting / Crepe (Structured)"); self.a_sa.setValue(1.5)
        else: self.a_fab.setCurrentText("Silk Charmeuse / Satin (Drapey)"); self.a_sa.setValue(1.0)

    def _update_woven_styles(self, cat: str):
        self.w_style.clear(); self.w_style.addItems(WOVEN_STYLES[cat])
        is_si = cat in ("Swimwear & Bikinis", "Underwear & Intimates")
        self.w_closure.clear(); self.w_closure.addItems(SWIM_INTIMATE_FASTENINGS if is_si else GARMENT_CLOSURES)
        self.w_strap.setEnabled(is_si); self.w_coverage.setEnabled(is_si)
        self.w_neck.setEnabled(not is_si); self.w_sleeve.setEnabled(not is_si); self.w_len.setEnabled(not is_si)
        self.w_pockets.setEnabled(not is_si); self.w_princess.setEnabled(cat in ("Dresses", "Tops")); self.w_skirt_mod.setEnabled(cat in ("Dresses", "Skirts"))
        if cat == "Swimwear & Bikinis": self.w_fab.setCurrentText("Swimwear Tricot / Nylon-Spandex (4-Way, -18% Ease)"); self.w_occ.setCurrentText("Beach / Resort / Swim"); self.w_sa.setValue(0.8)
        elif cat == "Underwear & Intimates": self.w_fab.setCurrentText("Cotton Jersey (2-Way Knit, -8% Ease)"); self.w_occ.setCurrentText("Loungewear / Intimates"); self.w_sa.setValue(0.7)
        else:
            self.w_sa.setValue(1.5); self.w_len.clear()
            self.w_len.addItems(["Bralette / Crop", "Natural Waist", "High-Hip", "Low-Hip", "Tunic"] if cat == "Tops" else ["Micro-Mini", "Mini", "Knee", "Midi", "Maxi", "Floor / Gala"])
            self.w_len.setCurrentText("High-Hip" if cat == "Tops" else "Knee")

    def _update_crochet_styles(self, cat: str):
        self.c_style.clear(); self.c_style.addItems(CROCHET_STYLES[cat])
        is_si = cat in ("Swimwear & Bikinis", "Underwear & Intimates")
        self.c_strap.setEnabled(is_si); self.c_fast.setEnabled(is_si); self.c_cov.setEnabled(is_si); self.c_len.setEnabled(not is_si)
        self.c_len.clear(); self.c_len.addItems(["Bralette / Crop", "Natural Waist", "High-Hip", "Tunic"] if cat == "Tops" else ["Mini", "Knee", "Midi", "Maxi"])

    def _update_macrame_styles(self, cat: str):
        self.mac_style.clear(); self.mac_style.addItems(MACRAME_STYLES[cat])
        is_s = cat == "Swimwear & Bikinis"
        self.mac_strap.setEnabled(is_s); self.mac_fast.setEnabled(is_s); self.mac_cov.setEnabled(is_s); self.mac_len.setEnabled(not is_s)
        self.mac_len.clear(); self.mac_len.addItems(["Bralette / Crop", "Natural Waist", "High-Hip"] if cat == "Tops" else ["Micro-Mini", "Mini", "Knee"])

    def _on_unit_change(self):
        to_cm = self.cmb_units.currentIndex() == 0
        if to_cm == self._last_unit_cm: return
        factor = 2.54 if to_cm else (1.0 / 2.54)
        for sp in self.m_spins.values(): sp.blockSignals(True); sp.setValue(sp.value() * factor); sp.blockSignals(False)
        self._last_unit_cm = to_cm; self._update_cup_readout()

    def _apply_size_preset(self, label: str):
        hb, fb, ub, w, h, sh, tg, cl = SIZE_PRESETS_CM[label]
        factor = 1.0 if self._last_unit_cm else (1.0 / 2.54)
        for k, v in [("high_bust", hb), ("full_bust", fb), ("underbust", ub), ("waist", w), ("full_hip", h), ("shoulder_width", sh), ("torso_girth", tg), ("crotch_length", cl)]:
            self.m_spins[k].setValue(v * factor)
        self._update_cup_readout()

    def _read_measurements(self) -> BodyMeasurements:
        factor = 1.0 if self._last_unit_cm else 2.54
        return BodyMeasurements(bust_mode=self.cmb_bust_mode.currentText(), **{k: sp.value() * factor for k, sp in self.m_spins.items()})

    def _apply_measurements_cm(self, body_dict: Dict[str, Any], acc_dict: Optional[Dict[str, Any]] = None):
        factor = 1.0 if self._last_unit_cm else (1.0 / 2.54)
        if "bust_mode" in body_dict: self.cmb_bust_mode.setCurrentText(body_dict["bust_mode"])
        for k, sp in self.m_spins.items():
            if k in body_dict: sp.blockSignals(True); sp.setValue(float(body_dict[k]) * factor); sp.blockSignals(False)
        if acc_dict:
            for k, sp in self.a_spins.items():
                if k in acc_dict: sp.blockSignals(True); sp.setValue(int(acc_dict[k]) if isinstance(sp, QSpinBox) else float(acc_dict[k])); sp.blockSignals(False)
        self._update_cup_readout()

    def _read_accessory_measurements(self) -> AccessoryMeasurements:
        return AccessoryMeasurements(**{k: sp.value() for k, sp in self.a_spins.items()})

    def _update_cup_readout(self):
        m = self._read_measurements(); self.lbl_cup_info.setText(f"Cup Diff: {m.cup_diff_cm:.1f} cm ({m.estimated_cup_label})")

    def _capture_ui_state(self) -> Dict[str, Any]:
        return {
            "active_tab": self.craft_tabs.currentIndex(), "color": self.cmb_color.currentText(),
            "backdrop": self.cmb_backdrop.currentText(), "show_sa": self.chk_show_sa.isChecked(),
            "show_support": self.chk_show_support.isChecked(), "show_croquis": self.chk_croquis.isChecked(),
        }

    # --- Save / Load Project & Body Profiles ---
    def save_project(self):
        if not self.current_result: return
        path, _ = QFileDialog.getSaveFileName(self, "Save Garment CAD Project", "garment_project.json", "CAD Project (*.json)")
        if path:
            save_project_json(path, self._read_measurements(), self._read_accessory_measurements(), self._capture_ui_state(), self.current_result)
            QMessageBox.information(self, "Project Saved", f"Saved full workspace to:\n{path}")

    def load_project(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load Garment CAD Project", "", "CAD Project (*.json)")
        if not path: return
        try:
            data = load_project_json(path)
            self._apply_measurements_cm(data.get("body_measurements_cm", {}), data.get("accessory_measurements_cm"))
            ui = data.get("ui_state", {})
            if "active_tab" in ui:
                self.craft_tabs.blockSignals(True); self.craft_tabs.setCurrentIndex(int(ui["active_tab"])); self.craft_tabs.blockSignals(False)
            if "color" in ui: self.cmb_color.setCurrentText(ui["color"])
            if "backdrop" in ui: self.cmb_backdrop.setCurrentText(ui["backdrop"])
            if "show_croquis" in ui: self.chk_croquis.setChecked(bool(ui["show_croquis"]))
            self.current_result = data["deserialized_result"]
            self._refresh_views(reset_history=True); self._refresh_outputs()
            QMessageBox.information(self, "Project Loaded", f"Restored project:\n{self.current_result.style_title}")
        except Exception as exc:
            QMessageBox.critical(self, "Load Error", f"Could not load project file:\n{exc}")

    def save_body_profile(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Body Measurement Profile", "body_profile.json", "Profile (*.json)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"body_measurements_cm": asdict(self._read_measurements()), "accessory_measurements_cm": asdict(self._read_accessory_measurements())}, f, indent=2)
            QMessageBox.information(self, "Profile Saved", f"Saved body & accessory measurements to:\n{path}")

    def load_body_profile(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load Body Measurement Profile", "", "Profile (*.json)")
        if not path: return
        try:
            with open(path, "r", encoding="utf-8") as f: data = json.load(f)
            self._apply_measurements_cm(data.get("body_measurements_cm", {}), data.get("accessory_measurements_cm"))
            self.generate_current_tab()
        except Exception as exc:
            QMessageBox.critical(self, "Profile Error", f"Could not load body profile:\n{exc}")

    def generate_current_tab(self):
        m = self._read_measurements()
        idx = self.craft_tabs.currentIndex()
        if idx == 0:
            grain_map = {"Straight Grain (0°)": 0.0, "Cross-Grain (90°)": 90.0, "True Bias (45°)": 45.0}
            self.current_result = generate_woven_knit(m, {
                "occasion": self.w_occ.currentText(), "fabric": self.w_fab.currentText(), "category": self.w_cat.currentText(),
                "style": self.w_style.currentText(), "neckline": self.w_neck.currentText(), "sleeve": self.w_sleeve.currentText(),
                "length": self.w_len.currentText(), "closure": self.w_closure.currentText(), "strap": self.w_strap.currentText(),
                "coverage": self.w_coverage.currentText(), "grain_angle": grain_map[self.w_grain.currentText()],
                "sa_cm": self.w_sa.value(), "custom_ease": self.w_ease.value(), "pockets": self.w_pockets.isChecked(),
                "princess_mode": self.w_princess.currentText(), "skirt_mod": self.w_skirt_mod.currentText(),
            })
        elif idx == 1:
            self.current_result = generate_crochet(m, {
                "category": self.c_cat.currentText(), "style": self.c_style.currentText(), "length": self.c_len.currentText(),
                "strap": self.c_strap.currentText(), "fastening": self.c_fast.currentText(), "coverage": self.c_cov.currentText(),
                "stitch_pattern": self.c_pattern.currentText(), "sts_per_10": self.c_sts.value(), "rows_per_10": self.c_rows.value(),
                "hook_mm": self.c_hook.value(), "yarn_strands": self.c_yarn_strands.value(), "tie_strands": self.c_tie_strands.value(), "ease_cm": self.c_ease.value(),
            })
        elif idx == 2:
            self.current_result = generate_macrame(m, {
                "category": self.mac_cat.currentText(), "style": self.mac_style.currentText(), "length": self.mac_len.currentText(),
                "strap": self.mac_strap.currentText(), "fastening": self.mac_fast.currentText(), "coverage": self.mac_cov.currentText(),
                "cord_mm": self.mac_cord.value(), "knot_type": self.mac_knot.currentText(), "auto_cords": self.mac_auto_cords.isChecked(),
                "manual_cords": self.mac_manual_cords.value(), "knot_spacing": self.mac_spacing.value(), "tie_cords": self.mac_tie_cords.value(), "fringe_cm": self.mac_fringe.value(),
            })
        elif idx == 3:
            self.current_result = generate_hybrid_garment(m, {
                "base": self.h_base.currentText(), "zone_top": self.h_z_top.currentText(), "zone_bot": self.h_z_bot.currentText(),
                "zone_slv": self.h_z_slv.currentText(), "fabric": self.h_fab.currentText(), "crochet_pattern": self.h_c_pat.currentText(),
                "neckline": self.h_neck.currentText(), "sleeve": self.h_sleeve.currentText(), "length": self.h_len.currentText(),
                "silhouette": self.h_sil.currentText(), "skirt_mod": self.h_smod.currentText(),
            })
        elif idx == 4:
            self.current_result = generate_accessory_garment(m, self._read_accessory_measurements(), {
                "category": self.a_cat.currentText(), "style": self.a_style.currentText(), "craft": self.a_craft.currentText(),
                "fabric": self.a_fab.currentText(), "crochet_pattern": self.a_c_pat.currentText(), "sa_cm": self.a_sa.value(),
            })
        else:
            self.current_result = generate_performance_garment(m, self._read_accessory_measurements(), {
                "category": self.p_cat.currentText(), "style": self.p_style.currentText(), "compression": self.p_comp.currentText(),
                "fabric": self.p_fab.currentText(), "sa_cm": self.p_sa.value(),
                "mesh_yoke": self.p_mesh_yoke.isChecked(), "scrunch_back": self.p_scrunch.isChecked(), "pockets": self.p_pockets.isChecked(),
            })

        self._refresh_views(reset_history=True)
        self._refresh_outputs()

    def _refresh_views(self, reset_history: bool = False):
        if not self.current_result: return
        self.canvas.render_result(self.current_result, show_sa=self.chk_show_sa.isChecked(), show_support=self.chk_show_support.isChecked(), reset_history=reset_history)
        self._refresh_visualizer_only()

    def _refresh_visualizer_only(self):
        if not self.current_result: return
        cov = self.visualizer.render_assembled(
            self.current_result, FIBER_COLORS[self.cmb_color.currentText()], self.cmb_backdrop.currentText(),
            body_m=self._read_measurements(), show_croquis=self.chk_croquis.isChecked(),
        )
        if self.current_result.discipline in ("Hybrid Multi-Craft", "Performance & Activewear"):
            self.lbl_coverage.setText("Multi-Zone / Per-Piece Density Active")
        else:
            desc = "Very Open / Sheer" if cov < 45 else ("Semi-Sheer / Openwork" if cov < 72 else ("Dense / Slight Light" if cov < 90 else "Opaque"))
            self.lbl_coverage.setText(f"Fiber Coverage: {cov:.0f}% ({desc})")

    def _refresh_nesting_report(self):
        if not self.current_result: return
        bw = BOLT_WIDTHS_CM[self.cmb_bolt_w.currentText()]
        self.txt_nesting.setPlainText(calculate_bolt_nesting(self.current_result, bolt_width_cm=bw))

    def _refresh_outputs(self):
        res = self.current_result
        if not res: return
        self.txt_manifest.setPlainText(res.seam_map_text)
        self._refresh_nesting_report()
        self.tbl_craft.clear()
        if res.craft_table_headers:
            self.tbl_craft.setColumnCount(len(res.craft_table_headers)); self.tbl_craft.setHorizontalHeaderLabels(res.craft_table_headers)
            self.tbl_craft.setRowCount(len(res.craft_table_rows))
            for r_i, row in enumerate(res.craft_table_rows):
                for c_i, val in enumerate(row): self.tbl_craft.setItem(r_i, c_i, QTableWidgetItem(val))
            self.tbl_craft.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        else:
            self.tbl_craft.setColumnCount(4); self.tbl_craft.setHorizontalHeaderLabels(["Piece Name", "Type", "Cut Qty / Overrides", "Construction Notes"])
            self.tbl_craft.setRowCount(len(res.pieces))
            for r_i, p in enumerate(res.pieces):
                self.tbl_craft.setItem(r_i, 0, QTableWidgetItem(p.name)); self.tbl_craft.setItem(r_i, 1, QTableWidgetItem(p.craft_override or p.category))
                self.tbl_craft.setItem(r_i, 2, QTableWidgetItem(p.cut_qty)); self.tbl_craft.setItem(r_i, 3, QTableWidgetItem(p.notes))
            self.tbl_craft.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

    # --- Export Handlers ---
    def export_dxf_drapexd_3d(self):
        if not self.current_result: return
        path, _ = QFileDialog.getSaveFileName(self, "Export DrapeXD 3D-Ready DXF (mm)", "pattern_drapexd_3d_ready.dxf", "DXF Files (*.dxf)")
        if path:
            export_dxf_aama(
                self.current_result, path,
                net_for_drapexd=True, unfold_for_3d=True, shell_only=True,
                anatomical_layout=True, v_cut_darts=self.chk_v_darts.isChecked(),
            )
            QMessageBox.information(
                self, "DrapeXD 3D-Ready DXF Exported",
                f"Saved DrapeXD 3D-Ready DXF (mm) to:\n{path}\n\n"
                "• Edge-anchored Seam-Match Labels ([1] SHOULDER, [2] SIDE, [3] WAIST...)\n"
                f"• True V-Cut Perimeter Darts: {'ON' if self.chk_v_darts.isChecked() else 'OFF'}\n"
                "• Auto-matched arc-length seam notches & Layer 2 turn points\n"
                "• DrapeXD Fabric Physics Cheat-Sheet saved in companion _seam_map.txt",
            )

    def export_obj_companion(self):
        if not self.current_result: return
        path, _ = QFileDialog.getSaveFileName(self, "Export Experimental Pre-Wrapped 3D OBJ", "pattern_prewrapped_3d.obj", "OBJ Mesh (*.obj)")
        if path:
            export_companion_obj_wrapped(self.current_result, self._read_measurements(), path)
            QMessageBox.information(self, "3D OBJ Exported", f"Saved pre-wrapped cylindrical 3D companion mesh (cm, with 2D pattern UVs) to:\n{path}")

    def export_dxf_production(self):
        if not self.current_result: return
        path, _ = QFileDialog.getSaveFileName(self, "Export Production Cut DXF (mm)", "pattern_production_cut.dxf", "DXF Files (*.dxf)")
        if path:
            export_dxf_aama(
                self.current_result, path,
                net_for_drapexd=False, unfold_for_3d=False, shell_only=False,
                anatomical_layout=False, v_cut_darts=False,
            )
            QMessageBox.information(self, "Production DXF Exported", f"Saved full production DXF (with seam allowances & support pieces) to:\n{path}")

    def export_a0(self):
        if not self.current_result: return
        path, _ = QFileDialog.getSaveFileName(self, "Export A0 Plotter PDF", "pattern_A0_1to1.pdf", "PDF Files (*.pdf)")
        if path:
            export_pdf_a0(self.current_result, path)
            QMessageBox.information(self, "A0 PDF Exported", f"Saved true 1:1 A0 plotter sheet to:\n{path}")

    def export_tiled(self):
        if not self.current_result: return
        path, _ = QFileDialog.getSaveFileName(self, "Export Tiled PDF (US Letter)", "pattern_tiled_letter.pdf", "PDF Files (*.pdf)")
        if path:
            export_pdf_tiled(self.current_result, path, paper="US Letter")
            QMessageBox.information(self, "Tiled PDF Exported", f"Saved 1:1 tiled PDF to:\n{path}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = GarmentCADWindow()
    win.show()
    sys.exit(app.exec())