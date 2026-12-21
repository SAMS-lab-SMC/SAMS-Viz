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
import csv
import gc
from pathlib import Path
import time
import numpy as np
import vtk
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, 
    QSpinBox, QFrame, QCheckBox, QComboBox
)

import Modules.tqdm_web

from qtrangeslider import QLabeledRangeSlider, QRangeSlider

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
    rec = Visualizer.GetCurrentSelected()
    if not rec:
        Visualizer.UI.log("No mesh selected. Please select a mesh in the outliner first.")
        return

    sams_mesh: Mesh.Mesh = rec.SAMSMesh
    threshold = 17
    
    Visualizer.UI.log(f"Partitioning '{rec.Name}' at {threshold} degrees...")
    
    # Generate FacetGraph if it doesn't exist yet
        
    # Generate SurfaceGraph on demand
    sg = rec.FacetGraph.createSurfaceGraph(Threshold=threshold)
    rec.SurfaceGraph[threshold] = sg
    
    vertices = []
    points = []

    for Vertex in sams_mesh.Vertices:
        riskFactor = 0

        if Vertex.Concavity == Concavity.Concave or Vertex.Concavity == Concavity.Convex:
            riskFactor += 1

        partitionCount = len(sg.findMeshVertexPartitions(Vertex))
        if partitionCount >= partlowercount.value() and partitionCount <= partuppercount.value():
            riskFactor += 1
        elif partitionCount > partuppercount.value():
            riskFactor += 2

        angleSum = 0
        angleAverage = 0

        for Edge in Vertex.Edges:
            angleSum += rec.FacetGraph.FacetEdges[Edge.Id].Angle

        angleAverage = angleSum / len(Vertex.Edges)

        if (angleAverage >= lowriskangle.value()[0] and angleAverage <= lowriskangle.value()[1]):
            riskFactor += 1
        elif (angleAverage > highriskangle.value()[0] and angleAverage <= highriskangle.value()[1]):
            riskFactor += 2

        if riskFactor >= 3:
            vertices.append(Vertex.Id)
            points.append((Vertex.Point.x, Vertex.Point.y, Vertex.Point.z))
    print(f"Detected {len(vertices)} shifted vertices in '{rec.Name}'")

    spheres = Spheres(points, r=1, c="red", res=12)
    Visualizer.AddVedoMesh(spheres, Name=f"{rec.Name}_shifted_vertices")


plugin_widget = QWidget()
layout = QVBoxLayout(plugin_widget)
layout.setAlignment(Qt.AlignmentFlag.AlignTop)
layout.setSpacing(9)

layout.addWidget(QLabel("Detection Method:"))

combo_render_mode = QComboBox()
combo_render_mode.addItems(DetectionTypes)
layout.addWidget(combo_render_mode)

# # Threshold Input
layout.addWidget(QLabel("Partition Lower Count:"))
partlowercount = QSpinBox()
partlowercount.setRange(0, 10000)
partlowercount.setValue(4)
layout.addWidget(partlowercount)

layout.addWidget(QLabel("Partition Upper Count:"))
partuppercount = QSpinBox()
partuppercount.setRange(0, 10000)
partuppercount.setValue(7)
layout.addWidget(partuppercount)

layout.addWidget(QLabel("Low Risk Angle:"))
lowriskangle = QRangeSlider(Qt.Orientation.Horizontal)
lowriskangle.setRange(0, 180)
lowriskangle.setValue((24, 71))
layout.addWidget(lowriskangle)

layout.addWidget(QLabel("High Risk Angle:"))
highriskangle = QRangeSlider(Qt.Orientation.Horizontal)
highriskangle.setRange(0, 180)
highriskangle.setValue((71, 125))
layout.addWidget(highriskangle)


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

