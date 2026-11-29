import builtins
import numpy as np
import vtk
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, 
    QColorDialog, QFrame, QComboBox, QTextEdit
)
from PyQt6.QtCore import Qt, QObject, QEvent
from PyQt6.QtGui import QColor, QFont
import vedo

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..Classes.VisualizerCore import VisualizerCore
    from ..Classes.UIManager import UIManager
    Visualizer: VisualizerCore = None
    UICore: UIManager = None


MANIFEST = {
    "Name": "Object",
    "Version": "2026-Nov-05",
    "Description": "Inspect object, vertex, and face properties, with interactive picking, multi-selection, and coloring.",
    "Type": "Plugin",
    "AuthorIdentifier": "SAMS",
    "ConsoleIdentifier": "obj"
}

# 1. State Tracking
selected_mesh = None
selected_mesh_name = ""
selected_cell_ids = set()
selected_vertex_ids = set()
selected_objects = []

active_face_color = [255, 69, 0]  # Orange-Red RGB
highlight_actors = []
INSPECT_MODES = ["Object", "Face", "Vertex"]
current_inspect_mode = "Object"

cell_picker = vtk.vtkCellPicker()
cell_picker.SetTolerance(0.005)

# 2. UI Layout
plugin_widget = QWidget()
layout = QVBoxLayout(plugin_widget)
layout.setAlignment(Qt.AlignmentFlag.AlignTop)
layout.setSpacing(9)

def _make_divider():
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFrameShadow(QFrame.Shadow.Sunken)
    line.setStyleSheet("margin-top: 4px; margin-bottom: 4px;")
    return line

# Selection Mode
lbl_mode = QLabel("Selection Mode ('m' to cycle)")
lbl_mode.setStyleSheet("font-weight: bold; font-size: 12px;")
layout.addWidget(lbl_mode)

combo_mode = QComboBox()
combo_mode.addItems(INSPECT_MODES)
combo_mode.setCurrentIndex(0)
layout.addWidget(combo_mode)

lbl_hint = QLabel("Tip: Hold ⌘ (Cmd) or Ctrl to multi-select")
lbl_hint.setStyleSheet("color: #888; font-size: 10px; font-style: italic;")
layout.addWidget(lbl_hint)

layout.addWidget(_make_divider())

# Properties Display Box
lbl_info_title = QLabel("Inspection Properties")
lbl_info_title.setStyleSheet("font-weight: bold;")
layout.addWidget(lbl_info_title)

txt_info = QTextEdit()
txt_info.setReadOnly(True)
txt_info.setFont(QFont("Courier", 9))
txt_info.setFixedHeight(180)
txt_info.setPlaceholderText("Click in the viewport to select elements...")
layout.addWidget(txt_info)

layout.addWidget(_make_divider())

# Mesh & Face Styling
lbl_style_title = QLabel("Appearance & Coloring")
lbl_style_title.setStyleSheet("font-weight: bold;")
layout.addWidget(lbl_style_title)

btn_mesh_color = QPushButton("Change Object Color")
layout.addWidget(btn_mesh_color)

btn_pick_face_color = QPushButton("Choose Paint Color")
layout.addWidget(btn_pick_face_color)

btn_apply_face_color = QPushButton("Apply Color to Selected Faces")
btn_apply_face_color.setStyleSheet("background-color: #388E3C; color: white; font-weight: bold;")
layout.addWidget(btn_apply_face_color)

btn_reset_faces = QPushButton("Reset Face Colors")
layout.addWidget(btn_reset_faces)

btn_clear_selection = QPushButton("Clear Selection")
layout.addWidget(btn_clear_selection)

layout.addStretch()


# =========================================================================
# Lightweight 1D Line Highlight Pipeline
# =========================================================================
def clear_inspect_overlays():
    """Removes all highlight line actors without touching mesh geometry."""
    global highlight_actors
    plt = Visualizer.UI.plt
    for actor in highlight_actors:
        try:
            plt.remove(actor)
        except Exception:
            pass
    highlight_actors.clear()
    Visualizer.UI.vtkWidget.GetRenderWindow().Render()

