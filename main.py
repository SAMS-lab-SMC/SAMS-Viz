import importlib
import pkgutil
import plugins
import builtins
import sys

from Classes.VisualizerCore import VisualizerCore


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
    # 1. Initialize core and UI on the main thread
    builtins.Visualizer = VisualizerCore()
    
    # 2. Discover plugins and register them with core
    loaded = discover_plugins(plugins)
    for name, info in loaded.items():
        builtins.Visualizer.register_plugin(info["module"], info["manifest"])
        # print(f"Loaded: {name} -> {info['manifest']}")
        
    # 3. Start the blocking Qt event loop on the main thread
    sys.exit(builtins.Visualizer.app.exec())