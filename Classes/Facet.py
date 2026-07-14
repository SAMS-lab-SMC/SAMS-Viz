import Classes.Mesh
import Classes.Surface
        
class FacetVertex:
    Id: int
    AdjacentAngles: list[float]
    AdjacentFaces: list["Classes.Mesh.MeshFace"]
    AdjacentFacets: list["FacetVertex"]
    Area: float
    Centroid: tuple[float, float, float]
    FacetEdges: list["FacetEdge"]
    FacetGraph: "FacetGraph"
    Mesh: "Classes.Mesh.Mesh"
    MeshFace: "Classes.Mesh.MeshFace"
    MeshVertices: list["Classes.Mesh.MeshVertex"]
    Normal: tuple[float, float, float]
    
    __slots__ = ('Id', 'AdjacentFaces', 'AdjacentFacets', 'AdjacentAngles', 'Area', 'MeshVertices', 'MeshFace', 'Centroid', 'Normal', 'FacetEdges', 'FacetGraph', 'Mesh')
    
    def __init__(self):
        self.AdjacentAngles = []
        self.AdjacentFaces = []
        self.AdjacentFacets = []
        self.FacetEdges = []
        pass
    
    def isAdjacent(self, FacetVertex: "FacetVertex") -> bool:
        return FacetVertex in self.AdjacentFacets
    
    def angleBetween(self, FacetVertex: "FacetVertex") -> float:
        return self.MeshFace.angleBetween(FacetVertex.MeshFace)

class FacetEdge:
    Id: int
    Angle: float
    AreaDifference: float
    FacetGraph: "FacetGraph"
    FacetVertices: list["FacetVertex"]
    Length: float
    Mesh: "Classes.Mesh.Mesh"
    MeshFaces: list["Classes.Mesh.MeshFace"]
    MeshVertices: list["Classes.Mesh.MeshVertex"]
    
    def __init__(self):
        pass

class FacetGraph:
    FacetVertices: list["FacetVertex"]
    FacetEdges: list["FacetEdge"]
    Mesh: "Classes.Mesh.Mesh"
    
    def __init__(self, Mesh: "Classes.Mesh.Mesh", Print_Debug_Mesh_Info = False, TQDM_Output = False):
        self.Mesh = Mesh
        self.FacetVertices = [None] * len(Mesh.Faces)
        self.FacetEdges = [None] * len(Mesh.Edges)
        HAS_TQDM = False
        foundEdgeIds = set()

        try:
            from tqdm import tqdm
            HAS_TQDM = True
        except ImportError:
            HAS_TQDM = False

        iterator = Mesh.Faces
        if HAS_TQDM and TQDM_Output:
            iterator = tqdm(Mesh.Faces, leave=False, unit="face", desc="FG - Processing Faces")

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

    def createSurfaceGraph(self, Threshold = float(15), Print_Debug_Mesh_Info = False, TQDM_Output = False):
        sg = Classes.Surface.SurfaceGraph(Mesh=self.Mesh, FacetGraph=self, Threshold=float(Threshold), Print_Debug_Mesh_Info=Print_Debug_Mesh_Info, TQDM_Output=TQDM_Output)
        self.Mesh.SurfaceGraph.append(sg)
        return sg