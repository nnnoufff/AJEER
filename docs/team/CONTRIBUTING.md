# Team Rules

## 1. Never push to `main`
- `main` is changed only through a Pull Request.
- Every PR needs one approval from another member before merge.
- CI must pass before merge.

## 2. Work only in the files you own
| Member | Owns |
|---|---|
| Member 1 | `backend/vision/`, `frontend/src/inspection/`, `frontend/src/api/vision.js` |
| Member 2 | `backend/policy/`, `frontend/src/policy/`, `frontend/src/api/policy.js` |
| Member 3 | `backend/decision/`, `frontend/src/settlement/`, `frontend/src/api/decision.js` |
| Member 4 | `backend/gateway/`, `frontend/src/app/`, `frontend/src/chat/`, `frontend/src/ui/`, `frontend/src/mocks/`, `frontend/src/api/gateway.js`, `frontend/src/api/config.js`, `frontend/` config files, `docker-compose.yml`, `.github/` |

Do not edit files outside your list.

**Shared UI:** build pages with the components and tokens in `frontend/src/ui/` (`Button`, `Card`, `Badge`, `Money`, `ClauseChip`, `PageHeader`, `Stat`, `CarBlueprint`, colors in `theme.css`). Need a new shared component? Ask Member 4 or open a PR to `ui/` with Member 4 as reviewer.

**Exception — UI:** any member may edit another member's page files (`.jsx` in `frontend/src/app|chat|inspection|policy|settlement/`) to adjust the UI, in a separate PR, and must tag that page's owner as reviewer. This does not cover `frontend/src/api/` or `frontend/src/mocks/`.

## 3. Contracts are shared
- `contracts/ajeer_contracts/` defines what every service receives and returns. A change here (add, rename or remove a field or endpoint) needs a PR approved by all four members.
- `contracts/fixtures/<area>/` holds sample responses. The area's owner may update the values (e.g. replace `[SAMPLE]` text with real clauses) with the normal one approval, as long as the shape stays the same.
- Keep function names and signatures in `app/core/` as written. Add helpers freely; do not rename the ones other code calls.
- If you change a model, update its fixture in the same PR. `contracts/tests` fails otherwise.

## 4. Nobody waits for anybody
- Every service runs with `MOCK=true` and returns its fixture. Routes in `app/main.py` are already wired.
- Your job: replace each `raise NotImplementedError` with the real implementation, then run your service with `MOCK=false`.
- If your code needs another service, call it while that service runs with `MOCK=true`. Nothing changes on your side when it becomes real.
- `tests/test_api.py` checks your routes in mock mode (CI runs it on every PR). Put tests for your own logic in `tests/test_core.py`.
- The frontend runs on MSW mocks (`VITE_MOCK=true`), so every page works without any backend.

## 5. Branches and commits
- Branch name: `<area>/<short-task>` — e.g. `vision/segmentation-model`, `policy/rag-search`.
- One task per branch. Keep PRs small.
- Commit message: `<area>: <what changed>` — e.g. `decision: add deductible rule`.

## 6. Never commit
- Datasets, model weights, photos → `data/` (git-ignored). Share them via the team drive.
- `.env` files, API keys, passwords.

## 7. Run locally
```bash
# Everything (mock mode)
cp .env.example .env
docker compose up --build
# frontend http://localhost:5173 · gateway :8000 · vision :8001 · policy :8002 · decision :8003 (/docs on each)

# One service without Docker
pip install -e contracts -r backend/<service>/requirements.txt
cd backend/<service> && uvicorn app.main:app --reload
pytest -q

# Frontend only
cd frontend && npm install && npm run dev
```
