import sys
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QMenuBar, QToolBar, QTreeWidget, QTreeWidgetItem,
    QStackedWidget, QTextEdit, QLineEdit, QLabel, QMenu,
    QCompleter
)
from PyQt6.QtCore import Qt, QTimer, QStringListModel
from PyQt6.QtGui import QAction, QActionGroup, QFont
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera
from vtkmodules.vtkRenderingCore import vtkRenderer
import vtkmodules.vtkRenderingOpenGL2  # noqa: F401
import vedo


class SafeQVTKWidget(QVTKRenderWindowInteractor):
    def __init__(self, parent=None, **kwargs):
        super().__init__(parent, **kwargs)
        if sys.platform == "darwin":
            self.setAttribute(Qt.WidgetAttribute.WA_PaintOnScreen, False)
        self._is_rendering = False
        self._vtk_initialized = False

    def paintEvent(self, ev):
        if not self._vtk_initialized or self._is_rendering:
            return
        self._is_rendering = True
        try:
            super().paintEvent(ev)
        finally:
            self._is_rendering = False


class VTKPlotterAdapter:
    """Drop-in replacement for vedo.Plotter(qt_widget=...) using vtkRenderer directly."""
    def __init__(self, qt_widget, bg=(35, 35, 35)):
        self.qt_widget = qt_widget
        self.window = qt_widget.GetRenderWindow()
        self.renderer = vtkRenderer()
        self.renderer.SetBackground(bg[0] / 255.0, bg[1] / 255.0, bg[2] / 255.0)
        self.window.AddRenderer(self.renderer)
        self.actors = []

    def _to_prop(self, obj):
        return obj.actor if hasattr(obj, "actor") else obj

    def add(self, *objs):
        for obj in objs:
            if obj is None:
                continue
            if isinstance(obj, (list, tuple)):
                self.add(*obj)
                continue
            prop = self._to_prop(obj)
            if prop is not None:
                self.renderer.AddViewProp(prop)
                if obj not in self.actors:
                    self.actors.append(obj)
        return self

    def remove(self, *objs):
        for obj in objs:
            if obj is None:
                continue
            if isinstance(obj, (list, tuple)):
                self.remove(*obj)
                continue
            prop = self._to_prop(obj)
            if prop is not None:
                self.renderer.RemoveViewProp(prop)
            if obj in self.actors:
                self.actors.remove(obj)
        return self

    def clear(self):
        self.renderer.RemoveAllViewProps()
        self.actors.clear()
        return self

    def reset_camera(self):
        self.renderer.ResetCamera()
        return self

    def render(self):
        if getattr(self.qt_widget, "_vtk_initialized", False):
            self.window.Render()
        return self

    def show(self, *args, **kwargs):
        return self.render()


