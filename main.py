# main.py
import importlib
import pkgutil
import plugins
import builtins

from Classes.VisualizerCore import VisualizerCore
from Classes.UIManager import UIManager

def discover_plugins(package):
    discovered = {}
    
    # Iterate over all modules in the package's folder
    for finder, module_name, is_pkg in pkgutil.iter_modules(package.__path__):
        full_module_name = f"{package.__name__}.{module_name}"
        module = importlib.import_module(full_module_name)
        
        # Extract metadata (safe fallback if attribute is missing)
        metadata = getattr(module, "MANIFEST", None)
        
        discovered[module_name] = {
            "module": module,
            "manifest": metadata,
        }
        
    return discovered

if __name__ == "__main__":
    builtins.Visualizer = VisualizerCore()
    builtins.UICore = UIManager()
    
    loaded = discover_plugins(plugins)
    for name, info in loaded.items():
        print(f"Loaded: {name} -> {info['manifest']}")