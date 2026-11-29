import math
import sys
import shlex
from Classes.VizTypes import *
import SAMS.Mesh
import random
from PyQt6.QtCore import Qt

from PyQt6.QtGui import QSurfaceFormat, QIcon
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
from PyQt6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon, QFileDialog

from Classes.UIManager import UIManager


class VisualizerCore:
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
        self.objects = []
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

    # Object functions

    def add_object(self, file_path: str, vedo_mesh, name: str = "Object", reset_camera: bool = False):
        sams_mesh = SAMS.Mesh.Mesh(FilePath=file_path)

        obj_record = {
            "name": name,
            "mesh": vedo_mesh,
            "sams_mesh": sams_mesh,
            "facet_graph": None,
            "surface_graph": None,
            "visible": True
        }
        self.objects.append(obj_record)
        self.UI.add_mesh(vedo_mesh, reset_camera=reset_camera, name=name, obj_record=obj_record)
        return obj_record

    def add_vedo_object(self, vedo_mesh, name: str = "Object", reset_camera: bool = False):
    
            obj_record = {
                "name": name,
                "mesh": vedo_mesh,
                "sams_mesh": None,
                "facet_graph": None,
                "surface_graph": None,
                "visible": True
            }
            self.objects.append(obj_record)
            self.UI.add_mesh(vedo_mesh, reset_camera=reset_camera, name=name, obj_record=obj_record)
            return obj_record

    def remove_object(self, obj_record):
        """Removes the mesh record from core, UI, and viewport."""
        if obj_record in self.objects:
            self.objects.remove(obj_record)
            self.UI.remove_mesh(obj_record.VedoMesh)

    def clear_objects(self):
        """Clears all objects from core and UI."""
        self.objects.clear()
        self.UI.clear()

    def get_current_selected(self):
        """Get the currently selected object in the workspace tree"""
        item = self.UI.tree_widget.currentItem()

        if not item:
            return None
        rec = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(rec, dict) and "sams_mesh" in rec:
            return rec
        return None

    # Plugin Functions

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

    def execute_command(self, raw_input: str) -> bool:
        """
        Parses commands like: test cube color:"red" size:2.5
        and dispatches to the corresponding plugin's console_command method.
        """
        try:
            tokens = shlex.split(raw_input)
        except ValueError as err:
            self.UI.log(f"Syntax error in command: {err}")
            return True

        if len(tokens) < 2:
            return False

        ident, cmd = tokens[0].lower(), tokens[1].lower()
        key = (ident, cmd)

        if key not in self.command_registry:
            return False

        reg = self.command_registry[key]
        mod = reg["module"]

        kwargs = {}
        positional = []

        for token in tokens[2:]:
            if ":" in token:
                k, v = token.split(":", 1)
                if v.lower() == "true":
                    v = True
                elif v.lower() == "false":
                    v = False
                else:
                    try:
                        v = int(v)
                    except ValueError:
                        try:
                            v = float(v)
                        except ValueError:
                            pass
                kwargs[k] = v
            else:
                positional.append(token)

        # Check required parameters
        for spec in reg["params"]:
            if spec["required"] and spec["name"] not in kwargs:
                self.UI.log(f"Error: Missing required parameter '{spec['name']}'")
                self.UI.log(f"Usage: {reg['display']}")
                return True

        # Call plugin console handler
        if hasattr(mod, "console_command"):
            try:
                mod.console_command(reg["command"], kwargs if kwargs else positional)
            except TypeError:
                mod.console_command(reg["command"], positional)
            return True

        return False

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