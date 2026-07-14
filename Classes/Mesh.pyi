from enum import Enum
from typing import List, Optional, Tuple, Any

# Imported purely for type hinting the IDE
from Classes.Facet import FacetGraph
from Classes.Surface import SurfaceGraph
from Classes.Shell import Shell

class Vector3:
    x: float
    y: float
    z: float
    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> None: ...

class Concavity(Enum):
    Other = 0
    Convex = 1
    Concave = 2
    Planar = 3

class MeshVertex:
    Id: int
    Point: Vector3  # Changed from List[float]
    Faces: List['MeshFace']
    AdjacentVertices: List['MeshVertex']
    Edges: List['MeshEdge']
    Normal: Vector3  # Changed from List[float]
    Concavity: Concavity

    def __init__(self, id: int, point: Vector3) -> None: ...
    def addFace(self, face: 'MeshFace') -> None: ...
    def addEdge(self, edge: 'MeshEdge') -> None: ...
    def distanceBetween(self, other: 'MeshVertex') -> float: ...

class MeshEdge:
    Id: int
    Vertices: List[MeshVertex]
    Length: float
    Faces: List['MeshFace']

    def __init__(self, id: int, v1: MeshVertex, v2: MeshVertex) -> None: ...
    def addFace(self, face: 'MeshFace') -> None: ...

class MeshFace:
    Id: int
    Vertices: List[MeshVertex]
    Centroid: Vector3  # Changed from List[float]
    Area: float
    Normal: Vector3  # Changed from List[float]
    AdjacentFaces: List['MeshFace']
    Edges: List[MeshEdge]

    def __init__(self, id: int, normal: Vector3, vertices: List[MeshVertex]) -> None: ...
    def addEdge(self, edge: MeshEdge) -> None: ...
    def angleBetween(self, other: 'MeshFace') -> float: ...

class MeshCore:
    """
    The direct compiled C++ class exposed via pybind11.
    """
    FilePath: str
    Vertices: List[MeshVertex]
    Edges: List[MeshEdge]
    Faces: List[MeshFace]

    def __init__(self, filepath: str, TQDM_Output: bool = False, Print_Debug_Mesh_Info: bool = False, Print_Debug_Time: bool = False) -> None: ...
    def traverse(self, Mode: str = "BFS", StartingPoint: int = 0) -> List[MeshFace]: ...
    def split(self) -> List[List[MeshFace]]: ...  # C++ returns a nested list of faces
    def cleanup(self) -> None: ...

class Mesh:
    """
    Drop-in replacement wrapper utilizing C++ compiled MeshCore for high-performance 
    STL parsing and graph population.
    """
    FilePath: str
    Vertices: List[MeshVertex]
    Edges: List[MeshEdge]
    Faces: List[MeshFace]
    
    AdjacentPairs: List[Any]
    SurfaceGraph: List[SurfaceGraph]
    Shells: Optional[List[Shell]]
    FacetGraph: Optional[FacetGraph]
    _core: MeshCore  # Added so the IDE recognizes the inner C++ handle

    def __init__(
        self, 
        FilePath: str, 
        TQDM_Output: bool = False, 
        Create_Facet_Graph: bool = False, 
        Create_Surface_Graph: bool = False,
        Surface_Graph_Threshold: int = 15,
        Print_Debug_Mesh_Info: bool = False,
        Print_Debug_Time: bool = False
    ) -> None: ...

    def createFacetGraph(
        self, 
        Print_Debug_Mesh_Info: bool = False, 
        TQDM_Output: bool = False
    ) -> FacetGraph: ...

    def traverse(self, Mode: str = "BFS", StartingPoint: int = 0) -> List[MeshFace]: ...
    def split(self) -> List[Shell]: ...
    def cleanup(self) -> None: ...