def batchtest():
    files = Visualizer.File.PromptFile(extensions=["STL"], limit=-1)
    
    if len(files) < 1:
        return
    
    oracleEntries = [
        ["filepath", "mutated", "shifted_vertices", "total_vertices"]
    ]
    
    startTime = time.time_ns() // 1_000_000
    
    # Initialize the main progress bar for all selected STL files
    batch_bar = Modules.tqdm_web.TqdmWeb(
        desc="Batch VShift",
        units="files",
        min=0,
        max=len(files)
    )
    
    results_folder = None
    timestamp = round(time.time())
    
    try:
        for file_idx, meshpath in enumerate(files, start=1):
            file_path = Path(meshpath)
            stl_folder = file_path.parent
            results_folder = stl_folder / "SAMS"
            
            results_folder.mkdir(parents=True, exist_ok=True)
            result_entries = [
                ["vertex_id", "mutated", "risk"]
            ]
            
            timestamp = round(time.time())
            file_bar = None
            
            try:
                sams_mesh = Mesh.Mesh(FilePath=meshpath)
                fg = sams_mesh.createFacetGraph()
                sg = fg.createSurfaceGraph(Threshold=17)
                
                total_vertices = len(sams_mesh.Vertices)
                
                # Spawn a subprocess progress bar for the current mesh's vertices
                file_bar = batch_bar.spawn_subprocess(
                    desc=f"Processing {file_path.name}",
                    units="vertices",
                    min=0,
                    max=total_vertices
                )
                
                vertices = []
            
                for v_idx, Vertex in enumerate(sams_mesh.Vertices, start=1):
                    riskFactor = 0
            
                    if Vertex.Concavity == Concavity.Concave or Vertex.Concavity == Concavity.Convex:
                        riskFactor += 1
            
                    partitionCount = len(sg.findMeshVertexPartitions(Vertex))
                    if partitionCount >= partlowercount.value() and partitionCount <= partuppercount.value():
                        riskFactor += 1
                    elif partitionCount > partuppercount.value():
                        riskFactor += 2
            
                    angleSum = 0
                    angleAverage = 0
            
                    for Edge in Vertex.Edges:
                        angleSum += fg.FacetEdges[Edge.Id].Angle
            
                    angleAverage = angleSum / len(Vertex.Edges)
            
                    if (angleAverage >= lowriskangle.value()[0] and angleAverage <= lowriskangle.value()[1]):
                        riskFactor += 1
                    elif (angleAverage > highriskangle.value()[0] and angleAverage <= highriskangle.value()[1]):
                        riskFactor += 2
            
                    if riskFactor >= 3:
                        vertices.append(Vertex.Id)

                    result_entries.append([Vertex.Id, riskFactor > 3, riskFactor])
                    
                    # Step the vertex progress bar (automatically throttled by update_interval)
                    file_bar.step(v_idx)
                
                # Write the per-mesh CSV once all vertices are processed
                with open(results_folder / f"{file_path.name}-{timestamp}.csv", mode="w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerows(result_entries)
                        
                oracleEntries.append([file_path, len(vertices) > 0, len(vertices), total_vertices])
                
                # Mark the mesh subprocess bar as finished
                file_bar.end()
                
                del sg
                del fg
                del sams_mesh
                
                gc.collect()
                
            except Exception as e:
                print(f"Error processing file {file_path}: {e}")
                if file_bar is not None:
                    file_bar.cancel()
            
            # Update the overall batch progress bar after each file
            batch_bar.step(file_idx)
            
        if results_folder is not None:
            with open(results_folder / f"Oracle-{timestamp}.csv", mode="w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerows(oracleEntries)
                
        batch_bar.end()
        
    except Exception as e:
        batch_bar.cancel()
        raise e
            
    endTime = time.time_ns() // 1_000_000
    
    Visualizer.UI.log(f"Batch VShift: Finished {len(files)} in {endTime - startTime}ms; Results saved to {results_folder}")

btn_batchtest = QPushButton("Batch Test")
btn_batchtest.clicked.connect(lambda: batchtest())
layout.addWidget(btn_batchtest)

Visualizer.UI.register_sidebar_tab(MANIFEST["Name"], plugin_widget)