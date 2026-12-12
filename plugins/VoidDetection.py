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


def _bounds_contain(outer, inner):
    return all(
        outer_min <= inner_min <= inner_max <= outer_max
        for outer_min, inner_min, inner_max, outer_max in zip(
            outer.MinXYZ.to_list(),
            inner.MinXYZ.to_list(),
            inner.MaxXYZ.to_list(),
            outer.MaxXYZ.to_list(),
        )
    )


def on_detect_voids_clicked():
    ui = Visualizer.UI
    model = Visualizer.GetCurrentSelected()

    if model is None:
        imported = [
            obj for obj in Visualizer.Objects if obj.SAMSMesh is not None
        ]
        if len(imported) == 1:
            model = imported[0]

    if model is None:
        ui.log("No mesh selected. Select a mesh in the outliner first.")
        return

    mesh = model.SAMSMesh
    if mesh is None:
        ui.log("The selected model has no SAMS mesh. Open a model file first.")
        return

    shells_with_volumes = [(shell, shell.getVolume()) for shell in mesh.split()]
    outer_shells = [shell for shell, volume in shells_with_volumes if volume > 0]
    void_count = 0

    for shell, volume in shells_with_volumes:
        if volume >= 0:
            continue

        center = shell.centroid()
        enclosed = any(
            _bounds_contain(outer, shell)
            and outer.enclosureCheck(center) == "internal void!"
            for outer in outer_shells
        )
        if enclosed:
            void_count += 1
            ui.log(f"Shell {shell.Id}: internal void, signed volume {volume:.6g}")
        else:
            ui.log(
                f"Shell {shell.Id}: candidate, signed volume {volume:.6g}. "
                "Enclosure check did not find a containing shell."
            )

    if void_count:
        ui.log(f"{model.Name}: Found {void_count} void(s).")
    else:
        ui.log(f"{model.Name}: No voids found")


btn_partition.clicked.connect(on_detect_voids_clicked)