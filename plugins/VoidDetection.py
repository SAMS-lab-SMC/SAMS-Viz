import builtins
import csv
import gc
from pathlib import Path
import time
import numpy as np
import vtk
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel,
    QSpinBox, QFrame, QCheckBox
)
from PyQt6.QtCore import Qt
from typing import TYPE_CHECKING

import Modules.tqdm_web
from SAMS import Mesh

if TYPE_CHECKING:
    from ..Classes.VisualizerCore import VisualizerCore
    from ..Classes.UIManager import UIManager
    Visualizer: VisualizerCore = None
    UICore: UIManager = None

MANIFEST = {
    "Name": "Voids",
    "Version": "2026-Dec-20",
    "Description": "Detect Voids within Meshes using Volume",
    "Type": "Plugin",
    "AuthorIdentifier": "SAMS",
    "ConsoleIdentifier": "void"
}

# =========================================================================
# UI Layout Setup
# =========================================================================
plugin_widget = QWidget()
layout = QVBoxLayout(plugin_widget)
layout.setAlignment(Qt.AlignmentFlag.AlignTop)
layout.setSpacing(9)

# Partition Action
btn_partition = QPushButton("Detect Voids")
layout.addWidget(btn_partition)

def _make_divider():
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFrameShadow(QFrame.Shadow.Sunken)
    line.setStyleSheet("margin-top: 4px; margin-bottom: 4px;")
    return line

layout.addWidget(_make_divider())

btn_batchtest = QPushButton("Batch Test")
layout.addWidget(btn_batchtest)

Visualizer.UI.register_sidebar_tab(MANIFEST["Name"], plugin_widget)


def _bounds_contain(outer, inner):
    return all(
        outer_min <= inner_min <= inner_max <= outer_max
        for outer_min, inner_min, inner_max, outer_max in zip(
            outer.MinXYZ.to_list(),
            inner.MinXYZ.to_list(),
            inner.MaxXYZ.to_list(),
            outer.MaxXYZ.to_list(),
        )
    )


def _to_xyz_list(vec):
    if vec is None:
        return None
    if hasattr(vec, "to_list"):
        vals = vec.to_list()
    else:
        vals = list(vec)
    return [float(vals[0]), float(vals[1]), float(vals[2])]


def _shell_center_and_bounds(shell, center=None):
    if center is None:
        try:
            center = shell.centroid()
        except Exception:
            center = None

    center_list = _to_xyz_list(center) if center is not None else None

    try:
        min_xyz = _to_xyz_list(shell.MinXYZ)
        max_xyz = _to_xyz_list(shell.MaxXYZ)
        bounds_list = [min_xyz, max_xyz] if (min_xyz is not None and max_xyz is not None) else None
    except Exception:
        bounds_list = None

    center_str = str(center_list) if center_list is not None else ""
    bounds_str = str(bounds_list) if bounds_list is not None else ""
    return center_str, bounds_str


def analyze_voids(mesh, on_log=None, on_shell_progress=None):
    """Return (void_count, shell_records) for a SAMS Mesh."""
    shells = mesh.split()
    shells_with_volumes = [(shell, shell.getVolume()) for shell in shells]
    outer_shells = [shell for shell, volume in shells_with_volumes if volume > 0]

    void_count = 0
    shell_records = []

    for idx, (shell, volume) in enumerate(shells_with_volumes, start=1):
        is_void = False
        status = "outer_or_zero"
        center = None

        if volume < 0:
            center = shell.centroid()
            enclosed = any(
                _bounds_contain(outer, shell)
                and outer.enclosureCheck(center) == "internal void!"
                for outer in outer_shells
            )
            if enclosed:
                is_void = True
                status = "internal_void"
                void_count += 1
                if on_log:
                    on_log(f"Shell {shell.Id}: internal void, signed volume {volume:.6g}")
            else:
                status = "candidate_unenclosed"
                is_void = True
                if on_log:
                    on_log(
                        f"Shell {shell.Id}: candidate, signed volume {volume:.6g}. "
                        "Enclosure check did not find a containing shell."
                    )

        center_str, bounds_str = _shell_center_and_bounds(shell, center=center)
        shell_records.append([shell.Id, volume, is_void, status, center_str, bounds_str])

        if on_shell_progress:
            on_shell_progress(idx)

    return void_count, shell_records


