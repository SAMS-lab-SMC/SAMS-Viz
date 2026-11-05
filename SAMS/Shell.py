from typing import TYPE_CHECKING, Optional, List
import numpy as np

if TYPE_CHECKING:
    from SAMS.Mesh import Mesh, MeshEdge, MeshFace, MeshVertex
    from SAMS.Facet import FacetGraph

try:
    from .MeshPy import Vector3
except ImportError:
    from SAMS.MeshPy import Vector3


class Shell:
    Id: int
    Edges: list["MeshEdge"]
    Faces: list["MeshFace"]
    Volume: float
    Mesh: Optional["Mesh"]
    Vertices: list["MeshVertex"]
    FacetGraph: Optional["FacetGraph"]
    MinXYZ: Vector3
    MaxXYZ: Vector3

    def __init__(
        self,
        Id: int,
        Faces: list["MeshFace"],
        _cpp_shell=None,
        Mesh: Optional["Mesh"] = None,
    ):
        self.Id = Id
        self.Faces = Faces
        self.Mesh = Mesh
        self.Edges = []
        self.Vertices = []
        self.FacetGraph = None
        self._cpp_shell = _cpp_shell

        if _cpp_shell is not None:
            self.Volume = float(_cpp_shell.getVolume())
            min_pt = _cpp_shell.MinXYZ
            max_pt = _cpp_shell.MaxXYZ
            self.MinXYZ = Vector3(float(min_pt.x), float(min_pt.y), float(min_pt.z))
            self.MaxXYZ = Vector3(float(max_pt.x), float(max_pt.y), float(max_pt.z))
        else:
            self.Volume = 0.0
            self.MinXYZ = Vector3(float("inf"), float("inf"), float("inf"))
            self.MaxXYZ = Vector3(float("-inf"), float("-inf"), float("-inf"))

    @property
    def FaceIds(self) -> list[int]:
        if self._cpp_shell is not None and self.Mesh is not None:
            v_seen = set()
            e_seen = set()
            for face in self.Faces:
                for v in face.Vertices:
                    if v.Id not in v_seen:
                        self.Vertices.append(v)
                        v_seen.add(v.Id)
                for e in face.Edges:
                    if e.Id not in e_seen:
                        self.Edges.append(e)
                        e_seen.add(e.Id)

    def getVolume(self) -> float:
        """
        Calculates the signed enclosed volume of the shell using the divergence theorem
        (signed tetrahedron volume from the origin (0, 0, 0) to each triangular facet).
        Negative volumes indicate inward-facing void shells.
        """
        if self._cpp_shell is not None:
            self.Volume = float(self._cpp_shell.getVolume())
            return self.Volume

        if self.Volume != 0.0:
            return self.Volume

        min_x, min_y, min_z = float("inf"), float("inf"), float("inf")
        max_x, max_y, max_z = float("-inf"), float("-inf"), float("-inf")
        total_volume = 0.0

        for facet in self.Faces:
            for vertex in facet.Vertices:
                pt = vertex.Point
                if pt.x < min_x:
                    min_x = pt.x
                if pt.x > max_x:
                    max_x = pt.x
                if pt.y < min_y:
                    min_y = pt.y
                if pt.y > max_y:
                    max_y = pt.y
                if pt.z < min_z:
                    min_z = pt.z
                if pt.z > max_z:
                    max_z = pt.z

            area = facet.Area
            normal = facet.Normal.to_list() if hasattr(facet.Normal, "to_list") else [facet.Normal.x, facet.Normal.y, facet.Normal.z]
            centroid = facet.Centroid.to_list() if hasattr(facet.Centroid, "to_list") else [facet.Centroid.x, facet.Centroid.y, facet.Centroid.z]

            height = centroid[0] * normal[0] + centroid[1] * normal[1] + centroid[2] * normal[2]
            facet_volume = (area * height) / 3.0
            total_volume += facet_volume

        self.MinXYZ = Vector3(min_x, min_y, min_z)
        self.MaxXYZ = Vector3(max_x, max_y, max_z)
        self.Volume = total_volume
        return total_volume

    def getBounds(self) -> None:
        if self.MinXYZ and self.MinXYZ.x != float("inf"):
            return

        if self._cpp_shell is not None:
            min_pt = self._cpp_shell.MinXYZ
            max_pt = self._cpp_shell.MaxXYZ
            self.MinXYZ = Vector3(float(min_pt.x), float(min_pt.y), float(min_pt.z))
            self.MaxXYZ = Vector3(float(max_pt.x), float(max_pt.y), float(max_pt.z))
            return

        min_x, min_y, min_z = float("inf"), float("inf"), float("inf")
        max_x, max_y, max_z = float("-inf"), float("-inf"), float("-inf")

        for facet in self.Faces:
            for vertex in facet.Vertices:
                pt = vertex.Point
                if pt.x < min_x:
                    min_x = pt.x
                if pt.x > max_x:
                    max_x = pt.x
                if pt.y < min_y:
                    min_y = pt.y
                if pt.y > max_y:
                    max_y = pt.y
                if pt.z < min_z:
                    min_z = pt.z
                if pt.z > max_z:
                    max_z = pt.z

        self.MinXYZ = Vector3(min_x, min_y, min_z)
        self.MaxXYZ = Vector3(max_x, max_y, max_z)

    def isInside(self, other_shell: "Shell") -> bool:
        if not self.MinXYZ or not other_shell.MinXYZ:
            return True

        self.getBounds()
        other_shell.getBounds()

        ax_min, ay_min, az_min = self.MinXYZ.to_list()
        ax_max, ay_max, az_max = self.MaxXYZ.to_list()

        bx_min, by_min, bz_min = other_shell.MinXYZ.to_list()
        bx_max, by_max, bz_max = other_shell.MaxXYZ.to_list()

        if (
            ax_max < bx_min or ax_min > bx_max or
            ay_max < by_min or ay_min > by_max or
            az_max < bz_min or az_min > bz_max
        ):
            return False

        return True

    def enclosureCheck(self, void_point, k: int = 10) -> str:
        all_vertices = [vertex for facet in self.Faces for vertex in facet.Vertices]
        pts = np.array([
            v.Point.to_list() if hasattr(v.Point, "to_list") else [v.Point.x, v.Point.y, v.Point.z]
            for v in all_vertices
        ])
        norms = np.array([
            v.Normal.to_list() if hasattr(v.Normal, "to_list") else [v.Normal.x, v.Normal.y, v.Normal.z]
            for v in all_vertices
        ])
        void_coords = np.array(
            void_point.to_list() if hasattr(void_point, "to_list") else void_point
        )

        x_sorted = np.argsort(pts[:, 0])
        y_sorted = np.argsort(pts[:, 1])
        z_sorted = np.argsort(pts[:, 2])

        candidates = set()
        for axis, sorted_indices in enumerate([x_sorted, y_sorted, z_sorted]):
            pos = np.searchsorted(pts[sorted_indices, axis], void_coords[axis])
            low, high = max(0, pos - k), min(len(pts), pos + k)
            candidates.update(sorted_indices[low:high])

        cand_idx = list(candidates)
        closest_local = np.argmin(np.linalg.norm(pts[cand_idx] - void_coords, axis=1))
        closest_idx = cand_idx[closest_local]

        vec_vertex_to_void = void_coords - pts[closest_idx]
        dot_product = np.dot(norms[closest_idx], vec_vertex_to_void)
        return "external void!" if dot_product > 0 else "internal void!"

    def centroid(self) -> Vector3:
        self.getBounds()
        min_coords = self.MinXYZ.to_list()
        max_coords = self.MaxXYZ.to_list()

        cx = (min_coords[0] + max_coords[0]) / 2.0
        cy = (min_coords[1] + max_coords[1]) / 2.0
        cz = (min_coords[2] + max_coords[2]) / 2.0
        return Vector3(cx, cy, cz)