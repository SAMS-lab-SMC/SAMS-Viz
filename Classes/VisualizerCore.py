import math
from Classes.VizTypes import *

class VisualizerCore:
    
    def __init__(self):
        self.Math = self.Math()
        self.Color = self.Color()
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
                    gradient_stops = [
                        (0.00, Color.FromHex("FF0000")),
                        (0.22, Color.FromHex("4AD5FF")),
                        (0.33, Color.FromHex("00A93E")),
                        (0.49, Color.FromHex("FFEF08")),
                        (0.66, Color.FromHex("008EE1")),
                        (1, Color.FromHex("FFFFFF")),
                    ]
                case ColorMode.Greyscale:
                    gradient_stops = [
                        (0.00, Color.FromHex("000000")),
                        (1, Color.FromHex("FFFFFF")),
                    ]
                case ColorMode.RGProtanopia:
                    gradient_stops = [
                        (0.00, Color.FromHex("FF0000")),
                        (0.22, Color.FromHex("4AD5FF")),
                        (0.33, Color.FromHex("00A93E")),
                        (0.49, Color.FromHex("FFEF08")),
                        (0.66, Color.FromHex("008EE1")),
                        (1, Color.FromHex("FFFFFF")),
                    ]
                case ColorMode.GRDeuteranopia:
                    gradient_stops = [
                        (0.00, Color.FromHex("FF0000")),
                        (0.33, Color.FromHex("008EE1")),
                        (0.66, Color.FromHex("DD3F96")),
                        (1, Color.FromHex("FFFFFF")),
                    ]
                case ColorMode.GRDeuteranopia:
                    gradient_stops = [
                        (0.00, Color.FromHex("FF0000")),
                        (0.33, Color.FromHex("008EE1")),
                        (0.66, Color.FromHex("DD3F96")),
                        (1, Color.FromHex("FFFFFF")),
                    ]
            palette = []
            
            for i in range(n_Colors):
                # Calculate the normalized position (0.0 to 1.0) for the current color
                t = i / (n_Colors - 1) if n_Colors > 1 else 0.0

                # Find the correct segment of the gradient to interpolate
                for j in range(len(gradient_stops) - 1):
                    t_start, c_start = gradient_stops[j]
                    t_end, c_end = gradient_stops[j + 1]

                    # Check if our position 't' falls within the current segment
                    if t_start <= t <= t_end:
                        segment_range = t_end - t_start
                        local_t = (t - t_start) / segment_range if segment_range > 0 else 0.0

                        # Perform linear interpolation for RGBA channels
                        r = int(c_start.r + local_t * (c_end.r - c_start.r))
                        g = int(c_start.g + local_t * (c_end.g - c_start.g))
                        b = int(c_start.b + local_t * (c_end.b - c_start.b))
                        
                        # Interpolate alpha if present, otherwise fallback to 255
                        a_start = getattr(c_start, 'a', 255)
                        a_end = getattr(c_end, 'a', 255)
                        a = int(a_start + local_t * (a_end - a_start))

                        palette.append(Color(r, g, b, a))
                        break
            return palette