def _add_line_highlight(start_points, end_points):
    """
    Renders pure 1D wire lines over edges. 
    Completely immune to normal distortion, Z-fighting, and surface blackening.
    """
    global highlight_actors
    if not start_points or not end_points:
        return
    plt = Visualizer.UI.plt
    lines = vedo.Lines(start_points, end_points, c="gold", lw=4)
    lines.lighting("off")
    plt.add(lines)
    highlight_actors.append(lines)

def _compute_triangle_normal_and_area(p0, p1, p2):
    cross = np.cross(p1 - p0, p2 - p0)
    norm = np.linalg.norm(cross)
    area = 0.5 * norm
    normal = cross / norm if norm > 1e-12 else np.array([0.0, 0.0, 1.0])
    return normal, area

def update_object_display():
    """Highlights selected objects with a clean wireframe bounding box."""
    global selected_objects
    clear_inspect_overlays()

    if not selected_objects:
        txt_info.setText("No object selected.\nClick an object in the viewport to select.")
        return

    info_lines = [f"--- Selected Objects ({len(selected_objects)}) ---"]
    for i, obj in enumerate(selected_objects):
        mesh = obj["mesh"].VedoMesh
        name = obj["mesh"].Name
        b = mesh.bounds()
        center = mesh.center_of_mass()
        vol = mesh.volume() if mesh.is_closed() else 0.0

        info_lines.append(
            f"[{i+1}] {name}\n"
            f"  Faces: {mesh.ncells:,} | Verts: {mesh.npoints:,}\n"
            f"  Center: ({center[0]:.2f}, {center[1]:.2f}, {center[2]:.2f})\n"
            f"  Bounds: [{b[0]:.1f}, {b[1]:.1f}] x [{b[2]:.1f}, {b[3]:.1f}] x [{b[4]:.1f}, {b[5]:.1f}]\n"
            f"  Volume: {f'{vol:.2f}' if vol > 0 else 'Open Surface'}"
        )

        box = mesh.box().wireframe(True).c("gold")
        box.properties.SetLineWidth(2.5)
        box.lighting("off")
        Visualizer.UI.plt.add(box)
        highlight_actors.append(box)

    txt_info.setText("\n".join(info_lines))
    Visualizer.UI.vtkWidget.GetRenderWindow().Render()

