"""Kassah: a small, live visual dataflow editor.

Run with: python -m kassah
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QAction, QBrush, QColor, QIntValidator, QPainter, QPen, QPainterPath
from PySide6.QtWidgets import (
    QApplication, QFrame, QFileDialog, QGraphicsEllipseItem, QGraphicsItem,
    QGraphicsPathItem, QGraphicsProxyWidget, QGraphicsRectItem, QGraphicsScene,
    QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu,
    QMessageBox, QPushButton, QToolBar, QVBoxLayout, QWidget,
)

PORT_RADIUS = 6
NODE_WIDTH = 220
CANVAS = "#18212b"
NODE = "#293542"
HEADER = "#34495b"
TEXT = "#edf3f8"
MUTED = "#aebdca"
ACCENT = "#e7b85c"
INPUT = "#55b9d5"


class EvaluationError(Exception):
    """A graph value is not available or cannot be evaluated."""


class Port(QGraphicsEllipseItem):
    def __init__(self, node: "NodeItem", name: str, is_output: bool, index: int):
        super().__init__(-PORT_RADIUS, -PORT_RADIUS, PORT_RADIUS * 2, PORT_RADIUS * 2, node)
        self.node = node
        self.name = name
        self.is_output = is_output
        self.wires: list[WireItem] = []
        self.setPos(node.port_x(is_output), node.port_y(index))
        self.setBrush(QBrush(QColor(ACCENT if is_output else INPUT)))
        self.setPen(QPen(QColor("#111820"), 1.3))
        self.setZValue(4)
        self.setToolTip(("Output: " if is_output else "Input: ") + name)

    def scene_center(self) -> QPointF:
        return self.mapToScene(QPointF(0, 0))


class NodeItem(QGraphicsRectItem):
    def __init__(
        self, node_id: str, kind: str, x: float = 0, y: float = 0,
        values: dict | None = None,
    ):
        specs = {
            "Integer": ([], ["value"], 94),
            "Add": (["a", "b"], ["result"], 116),
            "Subtract": (["a", "b"], ["result"], 116),
            "Output": (["value"], [], 116),
        }
        inputs, outputs, height = specs[kind]
        super().__init__(0, 0, NODE_WIDTH, height)
        self.node_id = node_id
        self.kind = kind
        self.title = kind
        self.inputs = inputs
        self.outputs = outputs
        self.values = dict(values or {})
        self.input_ports: list[Port] = []
        self.output_ports: list[Port] = []
        self.value_editor: QLineEdit | None = None
        self.display_editor: QLineEdit | None = None

        self.setPos(x, y)
        self.setBrush(QBrush(QColor(NODE)))
        self.setPen(QPen(QColor("#607487"), 1.4))
        self.setFlags(
            QGraphicsItem.ItemIsMovable
            | QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemSendsGeometryChanges
        )
        self.setZValue(1)

        for index, name in enumerate(inputs):
            self.input_ports.append(Port(self, name, False, index))
        for index, name in enumerate(outputs):
            self.output_ports.append(Port(self, name, True, index))

        if kind == "Integer":
            self.value_editor = QLineEdit(str(self.values.get("value", 1)))
            self.value_editor.setValidator(QIntValidator(-2147483648, 2147483647))
            self.value_editor.setPlaceholderText("Enter an integer")
            self.value_editor.setToolTip("This value is sent through the output port.")
            self._embed_editor(self.value_editor, 13, 49, 184, 29)
            self.value_editor.textChanged.connect(self._integer_changed)
        elif kind == "Output":
            self.display_editor = QLineEdit("Waiting for input")
            self.display_editor.setReadOnly(True)
            self.display_editor.setPlaceholderText("Connected value appears here")
            self._embed_editor(self.display_editor, 13, 76, 194, 27)

    def _embed_editor(self, editor: QLineEdit, x: int, y: int, width: int, height: int):
        editor.setFixedSize(width, height)
        editor.setStyleSheet(
            "QLineEdit { background:#111a23; color:#edf3f8; border:1px solid #526779;"
            " border-radius:4px; padding:3px 6px; selection-background-color:#426783; }"
            "QLineEdit:read-only { color:#bfe6c9; }"
        )
        proxy = QGraphicsProxyWidget(self)
        proxy.setWidget(editor)
        proxy.setPos(x, y)
        proxy.setZValue(5)

    def _integer_changed(self, text: str):
        self.values["value"] = text
        graph = self.scene()
        if graph is not None and hasattr(graph, "evaluate") and not graph.loading:
            graph.evaluate()

    def set_display(self, text: str):
        if self.display_editor is not None and self.display_editor.text() != text:
            self.display_editor.setText(text)

    def port_x(self, output: bool) -> float:
        return NODE_WIDTH if output else 0

    def port_y(self, index: int) -> float:
        if self.kind == "Output":
            return 56
        if self.kind == "Integer":
            return 63
        return 58 + index * 28

    def itemChange(self, change, value):
        result = super().itemChange(change, value)
        if change == QGraphicsItem.ItemPositionHasChanged:
            for port in self.input_ports + self.output_ports:
                for wire in tuple(port.wires):
                    wire.update_path()
        return result

    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#8da4b8" if self.isSelected() else "#607487"), 1.5))
        painter.setBrush(QBrush(QColor(NODE)))
        painter.drawRoundedRect(self.rect(), 8, 8)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(HEADER)))
        painter.drawRoundedRect(QRectF(0, 0, NODE_WIDTH, 35), 8, 8)
        painter.drawRect(QRectF(0, 25, NODE_WIDTH, 10))
        painter.setPen(QColor(TEXT))
        painter.drawText(QRectF(13, 3, NODE_WIDTH - 26, 29), Qt.AlignVCenter, self.title)

        painter.setPen(QColor(MUTED))
        if self.kind == "Output":
            painter.drawText(QPointF(14, 63), "value")
        elif self.kind == "Integer":
            painter.drawText(QPointF(13, 43), "integer value")
            painter.drawText(QRectF(145, 78, 55, 12), Qt.AlignRight, "→ value")
        else:
            for index, name in enumerate(self.inputs):
                painter.drawText(QPointF(14, 63 + index * 28), name)
            for index, name in enumerate(self.outputs):
                painter.drawText(
                    QRectF(120, 48 + index * 28, 80, 22),
                    Qt.AlignRight | Qt.AlignVCenter,
                    name,
                )

    def contextMenuEvent(self, event):
        menu = QMenu()
        delete_action = menu.addAction("Delete component")
        chosen = menu.exec(event.screenPos())
        if chosen == delete_action:
            graph = self.scene()
            if graph is not None and hasattr(graph, "remove_node"):
                graph.remove_node(self)
        event.accept()


class WireItem(QGraphicsPathItem):
    def __init__(self, source: Port, target: Port):
        super().__init__()
        self.source = source
        self.target = target
        self.setPen(QPen(QColor(ACCENT), 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        self.setZValue(-1)
        self.setAcceptedMouseButtons(Qt.RightButton)
        source.wires.append(self)
        target.wires.append(self)
        self.update_path()

    def update_path(self):
        start = self.source.scene_center()
        end = self.target.scene_center()
        direction = 1 if end.x() >= start.x() else -1
        reach = max(58.0, abs(end.x() - start.x()) * 0.48)
        path = QPainterPath(start)
        path.cubicTo(
            start.x() + direction * reach, start.y(),
            end.x() - direction * reach, end.y(),
            end.x(), end.y(),
        )
        self.setPath(path)

    def contextMenuEvent(self, event):
        menu = QMenu()
        disconnect = menu.addAction("Disconnect wire")
        if menu.exec(event.screenPos()) == disconnect:
            graph = self.scene()
            if graph is not None and hasattr(graph, "remove_wire"):
                graph.remove_wire(self)
        event.accept()


class GraphScene(QGraphicsScene):
    def __init__(self):
        super().__init__()
        self.setSceneRect(-2400, -1800, 4800, 3600)
        self.setBackgroundBrush(QColor(CANVAS))
        self.nodes: dict[str, NodeItem] = {}
        self.wires: list[WireItem] = []
        self.pending: Port | None = None
        self.preview: QGraphicsPathItem | None = None
        self.counter = 0
        self.loading = False

    def drawBackground(self, painter: QPainter, rect: QRectF):
        super().drawBackground(painter, rect)
        grid = 32
        left = int(rect.left()) - (int(rect.left()) % grid)
        top = int(rect.top()) - (int(rect.top()) % grid)
        lines = []
        x = left
        while x < rect.right():
            lines.append((QPointF(x, rect.top()), QPointF(x, rect.bottom())))
            x += grid
        y = top
        while y < rect.bottom():
            lines.append((QPointF(rect.left(), y), QPointF(rect.right(), y)))
            y += grid
        painter.setPen(QPen(QColor("#25313d"), 1))
        for a, b in lines:
            painter.drawLine(a, b)

    def add_node(self, kind: str, x: float = 80, y: float = 80, values: dict | None = None):
        while True:
            self.counter += 1
            node_id = f"n{self.counter}"
            if node_id not in self.nodes:
                break
        node = NodeItem(node_id, kind, x, y, values)
        self.nodes[node.node_id] = node
        self.addItem(node)
        if not self.loading:
            self.evaluate()
        return node

    def _would_create_cycle(self, source: NodeItem, target: NodeItem) -> bool:
        todo = [target]
        visited = set()
        while todo:
            node = todo.pop()
            if node is source:
                return True
            if node.node_id in visited:
                continue
            visited.add(node.node_id)
            for wire in self.wires:
                if wire.source.node is node:
                    todo.append(wire.target.node)
        return False

    def connect_ports(self, source: Port, target: Port) -> bool:
        if not source.is_output or target.is_output or source.node is target.node:
            return False
        if self._would_create_cycle(source.node, target.node):
            return False

        # An input has one driver. Reconnecting it replaces the previous wire.
        for wire in tuple(self.wires):
            if wire.target is target:
                self.remove_wire(wire, refresh=False)

        wire = WireItem(source, target)
        self.wires.append(wire)
        self.addItem(wire)
        self.evaluate()
        return True

    def remove_wire(self, wire: WireItem, refresh: bool = True):
        if wire not in self.wires:
            return
        self.wires.remove(wire)
        if wire in wire.source.wires:
            wire.source.wires.remove(wire)
        if wire in wire.target.wires:
            wire.target.wires.remove(wire)
        self.removeItem(wire)
        if refresh:
            self.evaluate()

    def remove_node(self, node: NodeItem):
        if node.node_id not in self.nodes:
            return
        if self.pending is not None and self.pending.node is node:
            self.cancel_connection()
        for port in node.input_ports + node.output_ports:
            for wire in tuple(port.wires):
                self.remove_wire(wire, refresh=False)
        self.nodes.pop(node.node_id, None)
        self.removeItem(node)
        self.evaluate()

    def cancel_connection(self):
        self.pending = None
        if self.preview is not None:
            self.removeItem(self.preview)
            self.preview = None

    def mousePressEvent(self, event):
        item = self.itemAt(event.scenePos(), self.views()[0].transform()) if self.views() else None
        if isinstance(item, Port) and event.button() == Qt.LeftButton:
            if item.is_output:
                self.cancel_connection()
                self.pending = item
                self.preview = QGraphicsPathItem()
                self.preview.setPen(QPen(QColor("#f4d48b"), 2, Qt.DashLine, Qt.RoundCap))
                self.preview.setZValue(0)
                self.addItem(self.preview)
                self._update_preview(item.scene_center())
            elif self.pending is not None:
                if not self.connect_ports(self.pending, item):
                    self.views()[0].window().statusBar().showMessage(
                        "That connection is not valid (cycles and self-connections are blocked).", 3500
                    )
                self.cancel_connection()
            event.accept()
            return
        if self.pending is not None:
            self.cancel_connection()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.pending is not None:
            self._update_preview(event.scenePos())
        super().mouseMoveEvent(event)

    def _update_preview(self, end: QPointF):
        if self.pending is None or self.preview is None:
            return
        start = self.pending.scene_center()
        direction = 1 if end.x() >= start.x() else -1
        reach = max(58.0, abs(end.x() - start.x()) * 0.48)
        path = QPainterPath(start)
        path.cubicTo(
            start.x() + direction * reach, start.y(),
            end.x() - direction * reach, end.y(),
            end.x(), end.y(),
        )
        self.preview.setPath(path)

    def _input_value(self, node: NodeItem, input_name: str, cache: dict) -> int:
        port = next(p for p in node.input_ports if p.name == input_name)
        wire = next((w for w in self.wires if w.target is port), None)
        if wire is None:
            raise EvaluationError(f"Input '{input_name}' is not connected.")
        values = self._evaluate_node(wire.source.node, cache)
        if wire.source.name not in values:
            raise EvaluationError("The connected output has no value.")
        return values[wire.source.name]

    def _evaluate_node(self, node: NodeItem, cache: dict) -> dict:
        if node.node_id in cache:
            return cache[node.node_id]
        if node.kind == "Integer":
            text = node.value_editor.text().strip() if node.value_editor else ""
            if not text or text == "-":
                raise EvaluationError("Enter a valid integer.")
            try:
                result = {"value": int(text)}
            except ValueError as exc:
                raise EvaluationError("Enter a valid integer.") from exc
        elif node.kind in ("Add", "Subtract"):
            a = self._input_value(node, "a", cache)
            b = self._input_value(node, "b", cache)
            result_value = a + b if node.kind == "Add" else a - b
            result = {"result": result_value}
        else:
            raise EvaluationError(f"No evaluator for {node.kind}.")
        cache[node.node_id] = result
        return result

    def evaluate(self):
        cache = {}
        for node in self.nodes.values():
            if node.kind != "Output":
                continue
            try:
                value = self._input_value(node, "value", cache)
                node.set_display(str(value))
            except EvaluationError as exc:
                message = "Waiting for input" if "not connected" in str(exc) else "Invalid input"
                node.set_display(message)

    def serialize(self) -> dict:
        return {
            "format": "kassah-project",
            "version": 2,
            "nodes": [{
                "id": node.node_id,
                "kind": node.kind,
                "x": node.pos().x(),
                "y": node.pos().y(),
                "values": {"value": node.value_editor.text()} if node.value_editor else node.values,
            } for node in self.nodes.values()],
            "connections": [{
                "from": [wire.source.node.node_id, wire.source.name],
                "to": [wire.target.node.node_id, wire.target.name],
            } for wire in self.wires],
        }

    def load_data(self, data: dict):
        self.loading = True
        self.cancel_connection()
        self.clear()
        self.nodes.clear()
        self.wires.clear()
        self.counter = 0
        aliases = {"Constant": "Integer", "Print": "Output"}
        try:
            for entry in data.get("nodes", []):
                kind = aliases.get(entry["kind"], entry["kind"])
                if kind not in ("Integer", "Add", "Subtract", "Output"):
                    continue
                node = self.add_node(
                    kind, entry.get("x", 80), entry.get("y", 80), entry.get("values", {})
                )
                old_id = node.node_id
                node.node_id = entry.get("id", old_id)
                self.nodes.pop(old_id, None)
                self.nodes[node.node_id] = node
                if node.value_editor is not None:
                    node.value_editor.setText(str(entry.get("values", {}).get("value", 1)))
            for connection in data.get("connections", []):
                source_id, source_name = connection["from"]
                target_id, target_name = connection["to"]
                source_node = self.nodes[source_id]
                target_node = self.nodes[target_id]
                source = next(p for p in source_node.output_ports if p.name == source_name)
                target = next(p for p in target_node.input_ports if p.name == target_name)
                self.connect_ports(source, target)
        finally:
            self.loading = False
        self.evaluate()


class GraphView(QGraphicsView):
    def __init__(self, scene: GraphScene):
        super().__init__(scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setViewportUpdateMode(QGraphicsView.BoundingRectViewportUpdate)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setBackgroundBrush(QColor(CANVAS))
        self.setFrameShape(QFrame.NoFrame)
        self.setMinimumWidth(480)

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Kassah")
        self.resize(1280, 820)
        self.scene = GraphScene()
        self.view = GraphView(self.scene)
        self._placement_count = 0

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._make_sidebar())
        layout.addWidget(self.view, 1)
        self.setCentralWidget(central)

        toolbar = QToolBar("Project")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        save_action = QAction("Save", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self.save_project)
        toolbar.addAction(save_action)
        open_action = QAction("Open", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.open_project)
        toolbar.addAction(open_action)

        self.statusBar().showMessage(
            "Add a component from the left. Connect an output port to an input port. "
            "Right-click a node to delete it."
        )

    def _make_sidebar(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("componentSidebar")
        panel.setFixedWidth(236)
        panel.setStyleSheet(
            "#componentSidebar { background:#202b36; border-right:1px solid #334453; }"
            "QLabel { color:#edf3f8; }"
            "QPushButton { text-align:left; padding:10px 12px; color:#e8f0f6;"
            " background:#2b3947; border:1px solid #42586a; border-radius:6px; }"
            "QPushButton:hover { background:#35495b; border-color:#77a4c4; }"
            "QPushButton:pressed { background:#24313d; }"
        )
        box = QVBoxLayout(panel)
        box.setContentsMargins(14, 18, 14, 14)
        box.setSpacing(9)
        heading = QLabel("COMPONENTS")
        heading.setStyleSheet("font-size:13px; font-weight:700; letter-spacing:1px;")
        box.addWidget(heading)
        hint = QLabel("Click a component to add it to the workspace.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#aebdca; font-size:11px;")
        box.addWidget(hint)
        box.addSpacing(8)

        for kind, detail in (
            ("Integer", "A number you can edit"),
            ("Add", "Adds two input values"),
            ("Subtract", "Subtracts b from a"),
            ("Output", "Displays the connected result"),
        ):
            button = QPushButton(f"+   {kind}")
            button.setToolTip(detail)
            button.clicked.connect(lambda checked=False, k=kind: self.add_component(k))
            box.addWidget(button)
        box.addStretch(1)
        note = QLabel("WIRING\nDrag from a gold output dot to a blue input dot.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#9fb2c2; font-size:11px;")
        box.addWidget(note)
        return panel

    def add_component(self, kind: str):
        center = self.view.mapToScene(self.view.viewport().rect().center())
        offset = (self._placement_count % 7) * 24
        self._placement_count += 1
        self.scene.add_node(kind, center.x() - NODE_WIDTH / 2 + offset, center.y() - 45 + offset)

    def save_project(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Kassah project", "", "Kassah project (*.kassah);;JSON (*.json)"
        )
        if path:
            try:
                Path(path).write_text(
                    json.dumps(self.scene.serialize(), indent=2), encoding="utf-8"
                )
            except OSError as exc:
                QMessageBox.critical(self, "Could not save project", str(exc))

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Kassah project", "", "Kassah project (*.kassah *.json)"
        )
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            self.scene.load_data(data)
        except Exception as exc:
            QMessageBox.critical(self, "Could not open project", str(exc))


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
