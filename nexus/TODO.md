# NEXUS Fixes TODO

- [x] Fix LangGraph workflow graph wiring/routing issues in `backend/app/orchestration/workflow_runner.py`
- [x] Ensure states/nodes match `WorkflowNode` enum (remove/handle unused nodes like `AWAIT_RESULTS`)
- [ ] Add any missing conditional edge targets referenced by router logic

- [ ] Run backend tests/import checks in docker (`docker compose exec backend pytest`)
- [ ] If frontend build fails, run `docker compose exec nexus-frontend ...` and fix TS errors


