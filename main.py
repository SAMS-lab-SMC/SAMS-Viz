import sys
from PyQt5 import QtCore, QtWidgets, QtGui, Qt

# QVTKRenderWindowInteractor is the official bridge component between VTK/Vedo and Qt
from tqdm import tqdm
from vtk.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
import vedo
import Classes.Mesh
import Modules.ColorPalette
import time

class VedoEmbeddedWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SAMS-Viz")
        self.resize(1280, 720)
        
        self.settings = QtCore.QSettings()

        # 1. Main container and horizontal splitter
        self.main_widget = QtWidgets.QWidget()
        self.setCentralWidget(self.main_widget)
        self.main_layout = QtWidgets.QHBoxLayout(self.main_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)

        # Horizontal Splitter handles resizes between the viewport and the entire sidebar
        self.splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.main_layout.addWidget(self.splitter)

        # ==================== LEFT: 3D VIEWPORT ====================
        self.vtkWidget = QVTKRenderWindowInteractor(self.main_widget)
        self.splitter.addWidget(self.vtkWidget)

        vedo.settings.enable_default_keyboard_callbacks = False

        # Initialize the vedo Plotter by passing the Qt widget wrapper
        self.plt = vedo.Plotter(qt_widget=self.vtkWidget)
        self.plt.background((40, 40, 40))
        self.plt.add_callback("LeftButtonPress", self.vedo_mouse_click)
        self.plt.show()
        
        self.vedo_last_left_click = 0
        
        self.mesh = None
        self.facetGraph = None
        self.surfaceGraph = None
        self.faceToPartition = {}

        # ==================== RIGHT: SIDEBAR CONTAINER ====================
        self.sidebar_widget = QtWidgets.QWidget()
        self.sidebar_layout = QtWidgets.QVBoxLayout(self.sidebar_widget)
        self.sidebar_layout.setContentsMargins(10, 10, 10, 10)
        self.sidebar_layout.setSpacing(10)
        self.splitter.addWidget(self.sidebar_widget)

        # Configure Splitter sizing ratio: 75% Viewport, 25% Sidebar
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 1)

        # ----------------------------------------------------
        # 1. STATIC TOP CONTAINER: File Loader Area
        # ----------------------------------------------------
        self.file_loader_container = QtWidgets.QWidget()
        self.file_loader_layout = QtWidgets.QVBoxLayout(self.file_loader_container)
        self.file_loader_layout.setContentsMargins(0, 0, 0, 0)
        self.file_loader_layout.setSpacing(8)

        # Filepath input field
        self.widget_filePathBox = QtWidgets.QLineEdit(self.file_loader_container)
        self.widget_filePathBox.setPlaceholderText("Filepath to .stl file")
        self.file_loader_layout.addWidget(self.widget_filePathBox)
        
        last_file = self.settings.value("last_opened_file", "") 
        self.widget_filePathBox.setText(last_file)

        # File dialog action buttons
        self.layout_topButtons = QtWidgets.QHBoxLayout()
        self.widget_filePathSelectButton = QtWidgets.QPushButton(self.file_loader_container)
        self.widget_filePathSelectButton.setText("Select File")  
        self.widget_filePathSelectButton.clicked.connect(self.pickFile)
        self.layout_topButtons.addWidget(self.widget_filePathSelectButton)

        self.widget_fileLoadMeshButton = QtWidgets.QPushButton(self.file_loader_container)
        self.widget_fileLoadMeshButton.clicked.connect(self.loadMesh)
        self.widget_fileLoadMeshButton.setText("Load Mesh")  
        self.layout_topButtons.addWidget(self.widget_fileLoadMeshButton)
        self.file_loader_layout.addLayout(self.layout_topButtons)

        # Add the static loader container to the top of the sidebar
        self.sidebar_layout.addWidget(self.file_loader_container)

        # Visual divider line between static file loader and dynamic tab panels
        self.static_divider = QtWidgets.QFrame()
        self.static_divider.setFrameShape(QtWidgets.QFrame.HLine)
        self.static_divider.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.sidebar_layout.addWidget(self.static_divider)

        # ----------------------------------------------------
        # 2. TAB CONTROLLER: Holds Context-Specific Controls
        # ----------------------------------------------------
        self.tabWidget = QtWidgets.QTabWidget()
        self.tabWidget.setTabPosition(QtWidgets.QTabWidget.East) # Keep Tab Position on East side
        self.sidebar_layout.addWidget(self.tabWidget)

        # --- File Tab ---
        self.tab_file_info = QtWidgets.QWidget()
        self.tab_file_info_layout = QtWidgets.QVBoxLayout(self.tab_file_info)
        self.tab_file_info_layout.setAlignment(QtCore.Qt.AlignTop)
        self.tab_file_info_layout.setContentsMargins(8, 8, 8, 8)
        
        # Live mesh metadata display panel (now cleanly encapsulated inside this tab)
        self.widget_fileInfo = QtWidgets.QLabel("File:\nFaces:\nEdges:\nVertices: ")
        self.widget_fileInfo.setWordWrap(False) # Ensure path doesn't break horizontal sizing
        self.tab_file_info_layout.addWidget(self.widget_fileInfo)
        
        self.static_divider = QtWidgets.QFrame()
        self.static_divider.setFrameShape(QtWidgets.QFrame.HLine)
        self.static_divider.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.tab_file_info_layout.addWidget(self.static_divider)
        
        self.widget_fix_degen_faces = QtWidgets.QPushButton(self.tab_file_info)
        self.widget_fix_degen_faces.setText("Fix Degenerate Faces")
        self.widget_fix_degen_faces.clicked.connect(self.fixDegenerateFaces)
        self.tab_file_info_layout.addWidget(self.widget_fix_degen_faces)
        self.widget_fix_degen_faces.setEnabled(False)
        
        self.widget_split_mesh = QtWidgets.QPushButton(self.tab_file_info)
        self.widget_split_mesh.setText("Split Mesh")
        self.widget_split_mesh.clicked.connect(self.split_mesh)
        self.tab_file_info_layout.addWidget(self.widget_split_mesh)
        self.widget_split_mesh.setEnabled(False)
        
        self.tabWidget.addTab(self.tab_file_info, "File")

        # --- Partition Tab ---
        self.tab_partition = QtWidgets.QWidget()
        self.tab_partition_layout = QtWidgets.QVBoxLayout(self.tab_partition)
        self.tab_partition_layout.setAlignment(QtCore.Qt.AlignTop)
        self.tab_partition_layout.setContentsMargins(8, 8, 8, 8)
        self.tab_partition_layout.setSpacing(10)
        
        # First Input: Degree Threshold
        self.widget_threshold_input = QtWidgets.QLineEdit(self.tab_partition)
        self.widget_threshold_input.setPlaceholderText("Degree Threshold")
        int_validator = QtGui.QIntValidator()
        self.widget_threshold_input.setValidator(int_validator)
        self.tab_partition_layout.addWidget(self.widget_threshold_input)
        self.widget_threshold_input.setText(self.settings.value("partition_threshold", ""))
        
        # Button
        self.widget_create_surfacegraph = QtWidgets.QPushButton(self.tab_partition)
        self.widget_create_surfacegraph.setText("Create Surface Graph")
        self.widget_create_surfacegraph.clicked.connect(self.createSurfaceGraph)
        self.tab_partition_layout.addWidget(self.widget_create_surfacegraph)
        
        self.widget_partition_created_text = QtWidgets.QLabel("Created Partitions:", self.tab_partition)
        self.widget_partition_created_text.setWordWrap(False)
        self.tab_partition_layout.addWidget(self.widget_partition_created_text)
        
        # Divider
        self.static_divider = QtWidgets.QFrame()
        self.static_divider.setFrameShape(QtWidgets.QFrame.HLine)
        self.static_divider.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.tab_partition_layout.addWidget(self.static_divider)
        
        # Slider
        self.widget_partition_slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal, self.tab_partition)
        self.widget_partition_slider.setMinimum(-1)
        self.widget_partition_slider.setMaximum(0)
        self.widget_partition_slider.setEnabled(False)
        self.widget_partition_slider.setTickInterval(1)
        self.widget_partition_slider.valueChanged.connect(self.handle_partition_change)
        self.tab_partition_layout.addWidget(self.widget_partition_slider)
        
        # Horizontal Sub-Layout (Fixed: No parent passed to constructor)
        self.layout_horizontal_partition = QtWidgets.QHBoxLayout()
        
        # Text Label
        self.widget_partition_slider_text = QtWidgets.QLabel("Selected Partition:", self.tab_partition)
        self.widget_partition_slider_text.setWordWrap(False)
        self.layout_horizontal_partition.addWidget(self.widget_partition_slider_text)
        
        # Second Input (Fixed: Changed variable name and passed correct parent widget)
        self.widget_partition_input = QtWidgets.QLineEdit(self.tab_partition)
        self.widget_partition_input.setPlaceholderText("")
        int_validator2 = QtGui.QIntValidator()
        self.widget_partition_input.setValidator(int_validator2)
        self.widget_partition_input.textChanged.connect(self.handle_partition_change)
        self.layout_horizontal_partition.addWidget(self.widget_partition_input)
        
        # Add the horizontal layout into the main vertical layout
        self.tab_partition_layout.addLayout(self.layout_horizontal_partition)
        
        self.widget_partition_triangle_count_text = QtWidgets.QLabel("Triangles:", self.tab_partition)
        self.widget_partition_triangle_count_text.setWordWrap(False)
        self.tab_partition_layout.addWidget(self.widget_partition_triangle_count_text)
        
        self.tabWidget.addTab(self.tab_partition, "Partition")
        
        # --- AngleStep Tab ---
        self.tab_anglestep = QtWidgets.QWidget()
        self.tab_anglestep_layout = QtWidgets.QVBoxLayout(self.tab_anglestep)
        self.tab_anglestep_layout.setAlignment(QtCore.Qt.AlignTop)
        self.tab_anglestep_layout.setContentsMargins(8, 8, 8, 8)
        self.tab_anglestep_layout.setSpacing(10)
        
        self.tabWidget.addTab(self.tab_anglestep, "AngleStep")  
        
        # --- Classifier Tab ---
        self.tab_classifier = QtWidgets.QWidget()
        self.tab_classifier_layout = QtWidgets.QVBoxLayout(self.tab_classifier)
        self.tab_classifier_layout.setAlignment(QtCore.Qt.AlignTop)
        self.tab_classifier_layout.setContentsMargins(8, 8, 8, 8)
        self.tab_classifier_layout.setSpacing(10)
        
        self.tabWidget.addTab(self.tab_classifier, "Classifier")
        
        # --- Voids Tab ---
        self.tab_voids = QtWidgets.QWidget()
        self.tab_voids_layout = QtWidgets.QVBoxLayout(self.tab_voids)
        self.tab_voids_layout.setAlignment(QtCore.Qt.AlignTop)
        self.tab_voids_layout.setContentsMargins(8, 8, 8, 8)
        self.tab_voids_layout.setSpacing(10)
        
        self.tabWidget.addTab(self.tab_voids, "Voids")  
        
        # --- Color Tab ---
        self.tab_color = QtWidgets.QWidget()
        self.tab_color_layout = QtWidgets.QVBoxLayout(self.tab_color)
        self.tab_color_layout.setAlignment(QtCore.Qt.AlignTop)
        self.tab_color_layout.setContentsMargins(8, 8, 8, 8)
        self.tab_color_layout.setSpacing(10)
        
        self.widget_color_palette_label = QtWidgets.QLabel("Color Palette:")
        self.tab_color_layout.addWidget(self.widget_color_palette_label)
        
        self.widget_color_palete = QtWidgets.QComboBox(self.tab_color)
        self.widget_color_palete.addItems(["Original", "Greyscale", "Red/Green (Protanopia)", "Green/Red (Deuteranopia)", "Blue/Yellow (Tritanopia)"])
        self.widget_color_palete.currentTextChanged.connect(self.colorPaletteChanged)
        self.tab_color_layout.addWidget(self.widget_color_palete)
        self.widget_color_palete.setCurrentText(self.settings.value("color_palette", "Original"))
        Modules.ColorPalette.ColorMode = self.settings.value("color_palette", "Original")
        
        self.static_divider = QtWidgets.QFrame()
        self.static_divider.setFrameShape(QtWidgets.QFrame.HLine)
        self.static_divider.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.tab_color_layout.addWidget(self.static_divider)
        
        # Create a VStack/Scrolling List for all the selections
        # Add a + and - button
        # have + button add a new HStack that has an QLine edit and color picker
        # use - to remove
        
        self.tabWidget.addTab(self.tab_color, "Color")      

    # ==================== CONTROLLER METHODS ====================
    
    def split_mesh(self):
        pass
            
    def change_mesh_color(self):
        """Randomly cycles colors on the 3D model."""
        import random
        colors = ["crimson", "purple", "emerald", "dodgerblue", "orange"]
        chosen_color = random.choice(colors)
        self.mesh_3d.color(chosen_color)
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
        import os
        
        # Check what's currently in the box, fallback to current working directory
        current_path = self.widget_filePathBox.text()
        start_dir = os.path.dirname(current_path) if current_path else ""

        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, 
            "Select STL File", 
            start_dir, # <-- Pass the last directory here
            "STL Files (*.stl)"
        )
        if file_path:
            self.widget_filePathBox.setText(file_path)
    
    def loadMesh(self, event):
        """Create a Mesh obj and load into the plotter"""
        if not (self.widget_filePathBox.text()):
            QtWidgets.QMessageBox.critical(
                self,                      # Parent widget
                "No File Selected",         # Title of the window
                "No valid model file was provided", # Message text
                QtWidgets.QMessageBox.Ok             # Button configuration
            )
            return
        
        if self.mesh:
            self.plt -= self.VedoMesh
            self.mesh.cleanup()
            del self.facetGraph
            del self.surfaceGraph
            del self.mesh
        
        self.mesh = Classes.Mesh.Mesh(self.widget_filePathBox.text())
        self.facetGraph = self.mesh.createFacetGraph()
        Modules.ColorPalette.Seed = len(self.mesh.Faces)
        
        self.settings.setValue("last_opened_file", self.widget_filePathBox.text())
        
        degenerateFaces = 0
        
        for face in self.mesh.Faces:
            if face.Area == 0 or face.Area == None or len(face.Vertices) < 3 or len(face.AdjacentFaces) < 3:
                degenerateFaces += 1
        
        # When a file loads, switch focus to the 'File' tab automatically so the user sees updates immediately
        self.tabWidget.setCurrentWidget(self.tab_file_info)
        self.widget_split_mesh.setEnabled(True)

        if degenerateFaces > 0:
            self.widget_fix_degen_faces.setEnabled(True)
            self.widget_fileInfo.setText(f"File: {self.widget_filePathBox.text().split('/')[-1]}\nFaces: {len(self.mesh.Faces)}\nEdges: {len(self.mesh.Edges)}\nVertices: {len(self.mesh.Vertices)}\nDegenerate Faces: {degenerateFaces}")
        else:
            self.widget_fix_degen_faces.setEnabled(False)
            self.widget_fileInfo.setText(f"File: {self.widget_filePathBox.text().split('/')[-1]}\nFaces: {len(self.mesh.Faces)}\nEdges: {len(self.mesh.Edges)}\nVertices: {len(self.mesh.Vertices)}")
            
        points = []
        faces = []

        for vertex in self.mesh.Vertices:
            points.append([vertex.Point.x, vertex.Point.y, vertex.Point.z])

        for face in self.mesh.Faces:
            faces.append([vertex.Id for vertex in face.Vertices])
        
        # Now vedo receives clean native lists and can form a valid homogeneous array
        self.VedoMesh = vedo.Mesh([points, faces]).linewidth(0.15).c("grey5").phong().normalize()
        self.VedoMesh.pos(0, 0, 0)

        # Plot and force the camera to reset its bounding box
        self.plt.show(self.VedoMesh, resetcam=True)
        
    def createSurfaceGraph(self, event):
        self.surfaceGraph = self.facetGraph.createSurfaceGraph(Threshold=int(self.widget_threshold_input.text()))
        self.faceToPartition = {}
        
        self.colorPalette = Modules.ColorPalette.GetPalette(len(self.surfaceGraph.SurfaceVertices))
        
        for vertex in self.surfaceGraph.SurfaceVertices:
            for face in vertex.Faces:
                self.VedoMesh.cellcolors[face.Id] = self.colorPalette[vertex.Id]
                self.faceToPartition[face.Id] = vertex.Id
                
        
        self.widget_partition_slider.setMaximum(len(self.surfaceGraph.SurfaceVertices))
        self.widget_partition_slider.setEnabled(True)
        self.widget_partition_slider.setValue(-1)
        self.widget_partition_created_text.setText(f"Created Partitions: {len(self.surfaceGraph.SurfaceVertices)}")
        
        self.settings.setValue("partition_threshold", str(self.widget_threshold_input.text()))
        self.plt.render()
    
    def fixDegenerateFaces(self, event):
        pass
    
    def colorPaletteChanged(self, selected_mode):
        Modules.ColorPalette.ColorMode = selected_mode
        self.settings.setValue("color_palette", selected_mode)
        
        if self.surfaceGraph:
            self.colorPalette = Modules.ColorPalette.GetPalette(len(self.surfaceGraph.SurfaceVertices))
        
            for vertex in self.surfaceGraph.SurfaceVertices:
                for face in vertex.Faces:
                    self.VedoMesh.cellcolors[face.Id] = self.colorPalette[vertex.Id]
                    
            self.plt.render()
        pass
    
    def handle_partition_change(self, value):
        # Allow the user to still type in numbers
        if value == '' or value == "-":
            return
        
        # Not go out of bounds
        if int(value) >= len(self.surfaceGraph.SurfaceVertices):
            return
        
        value = int(value)
        
        self.VedoMesh.cellcolors[:, 3] = 0
        
        if value == -1:
            self.widget_partition_input.blockSignals(True)
            self.widget_partition_input.setText(f"{-1}")
            self.widget_partition_input.blockSignals(False)
            
            self.widget_partition_slider.blockSignals(True)
            self.widget_partition_slider.setValue(value)
            self.widget_partition_slider.blockSignals(False)
            
            self.widget_partition_triangle_count_text.setText(f"Triangles: {len(self.mesh.Faces)}")
            self.VedoMesh.cellcolors[:, 3] = 255
        else:
            # self.widget_partition_slider_text.setText(f"Selected Partition: {value}")
            self.widget_partition_input.blockSignals(True)
            self.widget_partition_input.setText(f"{value}")
            self.widget_partition_input.blockSignals(False)
            
            self.widget_partition_slider.blockSignals(True)
            self.widget_partition_slider.setValue(value)
            self.widget_partition_slider.blockSignals(False)
            
            self.widget_partition_triangle_count_text.setText(f"Triangles: {len(self.surfaceGraph.SurfaceVertices[value].Faces)}")
            
            facets = []
            for face in self.surfaceGraph.SurfaceVertices[value].Faces:
                facets.append(face.Id)
                
            self.VedoMesh.cellcolors[facets, 3] = 255
        
        self.plt.render()
        
    def vedo_mouse_click(self, event):
        current_tab_name = self.tabWidget.tabText(self.tabWidget.currentIndex())
        
        if (current_tab_name == "Partition"):
            if ((time.time() - self.vedo_last_left_click) < 0.5) and (self.surfaceGraph):
                selectedFaceId = self.VedoMesh.closest_point(event.picked3d, return_cell_id=True)
                partitionId = self.faceToPartition[selectedFaceId]
                self.handle_partition_change(partitionId)
        else:
            pass
            
        self.vedo_last_left_click = time.time()
        
if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    
    app.setOrganizationName("SAMS-Lab-Research")
    app.setApplicationName("SAMS-Viz")
    
    window = VedoEmbeddedWindow()
    window.show()
    sys.exit(app.exec_())