def on_detect_voids_clicked():
    ui = Visualizer.UI
    model = Visualizer.GetCurrentSelected()

    if model is None:
        imported = [
            obj for obj in Visualizer.Objects if obj.SAMSMesh is not None
        ]
        if len(imported) == 1:
            model = imported[0]

    if model is None:
        ui.log("No mesh selected. Select a mesh in the outliner first.")
        return

    mesh = model.SAMSMesh
    if mesh is None:
        ui.log("The selected model has no SAMS mesh. Open a model file first.")
        return

    void_count, _ = analyze_voids(mesh, on_log=ui.log)

    if void_count:
        ui.log(f"{model.Name}: Found {void_count} void(s).")
    else:
        ui.log(f"{model.Name}: No voids found")


def batchtest():
    files = Visualizer.File.PromptFile(extensions=["STL"], limit=-1)

    if len(files) < 1:
        return

    oracle_entries = [
        ["filepath", "has_voids", "void_count", "total_shells"]
    ]

    start_time = time.time_ns() // 1_000_000

    batch_bar = Modules.tqdm_web.TqdmWeb(
        desc="Batch Voids",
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
            results_folder = stl_folder / "SAMS" / "Voids"
            results_folder.mkdir(parents=True, exist_ok=True)

            result_entries = [
                ["shell_id", "signed_volume", "is_void", "status", "center_mass", "bounds"]
            ]

            timestamp = round(time.time())
            file_bar = None

            try:
                sams_mesh = Mesh.Mesh(FilePath=meshpath)
                shells = sams_mesh.split()
                total_shells = len(shells)

                file_bar = batch_bar.spawn_subprocess(
                    desc=f"Processing {file_path.name}",
                    units="shells",
                    min=0,
                    max=max(total_shells, 1)
                )

                shells_with_volumes = [(shell, shell.getVolume()) for shell in shells]
                outer_shells = [shell for shell, volume in shells_with_volumes if volume > 0]

                void_count = 0
                for s_idx, (shell, volume) in enumerate(shells_with_volumes, start=1):
                    is_void = False
                    status = "outer_or_zero"
                    center = None

                    if volume < 0:
                        center = shell.centroid()
                        enclosed = any(
                            _bounds_contain(outer, shell)
                            and outer.enclosureCheck(center) == "internal void!"
                            for outer in outer_shells
                        )
                        if enclosed:
                            is_void = True
                            status = "internal_void"
                            void_count += 1
                        else:
                            status = "candidate_unenclosed"
                            is_void = True

                    center_str, bounds_str = _shell_center_and_bounds(shell, center=center)
                    result_entries.append([shell.Id, volume, is_void, status, center_str, bounds_str])
                    file_bar.step(s_idx)

                with open(
                    results_folder / f"{file_path.name}-{timestamp}.csv",
                    mode="w",
                    newline="",
                    encoding="utf-8"
                ) as f:
                    writer = csv.writer(f)
                    writer.writerows(result_entries)

                oracle_entries.append([file_path, void_count > 0, void_count, total_shells])

                file_bar.end()

                del shells_with_volumes
                del outer_shells
                del shells
                del sams_mesh
                gc.collect()

            except Exception as e:
                print(f"Error processing file {file_path}: {e}")
                if file_bar is not None:
                    file_bar.cancel()

            batch_bar.step(file_idx)

        if results_folder is not None:
            with open(
                results_folder / f"Oracle-{timestamp}.csv",
                mode="w",
                newline="",
                encoding="utf-8"
            ) as f:
                writer = csv.writer(f)
                writer.writerows(oracle_entries)

        batch_bar.end()

    except Exception as e:
        batch_bar.cancel()
        raise e

    end_time = time.time_ns() // 1_000_000
    Visualizer.UI.log(
        f"Batch Voids: Finished {len(files)} in {end_time - start_time}ms; "
        f"Results saved to {results_folder}"
    )


btn_partition.clicked.connect(on_detect_voids_clicked)
btn_batchtest.clicked.connect(lambda: batchtest())