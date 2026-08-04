import sys
from PyQt5 import QtWidgets, QtCore
import PyTouchBar  # The underlying PyObjC wrapper framework

class TouchBarWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Touch Bar Demo")
        self.resize(400, 300)
        
        # Central test layout elements
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        layout = QtWidgets.QVBoxLayout(central)
        self.label = QtWidgets.QLabel("Look at your physical MacBook Touch Bar!", self)
        layout.addWidget(self.label)
        
    def showEvent(self, event):
        """
        Overriding showEvent ensures the native window handle (winId) 
        is fully bound by the OS before we map the AppKit Touch Bar layout.
        """
        # Call the default base class implementation first
        super().showEvent(event)
        
        print(f"Window fully materialized with native ID: {int(self.winId())}")
        
        # Construct the buttons you want to appear on the hardware keyboard ribbon
        btn_action_1 = PyTouchBar.items.Button(title="Load Mesh", action=self.on_touch_load)
        btn_action_2 = PyTouchBar.items.Button(title="Clear Canvas", action=self.on_touch_clear)
        
        # Set the array onto the hardware ribbon once the runtime window environment is stable
        PyTouchBar.set_touchbar([btn_action_1, btn_action_2])

    def on_touch_load(self, button):
        self.label.setText("Load Mesh pressed via Touch Bar!")
        print("Hardware event parsed.")

    def on_touch_clear(self, button):
        self.label.setText("Canvas Cleared via Touch Bar!")

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = TouchBarWindow()
    window.show()
    sys.exit(app.exec_())