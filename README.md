# Kassah

A FlowStone-inspired visual programming environment for Windows.

Kassah is intended to be a general-purpose graphical programming system, not an audio-only DSP application. Programs are built by connecting nodes (primitives) into dataflow graphs. The long-term goal is to support reusable modules, networking, filesystem operations, process/system integration, user interfaces, and packaging projects as standalone Windows executables.

## Current status

**Early development.** The desktop editor now has a component sidebar and a small live dataflow system.

Available components:

- **Integer** — enter an integer in the node's text field and send it through its output.
- **Add** — adds values connected to inputs `a` and `b`.
- **Subtract** — subtracts input `b` from input `a`.
- **Output** — displays the value received by its input.

Click a component in the left sidebar to place it on the graph. Connect a gold output port to a blue input port. Values update when an Integer node changes or a connection is made. Right-click a node to delete it; right-click a wire to disconnect it. Projects can be saved to and opened from `.kassah` files.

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
