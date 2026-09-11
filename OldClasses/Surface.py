import Classes.Mesh
import Classes.Facet
from collections import defaultdict
class SurfaceVertex:
    Id: int
    AdjacentSurfaces: list["SurfaceVertex"]
    Area: float
    BoundaryFacets: list["Classes.Facet.FacetVertex"]
    Color: tuple[float, float, float, float]
    Faces: list["Classes.Mesh.MeshFace"]
    Facets: list["Classes.Facet.FacetVertex"]
    FacetGraph: "Classes.Facet.FacetGraph"
    Mesh: "Classes.Mesh.Mesh"
    SurfaceGraph: "SurfaceGraph"
    
    __slots__ = ('Id', 'AdjacentSurfaces', 'Area', 'BoundaryFacets', 'Color', 'Faces', 'Facets', 'FacetGraph', 'Mesh', 'SurfaceGraph')
    
    def __init__(self):
        self.AdjacentSurfaces = []
        self.Area = 0
        self.BoundaryFacets = []
        self.Faces = []
        self.Facets = []
    
class SurfaceEdge:
    Id: int
    FacetGraph: "Classes.Facet.FacetGraph"
    Mesh: "Classes.Mesh.Mesh"
    SurfaceGraph: "SurfaceGraph"
    SurfaceVertices: list["SurfaceVertex"]
    
    __slots__ = ('Id', 'FacetGraph', 'Mesh', 'SurfaceGraph', 'SurfaceVertices')
    
    def __init__(self):
        self.SurfaceVertices = []

class SurfaceGraph:
    FacetGraph: "Classes.Facet.FacetGraph"
    Mesh: "Classes.Mesh.Mesh"
    SurfaceEdges: list["SurfaceEdge"]
    SurfaceVertices: list["SurfaceVertex"]
    Threshold: float
    VertexLookup: dict
    
    __slots__ = ('FacetGraph', 'Mesh', 'SurfaceEdges', 'SurfaceVertices', 'Threshold', 'VertexLookup')
    
    def __init__(self, Mesh: "Classes.Mesh.Mesh", FacetGraph: "Classes.Facet.FacetGraph", Threshold = float(15), Print_Debug_Mesh_Info = False, TQDM_Output = False):
        self.SurfaceVertices = []
        self.SurfaceEdges = []
        self.VertexLookup = {}
        
        HAS_TQDM = False
        
        try:
            from tqdm import tqdm
            HAS_TQDM = True
        except ImportError:
            HAS_TQDM = False
            
        iterator = FacetGraph.FacetEdges
        if HAS_TQDM and TQDM_Output:
            iterator = tqdm(FacetGraph.FacetEdges, leave=False, unit="edge", desc="SG - Processing Edges")
        
        # start PartitionByAngles(design -> FacetGraph, threshold -> Threshold)
        surfaces: dict[int, list[Classes.Facet.FacetVertex]] = {}
        cache = {}
        part_id_to_index = {}
        
        for vertex in FacetGraph.FacetVertices:
            cache[vertex.Id] = vertex.Id
            surfaces[vertex.Id] = [vertex]
        
        for edge in iterator:
            if edge.Angle < Threshold:
                firstParitionId = cache[edge.FacetVertices[0].Id]
                otherParitionId = cache[edge.FacetVertices[1].Id]
                
                if firstParitionId == otherParitionId:
                    # already apart of the same partition
                    continue
                
                if (len(surfaces[firstParitionId]) > len(surfaces[otherParitionId])):
                    for vertex in surfaces[otherParitionId]:
                        surfaces[firstParitionId].append(vertex)
                        cache[vertex.Id] = firstParitionId
                       
                    del surfaces[otherParitionId]
                else:
                    for vertex in surfaces[firstParitionId]:
                        
                        surfaces[otherParitionId].append(vertex)
                        cache[vertex.Id] = otherParitionId
                       
                    del surfaces[firstParitionId]
        # end PartitionByAngles()
        
        partitionAdjaceny: dict[int,set[int]] = {pid: set() for pid in surfaces.keys()}
        boundaryFacets: dict[int, set["Classes.Facet.FacetVertex"]] = {pid: set() for pid in surfaces.keys()}
        
        iterator = FacetGraph.FacetEdges
        if HAS_TQDM and TQDM_Output:
            iterator = tqdm(FacetGraph.FacetEdges, leave=False, unit="edge", desc="SG - Processing Adjacent Edges")
        
        for edge in iterator:
            id0, id1 = cache[edge.FacetVertices[0].Id], cache[edge.FacetVertices[1].Id]
            
            if id0 != id1:
                if id0 < id1:
                    partitionAdjaceny[id0].add(id1)
                else:
                    partitionAdjaceny[id1].add(id0)
                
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
            surfaceVertex.Mesh = FacetGraph.Mesh
            surfaceVertex.SurfaceGraph = self
            surfaceVertex.AdjacentSurfaces = boundaryFacets[partId] 
            
            for vertex in facets:
                surfaceVertex.Faces.append(vertex.MeshFace)
                surfaceVertex.Area += abs(vertex.Area)
            
            surfaceVertex.BoundaryFacets = boundaryFacets[partId]
            # TODO: surfaceVertex.Color = (255, 255, 255, 255) - add color palette?
            
            self.SurfaceVertices.append(surfaceVertex)
        
        iterator = partitionAdjaceny
        if HAS_TQDM and TQDM_Output:
            iterator = tqdm(partitionAdjaceny, leave=False, unit="partition", desc="SG - Partition Adjaceny / Create SurfaceEdges objs")
        
        for v0 in iterator:
            for v1 in partitionAdjaceny[v0]:
                edge = SurfaceEdge()
                
                edge.Id = len(self.SurfaceEdges)
                edge.FacetGraph = FacetGraph
                edge.Mesh = FacetGraph.Mesh
                edge.SurfaceGraph = self
                
                idx0 = part_id_to_index[v0]
                idx1 = part_id_to_index[v1]
                
                edge.SurfaceVertices = [self.SurfaceVertices[idx0], self.SurfaceVertices[idx1]]                
                self.SurfaceEdges.append(edge)
                
        self.VertexLookup = defaultdict(set)

        # 2. Run your nested loop without any if/else checks
        for vertex in tqdm(self.SurfaceVertices, desc="Vertex Lookup", unit="surfacevertex", leave=False):
            for face in vertex.Faces:
                for meshvertex in face.Vertices:
                    # defaultdict automatically handles creating the set if the key is missing
                    self.VertexLookup[meshvertex].add(vertex)
                         
        
        if Print_Debug_Mesh_Info:
            print(f"SG - Completed: {len(self.SurfaceVertices)} vertices (paritions), {len(self.SurfaceEdges)} edges")
    
    def findMeshVertexPartitions(self, Vertex: "Classes.Mesh.MeshVertex") -> set:
        return self.VertexLookup[Vertex]