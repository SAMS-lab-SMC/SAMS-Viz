from collections import defaultdict
from typing import TYPE_CHECKING, Optional, List, Set

if TYPE_CHECKING:
    from SAMS.Mesh import Mesh, MeshFace, MeshVertex
    from SAMS.Facet import FacetGraph, FacetVertex


class SurfaceVertex:
    Id: int
    AdjacentSurfaces: list["SurfaceVertex"]
    Area: float
    BoundaryFacets: list["FacetVertex"]
    Color: tuple[float, float, float, float]
    Faces: list["MeshFace"]
    Facets: list["FacetVertex"]
    FacetGraph: "FacetGraph"
    Mesh: "Mesh"
    SurfaceGraph: "SurfaceGraph"

    __slots__ = (
        "Id",
        "AdjacentSurfaces",
        "Area",
        "BoundaryFacets",
        "Color",
        "Faces",
        "Facets",
        "FacetGraph",
        "Mesh",
        "SurfaceGraph",
    )

    def __init__(self):
        self.AdjacentSurfaces = []
        self.Area = 0.0
        self.BoundaryFacets = []
        self.Color = (1.0, 1.0, 1.0, 1.0)
        self.Faces = []
        self.Facets = []


class SurfaceEdge:
    Id: int
    FacetGraph: "FacetGraph"
    Mesh: "Mesh"
    SurfaceGraph: "SurfaceGraph"
    SurfaceVertices: list["SurfaceVertex"]

    __slots__ = ("Id", "FacetGraph", "Mesh", "SurfaceGraph", "SurfaceVertices")

    def __init__(self):
        self.SurfaceVertices = []


