import os
import struct
import time
import math
from enum import Enum
from collections import deque
from typing import Optional, List
from tqdm import tqdm
import numpy as np


class Concavity(Enum):
    Other = 0
    Convex = 1
    Concave = 2
    Planar = 3


class Vector3:
    __slots__ = ("x", "y", "z")
    x: float
    y: float
    z: float

    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0):
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)

    def to_list(self) -> list[float]:
        return [self.x, self.y, self.z]

    def to_array(self) -> np.ndarray:
        return np.array([self.x, self.y, self.z], dtype=np.float64)

    def __iter__(self):
        yield self.x
        yield self.y
        yield self.z

    def __getitem__(self, idx: int) -> float:
        if idx == 0:
            return self.x
        if idx == 1:
            return self.y
        if idx == 2:
            return self.z
        raise IndexError("Vector3 index out of range")

    def __repr__(self) -> str:
        return f"({self.x:.4f}, {self.y:.4f}, {self.z:.4f})"


class MeshFace:
    """
    Attributes:
        Id: Unique Id of the face for the mesh
        Vertices: List of multiple MeshVertex that make up the face (usually 3)
        Centroid: Vector3 that represents in 3D space the center point of the face
        Area: Float number of the area of the face
        Normal: Vector3 that represents the Normal Vector of the face
        AdjacentFaces: List of many MeshFace objects that are adjacent to a MeshFace
        Edges: List of all MeshEdge objects that make up a MeshFace
    """
    Id: int
    Vertices: list["MeshVertex"]
    Centroid: Vector3
    Area: float
    Normal: Vector3
    AdjacentFaces: list["MeshFace"]
    Edges: list["MeshEdge"]

    __slots__ = ("Id", "Vertices", "Centroid", "Area", "Normal", "AdjacentFaces", "Edges")

    def __init__(self, FaceId: int, NormalVector: Vector3, Vertices: list["MeshVertex"]):
        self.Id = FaceId
        self.Normal = NormalVector
        self.Vertices = Vertices
        self.Centroid = Vector3(0.0, 0.0, 0.0)
        self.Area = 0.0
        self.AdjacentFaces = []
        self.Edges = []

        if len(self.Vertices) == 3:
            self.Centroid = Vector3(
                sum(v.Point.x for v in self.Vertices) / 3.0,
                sum(v.Point.y for v in self.Vertices) / 3.0,
                sum(v.Point.z for v in self.Vertices) / 3.0,
            )

            v0 = self.Vertices[0].Point
            v1 = self.Vertices[1].Point
            v2 = self.Vertices[2].Point

            e1_x, e1_y, e1_z = v1.x - v0.x, v1.y - v0.y, v1.z - v0.z
            e2_x, e2_y, e2_z = v2.x - v0.x, v2.y - v0.y, v2.z - v0.z

            cp_x = e1_y * e2_z - e1_z * e2_y
            cp_y = e1_z * e2_x - e1_x * e2_z
            cp_z = e1_x * e2_y - e1_y * e2_x

            self.Area = 0.5 * math.sqrt(cp_x ** 2 + cp_y ** 2 + cp_z ** 2)

    def addEdge(self, Edge: "MeshEdge") -> None:
        self.Edges.append(Edge)

    def angleBetween(self, Face: "MeshFace") -> float:
        dot_product = (
            self.Normal.x * Face.Normal.x +
            self.Normal.y * Face.Normal.y +
            self.Normal.z * Face.Normal.z
        )
        mag1 = math.sqrt(self.Normal.x ** 2 + self.Normal.y ** 2 + self.Normal.z ** 2)
        mag2 = math.sqrt(Face.Normal.x ** 2 + Face.Normal.y ** 2 + Face.Normal.z ** 2)

        if mag1 == 0.0 or mag2 == 0.0:
            return 0.0

        cos_angle = dot_product / (mag1 * mag2)
        cos_angle = max(-1.0, min(1.0, cos_angle))
        return math.degrees(math.acos(cos_angle))