def update_face_display():
    """Highlights face boundaries using 1D lines without surface re-extraction."""
    global selected_mesh, selected_cell_ids
    clear_inspect_overlays()

    if not selected_mesh or not selected_cell_ids:
        txt_info.setText(f"Mode: Face\nObject: {selected_mesh_name or 'None'}\nClick faces to select.")
        return

    poly_data = selected_mesh.dataset
    face_list = list(selected_cell_ids)

    # Build perimeter segment lines for all selected faces
    starts = []
    ends = []
    for cid in face_list:
        cell = poly_data.GetCell(cid)
        n = cell.GetNumberOfPoints()
        pts = [np.array(poly_data.GetPoint(cell.GetPointId(i))) for i in range(n)]
        for i in range(n):
            starts.append(pts[i])
            ends.append(pts[(i + 1) % n])

    _add_line_highlight(starts, ends)

    if len(face_list) == 1:
        cid = face_list[0]
        cell = poly_data.GetCell(cid)
        n_pts = cell.GetNumberOfPoints()
        vert_ids = [cell.GetPointId(i) for i in range(n_pts)]
        pts = [np.array(poly_data.GetPoint(pid)) for pid in vert_ids]
        centroid = np.mean(pts, axis=0)
        
        normal, area = _compute_triangle_normal_and_area(pts[0], pts[1], pts[2])

        # Query edge neighbors without recomputing mesh normals
        all_adj_faces = []
        edge_id_list = vtk.vtkIdList()
        for i in range(n_pts):
            p1_id = vert_ids[i]
            p2_id = vert_ids[(i + 1) % n_pts]
            poly_data.GetCellEdgeNeighbors(cid, p1_id, p2_id, edge_id_list)
            for j in range(edge_id_list.GetNumberOfIds()):
                all_adj_faces.append(edge_id_list.GetId(j))

        txt_info.setText(
            f"--- Face Inspector ---\n"
            f"Object:        {selected_mesh_name}\n"
            f"Face ID:       {cid}\n"
            f"Area:          {area:.4f}\n"
            f"Centroid:      ({centroid[0]:.2f}, {centroid[1]:.2f}, {centroid[2]:.2f})\n"
            f"Normal:        ({normal[0]:.3f}, {normal[1]:.3f}, {normal[2]:.3f})\n"
            f"Vertex IDs:    {vert_ids}\n"
            f"Neighbor IDs:  {all_adj_faces} ({len(all_adj_faces)})\n"
            f"(Hold ⌘ to multi-select faces)"
        )
    else:
        total_area = 0.0
        for cid in face_list:
            cell = poly_data.GetCell(cid)
            if cell.GetNumberOfPoints() >= 3:
                p0 = np.array(poly_data.GetPoint(cell.GetPointId(0)))
                p1 = np.array(poly_data.GetPoint(cell.GetPointId(1)))
                p2 = np.array(poly_data.GetPoint(cell.GetPointId(2)))
                _, a = _compute_triangle_normal_and_area(p0, p1, p2)
                total_area += a

        txt_info.setText(
            f"--- Multi-Face Inspector ---\n"
            f"Object:         {selected_mesh_name}\n"
            f"Selected Count: {len(face_list)}\n"
            f"Total Area:     {total_area:.4f}\n"
            f"Face IDs:       {sorted(face_list)[:20]}{'...' if len(face_list) > 20 else ''}"
        )

    Visualizer.UI.vtkWidget.GetRenderWindow().Render()

def update_vertex_display():
    """Highlights edges radiating from selected vertices using 1D gold lines."""
    global selected_mesh, selected_vertex_ids
    clear_inspect_overlays()

    if not selected_mesh or not selected_vertex_ids:
        txt_info.setText(f"Mode: Vertex\nObject: {selected_mesh_name or 'None'}\nClick vertices to select.")
        return

    poly_data = selected_mesh.dataset
    vert_list = list(selected_vertex_ids)

    # Collect unique edge lines surrounding the vertex
    starts = []
    ends = []
    seen_edges = set()

    for vid in vert_list:
        cell_id_list = vtk.vtkIdList()
        poly_data.GetPointCells(vid, cell_id_list)
        for i in range(cell_id_list.GetNumberOfIds()):
            cid = cell_id_list.GetId(i)
            cell = poly_data.GetCell(cid)
            n = cell.GetNumberOfPoints()
            pids = [cell.GetPointId(j) for j in range(n)]
            for j in range(n):
                edge = tuple(sorted([pids[j], pids[(j + 1) % n]]))
                if edge not in seen_edges:
                    seen_edges.add(edge)
                    starts.append(np.array(poly_data.GetPoint(edge[0])))
                    ends.append(np.array(poly_data.GetPoint(edge[1])))

    _add_line_highlight(starts, ends)

    if len(vert_list) == 1:
        vid = vert_list[0]
        base_point = np.array(poly_data.GetPoint(vid))

        cell_id_list = vtk.vtkIdList()
        poly_data.GetPointCells(vid, cell_id_list)
        connected_face_ids = [cell_id_list.GetId(i) for i in range(cell_id_list.GetNumberOfIds())]

        # Calculate vertex normal by averaging adjacent face normals
        face_normals = []
        for fid in connected_face_ids:
            cell = poly_data.GetCell(fid)
            if cell.GetNumberOfPoints() >= 3:
                p0 = np.array(poly_data.GetPoint(cell.GetPointId(0)))
                p1 = np.array(poly_data.GetPoint(cell.GetPointId(1)))
                p2 = np.array(poly_data.GetPoint(cell.GetPointId(2)))
                fn, _ = _compute_triangle_normal_and_area(p0, p1, p2)
                face_normals.append(fn)

        v_normal = np.mean(face_normals, axis=0) if face_normals else np.array([0, 0, 1])
        v_norm_len = np.linalg.norm(v_normal)
        if v_norm_len > 1e-12:
            v_normal /= v_norm_len

        txt_info.setText(
            f"--- Vertex Inspector ---\n"
            f"Object:          {selected_mesh_name}\n"
            f"Vertex ID:       {vid}\n"
            f"Position:        ({base_point[0]:.3f}, {base_point[1]:.3f}, {base_point[2]:.3f})\n"
            f"Normal Vector:   ({v_normal[0]:.3f}, {v_normal[1]:.3f}, {v_normal[2]:.3f})\n"
            f"Connected Faces: {connected_face_ids} ({len(connected_face_ids)})\n"
            f"(Hold ⌘ to multi-select vertices)"
        )
    else:
        txt_info.setText(
            f"--- Multi-Vertex Inspector ---\n"
            f"Object:         {selected_mesh_name}\n"
            f"Selected Count: {len(vert_list)}\n"
            f"Vertex IDs:     {sorted(vert_list)[:20]}{'...' if len(vert_list) > 20 else ''}"
        )

    Visualizer.UI.vtkWidget.GetRenderWindow().Render()


