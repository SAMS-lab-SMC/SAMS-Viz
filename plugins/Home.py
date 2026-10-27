import builtins
import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, 
    QFrame, QComboBox, QCheckBox
)
from PyQt6.QtCore import Qt, QObject, QEvent
import vedo
import vtk

MANIFEST = {
    "Name": "Home",
    "Version": "2026-Oct-05",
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
layout.setSpacing(6)

# File Selection
btn_select = QPushButton("Select STL File")
lbl_selected_file = QLabel("No file selected.")
lbl_selected_file.setWordWrap(True)
lbl_selected_file.setStyleSheet("color: gray; font-style: italic; margin-bottom: 6px;")

btn_import = QPushButton("Import to Workspace")
btn_import.setEnabled(False)

layout.addWidget(btn_select)
layout.addWidget(lbl_selected_file)
layout.addWidget(btn_import)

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
    if hasattr(builtins.Visualizer, "objects"):
        for record in builtins.Visualizer.objects:
            apply_render_mode_to_mesh(record.get("mesh"), mode_name)
    builtins.Visualizer.UI.vtkWidget.GetRenderWindow().Render()

def on_render_mode_changed(index: int):
    apply_active_render_mode()

def cycle_render_mode():
    next_idx = (combo_render_mode.currentIndex() + 1) % len(RENDER_MODES)
    combo_render_mode.setCurrentIndex(next_idx)

def on_toggle_axis(checked: bool):
    builtins.Visualizer.UI.set_axes_visible(checked)


# =========================================================================
# Tab Key Event Filter
# =========================================================================
class TabKeyFilter(QObject):
    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Tab:
            focus_widget = builtins.Visualizer.app.focusWidget()
            if focus_widget in (
                builtins.Visualizer.UI.input_console, 
                builtins.Visualizer.UI.output_console
            ):
                return False
            cycle_render_mode()
            return True
        return super().eventFilter(watched, event)

tab_filter = TabKeyFilter(plugin_widget)
builtins.Visualizer.UI.window.installEventFilter(tab_filter)


# =========================================================================
# File Import Behaviors
# =========================================================================
def on_select_click():
    global active_file_path
    paths = builtins.Visualizer.File.PromptFile(extensions=["STL"], limit=1)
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
        mesh = vedo.Mesh(active_file_path)
        mesh.c("silver")
        apply_render_mode_to_mesh(mesh, combo_render_mode.currentText())

        faces = mesh.ncells
        vertices = mesh.npoints
        
        edge_extractor = vtk.vtkExtractEdges()
        edge_extractor.SetInputData(mesh.dataset)
        edge_extractor.Update()
        edges = edge_extractor.GetOutput().GetNumberOfCells()

        lbl_stats.setText(f"Faces: {faces:,}\nVertices: {vertices:,}\nEdges: {edges:,}")

        filename = os.path.basename(active_file_path)
        builtins.Visualizer.add_object(mesh, name=filename, reset_camera=True)
        
        # Ensure axis reflects state
        builtins.Visualizer.UI.set_axes_visible(chk_axis.isChecked())

        builtins.Visualizer.Notification.show(
            "Import Successful", 
            f"Successfully loaded {filename}.", 
            level="info"
        )
    except Exception as e:
        builtins.Visualizer.Notification.error_dialog(
            "Import Failed", 
            "An error occurred while trying to parse the STL file.", 
            details=str(e)
        )

btn_select.clicked.connect(on_select_click)
btn_import.clicked.connect(on_import_click)
chk_axis.toggled.connect(on_toggle_axis)
combo_render_mode.currentIndexChanged.connect(on_render_mode_changed)

builtins.Visualizer.UI.register_sidebar_tab(MANIFEST["Name"], plugin_widget)