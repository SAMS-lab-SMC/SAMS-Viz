import os
import sys
import math
import importlib
from typing import TYPE_CHECKING, Optional, List, Any

if TYPE_CHECKING:
    from SAMS.Facet import FacetGraph
    from SAMS.Surface import SurfaceGraph
    from SAMS.Shell import Shell

# Always import pure-Python primitives so Vector3 / Concavity are consistently available
try:
    from .MeshPy import (
        Vector3,
        Concavity as PyConcavity,
        MeshVertex as PyMeshVertex,
        MeshEdge as PyMeshEdge,
        MeshFace as PyMeshFace,
    )
    from . import MeshPy
except ImportError:
    from SAMS.MeshPy import (
        Vector3,
        Concavity as PyConcavity,
        MeshVertex as PyMeshVertex,
        MeshEdge as PyMeshEdge,
        MeshFace as PyMeshFace,
    )
    import SAMS.MeshPy as MeshPy

# --- DYNAMIC BACKEND LOADING (Supports Classes/Dist without __init__.py) ---
Core = "Python"
_cpp_mod = None

_current_dir = os.path.dirname(os.path.abspath(__file__))
_dist_dir = os.path.join(_current_dir, "Dist")

# 1. Register Classes/Dist and Classes/ in sys.path and Windows DLL directory
for _search_dir in (_dist_dir, _current_dir):
    if os.path.isdir(_search_dir):
        if _search_dir not in sys.path:
            sys.path.insert(0, _search_dir)
        # Required on Windows (Python 3.8+) to resolve .dll dependencies in Dist/
        if sys.platform == "win32" and hasattr(os, "add_dll_directory"):
            try:
                os.add_dll_directory(_search_dir)
            except Exception:
                pass

# 2. Try loading the compiled C++ backend (meshcore_fast first, then legacy MeshCore)
for _mod_name in ("meshcore_fast", "MeshCore"):
    try:
        _cpp_mod = importlib.import_module(_mod_name)
        Core = _mod_name
        break
    except Exception:
        continue

if Core == "Python":
    print("Warning: C++ MeshCore backend not found for this hardware. Falling back to pure Python (MeshPy).")
    Concavity = PyConcavity
    MeshVertex = PyMeshVertex
    MeshEdge = PyMeshEdge
    MeshFace = PyMeshFace
elif Core == "MeshCore":
    Concavity = _cpp_mod.Concavity
    MeshVertex = _cpp_mod.MeshVertex
    MeshEdge = _cpp_mod.MeshEdge
    MeshFace = _cpp_mod.MeshFace
else:
    # meshcore_fast C++ backend with unified Python-compatible proxy wrappers
    Concavity = PyConcavity

print(f"SAMS Class Backend: {Core}")

# --- ADAPTERS FOR MESHCORE_FAST C++ BACKEND ---
def _vec3_to_vector3(v) -> Vector3:
    if isinstance(v, Vector3):
        return v
    return Vector3(float(v.x), float(v.y), float(v.z))


def _map_concavity(c) -> PyConcavity:
    name = getattr(c, "name", str(c)).upper()
    if "CONVEX" in name:
        return PyConcavity.Convex
    if "CONCAVE" in name:
        return PyConcavity.Concave
    if "PLANAR" in name:
        return PyConcavity.Planar
    return PyConcavity.Other


class _FastVertexProxy:
    __slots__ = ("Id", "_mesh", "_raw", "_point", "_normal", "_concavity")

    def __init__(self, vid: int, mesh: "Mesh", raw_v):
        self.Id = vid
        self._mesh = mesh
        self._raw = raw_v
        self._point = _vec3_to_vector3(raw_v.point)
        self._normal = _vec3_to_vector3(raw_v.normal)
        self._concavity = _map_concavity(raw_v.concavity)

    @property
    def Point(self) -> Vector3:
        return self._point

    @property
    def Normal(self) -> Vector3:
        return self._normal

    @property
    def Concavity(self) -> PyConcavity:
        return self._concavity

    @property
    def Faces(self) -> list:
        return [self._mesh.Faces[fid] for fid in self._raw.faces]

    @property
    def Edges(self) -> list:
        return [self._mesh.Edges[eid] for eid in self._raw.edges]

    @property
    def AdjacentVertices(self) -> list:
        return [self._mesh.Vertices[vid] for vid in self._raw.adjacent_vertices]

    def distanceBetween(self, other: "_FastVertexProxy") -> float:
        return math.sqrt(
            (self._point.x - other.Point.x) ** 2 +
            (self._point.y - other.Point.y) ** 2 +
            (self._point.z - other.Point.z) ** 2
        )

    def __hash__(self):
        return hash(self.Id)

    def __eq__(self, other):
        return isinstance(other, _FastVertexProxy) and self.Id == other.Id


