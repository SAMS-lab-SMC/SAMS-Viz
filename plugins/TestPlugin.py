from typing import TYPE_CHECKING
from Classes.VizTypes import *

if TYPE_CHECKING:
    from ..Classes.VisualizerCore import VisualizerCore
    from ..Classes.UIManager import UIManager
    Visualizer: VisualizerCore = None
    UICore: UIManager = None

MANIFEST = {
    "Name": "Test Plugin",
    "Version": "2026-Sept-09",
    "Description": "This a plugin to test plugin loading",
    "Type": "Plugin",
    "AuthorIdentifier": "SAMS"
}

print(Visualizer.Math.AngleBetween(Vector3(1, 2, 3), Vector3(3, 5, 1)))