class ConsoleLineEdit(QLineEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.history: list[str] = []
        self.history_index: int = -1
        self._temp_buffer: str = ""

    def add_to_history(self, text: str):
        if not text:
            return
        if not self.history or self.history[-1] != text:
            self.history.append(text)
        self.history_index = len(self.history)
        self._temp_buffer = ""

    def keyPressEvent(self, event):
        if self.completer() and self.completer().popup() and self.completer().popup().isVisible():
            super().keyPressEvent(event)
            return

        if event.key() == Qt.Key.Key_Up:
            if not self.history:
                return
            if self.history_index == len(self.history):
                self._temp_buffer = self.text()
            if self.history_index > 0:
                self.history_index -= 1
                self.setText(self.history[self.history_index])
            elif self.history_index == 0:
                self.setText(self.history[0])
            return

        elif event.key() == Qt.Key.Key_Down:
            if not self.history or self.history_index >= len(self.history):
                return
            self.history_index += 1
            if self.history_index < len(self.history):
                self.setText(self.history[self.history_index])
            else:
                self.setText(self._temp_buffer)
            return

        super().keyPressEvent(event)


class UIManager:
    def __init__(self, core=None):
        self.core = core

        self.window = QMainWindow()
        self.window.setWindowTitle("SAMS Viz")
        self.window.resize(1600, 720)

        self.central_widget = QWidget(self.window)
        self.root_layout = QVBoxLayout(self.central_widget)
        self.root_layout.setContentsMargins(4, 4, 4, 4)
        self.root_layout.setSpacing(4)
        self.window.setCentralWidget(self.central_widget)

        vedo.settings.enable_default_keyboard_callbacks = False

        self._setup_top_bar()
        self._setup_plugin_toolbar()
        self._setup_middle_row()
        self._setup_console_area()

        self.plt = VTKPlotterAdapter(qt_widget=self.vtkWidget, bg=(35, 35, 35))
        self.axes_actor = vedo.Axes(
            xrange=(-5, 5), yrange=(-5, 5), zrange=(-5, 5),
            c="grey", xygrid=True, yzgrid=False, zxgrid=False
        )
        self.plt.add(self.axes_actor)

        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

        # Defer VTK initialization until app.exec() starts on both platforms
        delay = 100 if sys.platform == "darwin" else 0
        QTimer.singleShot(delay, self._initialize_vtk)

    def _setup_top_bar(self):
        self.menu_bar = QMenuBar()
        self.menu_bar.setFixedHeight(26)

        file_menu = self.menu_bar.addMenu("File")
        self.menu_bar.addMenu("Edit")
        self.menu_bar.addMenu("View")
        self.menu_bar.addMenu("Help")

        file_menu.addAction("Open...").triggered.connect(
            lambda: self.log(f"Selected: {self.core.File.PromptFile() if self.core else 'No Core'}")
        )
        file_menu.addSeparator()
        file_menu.addAction("Exit").triggered.connect(self.window.close)

        self.root_layout.addWidget(self.menu_bar, stretch=1)

    def _setup_plugin_toolbar(self):
        self.plugin_bar = QToolBar("Plugin Selector")
        self.plugin_bar.setFixedHeight(38)
        self.plugin_bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.plugin_bar.setMovable(False)
        self.plugin_bar.setFloatable(False)

        self.plugin_bar.setStyleSheet("""
            QToolBar {
                background: #1e1e1e;
                border-bottom: 1px solid #333;
                spacing: 6px;
                padding-left: 6px;
            }
            QToolButton {
                background: #2b2b2b;
                color: #888;
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                padding: 4px 14px;
                font-size: 11px;
                font-weight: 500;
            }
            QToolButton:hover {
                background: #353535;
                color: #ccc;
                border-color: #555;
            }
            QToolButton:checked {
                background: #16365c;
                color: #38bdf8;
                border: 1px solid #0284c7;
                font-weight: bold;
            }
        """)

        self.plugin_action_group = QActionGroup(self.window)
        self.plugin_action_group.setExclusive(True)

        self.plugin_tabs = {}     # name -> stack_idx
        self.plugin_actions = {}  # name -> QAction

        self.root_layout.addWidget(self.plugin_bar, stretch=1)

    def _setup_middle_row(self):
        self.middle_container = QWidget(self.central_widget)
        self.middle_layout = QHBoxLayout(self.middle_container)
        self.middle_layout.setContentsMargins(0, 0, 0, 0)
        self.middle_layout.setSpacing(4)

        # Pane 1: Object Explorer
        self.explorer_widget = QWidget(self.middle_container)
        explorer_layout = QVBoxLayout(self.explorer_widget)
        explorer_layout.setContentsMargins(0, 0, 0, 0)
        explorer_layout.setSpacing(2)

        lbl_explorer = QLabel(" Object Hierarchy", self.explorer_widget)
        lbl_explorer.setStyleSheet("font-weight: bold; background: #222; color: #EEE; padding: 2px;")
        explorer_layout.addWidget(lbl_explorer)

        self.tree_widget = QTreeWidget(self.explorer_widget)
        self.tree_widget.setHeaderLabels(["Project Objects"])
        self.tree_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree_widget.customContextMenuRequested.connect(self._on_tree_context_menu)
        explorer_layout.addWidget(self.tree_widget)

        # Pane 2: Vedo Viewport
        self.vtk_container = QWidget(self.middle_container)
        self.vtk_layout = QVBoxLayout(self.vtk_container)
        self.vtk_layout.setContentsMargins(0, 0, 0, 0)

        self.vtkWidget = SafeQVTKWidget(self.vtk_container)
        self.vtk_layout.addWidget(self.vtkWidget)

        # Pane 3: Plugin UI
        self.plugin_container = QWidget(self.middle_container)
        plugin_layout = QVBoxLayout(self.plugin_container)
        plugin_layout.setContentsMargins(0, 0, 0, 0)
        plugin_layout.setSpacing(2)

        self.plugin_label = QLabel(" Active Plugin", self.plugin_container)
        self.plugin_label.setStyleSheet("font-weight: bold; background: #222; color: #EEE; padding: 2px;")
        plugin_layout.addWidget(self.plugin_label)

        self.plugin_stack = QStackedWidget(self.plugin_container)
        default_empty = QLabel("No active plugin selected", self.plugin_stack)
        default_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.plugin_stack.addWidget(default_empty)
        plugin_layout.addWidget(self.plugin_stack)

        self.middle_layout.addWidget(self.explorer_widget, stretch=5)
        self.middle_layout.addWidget(self.vtk_container, stretch=23)
        self.middle_layout.addWidget(self.plugin_container, stretch=5)

        self.root_layout.addWidget(self.middle_container, stretch=14)

    def _setup_console_area(self):
        font = QFont("Courier", 10)

        self.output_console = QTextEdit()
        self.output_console.setReadOnly(True)
        self.output_console.setFont(font)
        self.output_console.setPlaceholderText("Console Output...")
        self.root_layout.addWidget(self.output_console, stretch=1)

        self.input_console = ConsoleLineEdit()
        self.input_console.setFont(font)
        self.input_console.setPlaceholderText("Enter command: <plugin> <command> key:val ...")
        self.input_console.returnPressed.connect(self._handle_input_command)

        self.completer_model = QStringListModel(["clear", "help"], self.input_console)
        self.completer = QCompleter(self.completer_model, self.input_console)
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.completer.activated.connect(self._on_completion_selected)

        self.input_console.setCompleter(self.completer)
        self.root_layout.addWidget(self.input_console, stretch=1)

    def _on_completion_selected(self, text: str):
        parts = text.split()
        if len(parts) >= 2 and not text.startswith("clear") and not text.startswith("help"):
            base_cmd = f"{parts[0]} {parts[1]} "
            QTimer.singleShot(0, lambda: self.input_console.setText(base_cmd))

    def _initialize_vtk(self):
        self.vtkWidget.Initialize()
        style = vtkInteractorStyleTrackballCamera()
        self.vtkWidget.GetRenderWindow().GetInteractor().SetInteractorStyle(style)
        self.vtkWidget._vtk_initialized = True
        self.plt.reset_camera()
        self.plt.render()

    # =========================================================================
    # PUBLIC API
    # =========================================================================
    def set_axes_visible(self, visible: bool):
        if hasattr(self, "axes_actor") and self.axes_actor:
            if visible:
                self.axes_actor.on()
            else:
                self.axes_actor.off()
            self.plt.render()

    def update_command_completer(self, command_display_list: list[str]):
        base_cmds = ["clear", "help"]
        all_options = sorted(list(set(base_cmds + command_display_list)))
        self.completer_model.setStringList(all_options)

    def register_sidebar_tab(self, name: str, widget: QWidget):
        """Registers a toggleable text action on the top bar and stores the pane widget."""
        stack_idx = self.plugin_stack.addWidget(widget)
        self.plugin_tabs[name] = stack_idx

        action = QAction(name, self.plugin_bar)
        action.setCheckable(True)
        action.setToolTip(f"Switch to {name}")
        action.triggered.connect(lambda checked, n=name: self.switch_plugin(n))

        self.plugin_action_group.addAction(action)
        self.plugin_bar.addAction(action)
        self.plugin_actions[name] = action

        if self.plugin_stack.count() == 2:
            self.switch_plugin(name)

    def switch_plugin(self, name: str):
        """Switches the right-hand panel view and marks the button checked."""
        if name in self.plugin_tabs:
            idx = self.plugin_tabs[name]
            self.plugin_stack.setCurrentIndex(idx)
            self.plugin_label.setText(f" Plugin: {name}")

            action = self.plugin_actions.get(name)
            if action and not action.isChecked():
                action.setChecked(True)

    def add_mesh(self, mesh, reset_camera: bool = False, name: str = "Object", obj_record=None):
        self.plt.add(mesh)

        if hasattr(self, "axes_actor") and self.axes_actor:
            b = mesh.bounds()
            self.plt.remove(self.axes_actor)
            self.axes_actor = vedo.Axes(
                xrange=(b[0], b[1]), yrange=(b[2], b[3]), zrange=(b[4], b[5]),
                c="grey", xygrid=True, yzgrid=False, zxgrid=False
            )
            self.plt.add(self.axes_actor)

        if reset_camera:
            self.plt.reset_camera()
        self.plt.render()

        item = QTreeWidgetItem(self.tree_widget, [name])
        item.setData(0, Qt.ItemDataRole.UserRole, obj_record if obj_record else {"mesh": mesh, "name": name, "visible": True})

    def remove_mesh(self, mesh):
        self.plt.remove(mesh)
        root = self.tree_widget.invisibleRootItem()
        for i in range(root.childCount()):
            item = root.child(i)
            rec = item.data(0, Qt.ItemDataRole.UserRole)
            if rec and rec.get("mesh") == mesh:
                root.removeChild(item)
                break
        self.plt.render()

    def clear(self):
        self.plt.clear()
        self.tree_widget.clear()
        if hasattr(self, "axes_actor") and self.axes_actor:
            self.plt.add(self.axes_actor)
        self.plt.render()

    def log(self, text: str):
        self.output_console.append(str(text))
        cursor = self.output_console.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.output_console.setTextCursor(cursor)

    def _handle_input_command(self):
        raw_text = self.input_console.text().strip()
        if not raw_text:
            return

        self.input_console.add_to_history(raw_text)
        self.log(f"> {raw_text}")
        self.input_console.clear()

        if raw_text == "clear":
            self.output_console.clear()
            return
        elif raw_text == "help":
            if self.core and hasattr(self.core, "command_registry"):
                help_lines = [f"  • {entry['display']}" for entry in self.core.command_registry.values()]
                self.log("Available commands:\n" + ("\n".join(help_lines) if help_lines else "  No commands registered."))
            return

        if self.core and hasattr(self.core, "execute_command"):
            handled = self.core.execute_command(raw_text)
            if handled:
                return

        self.log(f"Unknown command or format: '{raw_text}'. Format: <ident> <cmd> [key:val ...]")

    def _on_tree_context_menu(self, position):
        item = self.tree_widget.itemAt(position)
        if not item:
            return

        rec = item.data(0, Qt.ItemDataRole.UserRole)
        mesh = rec["mesh"] if isinstance(rec, dict) else rec

        menu = QMenu()
        hide_action = menu.addAction("Toggle Visibility")
        remove_action = menu.addAction("Delete Object")

        action = menu.exec(self.tree_widget.viewport().mapToGlobal(position))

        if action == hide_action and mesh:
            current_alpha = mesh.alpha()
            mesh.alpha(0.0 if current_alpha > 0.0 else 1.0)
            if isinstance(rec, dict):
                rec["visible"] = (mesh.alpha() > 0.0)
            self.plt.render()
        elif action == remove_action and mesh:
            if self.core and isinstance(rec, dict):
                self.core.remove_object(rec)
            else:
                self.remove_mesh(mesh)