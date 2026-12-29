"""models (split from the single-file script)."""
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field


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
