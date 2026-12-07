---
name: llm_smoke
version: 1
role: extract_fast
---
## system
Read the document and report the rated value it states.

## user
{{ documents }}

Which rated value does the document state? Copy the exact words as `quote`.