class _FastEdgeProxy:
    __slots__ = ("Id", "_mesh", "_raw", "Length")

    def __init__(self, eid: int, mesh: "Mesh", raw_e):
        self.Id = eid
        self._mesh = mesh
        self._raw = raw_e
        self.Length = float(raw_e.length)

    @property
    def Vertices(self) -> list:
        return [self._mesh.Vertices[vid] for vid in self._raw.vertices]

    @property
    def Faces(self) -> list:
        return [self._mesh.Faces[fid] for fid in self._raw.faces]


class _FastFaceProxy:
    __slots__ = ("Id", "_mesh", "_raw", "Area", "_normal", "_centroid", "_adj_cache")

    def __init__(self, fid: int, mesh: "Mesh", raw_f):
        self.Id = fid
        self._mesh = mesh
        self._raw = raw_f
        self.Area = float(raw_f.area)
        self._normal = _vec3_to_vector3(raw_f.normal)
        self._centroid = _vec3_to_vector3(raw_f.centroid)
        self._adj_cache = None

    @property
    def Normal(self) -> Vector3:
        return self._normal

    @property
    def Centroid(self) -> Vector3:
        return self._centroid

    @property
    def Vertices(self) -> list:
        return [self._mesh.Vertices[vid] for vid in self._raw.vertices]

    @property
    def Edges(self) -> list:
        return [self._mesh.Edges[eid] for eid in self._raw.edges]

    @property
    def AdjacentFaces(self) -> list:
        if self._adj_cache is None:
            adj_ids = self._mesh._core.adjacent_faces(self.Id)
            self._adj_cache = [self._mesh.Faces[fid] for fid in adj_ids]
        return self._adj_cache

    def angleBetween(self, other: "_FastFaceProxy") -> float:
        return float(self._mesh._core.angle_between(self.Id, other.Id))

    def __hash__(self):
        return hash(self.Id)

    def __eq__(self, other):
        return isinstance(other, _FastFaceProxy) and self.Id == other.Id


if Core == "meshcore_fast":
    MeshVertex = _FastVertexProxy
    MeshEdge = _FastEdgeProxy
    MeshFace = _FastFaceProxy


