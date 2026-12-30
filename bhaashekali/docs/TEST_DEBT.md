# Test debt (tests are paused by the owner)

Everything below is implemented, checked by throwaway walkthroughs and a browser run, and has
**no kept automated tests**. Write them when the pause is lifted.

| Area | What to cover |
|---|---|
| Domain | `normalise_answer`, grading policies, `decide` schedule (ladder, resets, DST days), lesson validator (leaks, anchors, transfer step), source normalisation/segmenting, link validation, profile policy |
| Storage | migration applies and matches models; `UTCDateTime` rejects naive datetimes; `due_items` negative limit; delete keeps items without provenance |
| Services | profile isolation; child import refused, prepared install allowed; confirm/correct/stale; idempotency (same key, different answer refused); hints in order and counted once; reveal once; progress levels; review submit/resolve; daily cap; early retry not counted |
| UI | presenter answer lock (excerpt locked until correct or reveal); feedback wording; error mapping (no technical text); HTML escaping; child library form hidden |
| App | health endpoints; `/docs` is 404; non-loopback host refused; error body contract |
| Walkthroughs used instead | service walkthrough (45 checks) and browser walkthrough (23 checks), run on Linux only |
