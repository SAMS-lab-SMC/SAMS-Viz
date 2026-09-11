# SAMS-graph-classes

This is intended to be a submodule for the graph classes, so you can import them into any repository you wish.

Download Compiled C++ Objects from: https://github.com/SAMS-lab-SMC/SAMS-CClass/releases and add them into the `Classes` folder

## Usage

The graph classes support `.stl` files written in either Binary or ASCII

### Creating a mesh

```python
FilePath = "Cube.stl"
MeshObj = Classes.Mesh.Mesh(FilePath=FilePath)
```

##### Optional parameters

- Print_Debug_Time
- TQDM_Output
- Print_Debug_Mesh_Info
