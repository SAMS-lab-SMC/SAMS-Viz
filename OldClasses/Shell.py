from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import Classes.Mesh
    import Classes.Facet

class Shell:
    Id: int
    Edges: list["Classes.Mesh.MeshEdge"]
    Faces: list["Classes.Mesh.MeshFace"]
    Mesh: "Classes.Mesh.Mesh"
    Vertices: list["Classes.Mesh.MeshVertex"]
    FacetGraph: "Classes.Facet.FacetGraph"
    
    def __init__(self, Id, Faces):
        self.Id = Id
        self.Faces = Faces
        
    