# Kassah

A FlowStone-inspired visual programming environment for Windows.

Kassah is intended to be a general-purpose graphical programming system, not an audio-only DSP application. Programs are built by connecting nodes (primitives) into dataflow graphs. The long-term goal is to support reusable modules, networking, filesystem operations, process/system integration, user interfaces, and packaging projects as standalone Windows executables.

## Current status

**Early development.** The desktop editor has a drag-and-drop component palette and a small live integer dataflow system.

Available components:

- **Integer** — a bidirectional value/display node. With no incoming wire, its textbox is editable and its value is sent to the output. With an incoming wire, it displays the incoming value and passes it through to the output.
- **Add** — adds values connected to inputs `a` and `b`.
- **Subtract** — subtracts input `b` from input `a`.

Drag a component tile from the left sidebar onto the canvas to place it at the drop location. Each component has a distinct vector symbol in the palette and in its graph node header. Connect a gold output port to a blue input port. Integer values and downstream results update when a source value changes or a connection is made. Right-click a node to delete it; right-click a wire to disconnect it.

The application uses a traditional **File / Edit / View** menu bar:

- **File** — open and save projects, or exit Kassah.
- **Edit** — select all components or delete selected components.
- **View** — switch between dark and light appearance, and zoom in, out, or reset zoom. The bottom-right zoom slider and mouse wheel remain available.

Kassah remembers the selected appearance between launches. The preference is stored in `settings.ini` inside the operating system's application-config directory; it is separate from project files.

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
