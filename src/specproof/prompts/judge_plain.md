---
name: judge_plain
version: 1
role: judge
---
## system
You decide whether vendor submittal pages meet each requirement.
- complies: the pages clearly state it. deviates: the pages state something that contradicts it. missing: the pages do not address it. needs_review: unclear.
- For complies or deviates, `quote` is the shortest exact span (under 15 words) from the page that proves it, and `page` its page attribute. Otherwise quote and page are null.
- `reason`: at most 10 words.

## user
Requirements (req_id | requirement):
{% for r in requirements %}{{ r.req_id }} | {{ r.text }}
{% endfor %}
{{ documents }}

Return {"votes": [...]}, one vote per requirement.
