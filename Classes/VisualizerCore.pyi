import vedo.mesh.core
import VizTypes

class VisualizerCore:


    def __init__(self) -> None:
        """
        Internal; Used on startup of Visualizer.
        """
        ...

    def AddMeshFile(self, FilePath: str, VedoMesh: vedo.mesh.core.Mesh = None, Name: str = "", CreateFacetGraph: bool = False, CreateSurfaceGraph: float = 0) -> VizTypes.VisualizerObject:
        """
        Import a file from *filePath* and creates a SAMS Mesh Graph, and Vedo Mesh (if not provided already). \n\nReturns a *VisualizerObject* and adds to the workspace hierarchy.
        \n\nTo create a SurfaceGraph, set *CreateSurfaceGraph* to a number larger than 0.
        """
        
    def add_mesh_vedo(self, vedoMesh: vedo.mesh.core.Mesh, name: str = "", resetCamera = False) -> VizTypes.VisualizerObject:
        """
        Create a mesh in the workspace from a Vedo Mesh.
        """
        
    def remove_object(self, object: VizTypes.VisualizerObject) -> None:
        """
        Remove a provided object from the workspace.
        """
        
    def clear_objects(self) -> None:
        """
        Remove all objects from the workspace.
        """
        
    def get_current_selected(self) -> VizTypes.VisualizerObject:
        """
        Get the current *VisualizerObject* selected in the workspace hierarchy.
        """
        

    # TODO: is this still needed?
    # def register_plugin(self, module: )

    # TODO: re-work this?
    def execute_command(self, raw_input: str) -> bool: ...

    class File:
        def prompt_file(self, extensions: list[str] = None, limit: int = 1) -> list[str]: 
            """
            Prompt the User for *limit* amount of files with provided *extensions*. Returns list of selected files.
            """
            ...

    class Math:
        pi: float

        def __init__(self) -> None:
            """
            Internal; Used on startup of Visualizer.
            """
            ...

        def angle_between(self, vector1: VizTypes.Vector3, vector2: VizTypes.Vector3) -> float:
            """
            Get the angle between two Vector3 objects. Returns a float.
            """
            ...

        def dot_product(self, vector1: VizTypes.Vector3, vector2: VizTypes.Vector3) -> float:
            """
            Get the dot product between two Vector3 objects. Returns a float.
            """
            ...

        def cross_product(self, vector1: VizTypes.Vector3, vector2: VizTypes.Vector3) -> float:
            """
            Get the cross product between two Vector3 objects. Returns a float.
            """
            ...

        def vector_difference(self, vector1: VizTypes.Vector3, vector2: VizTypes.Vector3) -> VizTypes.Vector3:
            """
            Get the difference product between two Vector3 objects. Returns a new Vector3 object.
            """
            ...

    class Color:
        ActiveColorMode: VizTypes.ColorMode

        def __init__(self) -> None:
            """
            Internal; Used on startup of Visualizer.
            """
            ...

        def generate_palette(self, n_colors: int, shuffle: bool = True) -> list[VizTypes.Color]:
            """
            Generate a color palette with *n* amount of colors. Set *shuffle* to False if the same colors should appear in the same order.
            """
            ...

    class Notification:
        def __init__(self) -> None:
            """
            Internal; Used on startup of Visualizer.
            """
            ...

        # TODO: rework this entire module bc idk