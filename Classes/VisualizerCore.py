import math
import os
import random
import shlex
import sys
from pathlib import Path

import SAMS.Mesh
import vedo
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QSurfaceFormat
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox, QSystemTrayIcon
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor

from Classes.UIManager import UIManager
from Classes.VizTypes import *
import gc

class VisualizerCore:
    Objects: list["VisualizerObject"] = []

    def __init__(self):

        # 1. Apply VTK's required OpenGL format for PyQt6 on macOS only
        if sys.platform == "darwin":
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
        self.app.setWindowIcon(QIcon("Icon.png"))
        self.app.setQuitOnLastWindowClosed(True)

        # 3. Storage & Command Registries
        self.Objects = []
        self.command_registry = {}  # Key: (identifier, cmd_name)

        # 4. Initialize sub-modules
        self.Math = self.Math()
        self.Color = self.Color()
        self.Notification = self.Notification(self)
        self.File = self.File()

        # 5. Instantiate the UI manager
        self.UI = UIManager(self)

        core = SAMS.Mesh.Core
        coreStr = "Python (slow)"

        if core == "meshcore_fast":
            coreStr = "C++ (fast)"

        self.UI.log(f"SAMS Mesh Core: {coreStr}")

    def AddFileMesh(self, FilePath: str, VedoMesh: vedo.Mesh = None, Name: str = "", CreateFacetGraph: bool = False, CreateSurfaceGraph: float = 0) -> VisualizerObject:
        # First check that the file path exists
        if not os.path.exists(FilePath):
            # TODO: Prompt with Error
            self.UI.log(f"Unable to locate '{FilePath}'")
            return

        # Create a VizObj
        vizobj = VisualizerObject()

        vizobj.FilePath = Path(FilePath)
        vizobj.Visible = True

        vizobj.Name = Name or vizobj.FilePath.name
        vizobj.VedoMesh = VedoMesh or vedo.Mesh(FilePath)
        vizobj.SAMSMesh = SAMS.Mesh.Mesh(FilePath=FilePath) or None

        # If a FacetGraph has been requested
        if CreateFacetGraph:
            vizobj.FacetGraph = vizobj.SAMSMesh.createFacetGraph()
            self.UI.log(f"FacetGraph Created")
        else:
            vizobj.FacetGraph = None

        vizobj.SurfaceGraph = {}
        if CreateFacetGraph > 0:
            # Make one just incase it hasn't been made, since we cant make a SurfaceGraph without it
            if vizobj.FacetGraph == None:
                vizobj.FacetGraph = vizobj.SAMSMesh.createFacetGraph()
                self.UI.log(f"FacetGraph Created")

            # Save the SurfaceGraph to a dict so we can cache different thresholds
            vizobj.SurfaceGraph[CreateSurfaceGraph] = vizobj.FacetGraph.createSurfaceGraph(Threshold=CreateSurfaceGraph)
            self.UI.log(f"SurfaceGraph (Threshold: {CreateSurfaceGraph}) Created")

        self.Objects.append(vizobj)
        # TODO: UIManager rewrite
        self.UI.add_mesh(vizobj.VedoMesh, name=Name, obj_record=vizobj, reset_camera=True)
        return vizobj

    def AddVedoMesh(self, VedoMesh: vedo.Mesh, Name: str = "") -> VisualizerObject:
        # Create a VizObj
        vizobj = VisualizerObject()

        vizobj.FilePath = None
        vizobj.Visible = True

        vizobj.Name = Name or vizobj.FilePath.name
        vizobj.VedoMesh = VedoMesh or "Imported Vedo Object"

        if vizobj.VedoMesh == None:
            # TODO: Prompt with Error
            self.UI.log(f"Error loading VedoMesh")
            return
            
        vizobj.FacetGraph = None
        vizobj.SurfaceGraph = {}
        vizobj.SAMSMesh = None

        self.Objects.append(vizobj)
        # TODO: UIManager rewrite
        self.UI.add_mesh(vizobj.VedoMesh, name=Name, obj_record=vizobj, reset_camera=True)
        return vizobj

    # TODO: bind "Del" key to this function on active selected
    # FIXME: lowkey small memory leak here bc of C++ code ✍️(◔◡◔)
    def RemoveObject(self, Object: VisualizerObject) -> bool:
        if Object not in self.Objects:
            # TODO: Prompt with Error
            self.UI.log("Attempted to delete object that doesn't exist in workspace")
            return False

        self.UI.remove_mesh(Object.VedoMesh)

        # Remove from self.Objects so the workspace drops its reference
        if isinstance(self.Objects, dict):
            del self.Objects[Object]
        else:
            self.Objects.remove(Object)

        # Use getattr() so missing optional attributes default to None instead of crashing
        if getattr(Object, "SAMSMesh", None) is not None:
            del Object.SAMSMesh
            Object.SAMSMesh = None

        if getattr(Object, "FacetGraph", None) is not None:
            del Object.FacetGraph
            Object.FacetGraph = None

        surface_graph = getattr(Object, "SurfaceGraph", None)
        if surface_graph is not None:
            surface_graph.clear()
            Object.SurfaceGraph = None

        Object.VedoMesh = None
        return True

    def RemoveAllObjects(self) -> None:
        # Iterate over a shallow copy (list(...)) so removing items doesn't skip elements
        for obj in list(self.Objects):
            self.RemoveObject(obj)

        gc.collect()

    # FIXME: gemini did not cook with this og structure (⊙ˍ⊙)
    # using this bs solution for now
    def GetCurrentSelected(self) -> VisualizerObject | None:
        item = self.UI.tree_widget.currentItem()
        if item is None:
            return None

        # 1. Standard PyQt6 approach (if UIManager stores obj_record via setData)
        obj = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(obj, VisualizerObject):
            return obj

        # 2. Fallback: if UIManager attached it as an attribute or only stored the name
        if hasattr(item, "obj_record"):
            return item.obj_record

        return next((o for o in self.Objects if o.Name == item.text(0)), None)
    
    def register_plugin(self, module, manifest: dict):
            """Indexes console commands in format: <identifier> <command> <params>."""
            if not manifest or "ConsoleCommands" not in manifest:
                return
    
            identifier = manifest.get("ConsoleIdentifier", "").strip().lower()
            commands = manifest.get("ConsoleCommands", {})
    
            for cmd_name, cmd_meta in commands.items():
                params_raw = cmd_meta.get("Params", [])
                param_hints = []
                param_spec = []
    
                for p in params_raw:
                    p_items = list(p) if isinstance(p, (set, tuple, list)) else []
                    p_name = "param"
                    p_type = "any"
                    p_required = False
    
                    for item in p_items:
                        if isinstance(item, str):
                            p_name = item
                        elif isinstance(item, type):
                            p_type = item.__name__
                        elif isinstance(item, bool):
                            p_required = item
    
                    param_spec.append({"name": p_name, "type": p_type, "required": p_required})
    
                    if p_required:
                        param_hints.append(f"<{p_name}:{p_type}>")
                    else:
                        param_hints.append(f"[{p_name}:{p_type}]")
    
                hint_str = " ".join(param_hints)
                cmd_full = f"{identifier} {cmd_name}".strip()
                display_text = f"{cmd_full} {hint_str}".strip()
    
                self.command_registry[(identifier, cmd_name.lower())] = {
                    "module": module,
                    "meta": cmd_meta,
                    "identifier": identifier,
                    "command": cmd_name,
                    "params": param_spec,
                    "command_base": cmd_full,
                    "display": display_text
                }
    
            # Update autocomplete in UI
            suggestions = [entry["display"] for entry in self.command_registry.values()]
            self.UI.update_command_completer(suggestions)

    # Submodules

    class File:
        def PromptFile(self, extensions: list[str] = None, limit: int = 1) -> list[str]:
            """
            Opens a native OS file dialog.
            Returns a list of absolute file paths, or an empty list if cancelled.
            """
            dialog = QFileDialog()

            if limit == 1:
                dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
            else:
                dialog.setFileMode(QFileDialog.FileMode.ExistingFiles)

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
            if mag1 == 0 or mag2 == 0:
                return 0.0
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

        def GeneratePalette(self, n_Colors: int, Shuffle=True) -> list[Color]:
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
            if Shuffle:
                random.shuffle(palette)

            return palette

    class Notification:
        def __init__(self, Core):
            self.Core = Core

        def show(self, title: str, message: str, level: str = "info", duration_ms: int = 5000):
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