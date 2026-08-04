import sys
from PyQt5 import QtCore, QtWidgets, QtGui
# QVTKRenderWindowInteractor is the official bridge component between VTK/Vedo and Qt
from tqdm import tqdm
from vtk.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
import vedo
import Classes.Mesh

class VedoEmbeddedWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SAMS-Viz")
        self.resize(900, 600)

        # 1. Setup the main application layout
        self.main_widget = QtWidgets.QWidget()
        self.setCentralWidget(self.main_widget)
        self.layout = QtWidgets.QHBoxLayout(self.main_widget)

        # ==================== LEFT: 3D VIEWPORT ====================
        # Create the specialized VTK-Qt interactor widget
        self.vtkWidget = QVTKRenderWindowInteractor(self.main_widget)
        self.layout.addWidget(self.vtkWidget, stretch=3) # Takes up 75% width

        # Initialize the vedo Plotter by passing the Qt widget wrapper
        self.plt = vedo.Plotter(qt_widget=self.vtkWidget)
        self.plt.background((40, 40, 40))

        # Create a 3D object (a metallic torus) and add it to the scene
        # self.mesh_3d = vedo.Torus(r1=1, r2=0.3).c("gold") #.metallic()
        # self.plt += self.mesh_3d
        
        # Open the scene inside the widget (interactorStyle=0 uses default trackball mouse controls)
        # self.plt.show(interactorStyle=0)
        self.plt.show()
        
        self.mesh = None
        self.facetGraph = None
        self.surfaceGraph = None

        # ==================== RIGHT: UI SIDEBAR ====================
        self.sidebar = QtWidgets.QSplitter()
        self.sidebar_layout = QtWidgets.QVBoxLayout(self.sidebar)
        self.sidebar_layout.setAlignment(QtCore.Qt.AlignTop)
        self.layout.addWidget(self.sidebar, stretch=1) 

        # 1. Group the top elements into a container widget so they stay together
        self.top_container = QtWidgets.QWidget()
        self.top_layout = QtWidgets.QVBoxLayout(self.top_container)
        self.top_layout.setContentsMargins(0, 0, 0, 0) # Clean up margins

        self.widget_filePathBox = QtWidgets.QLineEdit(self.top_container)
        self.widget_filePathBox.setPlaceholderText("Filepath to .stl file")
        self.top_layout.addWidget(self.widget_filePathBox)

        self.layout_topButtons = QtWidgets.QHBoxLayout()
        self.widget_filePathSelectButton = QtWidgets.QPushButton(self.top_container)
        self.widget_filePathSelectButton.setText("Select File")  
        self.widget_filePathSelectButton.clicked.connect(self.pickFile)
        self.layout_topButtons.addWidget(self.widget_filePathSelectButton)

        self.widget_fileLoadMeshButton = QtWidgets.QPushButton(self.top_container)
        self.widget_fileLoadMeshButton.clicked.connect(self.loadMesh)
        self.widget_fileLoadMeshButton.setText("Load Mesh")  
        self.layout_topButtons.addWidget(self.widget_fileLoadMeshButton)
        self.top_layout.addLayout(self.layout_topButtons)

        # --- THE DIVIDER LINE (Right after the buttons) ---
        self.divider = QtWidgets.QFrame()
        self.divider.setFrameShape(QtWidgets.QFrame.HLine)
        self.divider.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.top_layout.addWidget(self.divider) 
        
        self.widget_fileInfo = QtWidgets.QLabel("File:\nFaces:\nEdges:\nVertices: ")
        self.top_layout.addWidget(self.widget_fileInfo)
        
        # --- NEW: DROPDOWN FOR GRAPH MODE SELECTOR ---
        self.widget_modeDropdown = QtWidgets.QComboBox(self.top_container)
        self.widget_modeDropdown.addItems(["Partition", "Angle Step", "Classifier"])
        # Connect signal to handler method
        self.widget_modeDropdown.currentTextChanged.connect(self.toggle_graph_mode)
        self.top_layout.addWidget(self.widget_modeDropdown)

        self.mode_divider = QtWidgets.QFrame()
        self.mode_divider.setFrameShape(QtWidgets.QFrame.HLine)
        self.mode_divider.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.top_layout.addWidget(self.mode_divider) 
        # ----------------------------------------------

        # --- FACET GRAPH WIDGETS ---
        self.widget_createFacetGraphButton = QtWidgets.QPushButton(self.top_container)
        self.widget_createFacetGraphButton.clicked.connect(self.loadMesh)
        self.widget_createFacetGraphButton.setText("Create Facet Graph") 
        self.top_layout.addWidget(self.widget_createFacetGraphButton)
        
        # --- SURFACE GRAPH WIDGETS ---
        self.widget_surfaceThresholdBox = QtWidgets.QLineEdit(self.top_container)
        self.widget_surfaceThresholdBox.setPlaceholderText("Threshold")
        
        # Set to numbers only (Integers)
        int_validator = QtGui.QIntValidator()
        self.widget_surfaceThresholdBox.setValidator(int_validator)
        self.top_layout.addWidget(self.widget_surfaceThresholdBox)
        
        self.widget_createSurfaceGraphButton = QtWidgets.QPushButton(self.top_container)
        self.widget_createSurfaceGraphButton.clicked.connect(self.loadMesh)
        self.widget_createSurfaceGraphButton.setText("Create Surface Graph") 
        self.top_layout.addWidget(self.widget_createSurfaceGraphButton)
        
        self.end_divider = QtWidgets.QFrame()
        self.end_divider.setFrameShape(QtWidgets.QFrame.HLine)
        self.end_divider.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.top_layout.addWidget(self.end_divider) 

        # Initialize the visibility state based on current dropdown selection
        self.toggle_graph_mode(self.widget_modeDropdown.currentText())

        # 2. Add the top container to the sidebar layout
        self.sidebar_layout.addWidget(self.top_container)

        # 3. Create whatever goes BELOW the divider line and add it to the sidebar layout
        self.bottom_container = QtWidgets.QWidget()
        # (Add your bottom layout/widgets here...)
        self.sidebar_layout.addWidget(self.bottom_container)
        
        # Add a title label
        # self.title = QtWidgets.QLabel("<h3>Controls</h3>")
        # self.sidebar_layout.addWidget(self.title)

        # # Add a button to change color
        # self.color_button = QtWidgets.QPushButton("Change Color")
        # self.color_button.clicked.connect(self.change_mesh_color)
        # self.sidebar_layout.addWidget(self.color_button)

        # # Add a checkbox to toggle wireframe mode
        # self.wireframe_check = QtWidgets.QCheckBox("Wireframe Mode")
        # self.wireframe_check.stateChanged.connect(self.toggle_wireframe)
        # self.sidebar_layout.addWidget(self.wireframe_check)

    # ==================== CONTROLLER METHODS ====================
    
    def toggle_graph_mode(self, selected_mode):
        if selected_mode == "Facet Graph Mode":
            # Show Facet elements
            self.widget_createFacetGraphButton.setVisible(True)
            
            # Hide Surface elements
            self.widget_surfaceThresholdBox.setVisible(False)
            self.widget_createSurfaceGraphButton.setVisible(False)
            
        elif selected_mode == "Partition":
            # Hide Facet elements
            self.widget_createFacetGraphButton.setVisible(False)
            
            # Show Surface elements
            self.widget_surfaceThresholdBox.setVisible(True)
            self.widget_createSurfaceGraphButton.setVisible(True)
            
            
    def change_mesh_color(self):
        """Randomly cycles colors on the 3D model."""
        import random
        colors = ["crimson", "purple", "emerald", "dodgerblue", "orange"]
        chosen_color = random.choice(colors)
        
        self.mesh_3d.color(chosen_color)
        
        # CRITICAL: Always call Render() to force the VTK widget to redraw the updates
        self.plt.interactor.Render()

    def toggle_wireframe(self, state):
        """Toggles the mesh between solid filling and lines."""
        if state == QtCore.Qt.Checked:
            self.mesh_3d.wireframe(True)
        else:
            self.mesh_3d.wireframe(False)
            
        self.plt.interactor.Render()

    def closeEvent(self, event):
        """Cleans up the C++ underlying VTK memory when closing the window."""
        self.vtkWidget.close()
        event.accept()
        
    def pickFile(self, event):
        """Creates a file box for the user to select a file"""
        # Open the file dialog; it returns a tuple: (file_path, selected_filter)
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, 
            "Select STL File", 
            "", 
            "STL Files (*.stl)"
        )
        
        # If the user didn't cancel, update the line edit text box
        if file_path:
            self.widget_filePathBox.setText(file_path)
    
    def loadMesh(self, event):
        """Create a Mesh obj and load into the plotter"""
        if self.mesh:
            self.plt -= self.VedoMesh
            self.mesh.cleanup()
            del self.mesh
            
        self.mesh = Classes.Mesh.Mesh(self.widget_filePathBox.text())
        
        degenerateFaces = 0
        
        for face in self.mesh.Faces:
            if face.Area == 0 or face.Area == None or len(face.Vertices) < 3 or len(face.AdjacentFaces) < 3:
                degenerateFaces += 1
        
        if degenerateFaces > 0:
            self.widget_fileInfo.setText(f"File: {self.widget_filePathBox.text().split("/")[-1]}\nFaces: {len(self.mesh.Faces)}\nEdges: {len(self.mesh.Edges)}\nVertices: {len(self.mesh.Vertices)}\nDegenerate Faces: {degenerateFaces}")
        else:
            self.widget_fileInfo.setText(f"File: {self.widget_filePathBox.text().split("/")[-1]}\nFaces: {len(self.mesh.Faces)}\nEdges: {len(self.mesh.Edges)}\nVertices: {len(self.mesh.Vertices)}")
            
        points = []
        faces = []

        # FIX 1: Convert Vector3 objects back to raw lists [x, y, z]
        # for vertex in tqdm(self.mesh.Vertices, desc="Viz - Creating Vertices", unit="vertex", leave=False):
        for vertex in self.mesh.Vertices:
            points.append([vertex.Point.x, vertex.Point.y, vertex.Point.z])

        # for face in tqdm(self.Mesh.Faces, desc="Viz - Creating Faces", unit="face", leave=False):
        for face in self.mesh.Faces:
            faces.append([vertex.Id for vertex in face.Vertices])
        
        # Now vedo receives clean native lists and can form a valid homogeneous array
        self.VedoMesh = vedo.Mesh([points, faces]).linewidth(0.15).c("grey5").phong().normalize()
        self.VedoMesh.pos(0, 0, 0)

        # 2. Plot and force the camera to reset its bounding box
        # Assuming 'plt' is your vedo.Plotter instance:
        self.plt.show(self.VedoMesh, resetcam=True)
        # self.VedoMesh = vedo.Mesh(points, cells=faces)
        
        # self.plt += self.VedoMesh
        
        # self.plt.interactor.Render()
        

if __name__ == "__main__":
    # Standard Qt App execution loop
    app = QtWidgets.QApplication(sys.argv)
    window = VedoEmbeddedWindow()
    window.show()
    sys.exit(app.exec_())