class MeshVertex:
    """
    Attributes:
        Id: Unique Id of the vertex for the mesh
        Faces: List of faces that the vertex is apart of
        AdjacentVertices: List of vertices that the current vertex is connected to by 1 edge
        Edges: List of edges that a vertex is apart of
        Point: Vector3 object representing the 3D point
        Normal: Average vector of all adjacent faces
        Concavity: Concavity enum classification
    """
    Id: int
    Faces: list["MeshFace"]
    AdjacentVertices: list["MeshVertex"]
    Edges: list["MeshEdge"]
    Point: Vector3
    Normal: Vector3
    Concavity: Concavity

    __slots__ = ("Id", "Faces", "AdjacentVertices", "Edges", "Point", "Normal", "Concavity")

    def __init__(self, Id: int, Point: Vector3):
        self.Id = Id
        self.Point = Point
        self.AdjacentVertices = []
        self.Edges = []
        self.Faces = []
        self.Normal = Vector3(0.0, 0.0, 0.0)
        self.Concavity = Concavity.Other

    def addFace(self, Face: "MeshFace") -> None:
        self.Faces.append(Face)

    def addEdge(self, Edge: "MeshEdge") -> None:
        if Edge not in self.Edges:
            self.Edges.append(Edge)

    def distanceBetween(self, Vertex: "MeshVertex") -> float:
        return math.sqrt(
            (self.Point.x - Vertex.Point.x) ** 2 +
            (self.Point.y - Vertex.Point.y) ** 2 +
            (self.Point.z - Vertex.Point.z) ** 2
        )


class MeshEdge:
    """
    Attributes:
        Id: Unique Id of the edge for the mesh
        Vertices: List of 2 MeshVertex that make up the edge
        Length: Length of the edge from the 2 points
        Faces: List of all MeshFace objects that edge makes up
    """
    Id: int
    Vertices: list["MeshVertex"]
    Length: float
    Faces: list["MeshFace"]

    __slots__ = ("Id", "Vertices", "Length", "Faces")

    def __init__(self, Id: int, Vertex1: "MeshVertex", Vertex2: "MeshVertex"):
        self.Id = Id
        self.Vertices = [Vertex1, Vertex2]
        self.Length = math.sqrt(
            (Vertex1.Point.x - Vertex2.Point.x) ** 2 +
            (Vertex1.Point.y - Vertex2.Point.y) ** 2 +
            (Vertex1.Point.z - Vertex2.Point.z) ** 2
        )
        self.Faces = []

    def addFace(self, Face: "MeshFace") -> None:
        self.Faces.append(Face)


