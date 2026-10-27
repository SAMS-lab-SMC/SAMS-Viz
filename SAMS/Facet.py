from typing import TYPE_CHECKING, Optional, List

if TYPE_CHECKING:
    from SAMS.Mesh import Mesh, MeshFace, MeshVertex, Vector3
    from SAMS.Surface import SurfaceGraph


class FacetVertex:
    Id: int
    AdjacentAngles: list[float]
    AdjacentFaces: list["MeshFace"]
    AdjacentFacets: list["FacetVertex"]
    Area: float
    Centroid: "Vector3"
    FacetEdges: list["FacetEdge"]
    FacetGraph: "FacetGraph"
    Mesh: "Mesh"
    MeshFace: "MeshFace"
    MeshVertices: list["MeshVertex"]
    Normal: "Vector3"

    __slots__ = (
        "Id",
        "AdjacentFaces",
        "AdjacentFacets",
        "AdjacentAngles",
        "Area",
        "MeshVertices",
        "MeshFace",
        "Centroid",
        "Normal",
        "FacetEdges",
        "FacetGraph",
        "Mesh",
    )

    def __init__(self):
        self.AdjacentAngles = []
        self.AdjacentFaces = []
        self.AdjacentFacets = []
        self.FacetEdges = []

    def isAdjacent(self, other: "FacetVertex | int") -> bool:
        if isinstance(other, int):
            return any(f.Id == other for f in self.AdjacentFacets)
        return other in self.AdjacentFacets

    def angleBetween(self, other: "FacetVertex") -> float:
        return self.MeshFace.angleBetween(other.MeshFace)


class FacetEdge:
    Id: int
    Angle: Optional[float]
    AreaDifference: Optional[float]
    FacetGraph: "FacetGraph"
    FacetVertices: list["FacetVertex"]
    Length: float
    Mesh: "Mesh"
    MeshFaces: list["MeshFace"]
    MeshVertices: list["MeshVertex"]

    __slots__ = (
        "Id",
        "Angle",
        "AreaDifference",
        "FacetGraph",
        "FacetVertices",
        "Length",
        "Mesh",
        "MeshFaces",
        "MeshVertices",
    )

    def __init__(self):
        self.Angle = None
        self.AreaDifference = None
        self.FacetVertices = []
        self.MeshFaces = []
        self.MeshVertices = []