# --- UNIFIED WRAPPER CLASS ---
class Mesh:
    """
    Drop-in wrapper utilizing either C++ (meshcore_fast / MeshCore) or pure Python (MeshPy)
    depending on system availability.
    """
    AdjacentPairs: List[List[int]]
    Edges: List[Any]
    Faces: List[Any]
    FacetGraph: Optional["FacetGraph"]
    FilePath: str
    SurfaceGraph: List["SurfaceGraph"]
    Vertices: List[Any]
    Shells: Optional[List["Shell"]]

    def __init__(
        self,
        FilePath: str,
        TQDM_Output: bool = False,
        Create_Facet_Graph: bool = False,
        Create_Surface_Graph: bool = False,
        Surface_Graph_Threshold: float = 15.0,
        Print_Debug_Mesh_Info: bool = False,
        Print_Debug_Time: bool = False,
    ):
        if not os.path.exists(FilePath):
            raise FileNotFoundError(f"File at {FilePath} was not found.")

        self.FilePath = FilePath
        self.AdjacentPairs = []
        self.SurfaceGraph = []
        self.Shells = None
        self.FacetGraph = None
        self._core = None
        self._py_mesh = None

        if Core == "meshcore_fast":
            self._core = _cpp_mod.MeshCore(FilePath)
            self.Vertices = [
                _FastVertexProxy(i, self, self._core.vertex(i))
                for i in range(self._core.vertex_count)
            ]
            self.Edges = [
                _FastEdgeProxy(i, self, self._core.edge(i))
                for i in range(self._core.edge_count)
            ]
            self.Faces = [
                _FastFaceProxy(i, self, self._core.face(i))
                for i in range(self._core.face_count)
            ]

        elif Core == "MeshCore":
            self._core = _cpp_mod.MeshCore(
                FilePath, TQDM_Output, Print_Debug_Mesh_Info, Print_Debug_Time
            )
            self.FilePath = self._core.FilePath
            self.Vertices = self._core.Vertices
            self.Edges = self._core.Edges
            self.Faces = self._core.Faces

        else:
            self._py_mesh = MeshPy.Mesh(
                FilePath=FilePath,
                TQDM_Output=TQDM_Output,
                Create_Facet_Graph=False,
                Create_Surface_Graph=False,
                Surface_Graph_Threshold=Surface_Graph_Threshold,
                Print_Debug_Mesh_Info=Print_Debug_Mesh_Info,
                Print_Debug_Time=Print_Debug_Time,
            )
            self.Vertices = self._py_mesh.Vertices
            self.Edges = self._py_mesh.Edges
            self.Faces = self._py_mesh.Faces
            self.AdjacentPairs = self._py_mesh.AdjacentPairs

        if Create_Facet_Graph or Create_Surface_Graph:
            fg = self.createFacetGraph(
                Print_Debug_Mesh_Info=Print_Debug_Mesh_Info,
                TQDM_Output=TQDM_Output,
            )
            if Create_Surface_Graph:
                fg.createSurfaceGraph(
                    Threshold=float(Surface_Graph_Threshold),
                    Print_Debug_Mesh_Info=Print_Debug_Mesh_Info,
                    TQDM_Output=TQDM_Output,
                )

    def createFacetGraph(
        self, Print_Debug_Mesh_Info: bool = False, TQDM_Output: bool = False
    ) -> "FacetGraph":
        try:
            from .Facet import FacetGraph
        except ImportError:
            from SAMS.Facet import FacetGraph

        fg = FacetGraph(
            Mesh=self,
            Print_Debug_Mesh_Info=Print_Debug_Mesh_Info,
            TQDM_Output=TQDM_Output,
        )
        self.FacetGraph = fg
        if self._py_mesh is not None:
            self._py_mesh.FacetGraph = fg
        return fg

    def traverse(self, Mode: str = "BFS", StartingPoint: int = 0) -> List[Any]:
        if Core == "meshcore_fast":
            face_ids = self._core.traverse(StartingPoint)
            return [self.Faces[fid] for fid in face_ids]
        elif Core == "MeshCore":
            return self._core.traverse(Mode, StartingPoint)
        else:
            return self._py_mesh.traverse(Mode=Mode, StartingPoint=StartingPoint)

    def split(self) -> List["Shell"]:
        try:
            from .Shell import Shell
        except ImportError:
            from SAMS.Shell import Shell

        if Core == "meshcore_fast":
            cpp_shells = self._core.split()
            shells = []
            for cpp_s in cpp_shells:
                faces = [self.Faces[fid] for fid in cpp_s.FaceIds]
                s = Shell(Id=cpp_s.Id, Faces=faces, _cpp_shell=cpp_s, Mesh=self)
                shells.append(s)
            self.Shells = shells
            return shells

        elif Core == "MeshCore":
            face_groups = self._core.split()
            shells = [
                Shell(Id=i, Faces=faces, Mesh=self)
                for i, faces in enumerate(face_groups)
            ]
            self.Shells = shells
            return shells

        else:
            shells = self._py_mesh.split()
            self.Shells = shells
            return shells

    def checkForVoid(self) -> List["Shell"]:
        if Core == "meshcore_fast":
            cpp_voids = self._core.checkForVoid()
            voids = []
            for cpp_s in cpp_voids:
                faces = [self.Faces[fid] for fid in cpp_s.FaceIds]
                voids.append(Shell(Id=cpp_s.Id, Faces=faces, _cpp_shell=cpp_s, Mesh=self))
            return voids
        shells = self.split()
        return [shell for shell in shells if shell.getVolume() < 0.0]

    def cleanup(self) -> None:
        if Core in ("meshcore_fast", "MeshCore") and getattr(self, "_core", None) is not None:
            self.Vertices = []
            self.Edges = []
            self.Faces = []
            if hasattr(self._core, "cleanup"):
                self._core.cleanup()
            self._core = None
        elif Core == "Python" and getattr(self, "_py_mesh", None) is not None:
            self._py_mesh = None

    def __del__(self):
        try:
            self.cleanup()
        except Exception:
            pass