class Mesh:
    AdjacentPairs: list[list[int]]
    Edges: list["MeshEdge"]
    Faces: list["MeshFace"]
    FacetGraph: Optional["FacetGraph"]
    FilePath: str
    SurfaceGraph: list["SurfaceGraph"]
    Vertices: list["MeshVertex"]
    Shells: Optional[list["Shell"]]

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
        self.Edges = []
        self.Vertices = []
        self.Faces = []
        self.AdjacentPairs = []
        self.SurfaceGraph = []
        self.Shells = None
        self.FacetGraph = None

        loweredFilePath = FilePath.lower()
        times = {
            "Start": time.time_ns() // 1_000_000,
            "PopulateStart": 0,
            "PopulateEnd": 0,
            "ParseEnd": 0,
        }

        vertices: dict[tuple, MeshVertex] = {}
        edges: dict[tuple, MeshEdge] = {}
        triangle_count = 0

        if loweredFilePath.endswith(".stl"):
            parsing = "binary"
            file_size = os.path.getsize(FilePath)

            if file_size < 84:
                parsing = "ascii"
            else:
                with open(FilePath, "rb") as file:
                    file.read(80)
                    count_bytes = file.read(4)
                    num_triangles = struct.unpack("<I", count_bytes)[0]
                    expected_size = 80 + 4 + (num_triangles * 50)
                    if file_size != expected_size:
                        parsing = "ascii"

            if parsing == "binary":
                with open(FilePath, "rb") as file:
                    file.read(80)
                    triangle_count_data = file.read(4)
                    if not triangle_count_data:
                        raise FileNotFoundError(f"{FilePath} is an stl file incorrectly formatted")
                    triangle_count = struct.unpack("<I", triangle_count_data)[0]
                    iterator = range(triangle_count)

                    if TQDM_Output:
                        iterator = tqdm(
                            iterator,
                            total=triangle_count,
                            desc="Mesh - Parsing Triangles",
                            unit="triangle",
                            leave=False,
                        )

                    for face_id in iterator:
                        data = file.read(50)
                        if len(data) < 50:
                            break

                        normal_raw = struct.unpack("<3f", data[0:12])
                        normal_vector = Vector3(*normal_raw)
                        point_coords = struct.unpack("<9f", data[12:48])

                        face_vertices: list["MeshVertex"] = []
                        for i in range(0, 9, 3):
                            coord = (point_coords[i], point_coords[i + 1], point_coords[i + 2])
                            vertexObj = vertices.get(coord)

                            if vertexObj is None:
                                vertexObj = MeshVertex(len(self.Vertices), Vector3(*coord))
                                vertices[coord] = vertexObj
                                self.Vertices.append(vertexObj)

                            face_vertices.append(vertexObj)

                        face_obj = MeshFace(face_id, normal_vector, face_vertices)
                        self.Faces.append(face_obj)

                        edge_pairs = [(0, 1), (1, 2), (0, 2)]
                        for v1_idx, v2_idx in edge_pairs:
                            edge_key = tuple(sorted([face_vertices[v1_idx].Id, face_vertices[v2_idx].Id]))
                            edgeObj = edges.get(edge_key)

                            if edgeObj is None:
                                edgeObj = MeshEdge(len(self.Edges), face_vertices[v1_idx], face_vertices[v2_idx])
                                edges[edge_key] = edgeObj
                                self.Edges.append(edgeObj)

                            edgeObj.addFace(face_obj)
                            face_obj.addEdge(edgeObj)
                            face_vertices[v1_idx].addEdge(edgeObj)
                            face_vertices[v2_idx].addEdge(edgeObj)

                        for vertex in face_vertices:
                            vertex.addFace(face_obj)

            elif parsing == "ascii":
                with open(FilePath, "r", errors="ignore") as file:
                    normal_vector = Vector3(0.0, 0.0, 0.0)
                    current_face_coords = []
                    face_id = 0

                    for line in file:
                        tokens = line.split()
                        if not tokens:
                            continue

                        keyword = tokens[0].lower()
                        if keyword == "facet":
                            if len(tokens) >= 5 and tokens[1].lower() == "normal":
                                normal_vector = Vector3(float(tokens[2]), float(tokens[3]), float(tokens[4]))
                            elif len(tokens) >= 4:
                                normal_vector = Vector3(float(tokens[1]), float(tokens[2]), float(tokens[3]))

                        elif keyword == "vertex":
                            coord = (float(tokens[1]), float(tokens[2]), float(tokens[3]))
                            current_face_coords.append(coord)

                        elif keyword == "endfacet":
                            face_vertices: list["MeshVertex"] = []
                            for coord in current_face_coords:
                                vertexObj = vertices.get(coord)
                                if vertexObj is None:
                                    vertexObj = MeshVertex(len(self.Vertices), Vector3(*coord))
                                    vertices[coord] = vertexObj
                                    self.Vertices.append(vertexObj)
                                face_vertices.append(vertexObj)

                            face_obj = MeshFace(face_id, normal_vector, face_vertices)
                            self.Faces.append(face_obj)

                            edge_pairs = [(0, 1), (1, 2), (0, 2)]
                            for v1_idx, v2_idx in edge_pairs:
                                edge_key = tuple(sorted([face_vertices[v1_idx].Id, face_vertices[v2_idx].Id]))
                                edgeObj = edges.get(edge_key)

                                if edgeObj is None:
                                    edgeObj = MeshEdge(len(self.Edges), face_vertices[v1_idx], face_vertices[v2_idx])
                                    edges[edge_key] = edgeObj
                                    self.Edges.append(edgeObj)

                                edgeObj.addFace(face_obj)
                                face_obj.addEdge(edgeObj)
                                face_vertices[v1_idx].addEdge(edgeObj)
                                face_vertices[v2_idx].addEdge(edgeObj)

                            for vertex in face_vertices:
                                vertex.addFace(face_obj)

                            current_face_coords = []
                            face_id += 1
        else:
            raise FileNotFoundError(f"{FilePath} is an unsupported extension.")

        times["ParseEnd"] = time.time_ns() // 1_000_000
        times["PopulateStart"] = time.time_ns() // 1_000_000

        # Populate Topology Neighbor tracking
        for edge in self.Edges:
            if len(edge.Vertices) == 2:
                v1, v2 = edge.Vertices[0], edge.Vertices[1]
                if v2 not in v1.AdjacentVertices:
                    v1.AdjacentVertices.append(v2)
                if v1 not in v2.AdjacentVertices:
                    v2.AdjacentVertices.append(v1)

        iterator = self.Vertices
        if TQDM_Output:
            iterator = tqdm(iterator, desc="Mesh - Calculating Concavity", unit="vertex", leave=False)

        for vertex in iterator:
            base_point_arr = vertex.Point.to_array()
            vectors = [face.Normal.to_array() for face in vertex.Faces]

            if vectors:
                vectors_sum = np.sum(vectors, axis=0)
                vertex.Normal = Vector3(*vectors_sum)
                norm_vectors_sum = np.linalg.norm(vectors_sum)
                vector_u = vectors_sum / norm_vectors_sum if norm_vectors_sum != 0 else vectors_sum
            else:
                vector_u = np.array([0.0, 0.0, 0.0])

            angles = []
            for adj_vertex in vertex.AdjacentVertices:
                edgeVector = adj_vertex.Point.to_array() - base_point_arr
                edgeNorm = np.linalg.norm(edgeVector)
                edgeVector_u = edgeVector / edgeNorm if edgeNorm != 0 else edgeVector

                angles.append(np.degrees(np.arccos(np.clip(np.dot(edgeVector_u, vector_u), -1.0, 1.0))))

            angles = np.array(angles)
            if len(angles) == 0:
                vertex.Concavity = Concavity.Other
            elif (angles > 90).all():
                vertex.Concavity = Concavity.Convex
            elif (angles < 90).all():
                vertex.Concavity = Concavity.Concave
            elif np.isclose(angles, 90.0, atol=1e-4).all():
                vertex.Concavity = Concavity.Planar
            else:
                vertex.Concavity = Concavity.Other

        iterator = self.Faces
        if TQDM_Output:
            iterator = tqdm(iterator, desc="Mesh - Adding Adjacent Faces", unit="faces", leave=False)

        for face in iterator:
            for edge in face.Edges:
                for adj_face in edge.Faces:
                    if adj_face and adj_face != face and adj_face not in face.AdjacentFaces:
                        face.AdjacentFaces.append(adj_face)

        times["PopulateEnd"] = time.time_ns() // 1_000_000

        if Print_Debug_Mesh_Info:
            print(f"\n{FilePath}")
            print("FaceId:\tEdges:\t\tVertices:\tNormal:\t\tArea:\tCentroid:")
            for face in self.Faces:
                print(
                    f"{face.Id}\t{[e.Id for e in face.Edges]}\t{[v.Id for v in face.Vertices]}\t"
                    f"{face.Normal}\t{face.Area}\t{face.Centroid}"
                )
            print("\nVertexId:\tPoint:\tFaces:\t\tEdges:")
            for vertex in self.Vertices:
                print(
                    f"{vertex.Id}\t{vertex.Point}\t{[f.Id for f in vertex.Faces]}\t{[e.Id for e in vertex.Edges]}"
                )
            print("\nEdgeId:\tVertices:\tFaces:\tLength:")
            for edge in self.Edges:
                print(
                    f"{edge.Id}\t{[v.Id for v in edge.Vertices]}\t\t{[f.Id for f in edge.Faces]}\t{edge.Length}"
                )
            print("- - - - - - - -")

        if Print_Debug_Time:
            print("Mesh - ")
            print("Total Time:\tPopulate Time:\tParse Time: \tMethod:")
            print(
                f"{times['PopulateEnd'] - times['Start']}ms\t\t"
                f"{times['PopulateEnd'] - times['PopulateStart']}ms\t\t"
                f"{times['ParseEnd'] - times['Start']}ms\t\t{parsing}"
            )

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

    def createFacetGraph(self, Print_Debug_Mesh_Info: bool = False, TQDM_Output: bool = False) -> "FacetGraph":
        try:
            from .Facet import FacetGraph
        except ImportError:
            from SAMS.Facet import FacetGraph

        fg = FacetGraph(Mesh=self, Print_Debug_Mesh_Info=Print_Debug_Mesh_Info, TQDM_Output=TQDM_Output)
        self.FacetGraph = fg
        return fg

    def traverse(self, Mode: str = "BFS", StartingPoint: int = 0) -> list[MeshFace]:
        if not self.Faces or StartingPoint >= len(self.Faces):
            return []
        if Mode == "BFS":
            visited = set()
            queue = deque([self.Faces[StartingPoint]])
            order = []

            while queue:
                currentFace = queue.popleft()
                if currentFace in visited:
                    continue

                visited.add(currentFace)
                order.append(currentFace)
                for face in currentFace.AdjacentFaces:
                    if face not in visited:
                        queue.append(face)
            return order
        return []

    def split(self) -> list["Shell"]:
        try:
            from .Shell import Shell
        except ImportError:
            from SAMS.Shell import Shell

        bfsFound = set()
        shells = []

        while len(bfsFound) != len(self.Faces):
            if len(bfsFound) == 0:
                startingPoint = 0
            else:
                startingPoint = next(face.Id for face in self.Faces if face not in bfsFound)

            discoveredFaces = self.traverse(Mode="BFS", StartingPoint=startingPoint)
            shells.append(Shell(Id=len(shells), Faces=discoveredFaces, Mesh=self))
            for face in discoveredFaces:
                bfsFound.add(face)

        self.Shells = shells
        return shells

    def checkForVoid(self) -> list["Shell"]:
        shells = self.split()
        return [shell for shell in shells if shell.getVolume() < 0.0]