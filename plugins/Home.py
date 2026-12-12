import builtins
import numpy as np
import vtk
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, 
    QColorDialog, QFrame, QComboBox, QTextEdit, QCheckBox
)
from PyQt6.QtCore import Qt, QObject, QEvent
from PyQt6.QtGui import QColor, QFont
import vedo
import os

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..Classes.VisualizerCore import VisualizerCore
    from ..Classes.UIManager import UIManager
    Visualizer: VisualizerCore = None
    UICore: UIManager = None


MANIFEST = {
    "Name": "Home",
    "Version": "2026-Nov-28",
    "Description": "Main interface for importing STL files and configuring render view styles.",
    "Type": "Plugin",
    "AuthorIdentifier": "SAMS",
    "ConsoleIdentifier": "home"
}

RENDER_MODES = [
    "Glossy (Standard)",
    "Wireframe",
    "Surface + Edges",
    "Flat Shaded",
    "Points"
]

plugin_widget = QWidget()
layout = QVBoxLayout(plugin_widget)
layout.setAlignment(Qt.AlignmentFlag.AlignTop)
layout.setSpacing(9)

# File Selection
btn_select = QPushButton("Select STL File")
lbl_selected_file = QLabel("No file selected.")
lbl_selected_file.setWordWrap(True)
lbl_selected_file.setStyleSheet("color: gray; font-style: italic; margin-bottom: 6px;")

btn_import = QPushButton("Import to Workspace")
btn_import.setEnabled(False)

btn_cube = QPushButton("Create Cube")
btn_cubedel = QPushButton("Delete Cube")
btn_clearall = QPushButton("Delete All Objects")
cube = None

layout.addWidget(btn_select)
layout.addWidget(lbl_selected_file)
layout.addWidget(btn_import)
layout.addWidget(btn_cube)
layout.addWidget(btn_cubedel)
layout.addWidget(btn_clearall)

def _make_divider():
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFrameShadow(QFrame.Shadow.Sunken)
    line.setStyleSheet("margin-top: 8px; margin-bottom: 8px;")
    return line

layout.addWidget(_make_divider())

# View Options: Axis Checkbox
chk_axis = QCheckBox("Axis Visible")
chk_axis.setChecked(True)  # ON by default
layout.addWidget(chk_axis)

# Render Mode Selector
lbl_render_title = QLabel("Render View Mode (Tab to Cycle)")
lbl_render_title.setStyleSheet("font-weight: bold; margin-top: 4px;")
layout.addWidget(lbl_render_title)

combo_render_mode = QComboBox()
combo_render_mode.addItems(RENDER_MODES)
layout.addWidget(combo_render_mode)

layout.addWidget(_make_divider())

# Statistics
lbl_stats_title = QLabel("Mesh Statistics")
lbl_stats_title.setStyleSheet("font-weight: bold;")
lbl_stats = QLabel("Faces: 0\nVertices: 0\nEdges: 0")

layout.addWidget(lbl_stats_title)
layout.addWidget(lbl_stats)

active_file_path = None

# TODO: Reset camera option

# =========================================================================
# Render Mode Configuration
# =========================================================================
def apply_render_mode_to_mesh(mesh, mode_name: str):
    if not mesh:
        return

    prop = mesh.properties
    prop.SetRepresentationToSurface()
    prop.EdgeVisibilityOff()
    mesh.lighting("default")

    if mode_name == "Glossy (Standard)":
        mesh.wireframe(False)
        mesh.lighting("glossy")

    elif mode_name == "Wireframe":
        mesh.wireframe(True)
        mesh.lighting("off")

    elif mode_name == "Surface + Edges":
        mesh.wireframe(False)
        mesh.lighting("glossy")
        prop.EdgeVisibilityOn()
        prop.SetEdgeColor(0.2, 0.2, 0.2)
        prop.SetLineWidth(1.0)

    elif mode_name == "Flat Shaded":
        mesh.wireframe(False)
        mesh.flat()

    elif mode_name == "Points":
        prop.SetRepresentationToPoints()
        mesh.point_size(4)

def apply_active_render_mode():
    mode_name = combo_render_mode.currentText()
    if hasattr(Visualizer, "objects"):
        for record in Visualizer.objects:
            apply_render_mode_to_mesh(record.get("mesh"), mode_name)
    Visualizer.UI.vtkWidget.GetRenderWindow().Render()

def on_render_mode_changed(index: int):
    apply_active_render_mode()

def cycle_render_mode():
    next_idx = (combo_render_mode.currentIndex() + 1) % len(RENDER_MODES)
    combo_render_mode.setCurrentIndex(next_idx)

def on_toggle_axis(checked: bool):
    Visualizer.UI.set_axes_visible(checked)


def on_select_click():
    global active_file_path
    paths = Visualizer.File.PromptFile(extensions=["STL"], limit=1)
    if paths:
        active_file_path = paths[0]
        filename = os.path.basename(active_file_path)
        lbl_selected_file.setText(f"Selected: {filename}")
        lbl_selected_file.setStyleSheet("color: white;")
        btn_import.setEnabled(True)

def on_import_click():
    global active_file_path
    if not active_file_path:
        return
    
    try:
        vizmesh = Visualizer.AddFileMesh(FilePath=active_file_path)
        vizmesh.VedoMesh.c("silver")
        apply_render_mode_to_mesh(vizmesh.VedoMesh, combo_render_mode.currentText())

        faces = vizmesh.VedoMesh.ncells
        vertices = vizmesh.VedoMesh.npoints
        
        edge_extractor = vtk.vtkExtractEdges()
        edge_extractor.SetInputData(vizmesh.VedoMesh.dataset)
        edge_extractor.Update()
        edges = edge_extractor.GetOutput().GetNumberOfCells()

        lbl_stats.setText(f"Faces: {faces:,}\nVertices: {vertices:,}\nEdges: {edges:,}")
        
        # Ensure axis reflects state
        Visualizer.UI.set_axes_visible(chk_axis.isChecked())

        Visualizer.Notification.show(
            "Import Successful", 
            f"Successfully loaded {vizmesh.FilePath.name}.", 
            level="info"
        )
    except Exception as e:
        Visualizer.Notification.error_dialog(
            "Import Failed", 
            "An error occurred while trying to parse the STL file.", 
            details=str(e)
        )

def createCube():
    global cube
    cube = Visualizer.AddVedoMesh(vedo.Cube(pos=(0, 0, 0), side=1.0, c="royalblue", alpha=1.0), "Cube")

def deleteCube():
    global cube
    Visualizer.RemoveObject(cube)

btn_select.clicked.connect(on_select_click)
btn_import.clicked.connect(on_import_click)
chk_axis.toggled.connect(on_toggle_axis)
btn_cube.clicked.connect(createCube)
btn_cubedel.clicked.connect(deleteCube)
btn_clearall.clicked.connect(Visualizer.RemoveAllObjects)
combo_render_mode.currentIndexChanged.connect(on_render_mode_changed)

Visualizer.UI.register_sidebar_tab(MANIFEST["Name"], plugin_widget)