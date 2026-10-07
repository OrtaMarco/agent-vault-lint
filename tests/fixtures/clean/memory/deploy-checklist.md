---
name: deploy-checklist
description: >
  Steps to run before shipping a release.
metadata:
  type: reference
---

Run the tests, then tag. See [[rotate-cache-keys]] and the
[queue migration](retomar-migrate-queue.md).

Code is ignored by the link checks:

```
[[not-a-real-note]] and [x](missing.md)
```

Inline `[[also-ignored]]` too.
