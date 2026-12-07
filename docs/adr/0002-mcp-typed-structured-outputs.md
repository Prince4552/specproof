# ADR-0002: MCP with typed structured outputs is the primary interface

- Status: Proposed (accepted at M1)
- Date: 2026-12-07

## Context
The hackathon requires entries to be callable by another agent, preferably as an MCP server, with structured output rather than free text. Amber needs stable, machine-checkable results with confidence and hand-off signals.

## Decision
Expose every specialist as an MCP tool from the official Python SDK, with Pydantic return types. The SDK publishes an `outputSchema` per tool and returns `structuredContent` validated against it, plus the same JSON as text for older clients. Inputs are Pydantic models too (`contracts/mcp_io.py`). Transports: stdio (default) and streamable HTTP bound to localhost with an optional bearer token. The CLI and the Python API call the same functions.

## Consequences
- Contract changes are visible and versioned (`schema_version`, `schemas/`).
- Clients can validate results without parsing prose.
- SDK details change quickly; implementers check the installed SDK's docs before coding.

## Alternatives considered
- REST only: easy to call, but not what the brief and Amber prefer.
- Free-text tool results: rejected by the brief's rules.
