"""Kassah: early visual dataflow editor prototype.

Run with: python -m kassah
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QAction, QBrush, QColor, QPainter, QPen, QPainterPath
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QGraphicsEllipseItem, QGraphicsItem,
    QGraphicsPathItem, QGraphicsRectItem, QGraphicsScene, QGraphicsView,
    QMainWindow, QMessageBox, QToolBar,
)

PORT_R = 6


class Port(QGraphicsEllipseItem):
    def __init__(self, node: "NodeItem", name: str, is_output: bool, index: int):
        super().__init__(-PORT_R, -PORT_R, PORT_R * 2, PORT_R * 2, node)
        self.node, self.name, self.is_output = node, name, is_output
        self.setPos(node.port_x(is_output), 48 + index * 25)
        self.setBrush(QBrush(QColor("#e7b85c" if is_output else "#55b9d5")))
        self.setPen(QPen(QColor("#202630"), 1.2))
        self.setZValue(3)
        self.setToolTip(("Output: " if is_output else "Input: ") + name)

    def scene_center(self) -> QPointF:
        return self.mapToScene(QPointF(0, 0))


class NodeItem(QGraphicsRectItem):
    WIDTH = 190

    def __init__(self, node_id: str, kind: str, title: str, inputs: list[str],
                 outputs: list[str], x: float = 0, y: float = 0):
        super().__init__(0, 0, self.WIDTH, max(82, 58 + 25 * max(len(inputs), len(outputs))))
        self.node_id, self.kind, self.title = node_id, kind, title
        self.inputs, self.outputs = inputs, outputs
        self.values: dict = {}
        self.input_ports: list[Port] = []
        self.output_ports: list[Port] = []
        self.setPos(x, y)
        self.setBrush(QBrush(QColor("#293542")))
        self.setPen(QPen(QColor("#607487"), 1.5))
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable |
                      QGraphicsItem.ItemSendsGeometryChanges)
        self.setZValue(1)
        for i, name in enumerate(inputs):
            self.input_ports.append(Port(self, name, False, i))
        for i, name in enumerate(outputs):
            self.output_ports.append(Port(self, name, True, i))

    def port_x(self, output: bool) -> float:
        return self.WIDTH if output else 0

    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#34495b"))
        painter.drawRoundedRect(QRectF(0, 0, self.WIDTH, 34), 7, 7)
        painter.setPen(QColor("#f1f5f9"))
        painter.drawText(QRectF(12, 3, self.WIDTH - 24, 28), Qt.AlignVCenter, self.title)
        painter.setPen(QColor("#aebdca"))
        for i, name in enumerate(self.inputs):
            painter.drawText(QPointF(13, 52 + i * 25), name)
        for i, name in enumerate(self.outputs):
            painter.drawText(QRectF(95, 39 + i * 25, 82, 22), Qt.AlignRight | Qt.AlignVCenter, name)


class WireItem(QGraphicsPathItem):
    def __init__(self, source: Port, target: Port):
        super().__init__()
        self.source, self.target = source, target
        self.setPen(QPen(QColor("#e7b85c"), 2.2, Qt.SolidLine, Qt.RoundCap))
        self.setZValue(0)
        self.update_path()

    def update_path(self):
        a, b = self.source.scene_center(), self.target.scene_center()
        path = QPainterPath(a)
        dx = max(45, abs(b.x() - a.x()) * 0.5)
        path.cubicTo(a.x() + dx, a.y(), b.x() - dx, b.y(), b.x(), b.y())
        self.setPath(path)


class GraphScene(QGraphicsScene):
    def __init__(self):
        super().__init__()
        self.setSceneRect(-2000, -1500, 4000, 3000)
        self.nodes: dict[str, NodeItem] = {}
        self.wires: list[WireItem] = []
        self.pending: Port | None = None
        self.counter = 0
        self.setBackgroundBrush(QColor("#18212b"))

    def add_node(self, kind: str, x: float = 80, y: float = 80):
        specs = {
            "Constant": ([], ["value"]),
            "Add": (["a", "b"], ["sum"]),
            "Multiply": (["a", "b"], ["product"]),
            "Print": (["value"], []),
            "File Read": (["path"], ["text"]),
        }
        ins, outs = specs[kind]
        self.counter += 1
        node = NodeItem(f"n{self.counter}", kind, kind, ins, outs, x, y)
        if kind == "Constant":
            node.values["value"] = 1
        self.nodes[node.node_id] = node
        self.addItem(node)
        return node

    def mousePressEvent(self, event):
        item = self.itemAt(event.scenePos(), self.views()[0].transform()) if self.views() else None
        if isinstance(item, Port):
            if item.is_output:
                self.pending = item
            elif self.pending and self.pending.node is not item.node:
                wire = WireItem(self.pending, item)
                self.wires.append(wire)
                self.addItem(wire)
                self.pending = None
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        for wire in self.wires:
            wire.update_path()

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        for wire in self.wires:
            wire.update_path()

    def serialize(self) -> dict:
        return {
            "format": "kassah-project",
            "version": 1,
            "nodes": [{
                "id": n.node_id, "kind": n.kind, "x": n.pos().x(),
                "y": n.pos().y(), "values": n.values
            } for n in self.nodes.values()],
            "connections": [{
                "from": [w.source.node.node_id, w.source.name],
                "to": [w.target.node.node_id, w.target.name]
            } for w in self.wires],
        }

    def load_data(self, data: dict):
        self.clear()
        self.nodes.clear()
        self.wires.clear()
        self.counter = 0
        for entry in data.get("nodes", []):
            node = self.add_node(entry["kind"], entry.get("x", 80), entry.get("y", 80))
            old_id = node.node_id
            node.node_id = entry.get("id", old_id)
            self.nodes.pop(old_id, None)
            self.nodes[node.node_id] = node
            node.values = entry.get("values", {})
        for c in data.get("connections", []):
            src_id, src_name = c["from"]
            dst_id, dst_name = c["to"]
            src = next(p for p in self.nodes[src_id].output_ports if p.name == src_name)
            dst = next(p for p in self.nodes[dst_id].input_ports if p.name == dst_name)
            wire = WireItem(src, dst)
            self.wires.append(wire)
            self.addItem(wire)


class GraphView(QGraphicsView):
    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QColor("#18212b"))

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Kassah")
        self.resize(1200, 780)
        self.scene = GraphScene()
        self.setCentralWidget(GraphView(self.scene))
        bar = QToolBar("Main")
        self.addToolBar(bar)
        for kind in ("Constant", "Add", "Multiply", "Print", "File Read"):
            action = QAction("+ " + kind, self)
            action.triggered.connect(lambda checked=False, k=kind: self.scene.add_node(k, 100 + len(self.scene.nodes) * 28, 100 + len(self.scene.nodes) * 22))
            bar.addAction(action)
        bar.addSeparator()
        save_action = QAction("Save", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self.save_project)
        bar.addAction(save_action)
        load_action = QAction("Open", self)
        load_action.setShortcut("Ctrl+O")
        load_action.triggered.connect(self.open_project)
        bar.addAction(load_action)
        self.statusBar().showMessage("Drag nodes. Connect an output (right) to an input (left). Scroll to zoom.")

    def save_project(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Kassah project", "", "Kassah project (*.kassah);;JSON (*.json)")
        if path:
            Path(path).write_text(json.dumps(self.scene.serialize(), indent=2), encoding="utf-8")

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open Kassah project", "", "Kassah project (*.kassah *.json)")
        if not path:
            return
        try:
            self.scene.load_data(json.loads(Path(path).read_text(encoding="utf-8")))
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