# =========================================================================
# Viewport Click / Picking Pipeline
# =========================================================================
def _on_interactor_click(interactor, event):
    global selected_mesh, selected_mesh_name, selected_objects
    global selected_cell_ids, selected_vertex_ids, current_inspect_mode

    click_pos = interactor.GetEventPosition()
    renderer = Visualizer.UI.plt.renderer
    is_cmd_pressed = bool(interactor.GetControlKey())

    cell_picker.Pick(click_pos[0], click_pos[1], 0, renderer)
    picked_actor = cell_picker.GetActor()

    if not picked_actor:
        return

    clicked_mesh = None
    clicked_name = "Object"
    if hasattr(Visualizer, "objects"):
        for rec in Visualizer.objects:
            m = rec.get("mesh")
            if m and hasattr(m, "actor") and m.actor == picked_actor:
                clicked_mesh = m
                clicked_name = rec.get("name", "Object")
                break

    if not clicked_mesh:
        return

    # Mode 1: Object Mode
    if current_inspect_mode == "Object":
        obj_record = {"name": clicked_name, "mesh": clicked_mesh}
        if is_cmd_pressed:
            existing = [o for o in selected_objects if o["mesh"] == clicked_mesh]
            if existing:
                selected_objects.remove(existing[0])
            else:
                selected_objects.append(obj_record)
        else:
            selected_objects = [obj_record]

        selected_mesh = clicked_mesh
        selected_mesh_name = clicked_name
        update_object_display()

    # Mode 2: Face Mode
    elif current_inspect_mode == "Face":
        cell_id = cell_picker.GetCellId()
        if cell_id >= 0:
            if selected_mesh != clicked_mesh:
                selected_mesh = clicked_mesh
                selected_mesh_name = clicked_name
                selected_cell_ids.clear()

            if is_cmd_pressed:
                if cell_id in selected_cell_ids:
                    selected_cell_ids.remove(cell_id)
                else:
                    selected_cell_ids.add(cell_id)
            else:
                selected_cell_ids = {cell_id}

            update_face_display()

    # Mode 3: Vertex Mode
    elif current_inspect_mode == "Vertex":
        pick_pt = cell_picker.GetPickPosition()
        closest_vid = clicked_mesh.closest_point(pick_pt, return_point_id=True)
        if closest_vid is not None and closest_vid >= 0:
            if selected_mesh != clicked_mesh:
                selected_mesh = clicked_mesh
                selected_mesh_name = clicked_name
                selected_vertex_ids.clear()

            if is_cmd_pressed:
                if closest_vid in selected_vertex_ids:
                    selected_vertex_ids.remove(closest_vid)
                else:
                    selected_vertex_ids.add(closest_vid)
            else:
                selected_vertex_ids = {closest_vid}

            update_vertex_display()

