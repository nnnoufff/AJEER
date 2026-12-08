# Deploy the AJEER backend on Hugging Face Spaces

Member 4. One Docker Space runs the four services. The gateway is public on port 7860. Vision, policy and decision
listen on 127.0.0.1 inside the container. The frontend stays on Vercel.

```
Vercel (frontend) ──HTTPS──> Space: gateway :7860 ──> vision :8101 · policy :8102 · decision :8103
                                    │
                                    ├── Neon Postgres (DATABASE_URL): accounts, bookings, reports, photo copies
                                    └── private HF repo (HF_TOKEN): damage-seg.pt + policy index, fetched at start
```

## What lives where

| Thing | Where | Why |
|---|---|---|
| Code | The Space repo (built by `make_space.py` from git-tracked files only) | No `.env`, data or weights |
| Damage model and policy index | A **private** HF model repo (`AJEER_ASSETS_REPO`) | Never on GitHub, never public |
| Database | Neon Postgres (free tier) | The Space's disk is wiped on every restart |
| Photos | `/data/photos`, plus a copy in the database (`PHOTO_DB_COPY=true`) | A missing file is restored from the database; the hash check still runs |
| Embedding model and car detector | Downloaded into the image at build time | Public models |

## Steps (Windows PowerShell, from the repo root)

1. **Accounts (yours).** Create a Hugging Face account and a Neon account. In Neon, create a project and copy the
   connection string (`postgresql://...?sslmode=require`).
2. **HF token.** In Hugging Face, go to Settings → Access Tokens. Create a **write** token for the uploads below.
   For the Space secret, a fine-grained **read** token on the assets repo is enough.
3. **Install the CLI and log in:**
   ```powershell
   pip install -U huggingface_hub
   ```
   ```powershell
   hf auth login
   ```
4. **Build the two folders** (outside the repo; nothing is uploaded yet). `--index` is the built policy index folder
   (it has `chroma/`, `clauses/` and `terms/`):
   ```powershell
   python deploy/hf/make_space.py ..\ajeer-space --assets ..\ajeer-assets --index PATH\TO\policy_index
   ```
5. **Private assets repo:**
   ```powershell
   hf repo create ajeer-assets --private
   ```
   ```powershell
   hf upload USER/ajeer-assets ..\ajeer-assets . --private
   ```
6. **The Space:**
   ```powershell
   hf repo create ajeer-api --repo-type space --space_sdk docker
   ```
   ```powershell
   hf upload USER/ajeer-api ..\ajeer-space . --repo-type space
   ```
   If a flag name differs in your CLI version, check `hf repo create --help` and `hf upload --help`.
7. **Space secrets.** In the Space, go to Settings → Variables and secrets and add these as secrets:

   | Name | Value |
   |---|---|
   | `DATABASE_URL` | The Neon connection string |
   | `JWT_SECRET` | A long random string. The Space will not start with an empty value or `change-me` |
   | `LLM_API_KEY` | The OpenAI key for Ask AJEER |
   | `HF_TOKEN` | The read token from step 2 |
   | `AJEER_ASSETS_REPO` | `USER/ajeer-assets` |
   | `SEED_OFFICE_PASSWORD` | First password of the 4 office logins seeded from `backend/gateway/app/catalog.json` |

   Add `CORS_ORIGINS` as a variable: the site's address from step 9, e.g. `https://ajeer.vercel.app` (comma-separated
   if more than one, no trailing slash). Until it is set, any site can call the gateway.

   Optional variables: `FUEL_PRICE_SAR_PER_LITRE` (default 2.18) and `FUEL_PRICE_LABEL`.
   Update both when Aramco announces a new monthly price.
8. **Build.** The Space builds the image (about 10–20 minutes the first time: torch, tesseract, the e5 model).
   Then check that this returns `{"service":"gateway","mock":false}`:
   ```powershell
   curl.exe https://USER-ajeer-api.hf.space/health
   ```
9. **Vercel.** In the project's Environment Variables, set these, then redeploy:
   - `VITE_MOCK=false`
   - `VITE_DEMO=false`
   - `VITE_AGENT_LIVE=true`
   - `VITE_GATEWAY_URL=https://USER-ajeer-api.hf.space`

**Real offices and car photos.** On an empty database the gateway seeds the 4 real offices and their 35 cars from
`backend/gateway/app/catalog.json` (no photos, no bookings). Load the photos once into Neon from your machine
(they are kept in the database with `PHOTO_DB_COPY=true`, so the Space serves them after any restart):
```powershell
cd backend\gateway; $env:MOCK='false'; $env:PHOTO_DB_COPY='true'; $env:DATABASE_URL='<Neon connection string>'; $env:PHOTO_DIR="$env:TEMP\ajeer-photos"; $env:SEED_OFFICE_PASSWORD='<same as the Space secret>'; python scripts\load_catalog.py --photos ..\..\data\local\catalog_src\frontend\src\assets\cars
```
Without `--apply` it only prints what it would do. With `--apply` it **deletes everything** in that database first.

**Update after a code change:** run step 4 into a new, empty folder, then run the upload in step 6 again.

## Limits of the free Space

- **Sleep.** A free Space sleeps after a while without visits. The first request after that waits for the start-up
  (a few minutes). Open the site before a demo.
- **Disk.** It is wiped on restart. The database (Neon) and the photo copies survive. A policy an office uploads
  after start-up is indexed in `/data/policy_index` and is lost on restart. Re-upload it, rebuild the assets repo, or
  add HF persistent storage, which mounts `/data` and keeps everything.
- **Demo accounts.** On an empty database the example offices and two demo accounts are seeded with the password in
  `db.DEMO_PASSWORD`. Anyone who knows it can log in as the demo office. This is fine for a demo with example data
  only; never put real customer data in this deployment.
- **Test integrations.** Payment and Tajeer stay test integrations (`app/integrations/`). No real money and no real
  contract.

## Tested locally (without Docker)

- The Space folder's services were started from the `make_space.py` output, with the assets "downloaded" by
  `fetch_assets.py`.
- A full rental ran on them: booking, payment, accept, 8 pickup photos, readings, 8 return photos, receive.
  Vision found 4 damages, decision added the fuel fee, and Ask AJEER cited the office clause.
- The photo files were deleted before receive; the gateway restored all 16 from the database and they verified.
- **Not tested:** the Docker build itself (no Docker on the dev machine). The Space's build log is the first check.
