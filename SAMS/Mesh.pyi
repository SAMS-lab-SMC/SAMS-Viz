from enum import Enum
from typing import List, Optional, Any
import numpy as np

from SAMS.Facet import FacetGraph
from SAMS.Surface import SurfaceGraph
from SAMS.Shell import Shell

Core: str


class Vector3:
    x: float
    y: float
    z: float
    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> None: ...
    def to_list(self) -> List[float]: ...
    def to_array(self) -> np.ndarray: ...
    def __getitem__(self, idx: int) -> float: ...


class Concavity(Enum):
    Other = 0
    Convex = 1
    Concave = 2
    Planar = 3


class MeshVertex:
    Id: int
    Point: Vector3
    Faces: List["MeshFace"]
    AdjacentVertices: List["MeshVertex"]
    Edges: List["MeshEdge"]
    Normal: Vector3
    Concavity: Concavity
    def __init__(self, Id: int, Point: Vector3) -> None: ...
    def addFace(self, Face: "MeshFace") -> None: ...
    def addEdge(self, Edge: "MeshEdge") -> None: ...
    def distanceBetween(self, Vertex: "MeshVertex") -> float: ...


class MeshEdge:
    Id: int
    Vertices: List[MeshVertex]
    Length: float
    Faces: List["MeshFace"]
    def __init__(self, Id: int, Vertex1: MeshVertex, Vertex2: MeshVertex) -> None: ...
    def addFace(self, Face: "MeshFace") -> None: ...


class MeshFace:
    Id: int
    Vertices: List[MeshVertex]
    Centroid: Vector3
    Area: float
    Normal: Vector3
    AdjacentFaces: List["MeshFace"]
    Edges: List[MeshEdge]
    def __init__(self, FaceId: int, NormalVector: Vector3, Vertices: List[MeshVertex]) -> None: ...
    def addEdge(self, Edge: MeshEdge) -> None: ...
    def angleBetween(self, Face: "MeshFace") -> float: ...


class MeshCore:
    """
    Direct compiled C++ class exposed via pybind11.
    """
    FilePath: str
    Vertices: List[MeshVertex]
    Edges: List[MeshEdge]
    Faces: List[MeshFace]
    Shells: List[Shell]
    vertex_count: int
    edge_count: int
    face_count: int
    def __init__(
        self,
        filepath: str,
        TQDM_Output: bool = False,
        Print_Debug_Mesh_Info: bool = False,
        Print_Debug_Time: bool = False,
    ) -> None: ...
    def traverse(self, Mode: str = "BFS", StartingPoint: int = 0) -> List[MeshFace]: ...
    def split(self) -> List[Any]: ...
    def checkForVoid(self) -> List[Shell]: ...
    def cleanup(self) -> None: ...


class Mesh:
    """
    Drop-in replacement wrapper utilizing C++ compiled backend or pure Python MeshPy fallback.
    """
    FilePath: str
    Vertices: List[MeshVertex]
    Edges: List[MeshEdge]
    Faces: List[MeshFace]
    AdjacentPairs: List[Any]
    SurfaceGraph: List[SurfaceGraph]
    Shells: Optional[List[Shell]]
    FacetGraph: Optional[FacetGraph]
    _core: Optional[MeshCore]
    _py_mesh: Optional[Any]

    def __init__(
        self,
        FilePath: str,
        TQDM_Output: bool = False,
        Create_Facet_Graph: bool = False,
        Create_Surface_Graph: bool = False,
        Surface_Graph_Threshold: float = 15.0,
        Print_Debug_Mesh_Info: bool = False,
        Print_Debug_Time: bool = False,
    ) -> None: ...
    def createFacetGraph(
        self,
        Print_Debug_Mesh_Info: bool = False,
        TQDM_Output: bool = False,
    ) -> FacetGraph: ...
    def traverse(self, Mode: str = "BFS", StartingPoint: int = 0) -> List[MeshFace]: ...
    def split(self) -> List[Shell]: ...
    def checkForVoid(self) -> List[Shell]: ...
    def cleanup(self) -> None: ...