"""Kassah: a live, typed visual dataflow editor.

Run with: python -m kassah
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import QMimeData, QPointF, QRectF, QSettings, QStandardPaths, Qt, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QDrag, QIntValidator, QPainter, QPen, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QFileDialog, QGraphicsEllipseItem, QGraphicsItem,
    QGraphicsPathItem, QGraphicsProxyWidget, QGraphicsRectItem, QGraphicsScene,
    QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu,
    QMessageBox, QSlider, QVBoxLayout, QWidget,
)

PORT_RADIUS = 6
NODE_WIDTH = 220

THEMES = {
    "dark": {
        "window": "#1b2530",
        "toolbar": "#202b36",
        "sidebar": "#202b36",
        "canvas": "#18212b",
        "grid": "#25313d",
        "node": "#293542",
        "header": "#34495b",
        "border": "#607487",
        "selected": "#a9c5da",
        "text": "#edf3f8",
        "muted": "#aebdca",
        "field": "#111a23",
        "field_border": "#526779",
        "field_text": "#edf3f8",
        "field_output": "#bfe6c9",
        "wire": "#e7b85c",
        "preview": "#f4d48b",
        "input_port": "#55b9d5",
        "button": "#2b3947",
        "button_hover": "#35495b",
        "button_border": "#42586a",
    },
    "light": {
        "window": "#e9eef3",
        "toolbar": "#f5f7fa",
        "sidebar": "#e6edf3",
        "canvas": "#f6f8fa",
        "grid": "#e0e7ed",
        "node": "#ffffff",
        "header": "#dce6ee",
        "border": "#94a5b4",
        "selected": "#3f789e",
        "text": "#1e2c38",
        "muted": "#526372",
        "field": "#f4f7fa",
        "field_border": "#a7b6c3",
        "field_text": "#1e2c38",
        "field_output": "#276b45",
        "wire": "#a76b0b",
        "preview": "#be871d",
        "input_port": "#16809b",
        "button": "#ffffff",
        "button_hover": "#eaf1f6",
        "button_border": "#b5c3ce",
    },
}


class EvaluationError(Exception):
    """A graph value is not available or cannot be evaluated."""


def draw_component_symbol(painter: QPainter, kind: str, rect: QRectF, palette: dict):
    """Draw a compact vector symbol shared by the sidebar tiles and graph nodes."""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing)
    center = rect.center()
    symbol_color = QColor(palette["selected"])
    painter.setPen(QPen(symbol_color, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.setBrush(QBrush(Qt.NoBrush))

    if kind == "Integer":
        frame = QRectF(center.x() - 14, center.y() - 11, 28, 22)
        painter.setPen(QPen(symbol_color, 1.7))
        painter.drawRoundedRect(frame, 4, 4)
        painter.setPen(QColor(palette["text"]))
        painter.drawText(frame, Qt.AlignCenter, "123")
    else:
        radius = 12
        painter.drawEllipse(center, radius, radius)
        painter.drawLine(
            QPointF(center.x() - 6, center.y()),
            QPointF(center.x() + 6, center.y()),
        )
        if kind == "Add":
            painter.drawLine(
                QPointF(center.x(), center.y() - 6),
                QPointF(center.x(), center.y() + 6),
            )
    painter.restore()


class ComponentTile(QFrame):
    """A sidebar component card that starts a Qt drag operation."""

    MIME_TYPE = "application/x-kassah-component"

    def __init__(self, kind: str, description: str, palette_provider):
        super().__init__()
        self.kind = kind
        self.description = description
        self.palette_provider = palette_provider
        self.press_position = None
        self.setFixedHeight(72)
        self.setCursor(Qt.OpenHandCursor)
        self.setMouseTracking(True)
        self.setToolTip(description)

    def paintEvent(self, event):
        palette = self.palette_provider()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        hovered = self.underMouse()
        fill = palette["button_hover"] if hovered else palette["button"]
        border = palette["selected"] if hovered else palette["button_border"]
        painter.setPen(QPen(QColor(border), 1.2))
        painter.setBrush(QBrush(QColor(fill)))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.7, 0.7, -0.7, -0.7), 8, 8)

        draw_component_symbol(painter, self.kind, QRectF(10, 17, 38, 38), palette)
        painter.setPen(QColor(palette["text"]))
        painter.drawText(QRectF(58, 13, self.width() - 68, 24), Qt.AlignVCenter, self.kind)
        painter.setPen(QColor(palette["muted"]))
        painter.drawText(
            QRectF(58, 35, self.width() - 68, 29),
            Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap,
            self.description,
        )
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.press_position = event.position().toPoint()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (
            self.press_position is not None
            and event.buttons() & Qt.LeftButton
            and (event.position().toPoint() - self.press_position).manhattanLength()
            >= QApplication.startDragDistance()
        ):
            drag = QDrag(self)
            mime = QMimeData()
            mime.setData(self.MIME_TYPE, self.kind.encode("utf-8"))
            drag.setMimeData(mime)

            preview = QPixmap(self.size())
            preview.fill(Qt.transparent)
            self.render(preview)
            drag.setPixmap(preview)
            drag.setHotSpot(self.press_position)
            drag.exec(Qt.CopyAction)

            self.press_position = None
            self.setCursor(Qt.OpenHandCursor)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.press_position = None
        self.setCursor(Qt.OpenHandCursor)
        super().mouseReleaseEvent(event)


class Port(QGraphicsEllipseItem):
    def __init__(self, node: "NodeItem", name: str, is_output: bool, index: int):
        super().__init__(-PORT_RADIUS, -PORT_RADIUS, PORT_RADIUS * 2, PORT_RADIUS * 2, node)
        self.node = node
        self.name = name
        self.is_output = is_output
        self.wires: list[WireItem] = []
        self.setPos(node.port_x(is_output), node.port_y(index))
        self.setPen(QPen(QColor("#111820"), 1.3))
        self.setZValue(4)
        self.apply_theme()
        self.setToolTip(("Output: " if is_output else "Input: ") + name)

    def apply_theme(self):
        palette = self.node.palette()
        self.setBrush(QBrush(QColor(palette["wire"] if self.is_output else palette["input_port"])))

    def scene_center(self) -> QPointF:
        return self.mapToScene(QPointF(0, 0))


class NodeItem(QGraphicsRectItem):
    def __init__(
        self, node_id: str, kind: str, x: float = 0, y: float = 0,
        values: dict | None = None,
    ):
        specs = {
            "Integer": (["value"], ["value"], 96),
            "Add": (["a", "b"], ["result"], 116),
            "Subtract": (["a", "b"], ["result"], 116),
        }
        inputs, outputs, height = specs[kind]
        super().__init__(0, 0, NODE_WIDTH, height)
        self.node_id = node_id
        self.kind = kind
        self.title = kind
        self.inputs = inputs
        self.outputs = outputs
        self.values = dict(values or {})
        self.values.setdefault("value", 1) if kind == "Integer" else None
        self.input_ports: list[Port] = []
        self.output_ports: list[Port] = []
        self.value_editor: QLineEdit | None = None

        self.setPos(x, y)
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
            self.value_editor.setToolTip(
                "Without an incoming wire, this is the value sent out. "
                "With an incoming wire, the incoming value is displayed and passed through."
            )
            self._embed_editor(self.value_editor, 14, 55, NODE_WIDTH - 28, 28)
            self.value_editor.textChanged.connect(self._integer_changed)

    def palette(self) -> dict:
        graph = self.scene()
        return graph.palette if graph is not None else THEMES["dark"]

    def _embed_editor(self, editor: QLineEdit, x: int, y: int, width: int, height: int):
        editor.setFixedSize(width, height)
        proxy = QGraphicsProxyWidget(self)
        proxy.setWidget(editor)
        proxy.setPos(x, y)
        proxy.setZValue(5)

    def _integer_changed(self, text: str):
        if self.value_editor is not None and self.value_editor.isReadOnly():
            return
        self.values["value"] = text
        graph = self.scene()
        if graph is not None and hasattr(graph, "evaluate") and not graph.loading:
            graph.evaluate()

    def set_integer_display(self, text: str, driven: bool):
        if self.value_editor is None:
            return
        self.value_editor.setReadOnly(driven)
        if self.value_editor.text() != text:
            self.value_editor.setText(text)

    def apply_theme(self):
        palette = self.palette()
        self.setBrush(QBrush(QColor(palette["node"])))
        self.setPen(QPen(QColor(palette["border"]), 1.4))
        if self.value_editor is not None:
            self.value_editor.setStyleSheet(
                "QLineEdit { background:" + palette["field"]
                + "; color:" + palette["field_text"]
                + "; border:1px solid " + palette["field_border"]
                + "; border-radius:4px; padding:3px 6px; selection-background-color:#7398b4; }"
                + "QLineEdit:read-only { color:" + palette["field_output"] + "; }"
            )
        for port in self.input_ports + self.output_ports:
            port.apply_theme()
        self.update()

    def port_x(self, output: bool) -> float:
        return NODE_WIDTH if output else 0

    def port_y(self, index: int) -> float:
        if self.kind == "Integer":
            return 69
        return 58 + index * 28

    def itemChange(self, change, value):
        result = super().itemChange(change, value)
        if change == QGraphicsItem.ItemPositionHasChanged:
            for port in self.input_ports + self.output_ports:
                for wire in tuple(port.wires):
                    wire.update_path()
        return result

    def paint(self, painter: QPainter, option, widget=None):
        palette = self.palette()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(palette["selected"] if self.isSelected() else palette["border"]), 1.5))
        painter.setBrush(QBrush(QColor(palette["node"])))
        painter.drawRoundedRect(self.rect(), 8, 8)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(palette["header"])))
        painter.drawRoundedRect(QRectF(0, 0, NODE_WIDTH, 35), 8, 8)
        painter.drawRect(QRectF(0, 25, NODE_WIDTH, 10))
        draw_component_symbol(painter, self.kind, QRectF(9, 3, 30, 29), palette)
        painter.setPen(QColor(palette["text"]))
        painter.drawText(QRectF(47, 3, NODE_WIDTH - 60, 29), Qt.AlignVCenter, self.title)

        painter.setPen(QColor(palette["muted"]))
        if self.kind == "Integer":
            painter.drawText(QPointF(14, 49), "value")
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
        if menu.exec(event.screenPos()) == delete_action:
            graph = self.scene()
            if graph is not None and hasattr(graph, "remove_node"):
                graph.remove_node(self)
        event.accept()


class WireItem(QGraphicsPathItem):
    def __init__(self, source: Port, target: Port):
        super().__init__()
        self.source = source
        self.target = target
        self.setZValue(-1)
        self.setAcceptedMouseButtons(Qt.RightButton)
        source.wires.append(self)
        target.wires.append(self)
        self.apply_theme()
        self.update_path()

    def apply_theme(self):
        graph = self.scene()
        palette = graph.palette if graph is not None else THEMES["dark"]
        self.setPen(QPen(QColor(palette["wire"]), 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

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
        self.nodes: dict[str, NodeItem] = {}
        self.wires: list[WireItem] = []
        self.pending: Port | None = None
        self.preview: QGraphicsPathItem | None = None
        self.counter = 0
        self.loading = False
        self.theme_name = "dark"
        self.palette = THEMES[self.theme_name]
        self.setBackgroundBrush(QColor(self.palette["canvas"]))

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
        painter.setPen(QPen(QColor(self.palette["grid"]), 1))
        for a, b in lines:
            painter.drawLine(a, b)

    def set_theme(self, name: str):
        self.theme_name = name if name in THEMES else "dark"
        self.palette = THEMES[self.theme_name]
        self.setBackgroundBrush(QColor(self.palette["canvas"]))
        for node in self.nodes.values():
            node.apply_theme()
        for wire in self.wires:
            wire.apply_theme()
        if self.preview is not None:
            self.preview.setPen(QPen(QColor(self.palette["preview"]), 2, Qt.DashLine, Qt.RoundCap))
        self.update()

    def add_node(self, kind: str, x: float = 80, y: float = 80, values: dict | None = None):
        while True:
            self.counter += 1
            node_id = f"n{self.counter}"
            if node_id not in self.nodes:
                break
        node = NodeItem(node_id, kind, x, y, values)
        self.nodes[node.node_id] = node
        self.addItem(node)
        node.apply_theme()
        if not self.loading:
            self.evaluate()
        return node

    def _wire_for_input(self, node: NodeItem, input_name: str) -> WireItem | None:
        port = next(p for p in node.input_ports if p.name == input_name)
        return next((wire for wire in self.wires if wire.target is port), None)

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

        # Each input has one driver. A new connection replaces its old driver.
        for wire in tuple(self.wires):
            if wire.target is target:
                self.remove_wire(wire, refresh=False)

        wire = WireItem(source, target)
        self.wires.append(wire)
        self.addItem(wire)
        wire.apply_theme()
        if not self.loading:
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
        if refresh and not self.loading:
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
                self.preview.setPen(QPen(QColor(self.palette["preview"]), 2, Qt.DashLine, Qt.RoundCap))
                self.preview.setZValue(0)
                self.addItem(self.preview)
                self._update_preview(item.scene_center())
            elif self.pending is not None:
                if not self.connect_ports(self.pending, item):
                    if self.views():
                        window = self.views()[0].window()
                        if hasattr(window, "statusBar"):
                            window.statusBar().showMessage(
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
        wire = self._wire_for_input(node, input_name)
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
            incoming = self._wire_for_input(node, "value")
            if incoming is None:
                text = str(node.values.get("value", 1)).strip()
                node.set_integer_display(text, False)
                if not text or text == "-":
                    raise EvaluationError("Enter a valid integer.")
                try:
                    value = int(text)
                except ValueError as exc:
                    raise EvaluationError("Enter a valid integer.") from exc
            else:
                value = self._input_value(node, "value", cache)
                node.set_integer_display(str(value), True)
            result = {"value": value}
        elif node.kind in ("Add", "Subtract"):
            a = self._input_value(node, "a", cache)
            b = self._input_value(node, "b", cache)
            value = a + b if node.kind == "Add" else a - b
            result = {"result": value}
        else:
            raise EvaluationError(f"No evaluator for {node.kind}.")

        cache[node.node_id] = result
        return result

    def evaluate(self):
        cache = {}
        for node in self.nodes.values():
            if node.kind != "Integer":
                continue
            incoming = self._wire_for_input(node, "value")
            try:
                self._evaluate_node(node, cache)
            except EvaluationError:
                if incoming is not None:
                    node.set_integer_display("Invalid", True)

    def serialize(self) -> dict:
        return {
            "format": "kassah-project",
            "version": 3,
            "nodes": [{
                "id": node.node_id,
                "kind": node.kind,
                "x": node.pos().x(),
                "y": node.pos().y(),
                "values": {"value": node.values.get("value", 1)} if node.kind == "Integer" else node.values,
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

        # Older projects used Constant as a source and Print/Output as sinks.
        # Integer now serves both roles, so those old nodes migrate to Integer.
        aliases = {"Constant": "Integer", "Print": "Integer", "Output": "Integer"}
        try:
            for entry in data.get("nodes", []):
                kind = aliases.get(entry["kind"], entry["kind"])
                if kind not in ("Integer", "Add", "Subtract"):
                    continue
                node = self.add_node(
                    kind, entry.get("x", 80), entry.get("y", 80), entry.get("values", {})
                )
                old_id = node.node_id
                node.node_id = entry.get("id", old_id)
                self.nodes.pop(old_id, None)
                self.nodes[node.node_id] = node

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
    zoomChanged = Signal(int)

    def __init__(self, scene: GraphScene):
        super().__init__(scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setViewportUpdateMode(QGraphicsView.BoundingRectViewportUpdate)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setBackgroundBrush(QColor(scene.palette["canvas"]))
        self.setFrameShape(QFrame.NoFrame)
        self.setMinimumWidth(480)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(ComponentTile.MIME_TYPE):
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat(ComponentTile.MIME_TYPE):
            event.acceptProposedAction()
            return
        super().dragMoveEvent(event)

    def dropEvent(self, event):
        mime = event.mimeData()
        if not mime.hasFormat(ComponentTile.MIME_TYPE):
            super().dropEvent(event)
            return
        try:
            kind = bytes(mime.data(ComponentTile.MIME_TYPE)).decode("utf-8")
        except (UnicodeDecodeError, TypeError):
            event.ignore()
            return
        if kind not in ("Integer", "Add", "Subtract"):
            event.ignore()
            return

        drop_position = event.position().toPoint()
        scene_position = self.mapToScene(drop_position)
        graph = self.scene()
        graph.add_node(
            kind,
            scene_position.x() - NODE_WIDTH / 2,
            scene_position.y() - 48,
        )
        event.setDropAction(Qt.CopyAction)
        event.accept()

    def set_zoom_percent(self, percent: int):
        percent = max(30, min(250, int(percent)))
        current = self.transform().m11() * 100.0
        if current <= 0:
            return
        anchor = self.transformationAnchor()
        self.setTransformationAnchor(QGraphicsView.AnchorViewCenter)
        factor = percent / current
        self.scale(factor, factor)
        self.setTransformationAnchor(anchor)
        self.zoomChanged.emit(percent)

    def wheelEvent(self, event):
        current = self.transform().m11() * 100.0
        factor = 1.12 if event.angleDelta().y() > 0 else 1 / 1.12
        target = max(30, min(250, round(current * factor)))
        if abs(target - current) >= 0.5:
            self.scale(target / current, target / current)
            self.zoomChanged.emit(target)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Kassah")
        self.resize(1280, 820)
        self.scene = GraphScene()
        self.view = GraphView(self.scene)
        self._placement_count = 0

        config_dir = Path(
            QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation)
            or (Path.home() / ".config" / "Kassah")
        )
        config_dir.mkdir(parents=True, exist_ok=True)
        self.settings_file = config_dir / "settings.ini"
        self.settings = QSettings(str(self.settings_file), QSettings.IniFormat)
        self.settings.setFallbacksEnabled(False)
        saved_theme = str(self.settings.value("appearance/theme", "dark"))
        if saved_theme not in THEMES:
            saved_theme = "dark"

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._make_sidebar())
        layout.addWidget(self.view, 1)
        self.setCentralWidget(central)

        self._create_menus(saved_theme)

        self._make_zoom_control()
        self.view.zoomChanged.connect(self._sync_zoom_control)
        self.apply_theme(saved_theme)
        self.statusBar().showMessage(
            "Drag components from the sidebar onto the canvas. Connect output ports to input ports. "
            "Integer nodes can be sources, pass-through values, and displays. "
            "Right-click a node to delete it."
        )


    def _create_menus(self, saved_theme: str):
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("&File")
        open_action = QAction("&Open Project...", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.open_project)
        file_menu.addAction(open_action)

        save_action = QAction("&Save Project...", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self.save_project)
        file_menu.addAction(save_action)

        file_menu.addSeparator()
        exit_action = QAction("E&xit", self)
        exit_action.setShortcut("Alt+F4")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        edit_menu = menu_bar.addMenu("&Edit")
        select_all_action = QAction("Select &All Components", self)
        select_all_action.setShortcut("Ctrl+A")
        select_all_action.triggered.connect(self.select_all_components)
        edit_menu.addAction(select_all_action)

        delete_action = QAction("&Delete Selected Components", self)
        delete_action.setShortcut("Delete")
        delete_action.triggered.connect(self.delete_selected_components)
        edit_menu.addAction(delete_action)

        view_menu = menu_bar.addMenu("&View")
        self.theme_action = QAction("&Dark Mode", self)
        self.theme_action.setCheckable(True)
        self.theme_action.setChecked(saved_theme == "dark")
        self.theme_action.setToolTip("Remember this appearance for the next launch")
        self.theme_action.toggled.connect(
            lambda dark: self.apply_theme("dark" if dark else "light")
        )
        view_menu.addAction(self.theme_action)

        view_menu.addSeparator()
        zoom_menu = view_menu.addMenu("&Zoom")
        zoom_in_action = QAction("Zoom &In", self)
        zoom_in_action.setShortcut("Ctrl++")
        zoom_in_action.triggered.connect(
            lambda: self.zoom_slider.setValue(self.zoom_slider.value() + 10)
        )
        zoom_menu.addAction(zoom_in_action)

        zoom_out_action = QAction("Zoom &Out", self)
        zoom_out_action.setShortcut("Ctrl+-")
        zoom_out_action.triggered.connect(
            lambda: self.zoom_slider.setValue(self.zoom_slider.value() - 10)
        )
        zoom_menu.addAction(zoom_out_action)

        reset_zoom_action = QAction("&Reset Zoom", self)
        reset_zoom_action.setShortcut("Ctrl+0")
        reset_zoom_action.triggered.connect(lambda: self.zoom_slider.setValue(100))
        zoom_menu.addAction(reset_zoom_action)

    def select_all_components(self):
        for node in self.scene.nodes.values():
            node.setSelected(True)

    def delete_selected_components(self):
        selected_nodes = [
            item for item in self.scene.selectedItems()
            if isinstance(item, NodeItem)
        ]
        for node in selected_nodes:
            self.scene.remove_node(node)

    def _make_sidebar(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("componentSidebar")
        panel.setFixedWidth(236)
        box = QVBoxLayout(panel)
        box.setContentsMargins(14, 18, 14, 14)
        box.setSpacing(9)

        heading = QLabel("COMPONENTS")
        heading.setStyleSheet("font-size:13px; font-weight:700; letter-spacing:1px;")
        box.addWidget(heading)

        hint = QLabel("Drag a component onto the canvas to place it.")
        hint.setWordWrap(True)
        hint.setObjectName("sidebarHint")
        box.addWidget(hint)
        box.addSpacing(8)

        self.component_tiles = []
        for kind, detail in (
            ("Integer", "Value input, display, and pass-through"),
            ("Add", "Add two connected values"),
            ("Subtract", "Subtract b from a"),
        ):
            tile = ComponentTile(kind, detail, lambda: self.scene.palette)
            self.component_tiles.append(tile)
            box.addWidget(tile)

        box.addStretch(1)
        note = QLabel(
            "DRAG & DROP\nDrag a component tile onto the canvas.\n\n"
            "WIRING\nConnect gold output ports to blue input ports.\n\n"
            "INTEGER\nWithout an input, edit its value. With an input, it displays "
            "and passes through the incoming value."
        )
        note.setWordWrap(True)
        note.setObjectName("sidebarNote")
        box.addWidget(note)
        return panel

    def _make_zoom_control(self):
        panel = QFrame()
        panel.setObjectName("zoomPanel")
        row = QHBoxLayout(panel)
        row.setContentsMargins(8, 0, 6, 0)
        row.setSpacing(6)

        label = QLabel("Zoom")
        row.addWidget(label)

        self.zoom_slider = QSlider(Qt.Horizontal)
        self.zoom_slider.setRange(30, 250)
        self.zoom_slider.setValue(100)
        self.zoom_slider.setFixedWidth(112)
        self.zoom_slider.setToolTip("Canvas zoom: 30% to 250%")
        self.zoom_slider.valueChanged.connect(self.view.set_zoom_percent)
        row.addWidget(self.zoom_slider)

        self.zoom_label = QLabel("100%")
        self.zoom_label.setMinimumWidth(42)
        self.zoom_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(self.zoom_label)

        self.statusBar().addPermanentWidget(panel)

    def _sync_zoom_control(self, percent: int):
        self.zoom_slider.blockSignals(True)
        self.zoom_slider.setValue(percent)
        self.zoom_slider.blockSignals(False)
        self.zoom_label.setText(f"{percent}%")

    def apply_theme(self, name: str):
        if name not in THEMES:
            name = "dark"
        self.scene.set_theme(name)
        palette = self.scene.palette
        self.view.setBackgroundBrush(QColor(palette["canvas"]))

        self.theme_action.blockSignals(True)
        self.theme_action.setChecked(name == "dark")
        self.theme_action.setText("&Dark Mode")
        self.theme_action.blockSignals(False)

        self.settings.setValue("appearance/theme", name)
        self.settings.sync()

        self.setStyleSheet(
            "QMainWindow { background:" + palette["window"] + "; color:" + palette["text"] + "; }"
            "QMenuBar { background:" + palette["toolbar"] + "; color:" + palette["text"]
            + "; border-bottom:1px solid " + palette["border"] + "; padding:3px; }"
            "QMenuBar::item { background:transparent; padding:5px 10px; border-radius:4px; }"
            "QMenuBar::item:selected { background:" + palette["button_hover"] + "; }"
            "QMenu { background:" + palette["toolbar"] + "; color:" + palette["text"]
            + "; border:1px solid " + palette["border"] + "; padding:4px; }"
            "QMenu::item { padding:6px 26px 6px 22px; border-radius:3px; }"
            "QMenu::item:selected { background:" + palette["button_hover"] + "; }"
            "QMenu::separator { height:1px; background:" + palette["border"]
            + "; margin:4px 8px; }"
            "QStatusBar { background:" + palette["toolbar"] + "; color:" + palette["muted"]
            + "; border-top:1px solid " + palette["border"] + "; }"
            "#componentSidebar { background:" + palette["sidebar"] + "; border-right:1px solid "
            + palette["border"] + "; }"
            "#componentSidebar QLabel { color:" + palette["text"] + "; }"
            "#componentSidebar QLabel#sidebarHint, #componentSidebar QLabel#sidebarNote { color:"
            + palette["muted"] + "; font-size:11px; }"
            "#zoomPanel { background:transparent; }"
            "#zoomPanel QLabel { color:" + palette["muted"] + "; font-size:11px; }"
            "QSlider::groove:horizontal { height:4px; background:" + palette["border"]
            + "; border-radius:2px; }"
            "QSlider::handle:horizontal { background:" + palette["selected"]
            + "; width:12px; margin:-5px 0; border-radius:6px; }"
        )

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
    app.setOrganizationName("Kassah")
    app.setApplicationName("Kassah")
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
