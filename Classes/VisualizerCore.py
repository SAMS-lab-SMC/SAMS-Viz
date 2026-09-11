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
            dot_product = v1.x * v2.x + v1.y * v2.y + v1.z * v2.z
            mag1 = math.sqrt(v1.x**2 + v1.y**2 + v1.z**2)
            mag2 = math.sqrt(v2.x**2 + v2.y**2 + v2.z**2)
            
            if mag1 == 0 or mag2 == 0:
                return 0.0
            
            cos_angle = dot_product / (mag1 * mag2)
            cos_angle = max(-1.0, min(1.0, cos_angle))
            return math.degrees(math.acos(cos_angle))
        
        def DotProduct(self, v1: Vector3, v2: Vector3) -> float:
            return v1.x * v2.x + v1.y * v2.y + v1.z * v2.z
        
        def CrossProduct(self, v1: Vector3, v2: Vector3) -> Vector3:            
            return Vector3((v1.y * v2.z) - (v1.z * v2.y),
                           (v1.z * v2.x) - (v1.x * v2.z),
                           (v1.x * v2.y) - (v1.y * v2.x));
        
        def VectorDifference(self, v1: Vector3, v2: Vector3) -> Vector3:
            return Vector3(v2.x - v1.x, v2.y - v1.y, v2.z - v1.z)
        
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