interactor = Visualizer.UI.vtkWidget.GetRenderWindow().GetInteractor()
interactor.AddObserver("LeftButtonPressEvent", _on_interactor_click, 1.0)


# =========================================================================
# Mode Switching & Keyboard Handling
# =========================================================================
def on_mode_dropdown_changed(index: int):
    global current_inspect_mode
    current_inspect_mode = INSPECT_MODES[index]
    clear_inspect_overlays()

    if current_inspect_mode == "Object":
        update_object_display()
    elif current_inspect_mode == "Face":
        update_face_display()
    elif current_inspect_mode == "Vertex":
        update_vertex_display()

def cycle_inspect_mode():
    next_idx = (combo_mode.currentIndex() + 1) % len(INSPECT_MODES)
    combo_mode.setCurrentIndex(next_idx)

class KeyPressFilter(QObject):
    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_M:
                focus_widget = Visualizer.app.focusWidget()
                if focus_widget in (
                    Visualizer.UI.input_console, 
                    Visualizer.UI.output_console
                ):
                    return False
                cycle_inspect_mode()
                return True
        return super().eventFilter(watched, event)

key_filter = KeyPressFilter(plugin_widget)
Visualizer.UI.window.installEventFilter(key_filter)


# =========================================================================
# Color Application Pipeline
# =========================================================================
def _ensure_mesh_cell_colors(mesh):
    poly = mesh.dataset
    cell_data = poly.GetCellData()
    existing_scalars = cell_data.GetScalars()

    if existing_scalars is None or existing_scalars.GetNumberOfComponents() != 4:
        n_cells = mesh.ncells
        base_color = mesh.color()
        r = int(base_color[0] * 255)
        g = int(base_color[1] * 255)
        b = int(base_color[2] * 255)
        a = int(mesh.alpha() * 255)

        rgba_arr = vtk.vtkUnsignedCharArray()
        rgba_arr.SetName("RGBA")
        rgba_arr.SetNumberOfComponents(4)
        rgba_arr.SetNumberOfTuples(n_cells)
        
        fill_val = np.array([r, g, b, a], dtype=np.uint8)
        raw_bytes = np.tile(fill_val, n_cells).tobytes()
        rgba_arr.SetVoidArray(raw_bytes, n_cells * 4, 1)

        cell_data.SetScalars(rgba_arr)

        mapper = mesh.actor.GetMapper()
        mapper.ScalarVisibilityOn()
        mapper.SetScalarModeToUseCellData()
        mapper.SetColorModeToDirectScalars()
        return rgba_arr
    
    return existing_scalars

def on_change_mesh_color():
    global selected_objects, selected_mesh
    target_meshes = [o["mesh"] for o in selected_objects] if selected_objects else ([selected_mesh] if selected_mesh else [])
    if not target_meshes:
        return

    qcolor = QColorDialog.getColor(initial=QColor("silver"), parent=plugin_widget)
    if qcolor.isValid():
        r, g, b = qcolor.red() / 255.0, qcolor.green() / 255.0, qcolor.blue() / 255.0
        for m in target_meshes:
            m.dataset.GetCellData().SetScalars(None)
            m.actor.GetMapper().ScalarVisibilityOff()
            m.c((r, g, b))
        Visualizer.UI.vtkWidget.GetRenderWindow().Render()

