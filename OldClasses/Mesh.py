import os
import struct
import time
from typing import TYPE_CHECKING
import numpy as np
from tqdm import tqdm

if TYPE_CHECKING:
    from Classes.Facet import FacetGraph
    from Classes.Surface import SurfaceGraph
    from Classes.Shell import Shell

# --- DYNAMIC BACKEND LOADING ---
Core = "MeshCore"

try:
    # Try loading the high-performance C++ shared library
    from . import MeshCore
    
    Concavity = MeshCore.Concavity
    MeshFace = MeshCore.MeshFace
    MeshVertex = MeshCore.MeshVertex
    MeshEdge = MeshCore.MeshEdge
    
except Exception as e:
    # Fallback to your pure Python file (MeshPy.py)
    Core = "Python"
    print(f"Warning: Error loading MeshCore backend ({e}). Falling back to MeshPy.")
    
    try:
        # Import your Python equivalents from MeshPy.py
        from . import MeshPy
        Concavity = MeshPy.Concavity
        MeshFace = MeshPy.MeshFace
        MeshVertex = MeshPy.MeshVertex
        MeshEdge = MeshPy.MeshEdge
    except ImportError as inner_e:
        raise ImportError("Critical: Neither MeshCore binary nor MeshPy fallback could be loaded.") from inner_e

# --- WRAPPER CLASS ---
class Mesh:
    """
    Drop-in wrapper utilizing either C++ MeshCore or pure Python MeshPy 
    depending on system availability.
    """
    
    def __init__(self, 
                 FilePath: str, 
                 TQDM_Output = False, 
                 Create_Facet_Graph = False, 
                 Create_Surface_Graph = False,
                 Surface_Graph_Threshold = 15,
                 Print_Debug_Mesh_Info = False,
                 Print_Debug_Time = False
                 ):
        
        if not os.path.exists(FilePath):
            raise FileNotFoundError(f"File at {FilePath} was not found.")
            
        if Core == "MeshCore":
            # Direct utilization of the C++ Core binding
            self._core = MeshCore.MeshCore(FilePath, TQDM_Output, Print_Debug_Mesh_Info, Print_Debug_Time)
            
            self.FilePath = self._core.FilePath
            self.Vertices = self._core.Vertices
            self.Edges = self._core.Edges
            self.Faces = self._core.Faces
            
            self.AdjacentPairs = [] 
            self.SurfaceGraph = []
            self.Shells = None
            self.FacetGraph = None
            
        elif Core == "Python":
            # Instantiate the pure Python implementation from MeshPy
            self._py_mesh = MeshPy.Mesh(
                FilePath=FilePath,
                TQDM_Output=TQDM_Output,
                Create_Facet_Graph=Create_Facet_Graph,
                Create_Surface_Graph=Create_Surface_Graph,
                Surface_Graph_Threshold=Surface_Graph_Threshold,
                Print_Debug_Mesh_Info=Print_Debug_Mesh_Info,
                Print_Debug_Time=Print_Debug_Time
            )
            
            # Map the properties over seamlessly
            self.Vertices = self._py_mesh.Vertices
            self.Edges = self._py_mesh.Edges
            self.Faces = self._py_mesh.Faces
            self.AdjacentPairs = self._py_mesh.AdjacentPairs
            self.SurfaceGraph = self._py_mesh.SurfaceGraph
            self.Shells = self._py_mesh.Shells
            self.FacetGraph = None

    def createFacetGraph(self, Print_Debug_Mesh_Info=False, TQDM_Output=False) -> "FacetGraph":
        if Core == "MeshCore":
            from Classes.Facet import FacetGraph
            fg = FacetGraph(Mesh=self, Print_Debug_Mesh_Info=Print_Debug_Mesh_Info, TQDM_Output=TQDM_Output)
            self.FacetGraph = fg
            return fg
        else:
            # Call your MeshPy variant
            fg = self._py_mesh.createFacetGraph(Print_Debug_Mesh_Info, TQDM_Output)
            self.FacetGraph = fg
            return fg
    
    def traverse(self, Mode="BFS", StartingPoint=0) -> list[MeshFace]:
        if Core == "MeshCore":
            return self._core.traverse(Mode, StartingPoint)
        else:
            return self._py_mesh.traverse(Mode, StartingPoint)
    
    def split(self) -> list["Shell"]:
        if Core == "MeshCore":
            from Classes.Shell import Shell
            face_groups = self._core.split()
            shells = []
            for i, faces in enumerate(face_groups):
                shells.append(Shell(Id=i, Faces=faces))
            self.Shells = shells
            return shells
        else:
            shells = self._py_mesh.split()
            self.Shells = shells
            return shells
    
    def cleanup(self):
        if Core == "MeshCore" and hasattr(self, '_core') and self._core is not None:
            self.Vertices = []
            self.Edges = []
            self.Faces = []
            self._core.cleanup()
            self._core = None
        elif Core == "Python" and hasattr(self, '_py_mesh') and self._py_mesh is not None:
            # Let Python clear its own internal MeshPy instances
            self._py_mesh = None

    def __del__(self):
        self.cleanup()