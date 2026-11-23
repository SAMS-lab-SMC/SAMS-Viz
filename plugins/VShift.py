# function detectShifts(Mesh, FacetGraph, SurfaceGraph):
#     vertices = []
    
#     for Vertex in Mesh.Vertices:
#         riskFactor = 0
        
#         if Vertex.Concavity == Concavity.Convex or Vertex.Concavity == Concavity.Concave:
#             riskFactor += 1
            
#         partitionCount = SurfaceGraph.findMeshVertexPartitions(Vertex)
#         if partitionCount >= 3 and partitionCount <= 5:
#             riskFactor += 1
#         else if partitionCount > 5:
#             riskFactor += 2
            
#         angleSum = 0
#         for Edge in Vertex.Edges:
#             angleSum += FacetGraph.FacetEdges[Edge.Id].Angle
            
#         angleAverage = angleSum / len(Vertex.Edges)
#         if (angleAverage >= 20 and angleAverage <= 45):
#             riskFactor += 2
#         else if (angleAverage >= 45 and angleAverage <= 90):
#             riskFactor += 1
            
#        if riskFactor > 3:
#         vertices.add(Vertex)
        
#     return vertices

import builtins
import numpy as np
import vtk
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, 
    QSpinBox, QFrame, QCheckBox, QComboBox
)
from PyQt6.QtCore import Qt
from typing import TYPE_CHECKING
from vedo import Spheres

from SAMS import Mesh
from SAMS.Facet import FacetGraph
from SAMS.Mesh import Concavity
from SAMS.Surface import SurfaceGraph

if TYPE_CHECKING:
    from ..Classes.VisualizerCore import VisualizerCore
    from ..Classes.UIManager import UIManager
    Visualizer: VisualizerCore = None
    UICore: UIManager = None

MANIFEST = {
    "Name": "VShift",
    "Version": "2026-Nov-05",
    "Description": "Detect Shifted Vertices within Meshes",
    "Type": "Plugin",
    "AuthorIdentifier": "SAMS",
    "ConsoleIdentifier": "vshift"
}

DetectionTypes = [
    "Deterministic",
    "Graph Convolutional Network (GCN)"
]

def detectShifts():
    item = Visualizer.UI.tree_widget.currentItem()
    rec = Visualizer.get_current_selected()
    if not rec:
        Visualizer.UI.log("No mesh selected. Please select a mesh in the outliner first.")
        return

    sams_mesh: Mesh.Mesh = rec["sams_mesh"]
    threshold = 17
    
    Visualizer.UI.log(f"Partitioning '{rec['name']}' at {threshold} degrees...")
    
    # Generate FacetGraph if it doesn't exist yet
    if not rec.get("facet_graph"):
        rec["facet_graph"] = sams_mesh.createFacetGraph()
        
    # Generate SurfaceGraph on demand
    sg = rec["facet_graph"].createSurfaceGraph(Threshold=threshold)
    rec["surface_graph"] = sg
    
    vertices = []
    points = []

    for Vertex in sams_mesh.Vertices:
        riskFactor = 0

        if Vertex.Concavity == Concavity.Concave or Vertex.Concavity == Concavity.Convex:
            riskFactor += 1

        partitionCount = len(sg.findMeshVertexPartitions(Vertex))
        if partitionCount >= 3 and partitionCount <= 5:
            riskFactor += 1
        elif partitionCount > 5:
            riskFactor += 2

        angleSum = 0
        angleAverage = 0

        for Edge in Vertex.Edges:
            angleSum += rec["facet_graph"].FacetEdges[Edge.Id].Angle

        angleAverage = angleSum / len(Vertex.Edges)

        if (angleAverage >= 20 and angleAverage <= 45):
            riskFactor += 1
        elif (angleAverage > 45 and angleAverage <= 90):
            riskFactor += 2

        if riskFactor >= 3:
            vertices.append(Vertex.Id)
            points.append((Vertex.Point.x, Vertex.Point.y, Vertex.Point.z))
    print(f"Detected {len(vertices)} shifted vertices in '{rec['name']}'")

    spheres = Spheres(points, r=0.3, c="steelblue", res=12)
    Visualizer.add_object(spheres, name=f"{rec['name']}_shifted_vertices", parent=rec["name"], visible=True)


plugin_widget = QWidget()
layout = QVBoxLayout(plugin_widget)
layout.setAlignment(Qt.AlignmentFlag.AlignTop)
layout.setSpacing(9)

layout.addWidget(QLabel("Detection Method:"))

combo_render_mode = QComboBox()
combo_render_mode.addItems(DetectionTypes)
layout.addWidget(combo_render_mode)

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
btn_partition = QPushButton("Detect Shifted Vertices")
btn_partition.clicked.connect(lambda: detectShifts())
layout.addWidget(btn_partition)

def _make_divider():
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFrameShadow(QFrame.Shadow.Sunken)
    line.setStyleSheet("margin-top: 4px; margin-bottom: 4px;")
    return line

layout.addWidget(_make_divider())

Visualizer.UI.register_sidebar_tab(MANIFEST["Name"], plugin_widget)