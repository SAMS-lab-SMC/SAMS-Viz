import math
import sys
from Classes.VizTypes import *

# =========================================================================
# CRITICAL MACOS FIX: Import QSurfaceFormat and QVTKRenderWindowInteractor
# to set the OpenGL format BEFORE QApplication is created.
# =========================================================================
from PyQt6.QtGui import QSurfaceFormat
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon, QFileDialog

# Import UI Manager AFTER format is set
from Classes.UIManager import UIManager

class VisualizerCore:
    def __init__(self):
        # 1. Apply VTK's required OpenGL format for PyQt6 manually
        fmt = QSurfaceFormat()
        fmt.setVersion(3, 2)
        fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        fmt.setDepthBufferSize(24)
        fmt.setStencilBufferSize(8)
        fmt.setSwapBehavior(QSurfaceFormat.SwapBehavior.DoubleBuffer)
        QSurfaceFormat.setDefaultFormat(fmt)

        # 2. Start QApplication natively on the main thread
        self.app = QApplication.instance() or QApplication(sys.argv)
        self.app.setApplicationName("SAMS-Viz")
        self.app.setApplicationDisplayName("SAMS-Viz")
        self.app.setQuitOnLastWindowClosed(True)

        # 3. Setup Tray Icon directly
        tray_icon = QIcon("Icon.png")
        self.tray_icon = QSystemTrayIcon(tray_icon, self.app)
        self.tray_icon.setVisible(True)
        self.tray_icon.show()
        self.app.processEvents()

        # 4. Initialize sub-modules
        self.Math = self.Math()
        self.Color = self.Color()
        self.Notification = self.Notification(self)
        self.File = self.File()  # Inject the new File submodule
        
        # 5. Instantiate the UI manager
        self.UI = UIManager(self)

    class File:
        def PromptFile(self, extensions: list[str] = None, limit: int = 1) -> list[str]:
            """
            Opens a native OS file dialog. 
            Returns a list of absolute file paths, or an empty list if cancelled.
            """
            dialog = QFileDialog()
            
            # Set mode based on limit
            if limit == 1:
                dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
            else:
                dialog.setFileMode(QFileDialog.FileMode.ExistingFiles)

            # Build extension filters (e.g. "STL Files (*.stl)")
            if extensions:
                filters = " ".join([f"*.{ext.lower()}" for ext in extensions])
                dialog.setNameFilter(f"Supported Models ({filters});;All Files (*)")

            if dialog.exec():
                selected = dialog.selectedFiles()
                if limit > 0:
                    return selected[:limit]
                return selected
            return []

    class Math:
        pi: float

        def __init__(self):
            self.pi = math.pi

        def AngleBetween(self, v1: Vector3, v2: Vector3) -> float:
            dot_product = v1.x * v2.x + v1.y * v2.y + v1.z * v2.z
            mag1 = math.sqrt(v1.x**2 + v1.y**2 + v1.z**2)
            mag2 = math.sqrt(v2.x**2 + v2.y**2 + v2.z**2)
            if mag1 == 0 or mag2 == 0: return 0.0
            cos_angle = dot_product / (mag1 * mag2)
            cos_angle = max(-1.0, min(1.0, cos_angle))
            return math.degrees(math.acos(cos_angle))

        def DotProduct(self, v1: Vector3, v2: Vector3) -> float:
            return v1.x * v2.x + v1.y * v2.y + v1.z * v2.z

        def CrossProduct(self, v1: Vector3, v2: Vector3) -> Vector3:
            return Vector3((v1.y * v2.z) - (v1.z * v2.y), (v1.z * v2.x) - (v1.x * v2.z), (v1.x * v2.y) - (v1.y * v2.x))

        def VectorDifference(self, v1: Vector3, v2: Vector3) -> Vector3:
            return Vector3(v2.x - v1.x, v2.y - v1.y, v2.z - v1.z)
        
    class Color:
        ActiveColorMode: "ColorMode"

        def __init__(self):
            self.ActiveColorMode = ColorMode.Original

        def GeneratePalette(self, n_Colors: int, Seed=-1) -> list[Color]:
            gradient_stops = []
            match self.ActiveColorMode:
                case ColorMode.Original:
                    gradient_stops = [(0.00, Color.FromHex("FF0000")), (0.22, Color.FromHex("4AD5FF")), (0.33, Color.FromHex("00A93E")), (0.49, Color.FromHex("FFEF08")), (0.66, Color.FromHex("008EE1")), (1, Color.FromHex("FFFFFF"))]
                case ColorMode.Greyscale:
                    gradient_stops = [(0.00, Color.FromHex("000000")), (1, Color.FromHex("FFFFFF"))]
                case ColorMode.RGProtanopia:
                    gradient_stops = [(0.00, Color.FromHex("FF0000")), (0.22, Color.FromHex("4AD5FF")), (0.33, Color.FromHex("00A93E")), (0.49, Color.FromHex("FFEF08")), (0.66, Color.FromHex("008EE1")), (1, Color.FromHex("FFFFFF"))]
                case ColorMode.GRDeuteranopia:
                    gradient_stops = [(0.00, Color.FromHex("FF0000")), (0.33, Color.FromHex("008EE1")), (0.66, Color.FromHex("DD3F96")), (1, Color.FromHex("FFFFFF"))]

            palette = []
            for i in range(n_Colors):
                t = i / (n_Colors - 1) if n_Colors > 1 else 0.0
                for j in range(len(gradient_stops) - 1):
                    t_start, c_start = gradient_stops[j]
                    t_end, c_end = gradient_stops[j + 1]
                    if t_start <= t <= t_end:
                        segment_range = t_end - t_start
                        local_t = (t - t_start) / segment_range if segment_range > 0 else 0.0

                        r = int(c_start.r + local_t * (c_end.r - c_start.r))
                        g = int(c_start.g + local_t * (c_end.g - c_start.g))
                        b = int(c_start.b + local_t * (c_end.b - c_start.b))
                        
                        a_start = getattr(c_start, 'a', 255)
                        a_end = getattr(c_end, 'a', 255)
                        a = int(a_start + local_t * (a_end - a_start))
                        
                        palette.append(Color(r, g, b, a))
                        break
            return palette
        
    class Notification:
        def __init__(self, Core):
            self.Core = Core

        def show(self, title: str, message: str, level: str = "info", duration_ms: int = 5000):
            icon_map = {"info": QSystemTrayIcon.MessageIcon.Information, "warning": QSystemTrayIcon.MessageIcon.Warning, "error": QSystemTrayIcon.MessageIcon.Critical}
            icon = icon_map.get(level.lower(), QSystemTrayIcon.MessageIcon.Information)
            
            
            # CRITICAL MACOS FIX: QSystemTrayIcon.showMessage hangs unpackaged Python apps.
            # Reroute to console until the app is packaged into a .app bundle.
            print(f"[{level.upper()}] {title}: {message}")

        def error_dialog(self, title: str, message: str, details: str | None = None, parent=None):
            msg_box = QMessageBox(parent)
            msg_box.setIcon(QMessageBox.Icon.Critical)
            msg_box.setWindowTitle(title)
            msg_box.setText(message)
            if details:
                msg_box.setDetailedText(details)
            msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
            return msg_box.exec()

        def __call__(self, title: str, message: str, level: str = "info"):
            self.show(title, message, level)