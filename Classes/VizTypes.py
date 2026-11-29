from enum import Enum

from vedo import Mesh
import SAMS.Mesh
import SAMS.Facet
import SAMS.Surface
from pathlib import Path

class Vector3:
    __slots__ = ('x', 'y', 'z')
    x: float
    y: float
    z: float

    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0):
        self.x = x
        self.y = y
        self.z = z

    def to_list(self) -> list[float]:
        return [self.x, self.y, self.z]

    def to_array(self) -> list[float]:
        return [self.x, self.y, self.z]

    def __repr__(self):
        return f"({self.x:.4f}, {self.y:.4f}, {self.z:.4f})"
    
class Color:
    __slots__ = ('r', 'g', 'b', 'a')
    r: int
    g: int
    b: int
    a: int

    def __init__(self, r: int = 0, g: int = 0, b: int = 0, a: int = 255):
        self.r = r
        self.g = g
        self.b = b
        self.a = a

    @classmethod
    def FromHex(cls, hex_str: str) -> "Color":
        """Create a Color instance from a HEX string"""
        hex_clean = hex_str.lstrip('#')

        if len(hex_clean) in (3, 4):
            hex_clean = "".join(char * 2 for char in hex_clean)

        length = len(hex_clean)
        if length == 6:
            r = int(hex_clean[0:2], 16)
            g = int(hex_clean[2:4], 16)
            b = int(hex_clean[4:6], 16)
            a = 255
        elif length == 8:
            r = int(hex_clean[0:2], 16)
            g = int(hex_clean[2:4], 16)
            b = int(hex_clean[4:6], 16)
            a = int(hex_clean[6:8], 16)
        else:
            raise ValueError(f"Invalid HEX color string: '{hex_str}'")

        return cls(r, g, b, a)

    def ToHex(self, include_alpha: bool = False) -> str:
        """Convert current color object to a HEX string."""
        if include_alpha:
            return f"#{self.r:02X}{self.g:02X}{self.b:02X}{self.a:02X}"
        return f"#{self.r:02X}{self.g:02X}{self.b:02X}"

class Concavity(Enum):
    Other = 0
    Convex = 1
    Concave = 2
    Planar = 3

class ColorMode(Enum):
    Original = 0
    Greyscale = 1
    RGProtanopia = 2
    GRDeuteranopia = 3
    BYTritanopia = 4

class VisualizerObject:
    Name: str
    VedoMesh: Mesh
    SAMSMesh: SAMS.Mesh.Mesh
    FacetGraph: SAMS.Facet.FacetGraph
    SurfaceGraph: dict[float, SAMS.Surface.SurfaceGraph]
    Visible: bool
    FilePath: "Path"

    def __init__(self,):
        self._facet_graph: SAMS.Facet.FacetGraph | None = None

    @property
    def FacetGraph(self) -> SAMS.Facet.FacetGraph:
        if self.SAMSMesh is None:
            return
        
        if self._facet_graph is None:
            # Build it on demand (adjust constructor args to match your class)
            self._facet_graph = SAMS.Facet.FacetGraph(self.SAMSMesh)
        return self._facet_graph

    @FacetGraph.setter
    def FacetGraph(self, value: SAMS.Facet.FacetGraph | None) -> None:
        self._facet_graph = value


class VisualizerPlugin:
    Module: str
    Meta: dict
    Identifier: str
    # TODO: finalize the types and variables