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
    "Name": "Partition",
    "Version": "2026-Nov-05",
    "Description": "Segment meshes into surface partitions based on an angle threshold.",
    "Type": "Plugin",
    "AuthorIdentifier": "SAMS",
    "ConsoleIdentifier": "part"
}

# =========================================================================
# UI Layout Setup
# =========================================================================
plugin_widget = QWidget()
layout = QVBoxLayout(plugin_widget)
layout.setAlignment(Qt.AlignmentFlag.AlignTop)
layout.setSpacing(9)

# Threshold Input
layout.addWidget(QLabel("Angle Threshold (Degrees):"))
spin_threshold = QSpinBox()
spin_threshold.setRange(0, 180)
spin_threshold.setValue(17)
layout.addWidget(spin_threshold)

layout.addWidget(QLabel("Shuffle Color Palette:"))
color_shuffle = QCheckBox()
color_shuffle.setChecked(True)
layout.addWidget(color_shuffle)

# Partition Action
btn_partition = QPushButton("Partition Mesh")
layout.addWidget(btn_partition)

# Results
lbl_count = QLabel("Partition Count: 0")
lbl_count.setStyleSheet("font-weight: bold; margin-top: 8px; margin-bottom: 8px;")
layout.addWidget(lbl_count)

def _make_divider():
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFrameShadow(QFrame.Shadow.Sunken)
    line.setStyleSheet("margin-top: 4px; margin-bottom: 4px;")
    return line

layout.addWidget(_make_divider())

# Highlight Section
layout.addWidget(QLabel("Partition ID to Highlight (-1 for all):"))
spin_highlight = QSpinBox()
spin_highlight.setRange(-1, 0)
spin_highlight.setEnabled(False)
spin_highlight.setValue(-1)
layout.addWidget(spin_highlight)

btn_highlight = QPushButton("Highlight Partition")
btn_highlight.setEnabled(False)
layout.addWidget(btn_highlight)

layout.addStretch()


# =========================================================================
# Core Logic
# =========================================================================
def apply_partition_colors(rec, highlight_id=None):
    """Applies the SAMS color palette to the partition faces."""
    mesh = rec["mesh"]
    sg = rec.get("surface_graph")
    
    if not sg:
        print("no sg")
        return

    # Generate palette based on the number of surfaces found
    palette = Visualizer.Color.GeneratePalette(sg.surface_count, Shuffle=color_shuffle.isChecked())

    for i, surface_vertex in enumerate(sg.SurfaceVertices):
        color = palette[i]
        
        # A SurfaceVertex contains multiple faces. Loop through all of them.
        for face in surface_vertex.Faces:
            # Handle both C++ (int) and Python (MeshFace object) backends
            face_id = face if isinstance(face, int) else face.Id
            
            # Apply the color to each face in the partition
            if (highlight_id is not None) and (highlight_id > -1):  # FIX: safely handle 0
                if highlight_id == i:     # FIX: use 'i' instead of 'id'
                    mesh.cellcolors[face_id] = [color.r, color.g, color.b, color.a]
                else:
                    mesh.cellcolors[face_id] = [color.r, color.g, color.b, 0]
            else:
                mesh.cellcolors[face_id] = [color.r, color.g, color.b, color.a]
            
    Visualizer.UI.vtkWidget.GetRenderWindow().Render()

def on_partition_clicked():
    item = Visualizer.UI.tree_widget.currentItem()
    rec = Visualizer.get_current_selected()
    if not rec:
        Visualizer.UI.log("No mesh selected. Please select a mesh in the outliner first.")
        return

    sams_mesh = rec["sams_mesh"]
    threshold = float(spin_threshold.value())
    
    Visualizer.UI.log(f"Partitioning '{rec['name']}' at {threshold} degrees...")
    
    # Generate FacetGraph if it doesn't exist yet
    if not rec.get("facet_graph"):
        rec["facet_graph"] = sams_mesh.createFacetGraph()
        
    # Generate SurfaceGraph on demand
    sg = rec["facet_graph"].createSurfaceGraph(Threshold=threshold)
    rec["surface_graph"] = sg
    
    # CRITICAL FIX: Save the updated dictionary back to the UI tree item
    item.setData(0, Qt.ItemDataRole.UserRole, rec)
    
    count = sg.surface_count
    lbl_count.setText(f"Partition Count: {count}")
    
    if count > 0:
        spin_highlight.setEnabled(True)
        btn_highlight.setEnabled(True)
        spin_highlight.setRange(-1, count - 1)
        
    apply_partition_colors(rec)
    Visualizer.UI.log(f"Partitioning complete. Found {count} surfaces.")

def on_highlight_clicked():
    rec = Visualizer.get_current_selected()
    print(rec)
    apply_partition_colors(rec, highlight_id=spin_highlight.value())

# Wire up signals
btn_partition.clicked.connect(on_partition_clicked)
btn_highlight.clicked.connect(on_highlight_clicked)

# Register the plugin tab
Visualizer.UI.register_sidebar_tab(MANIFEST["Name"], plugin_widget)