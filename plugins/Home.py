import builtins
import os
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel, QFrame
from PyQt6.QtCore import Qt
import vedo
import vtk

MANIFEST = {
    "Name": "Home",
    "Version": "2026-Sept-22",
    "Description": "Main interface for importing and inspecting STL files.",
    "Type": "Plugin",
    "AuthorIdentifier": "SAMS"
}

# 1. Create the Plugin UI
plugin_widget = QWidget()
layout = QVBoxLayout(plugin_widget)
layout.setAlignment(Qt.AlignmentFlag.AlignTop)

# File Selection
btn_select = QPushButton("Select STL File")
lbl_selected_file = QLabel("No file selected.")
lbl_selected_file.setWordWrap(True)
lbl_selected_file.setStyleSheet("color: gray; font-style: italic; margin-bottom: 10px;")

btn_import = QPushButton("Import Model")
btn_import.setEnabled(False) # Locked until a file is selected

layout.addWidget(btn_select)
layout.addWidget(lbl_selected_file)
layout.addWidget(btn_import)

# Divider Line
line = QFrame()
line.setFrameShape(QFrame.Shape.HLine)
line.setFrameShadow(QFrame.Shadow.Sunken)
line.setStyleSheet("margin-top: 15px; margin-bottom: 15px;")
layout.addWidget(line)

# Statistics
lbl_stats_title = QLabel("Mesh Statistics")
lbl_stats_title.setStyleSheet("font-weight: bold;")
lbl_stats = QLabel("Faces: 0\nVertices: 0\nEdges: 0")

layout.addWidget(lbl_stats_title)
layout.addWidget(lbl_stats)

# State variable for the active file
active_file_path = None

# 2. Define Button Behaviors
def on_select_click():
    global active_file_path
    
    # Request 1 STL file via the VisualizerCore API
    paths = builtins.Visualizer.File.PromptFile(extensions=["STL"], limit=1)
    
    if paths:
        active_file_path = paths[0]
        filename = os.path.basename(active_file_path)
        lbl_selected_file.setText(f"Selected: {filename}")
        lbl_selected_file.setStyleSheet("color: white;")
        btn_import.setEnabled(True)

def on_import_click():
    global active_file_path
    if not active_file_path: return
    
    try:
        # Load mesh from file
        mesh = vedo.Mesh(active_file_path)
        
        # Give it a nice default appearance
        mesh.c("silver").lighting("glossy")

        # 1. Get Faces & Vertices (Native Vedo properties)
        faces = mesh.ncells
        vertices = mesh.npoints
        
        # 2. Get Edges (Using VTK natively for perfect accuracy)
        edge_extractor = vtk.vtkExtractEdges()
        edge_extractor.SetInputData(mesh.dataset)
        edge_extractor.Update()
        edges = edge_extractor.GetOutput().GetNumberOfCells()

        # Update UI Stats
        lbl_stats.setText(f"Faces: {faces:,}\nVertices: {vertices:,}\nEdges: {edges:,}")

        # Clear existing models and send to viewport
        builtins.Visualizer.UI.clear()
        builtins.Visualizer.UI.add_mesh(mesh, reset_camera=True)
        
        builtins.Visualizer.Notification.show(
            "Import Successful", 
            f"Successfully loaded {os.path.basename(active_file_path)}.", 
            level="info"
        )
        
    except Exception as e:
        builtins.Visualizer.Notification.error_dialog(
            "Import Failed", 
            "An error occurred while trying to parse the STL file.", 
            details=str(e)
        )

# Connect signals
btn_select.clicked.connect(on_select_click)
btn_import.clicked.connect(on_import_click)

# 3. Register the Tab
builtins.Visualizer.UI.register_sidebar_tab(MANIFEST["Name"], plugin_widget)