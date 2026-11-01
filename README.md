# Kassah

A FlowStone-inspired visual programming environment for Windows.

Kassah is intended to be a general-purpose graphical programming system, not an audio-only DSP application. Programs are built by connecting nodes (primitives) into dataflow graphs. The long-term goal is to support reusable modules, networking, filesystem operations, process/system integration, user interfaces, and packaging projects as standalone Windows executables.

## Current status

**Early development.** The desktop editor has a component sidebar and a small live integer dataflow system.

Available components:

- **Integer** — a bidirectional value/display node. With no incoming wire, its textbox is editable and its value is sent to the output. With an incoming wire, it displays the incoming value and passes it through to the output.
- **Add** — adds values connected to inputs `a` and `b`.
- **Subtract** — subtracts input `b` from input `a`.

Click a component in the left sidebar to place it on the graph. Connect a gold output port to a blue input port. Integer values and downstream results update when a source value changes or a connection is made. Right-click a node to delete it; right-click a wire to disconnect it. The toolbar includes a light/dark theme switch, and the bottom-right zoom slider controls canvas magnification. Mouse-wheel zoom is also supported.

Projects can be saved to and opened from `.kassah` files. Older projects using Constant and Print/Output nodes are migrated to the bidirectional Integer node when opened.

The current evaluator supports this integer dataflow only. Networking, filesystem operations, reusable modules, broader runtime primitives, and standalone Windows executable exporting remain future work. The runtime will continue to be developed separately from the visual editor.

## Development

- Python 3.10+
- PySide6

```powershell
py -m pip install -e .
py -m kassah
```

## Direction

See [ARCHITECTURE.md](ARCHITECTURE.md) for the design principles and roadmap.
