# Kassah

A FlowStone-inspired visual programming environment for Windows.

Kassah is intended to be a general-purpose graphical programming system, not an audio-only DSP application. Programs are built by connecting nodes (primitives) into dataflow graphs. The long-term goal is to support reusable modules, networking, filesystem operations, process/system integration, user interfaces, and packaging projects as standalone Windows executables.

## Current status

**Early development.** The first milestone is a desktop node-graph editor with editable nodes, connections, and project save/load. Execution/runtime capabilities will be added as a separate layer rather than being tied to the editor.

## Development

- Python 3.10+
- PySide6

```powershell
py -m pip install -r requirements.txt
py -m kassah
```

## Direction

See [ARCHITECTURE.md](ARCHITECTURE.md) for the initial design principles and roadmap.