class SurfaceGraph:
    FacetGraph: "FacetGraph"
    Mesh: "Mesh"
    SurfaceEdges: list["SurfaceEdge"]
    SurfaceVertices: list["SurfaceVertex"]
    Threshold: float
    VertexLookup: dict

    __slots__ = (
        "FacetGraph",
        "Mesh",
        "SurfaceEdges",
        "SurfaceVertices",
        "Threshold",
        "VertexLookup",
        "_cpp_sg",
    )

    def __init__(
        self,
        Mesh: "Mesh",
        FacetGraph: "FacetGraph",
        Threshold: float = 15.0,
        Print_Debug_Mesh_Info: bool = False,
        TQDM_Output: bool = False,
    ):
        self.Mesh = Mesh
        self.FacetGraph = FacetGraph
        self.Threshold = float(Threshold)
        self.SurfaceVertices = []
        self.SurfaceEdges = []
        self.VertexLookup = defaultdict(set)
        self._cpp_sg = None

        try:
            from .Mesh import Core, _cpp_mod
        except ImportError:
            from SAMS.Mesh import Core, _cpp_mod

        # Use C++ SurfaceGraph acceleration if meshcore_fast is active
        if (
            Core == "meshcore_fast"
            and getattr(Mesh, "_core", None) is not None
            and getattr(FacetGraph, "_cpp_fg", None) is not None
            and hasattr(_cpp_mod, "SurfaceGraph")
        ):
            self._cpp_sg = _cpp_mod.SurfaceGraph(
                Mesh._core,
                FacetGraph._cpp_fg,
                Threshold=float(Threshold),
                Print_Debug_Mesh_Info=Print_Debug_Mesh_Info,
                TQDM_Output=TQDM_Output,
            )

            for raw_sv in self._cpp_sg.SurfaceVertices:
                sv = SurfaceVertex()
                sv.Id = raw_sv.Id
                sv.Area = float(raw_sv.Area)
                sv.Color = tuple(raw_sv.Color)
                sv.FacetGraph = FacetGraph
                sv.Mesh = Mesh
                sv.SurfaceGraph = self
                sv.Facets = [FacetGraph.FacetVertices[fid] for fid in raw_sv.Facets]
                sv.Faces = [Mesh.Faces[fid] for fid in raw_sv.Faces]
                sv.BoundaryFacets = [FacetGraph.FacetVertices[fid] for fid in raw_sv.BoundaryFacets]
                self.SurfaceVertices.append(sv)

            for raw_sv in self._cpp_sg.SurfaceVertices:
                sv = self.SurfaceVertices[raw_sv.Id]
                sv.AdjacentSurfaces = [self.SurfaceVertices[sid] for sid in raw_sv.AdjacentSurfaces]

            for raw_se in self._cpp_sg.SurfaceEdges:
                se = SurfaceEdge()
                se.Id = raw_se.Id
                se.FacetGraph = FacetGraph
                se.Mesh = Mesh
                se.SurfaceGraph = self
                se.SurfaceVertices = [
                    self.SurfaceVertices[raw_se.SurfaceVertices[0]],
                    self.SurfaceVertices[raw_se.SurfaceVertices[1]],
                ]
                self.SurfaceEdges.append(se)

            for vid, surf_ids in self._cpp_sg.VertexLookup.items():
                mesh_vertex = Mesh.Vertices[vid]
                for sid in surf_ids:
                    self.VertexLookup[mesh_vertex].add(self.SurfaceVertices[sid])
            return

        # Pure Python SurfaceGraph construction
        HAS_TQDM = False
        try:
            from tqdm import tqdm
            HAS_TQDM = True
        except ImportError:
            HAS_TQDM = False

        iterator = FacetGraph.FacetEdges
        if HAS_TQDM and TQDM_Output:
            iterator = tqdm(FacetGraph.FacetEdges, leave=False, unit="edge", desc="SG - Processing Edges")

        surfaces: dict[int, list["FacetVertex"]] = {}
        cache: dict[int, int] = {}
        part_id_to_index: dict[int, int] = {}

        for vertex in FacetGraph.FacetVertices:
            cache[vertex.Id] = vertex.Id
            surfaces[vertex.Id] = [vertex]

        for edge in iterator:
            if len(edge.FacetVertices) != 2 or edge.Angle is None:
                continue
            if edge.Angle < self.Threshold:
                firstPartitionId = cache[edge.FacetVertices[0].Id]
                otherPartitionId = cache[edge.FacetVertices[1].Id]

                if firstPartitionId == otherPartitionId:
                    continue

                if len(surfaces[firstPartitionId]) > len(surfaces[otherPartitionId]):
                    for vertex in surfaces[otherPartitionId]:
                        surfaces[firstPartitionId].append(vertex)
                        cache[vertex.Id] = firstPartitionId
                    del surfaces[otherPartitionId]
                else:
                    for vertex in surfaces[firstPartitionId]:
                        surfaces[otherPartitionId].append(vertex)
                        cache[vertex.Id] = otherPartitionId
                    del surfaces[firstPartitionId]

        partitionAdjacency: dict[int, set[int]] = {pid: set() for pid in surfaces.keys()}
        boundaryFacets: dict[int, set["FacetVertex"]] = {pid: set() for pid in surfaces.keys()}

        iterator = FacetGraph.FacetEdges
        if HAS_TQDM and TQDM_Output:
            iterator = tqdm(FacetGraph.FacetEdges, leave=False, unit="edge", desc="SG - Processing Adjacent Edges")

        for edge in iterator:
            if len(edge.FacetVertices) != 2:
                continue
            id0, id1 = cache[edge.FacetVertices[0].Id], cache[edge.FacetVertices[1].Id]

            if id0 != id1:
                if id0 < id1:
                    partitionAdjacency[id0].add(id1)
                else:
                    partitionAdjacency[id1].add(id0)

                boundaryFacets[id0].add(edge.FacetVertices[0])
                boundaryFacets[id1].add(edge.FacetVertices[1])

        iterator = surfaces.items()
        if HAS_TQDM and TQDM_Output:
            iterator = tqdm(surfaces.items(), leave=False, unit="vertex", desc="SG - Create SurfaceVertex objs")

        for partId, facets in iterator:
            surfaceVertex = SurfaceVertex()

            newId = len(self.SurfaceVertices)
            part_id_to_index[partId] = newId
            surfaceVertex.Id = newId
            surfaceVertex.Facets = facets
            surfaceVertex.FacetGraph = FacetGraph
            surfaceVertex.Mesh = FacetGraph.Mesh
            surfaceVertex.SurfaceGraph = self

            for vertex in facets:
                surfaceVertex.Faces.append(vertex.MeshFace)
                surfaceVertex.Area += abs(vertex.Area)

            surfaceVertex.BoundaryFacets = list(boundaryFacets[partId])
            self.SurfaceVertices.append(surfaceVertex)

        iterator = partitionAdjacency
        if HAS_TQDM and TQDM_Output:
            iterator = tqdm(
                partitionAdjacency,
                leave=False,
                unit="partition",
                desc="SG - Partition Adjacency / Create SurfaceEdges objs",
            )

        for v0 in iterator:
            for v1 in sorted(partitionAdjacency[v0]):
                edge = SurfaceEdge()
                edge.Id = len(self.SurfaceEdges)
                edge.FacetGraph = FacetGraph
                edge.Mesh = FacetGraph.Mesh
                edge.SurfaceGraph = self

                idx0 = part_id_to_index[v0]
                idx1 = part_id_to_index[v1]

                sv0 = self.SurfaceVertices[idx0]
                sv1 = self.SurfaceVertices[idx1]
                edge.SurfaceVertices = [sv0, sv1]
                self.SurfaceEdges.append(edge)

                sv0.AdjacentSurfaces.append(sv1)
                sv1.AdjacentSurfaces.append(sv0)

        lookup_iter = self.SurfaceVertices
        if HAS_TQDM and TQDM_Output:
            lookup_iter = tqdm(self.SurfaceVertices, desc="Vertex Lookup", unit="surfacevertex", leave=False)

        for vertex in lookup_iter:
            for face in vertex.Faces:
                for meshvertex in face.Vertices:
                    self.VertexLookup[meshvertex].add(vertex)

        if Print_Debug_Mesh_Info:
            print(f"SG - Completed: {len(self.SurfaceVertices)} vertices (partitions), {len(self.SurfaceEdges)} edges")

    @property
    def surface_count(self) -> int:
        return len(self.SurfaceVertices)

    @property
    def edge_count(self) -> int:
        return len(self.SurfaceEdges)

    def findMeshVertexPartitions(self, Vertex: "MeshVertex | int") -> set:
        if isinstance(Vertex, int):
            Vertex = self.Mesh.Vertices[Vertex]
        return self.VertexLookup[Vertex]