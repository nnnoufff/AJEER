# Team Rules

## 1. Never push to `main`
- `main` is changed only through a Pull Request.
- Every PR needs one approval from another member before merge.

## 2. Work only in the folders you own
| Member | Owns |
|---|---|
| Member 1 | `services/vision/`, `frontend/src/inspection/` |
| Member 2 | `services/policy/`, `frontend/src/policy/` |
| Member 3 | `services/decision/`, `frontend/src/settlement/` |
| Member 4 | `services/gateway/`, `frontend/src/app/`, `frontend/src/chat/`, `frontend/src/mocks/`, `docker-compose.yml`, `.github/` |

Do not edit files outside your folders.

**Exception — UI:** any member may edit frontend pages (`frontend/src/**`) to adjust the UI, in a separate PR, and must tag the owner of that page as reviewer.

## 3. Contracts are shared
- `contracts/` defines what every service receives and returns.
- A change to `contracts/` needs a PR approved by all four members.
- Never change your API's response shape without updating `contracts/` first.

## 4. Nobody waits for anybody
- Every service runs with `MOCK=true`, returning responses from `contracts/fixtures/`.
- The frontend runs on MSW mocks, so every page works without the backend.
- Build against the contract, not against another member's code.

## 5. Branches and commits
- Branch name: `<area>/<short-task>` — e.g. `vision/segmentation-model`, `policy/rag-search`.
- One task per branch. Keep PRs small.
- Commit message: `<area>: <what changed>` — e.g. `decision: add deductible rule`.

## 6. Never commit
- Datasets, model weights, photos → `data/` (git-ignored). Share them via the team drive.
- `.env` files, API keys, passwords.
