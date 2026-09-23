import sys
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget
)
from PyQt6.QtCore import Qt, QTimer
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera
import vedo


class SafeQVTKWidget(QVTKRenderWindowInteractor):
    """
    Subclass that breaks the macOS Qt 6 <-> VTK infinite paint recursion loop.
    By guarding paintEvent against recursive calls and disabling WA_PaintOnScreen,
    macOS Cocoa views can render VTK without locking up the Qt event loop.
    """
    def __init__(self, parent=None, **kwargs):
        super().__init__(parent, **kwargs)
        self.setAttribute(Qt.WidgetAttribute.WA_PaintOnScreen, False)
        self._is_rendering = False

    def paintEvent(self, ev):
        if self._is_rendering:
            return
        self._is_rendering = True
        try:
            super().paintEvent(ev)
        finally:
            self._is_rendering = False


class UIManager:
    def __init__(self, core=None):
        self.core = core
        
        # Main Window setup
        self.window = QMainWindow()
        self.window.setWindowTitle("SAMS Viz")
        self.window.resize(1280, 720)

        # Central Widget & Main Layout (No Splitter, prevents resizing)
        self.central_widget = QWidget(self.window)
        self.layout = QHBoxLayout(self.central_widget)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)
        self.window.setCentralWidget(self.central_widget)

        # ==================== LEFT: 3D VIEWPORT ====================
        self.vtk_container = QWidget()
        self.vtk_layout = QVBoxLayout(self.vtk_container)
        self.vtk_layout.setContentsMargins(0, 0, 0, 0)
        
        # Use our patched widget here instead of the default QVTKRenderWindowInteractor
        self.vtkWidget = SafeQVTKWidget(self.vtk_container)
        self.vtk_layout.addWidget(self.vtkWidget)
        
        # Add to layout with stretch=1 so it takes all remaining space
        self.layout.addWidget(self.vtk_container, stretch=1)

        # Disable vedo's native keyboard hooks so it doesn't fight PyQt6
        vedo.settings.enable_default_keyboard_callbacks = False

        # ==================== RIGHT: SIDEBAR CONTAINER ====================
        self.sidebar_widget = QWidget()
        self.sidebar_widget.setFixedWidth(320)  # Lock the sidebar width completely
        self.sidebar_layout = QVBoxLayout(self.sidebar_widget)
        self.sidebar_layout.setContentsMargins(10, 10, 10, 10)
        self.sidebar_layout.setSpacing(10)
        
        # Sideways Tab Controller
        self.sidebar = QTabWidget()
        self.sidebar.setTabPosition(QTabWidget.TabPosition.East)
        self.sidebar_layout.addWidget(self.sidebar)
        
        # Add to layout with no stretch so it stays exactly 320px wide
        self.layout.addWidget(self.sidebar_widget)

        # Attach vedo.Plotter to the safe Qt widget
        self.plt = vedo.Plotter(qt_widget=self.vtkWidget, bg=(40, 40, 40))

        # Show the Qt window
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

        # Initialize VTK after Qt event loop runs
        QTimer.singleShot(100, self._initialize_vtk)

    def _initialize_vtk(self):
        """Initializes the interactor once the native macOS window has mapped."""
        self.vtkWidget.Initialize()
        self.vtkWidget.Start()
        
        # Force VTK to use Vedo's standard "Trackball Camera" rotation movement
        style = vtkInteractorStyleTrackballCamera()
        self.vtkWidget.GetRenderWindow().GetInteractor().SetInteractorStyle(style)
        
        self.vtkWidget.GetRenderWindow().Render()

    def register_sidebar_tab(self, name: str, widget: QWidget):
        """Allows plugins to append a new tab to the sidebar."""
        self.sidebar.addTab(widget, name)

    def add_mesh(self, mesh, reset_camera: bool = False):
        self.plt.add(mesh)
        if reset_camera:
            self.plt.reset_camera()
        self.vtkWidget.GetRenderWindow().Render()

    def clear(self):
        self.plt.clear()
        self.vtkWidget.GetRenderWindow().Render()