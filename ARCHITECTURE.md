# Kassah architecture

## Product goal

Kassah is a general-purpose visual programming environment inspired by FlowStone's dataflow model. DSP is one domain among many. The editor should be useful for ordinary software tasks: data transformation, files, networking, automation, UI construction, and eventually standalone executable applications.

## Core concepts

- **Graph**: a project is a directed graph of nodes and connections.
- **Node / primitive**: a typed operation with named input and output ports.
- **Connection**: carries a value or event from an output port to an input port.
- **Module**: a reusable graph exposed through a defined interface.
- **Runtime**: evaluates graphs independently of the graphical editor.
- **Exporter**: packages a project and its runtime into a Windows executable.

## Architectural boundaries

Keep the graph model and runtime independent from Qt. The UI is an editor/view over the model, not the owner of program semantics. Node implementations should be registered through a node catalogue so new domains can be added without rewriting the editor.

## Milestones

1. Desktop graph editor, node placement, connections, and project serialization.
2. Typed ports, graph validation, deterministic execution, and debugging.
3. General-purpose standard library: values, strings, collections, math, files, and networking.
4. Reusable subgraphs/modules and custom node authoring.
5. UI/application nodes and event-driven execution.
6. Windows executable packaging and deployment.

## Design constraints

- Windows 10 is a first-class target.
- Python is the initial implementation language.
- Prefer a portable project format (JSON initially).
- Keep external side effects explicit and permission-conscious.
- Do not make audio/DSP assumptions part of the core graph model.
