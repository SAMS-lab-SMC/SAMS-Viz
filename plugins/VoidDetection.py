import builtins
import numpy as np
import vtk
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, 
    QSpinBox, QFrame, QCheckBox
)
from PyQt6.QtCore import Qt
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..Classes.VisualizerCore import VisualizerCore
    from ..Classes.UIManager import UIManager
    Visualizer: VisualizerCore = None
    UICore: UIManager = None

MANIFEST = {
    "Name": "Voids",
    "Version": "2026-Nov-05",
    "Description": "Detect Voids within Meshes using Volume",
    "Type": "Plugin",
    "AuthorIdentifier": "SAMS",
    "ConsoleIdentifier": "void"
}

# =========================================================================
# UI Layout Setup
# =========================================================================
plugin_widget = QWidget()
layout = QVBoxLayout(plugin_widget)
layout.setAlignment(Qt.AlignmentFlag.AlignTop)
layout.setSpacing(9)

# # Threshold Input
# layout.addWidget(QLabel("Angle Threshold (Degrees):"))
# spin_threshold = QSpinBox()
# spin_threshold.setRange(0, 180)
# spin_threshold.setValue(17)
# layout.addWidget(spin_threshold)

# layout.addWidget(QLabel("Shuffle Color Palette:"))
# color_shuffle = QCheckBox()
# color_shuffle.setChecked(True)
# layout.addWidget(color_shuffle)

# Partition Action
btn_partition = QPushButton("Detect Voids")
layout.addWidget(btn_partition)

def _make_divider():
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFrameShadow(QFrame.Shadow.Sunken)
    line.setStyleSheet("margin-top: 4px; margin-bottom: 4px;")
    return line

layout.addWidget(_make_divider())

Visualizer.UI.register_sidebar_tab(MANIFEST["Name"], plugin_widget)