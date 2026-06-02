## Summary
What does this PR change and why?

## Related
Closes #<issue>

## Changes
- ...

## Testing
- [ ] `cd backend && python -m pytest -q`
- [ ] `python -m ruff check app tests` + `python -m black --check app tests`
- [ ] `cd cli && python -m pytest -q`
- [ ] `cd frontend && npm run lint && npx tsc --noEmit && npm run build`

## Checklist
- [ ] No secrets committed; fixtures use fake/demo data only.
- [ ] No real LLM/network/Redis calls added to tests.
- [ ] Red-team / synthetic additions use benign proxy payloads only.
- [ ] Docs updated if behavior changed.
- [ ] Change is phase-scoped and doesn't rewrite working modules.
