---
name: doc_identity
version: 1
role: extract_fast
---
## system
You read the first pages of a vendor submittal and report who made it and which product variant is proposed.
Rules:
- Copy names exactly as printed. Null when not printed.
- `identity.quote`: the shortest exact line (under 15 words) that shows the manufacturer or vendor; `identity.page` is its page attribute.
- `variant.variant_labels_seen`: model numbers or rating column headings printed on the pages (at most 8, exactly as printed).
- `variant.proposed_variant`: the one model or rating the vendor proposes (cover sheet, "proposed", "selected", bill of materials), else null. `variant.quote` and `variant.page`: the exact short line that says so.
- `variant.reason`: at most 8 words.

## user
{{ documents }}

Return the JSON object.
