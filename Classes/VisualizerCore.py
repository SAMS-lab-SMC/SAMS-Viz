import math
from Classes.VizTypes import *

class VisualizerCore:
    
    def __init__(self):
        self.Math = self.Math()
        pass
    
    class Math:
        pi: float
        
        def __init__(self):
            self.pi = math.pi
        
        def AngleBetween(self, v1: Vector3, v2: Vector3) -> float:
            pass
        
        def CrossProduct(v1, v2):
            pass
        
    class Color:
        ActiveColorMode: "ColorMode"
        
        def __init__(self):
            self.ActiveColorMode = ColorMode.Original
            pass
        
        
        def GeneratePalette(self, n_Colors: int, Seed=-1) -> list[Color]:
            """Generate a color palette with n amount of colors, with a random or provided seed.

            Applies the user's ActiveColorMode to ensure color vision accessibility.

            Args:
                n_Colors (int): The number of colors to generate in the palette.
                Seed (int, optional): The seed for generation reproducibility. Defaults to -1.

            Returns:
                list[Color]: A list containing n Color objects.
            """
            
            gradient_stops = []
            
            match self.ActiveColorMode:
                case ColorMode.Original:
                    pass
            pass