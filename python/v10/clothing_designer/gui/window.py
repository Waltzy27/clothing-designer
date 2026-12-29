"""gui.window (split from the single-file script)."""
from typing import Any, Dict, Optional
from dataclasses import asdict

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QMainWindow, QMessageBox, QPushButton, QScrollArea, QSpinBox, QSplitter, QTabWidget, QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget
import json

from ..catalogs import ACCESSORY_STYLES, BOLT_WIDTHS_CM, BOTTOM_COVERAGES, CATENARY_MATERIALS, COMPRESSION_LEVELS, CROCHET_STITCH_PATTERNS, CROCHET_STYLES, DART_ROTATION_TARGETS, FABRIC_PROFILES, GARMENT_CLOSURES, HYBRID_GARMENT_BASES, MACRAME_STYLES, PERFORMANCE_STYLES, PIECE_WEAVE_OVERRIDES, STRAP_OPTIONS, SWIM_INTIMATE_FASTENINGS, TRIM_MODIFIERS, WOVEN_OCCASIONS, WOVEN_STYLES
from ..drapexd import calculate_bolt_nesting
from ..export import export_companion_obj_wrapped, export_dxf_aama, export_pdf_a0, export_pdf_tiled
from ..generators import generate_accessory_garment, generate_crochet, generate_hybrid_garment, generate_macrame, generate_performance_garment, generate_woven_knit
from ..geometry import ADVANCED_SLEEVES, ATTACHMENT_MODES, CUTOUT_SHAPES, HARDWARE_TYPES, PRINCESS_MODES, SKIRT_MODIFIERS
from ..gui.canvas import AssembledVisualizerView, PatternCanvasView
from ..gui.render import FIBER_COLORS
from ..models import AccessoryMeasurements, BodyMeasurements, GenerationResult, PatternPiece
from ..project import load_project_json, save_project_json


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
