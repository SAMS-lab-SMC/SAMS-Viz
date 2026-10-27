import builtins
import os
import vedo
from Classes.VizTypes import *

MANIFEST = {
    "Name": "Viz Console Commands",
    "Version": "2026-Oct-5",
    "Description": "Base commands for the visualizer console",
    "Type": "Console",
    "AuthorIdentifier": "SAMS",
    "ConsoleIdentifier": "viz",
    "ConsoleCommands": {
        "axis": {
            "Params": [
                ("enabled", bool, True),
            ],
            "Description": "Enable/disable the visibility of the visualizer's axis"
        },
        "rendering": {
            "Params": [
                ("mode", str, True),
            ],
            "Description": "Change the rendering mode on all objects in the visualizer (glossy, wireframe, surface, flat, points)"
        },
        "add_mesh": {
            "Params": [
                ("path", str, True),
            ],
            "Description": "Import a mesh from file path or prompt with 'prompt'"
        },
    }
}


def _apply_render_mode(mesh, mode_name: str):
    """Applies representation styles across actor properties."""
    mode = mode_name.lower().strip()
    prop = mesh.properties
    prop.SetRepresentationToSurface()
    prop.EdgeVisibilityOff()
    mesh.lighting("default")

    if mode in ("glossy", "default"):
        mesh.wireframe(False)
        mesh.lighting("glossy")
    elif mode == "wireframe":
        mesh.wireframe(True)
        mesh.lighting("off")
    elif mode in ("surface", "surface+edges", "edges"):
        mesh.wireframe(False)
        mesh.lighting("glossy")
        prop.EdgeVisibilityOn()
        prop.SetEdgeColor(0.2, 0.2, 0.2)
        prop.SetLineWidth(1.0)
    elif mode == "flat":
        mesh.wireframe(False)
        mesh.flat()
    elif mode in ("points", "pointcloud"):
        prop.SetRepresentationToPoints()
        mesh.point_size(4)
    else:
        return False
    return True


def console_command(command: str, params: dict):
    core = builtins.Visualizer

    # 1. viz axis enabled:true / viz axis enabled:false
    if command == "axis":
        raw_val = params.get("enabled", True)
        if isinstance(raw_val, str):
            enabled = raw_val.lower() in ("true", "1", "yes", "on")
        else:
            enabled = bool(raw_val)

        core.UI.set_axes_visible(enabled)
        state_str = "visible" if enabled else "hidden"
        core.Notification.show("Viewport", f"Axes are now {state_str}.", level="info")
        core.UI.log(f"Axis visibility set to {enabled}.")

    # 2. viz rendering mode:"wireframe" / "glossy" / "surface" / "flat" / "points"
    elif command == "rendering":
        mode = str(params.get("mode", "glossy")).strip()
        updated_count = 0

        for obj in core.objects:
            mesh = obj.get("mesh")
            if mesh and _apply_render_mode(mesh, mode):
                updated_count += 1

        if updated_count > 0:
            core.UI.vtkWidget.GetRenderWindow().Render()
            core.Notification.show("Rendering Mode", f"Updated {updated_count} object(s) to '{mode}'.", level="info")
            core.UI.log(f"Applied rendering mode '{mode}' to {updated_count} objects.")
        else:
            core.UI.log(f"Failed to apply rendering mode '{mode}'. Valid: glossy, wireframe, surface, flat, points.")

    # 3. viz add_mesh path:"/path/to/model.stl" or viz add_mesh path:"prompt"
    elif command == "add_mesh":
        path_arg = str(params.get("path", "")).strip()

        # If user writes "prompt", open the OS file dialog using VisualizerCore.File
        if path_arg.lower() in ("prompt", "select", ""):
            selected_paths = core.File.PromptFile(extensions=["STL", "OBJ", "PLY"], limit=1)
            if not selected_paths:
                core.UI.log("Mesh import canceled.")
                return
            file_path = selected_paths[0]
        else:
            file_path = os.path.expanduser(path_arg)

        if not os.path.isfile(file_path):
            core.Notification.error_dialog("File Not Found", f"No file exists at: {file_path}")
            core.UI.log(f"Error: File does not exist: {file_path}")
            return

        try:
            mesh = vedo.Mesh(file_path).c("silver").lighting("glossy")
            name = os.path.basename(file_path)
            
            # Store in core array and display in hierarchy & viewport
            core.add_object(mesh, name=name, reset_camera=True)
            core.Notification.show("Import", f"Imported {name} into workspace.", level="info")
            core.UI.log(f"Successfully added mesh '{name}'.")
        except Exception as e:
            core.Notification.error_dialog("Import Failed", "Failed to load the specified 3D mesh.", details=str(e))
            core.UI.log(f"Error loading mesh: {e}")