class FacetGraph:
    FacetVertices: list["FacetVertex"]
    FacetEdges: list["FacetEdge"]
    Mesh: "Mesh"

    def __init__(
        self,
        Mesh: "Mesh",
        Print_Debug_Mesh_Info: bool = False,
        TQDM_Output: bool = False,
    ):
        self.Mesh = Mesh
        self._cpp_fg = None

        # Use C++ FacetGraph acceleration if meshcore_fast is active
        try:
            from .Mesh import Core, _cpp_mod
        except ImportError:
            from SAMS.Mesh import Core, _cpp_mod

        if Core == "meshcore_fast" and getattr(Mesh, "_core", None) is not None and hasattr(_cpp_mod, "FacetGraph"):
            self._cpp_fg = _cpp_mod.FacetGraph(
                Mesh._core,
                Print_Debug_Mesh_Info=Print_Debug_Mesh_Info,
                TQDM_Output=TQDM_Output,
            )
            self.FacetVertices = [None] * self._cpp_fg.facet_count
            self.FacetEdges = [None] * self._cpp_fg.edge_count

            for raw_fv in self._cpp_fg.FacetVertices:
                fv = FacetVertex()
                fv.Id = raw_fv.Id
                fv.Area = float(raw_fv.Area)
                face_obj = Mesh.Faces[raw_fv.MeshFace]
                fv.Centroid = face_obj.Centroid
                fv.Normal = face_obj.Normal
                fv.MeshFace = face_obj
                fv.FacetGraph = self
                fv.Mesh = Mesh
                fv.MeshVertices = [Mesh.Vertices[vid] for vid in raw_fv.MeshVertices]
                fv.AdjacentFaces = [Mesh.Faces[fid] for fid in raw_fv.AdjacentFaces]
                fv.AdjacentAngles = [float(a) for a in raw_fv.AdjacentAngles]
                self.FacetVertices[fv.Id] = fv

            for raw_fe in self._cpp_fg.FacetEdges:
                fe = FacetEdge()
                fe.Id = raw_fe.Id
                fe.Length = float(raw_fe.Length)
                fe.Angle = float(raw_fe.Angle) if raw_fe.Angle is not None else None
                fe.AreaDifference = float(raw_fe.AreaDifference) if raw_fe.AreaDifference is not None else None
                fe.Mesh = Mesh
                fe.FacetGraph = self
                fe.MeshVertices = [Mesh.Vertices[vid] for vid in raw_fe.MeshVertices]
                fe.MeshFaces = [Mesh.Faces[fid] for fid in raw_fe.MeshFaces]
                fe.FacetVertices = [self.FacetVertices[fid] for fid in raw_fe.FacetVertices]
                self.FacetEdges[fe.Id] = fe

            for raw_fv in self._cpp_fg.FacetVertices:
                fv = self.FacetVertices[raw_fv.Id]
                fv.FacetEdges = [self.FacetEdges[eid] for eid in raw_fv.FacetEdges]
                fv.AdjacentFacets = [self.FacetVertices[fid] for fid in raw_fv.AdjacentFacets]
            return

        # Pure Python FacetGraph construction
        self.FacetVertices = [None] * len(Mesh.Faces)
        self.FacetEdges = [None] * len(Mesh.Edges)

        foundEdgeIds = set()
        iterator = Mesh.Faces
        if TQDM_Output:
            try:
                from tqdm import tqdm
                iterator = tqdm(Mesh.Faces, leave=False, unit="face", desc="FG - Processing Faces")
            except ImportError:
                pass

        for Face in iterator:
            vertex = FacetVertex()
            vertex.Id = Face.Id
            vertex.Area = Face.Area
            vertex.Centroid = Face.Centroid
            vertex.Normal = Face.Normal
            vertex.MeshFace = Face
            vertex.FacetGraph = self
            vertex.Mesh = Mesh
            vertex.MeshVertices = Face.Vertices
            vertex.AdjacentFaces = Face.AdjacentFaces
            self.FacetVertices[Face.Id] = vertex

            for Edge in Face.Edges:
                if Edge.Id not in foundEdgeIds:
                    edgeObj = FacetEdge()
                    edgeObj.Id = Edge.Id
                    edgeObj.Length = Edge.Length
                    edgeObj.Mesh = Mesh
                    edgeObj.MeshVertices = Edge.Vertices
                    edgeObj.MeshFaces = Edge.Faces
                    edgeObj.FacetGraph = self
                    edgeObj.FacetVertices = [vertex]

                    self.FacetEdges[Edge.Id] = edgeObj
                    foundEdgeIds.add(Edge.Id)
                    vertex.FacetEdges.append(edgeObj)
                else:
                    edgeObj = self.FacetEdges[Edge.Id]
                    edgeObj.FacetVertices.append(vertex)
                    edgeObj.Angle = vertex.angleBetween(edgeObj.FacetVertices[0])
                    edgeObj.AreaDifference = abs(vertex.Area - edgeObj.FacetVertices[0].Area)
                    vertex.FacetEdges.append(edgeObj)

            for adjFace in Face.AdjacentFaces:
                vertex.AdjacentAngles.append(Face.angleBetween(adjFace))

        for Facet in self.FacetVertices:
            for adjFace in Facet.MeshFace.AdjacentFaces:
                Facet.AdjacentFacets.append(self.FacetVertices[adjFace.Id])

        if Print_Debug_Mesh_Info:
            print(f"FacetGraph - {len(self.FacetVertices)} facets, {len(self.FacetEdges)} edges")

    @property
    def facet_count(self) -> int:
        return len(self.FacetVertices)

    @property
    def edge_count(self) -> int:
        return len(self.FacetEdges)

    def createSurfaceGraph(
        self,
        Threshold: float = 15.0,
        Print_Debug_Mesh_Info: bool = False,
        TQDM_Output: bool = False,
    ) -> "SurfaceGraph":
        try:
            from .Surface import SurfaceGraph
        except ImportError:
            from SAMS.Surface import SurfaceGraph

        sg = SurfaceGraph(
            Mesh=self.Mesh,
            FacetGraph=self,
            Threshold=float(Threshold),
            Print_Debug_Mesh_Info=Print_Debug_Mesh_Info,
            TQDM_Output=TQDM_Output,
        )
        self.Mesh.SurfaceGraph.append(sg)
        return sg