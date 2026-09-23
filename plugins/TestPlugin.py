import builtins
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel
import vedo

MANIFEST = {
    "Name": "Test Plugin",
    "Version": "2026-Sept-22",
    "Description": "Generates a 3D cube to test rendering.",
    "Type": "Plugin",
    "AuthorIdentifier": "SAMS"
}

# 1. Create the plugin's sidebar UI
plugin_widget = QWidget()
layout = QVBoxLayout(plugin_widget)

label = QLabel(f"Welcome to {MANIFEST['Name']}!")
btn_notify = QPushButton("Test Notification")
btn_render = QPushButton("Render Cube")

layout.addWidget(label)
layout.addWidget(btn_notify)
layout.addWidget(btn_render)
layout.addStretch()

# 2. Define button behaviors
def on_notify_click():
    builtins.Visualizer.Notification.show(
        "Plugin Event", 
        "The test button was successfully triggered from the sidebar!"
    )

def on_render_click():
    # Create a 3D cube using vedo
    cube = vedo.Cube(pos=(0, 0, 0), side=2.0, c="tomato").lighting("glossy")
    
    # Send the mesh to the core UI manager
    builtins.Visualizer.UI.add_mesh(cube, reset_camera=True)
    
    builtins.Visualizer.Notification.show(
        "Render Status", 
        "Cube generated and sent to viewport.",
        level="info"
    )

btn_notify.clicked.connect(on_notify_click)
btn_render.clicked.connect(on_render_click)

# 3. Register the tab
builtins.Visualizer.UI.register_sidebar_tab(MANIFEST["Name"], plugin_widget)
print(f"{MANIFEST['Name']} sidebar tab successfully registered.")