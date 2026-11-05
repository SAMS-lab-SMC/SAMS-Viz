from SAMS.Mesh import Mesh
import time
# Loads via C++ MeshCore underneath, parses STL in C++, computes normals & concavity
meshPath = "/Users/lachlan/Desktop/Github/stl/3DBenchy-fixed.stl"
print(f"Loading mesh: {meshPath}")

startTime = time.time_ns() // 1_000_000
mesh = Mesh(meshPath)
# mesh = Mesh("/Users/lachlan/Desktop/Github/stl/Chonky_Red_Dragon_Wyrmling.stl")

# 1. Topological Queries
endTime = time.time_ns() // 1_000_000
print(f"Loaded {len(mesh.Vertices)} vertices, {len(mesh.Faces)} faces, took {endTime - startTime} ms to load into mesh")
face_0 = mesh.Faces[0]
adjacent_faces = face_0.AdjacentFaces
angle = face_0.angleBetween(adjacent_faces[0])

# 2. Fast BFS Traversal (runs in C++ with GIL released)

# traversal_order = mesh.traverse(StartingPoint=0)

# 3. Fast Connected Shell Extraction

# shells = mesh.split()
# for s in shells:
#     print(f"Shell {s.Id}: Volume = {s.getVolume():.4f}, Min = {s.MinXYZ}, Max = {s.MaxXYZ}")

# 4. Void Detection

# voids = mesh.checkForVoid()

# 5. Facet & Surface Graphs
# print("Starting Paritioning")
startTime = time.time_ns() // 1_000_000
facet_graph = mesh.createFacetGraph()
endTime = time.time_ns() // 1_000_000
print(f"Loaded facet graph in {endTime - startTime} ms")

startTime = time.time_ns() // 1_000_000
surface_graph = facet_graph.createSurfaceGraph(Threshold=15.0)
endTime = time.time_ns() // 1_000_000

print(f"Loaded surface graph in {endTime - startTime} ms")
# print(len(surface_graph.SurfaceVertices))