def pick_face_paint_color():
    global active_face_color
    qcolor = QColorDialog.getColor(
        initial=QColor(active_face_color[0], active_face_color[1], active_face_color[2]), 
        parent=plugin_widget
    )
    if qcolor.isValid():
        active_face_color = [qcolor.red(), qcolor.green(), qcolor.blue()]
        btn_apply_face_color.setStyleSheet(
            f"background-color: rgb({active_face_color[0]},{active_face_color[1]},{active_face_color[2]});"
            "color: white; font-weight: bold;"
        )

def apply_color_to_selection():
    global selected_mesh, selected_cell_ids, active_face_color
    if not selected_mesh or not selected_cell_ids:
        Visualizer.UI.log("No faces selected to color. Select face(s) in Face mode first.")
        return

    scalars = _ensure_mesh_cell_colors(selected_mesh)
    r, g, b = active_face_color[0], active_face_color[1], active_face_color[2]
    a = int(selected_mesh.alpha() * 255)

    for cid in selected_cell_ids:
        scalars.SetTuple4(cid, r, g, b, a)

    scalars.Modified()
    selected_mesh.dataset.GetCellData().SetScalars(scalars)
    selected_mesh.actor.GetMapper().ScalarVisibilityOn()
    selected_mesh.actor.GetMapper().SetColorModeToDirectScalars()
    selected_mesh.actor.GetMapper().Modified()

    clear_inspect_overlays()
    Visualizer.UI.log(f"Colored {len(selected_cell_ids)} face(s).")
    selected_cell_ids.clear()
    update_face_display()

def reset_all_faces():
    global selected_mesh, selected_cell_ids
    if not selected_mesh:
        return
    selected_mesh.dataset.GetCellData().SetScalars(None)
    selected_mesh.actor.GetMapper().ScalarVisibilityOff()
    selected_mesh.c(selected_mesh.color())
    selected_cell_ids.clear()
    clear_inspect_overlays()
    Visualizer.UI.vtkWidget.GetRenderWindow().Render()
    Visualizer.UI.log("Reset all face colors.")

def clear_all_selection():
    global selected_objects, selected_cell_ids, selected_vertex_ids
    selected_objects.clear()
    selected_cell_ids.clear()
    selected_vertex_ids.clear()
    clear_inspect_overlays()
    txt_info.clear()

def update_selection_from_tree(item=None, column=0):
    global selected_mesh, selected_mesh_name, selected_objects
    if not item:
        item = Visualizer.UI.tree_widget.currentItem()
    if not item:
        return

    rec = item.data(0, Qt.ItemDataRole.UserRole)
    if isinstance(rec, dict):
        selected_mesh = rec.get("mesh")
        selected_mesh_name = rec.get("name", "Object")
    else:
        selected_mesh = rec
        selected_mesh_name = item.text(0)

    selected_objects = [{"name": selected_mesh_name, "mesh": selected_mesh}]
    clear_inspect_overlays()

    if current_inspect_mode == "Object":
        update_object_display()
    elif current_inspect_mode == "Face":
        update_face_display()
    elif current_inspect_mode == "Vertex":
        update_vertex_display()

    # Visualizer.UI.switch_plugin("Object")


# Connect signals
combo_mode.currentIndexChanged.connect(on_mode_dropdown_changed)
btn_mesh_color.clicked.connect(on_change_mesh_color)
btn_pick_face_color.clicked.connect(pick_face_paint_color)
btn_apply_face_color.clicked.connect(apply_color_to_selection)
btn_clear_selection.clicked.connect(clear_all_selection)
btn_reset_faces.clicked.connect(reset_all_faces)

Visualizer.UI.tree_widget.itemClicked.connect(update_selection_from_tree)
Visualizer.UI.tree_widget.itemSelectionChanged.connect(update_selection_from_tree)

# Register the plugin tab
Visualizer.UI.register_sidebar_tab(MANIFEST["Name"], plugin_widget)