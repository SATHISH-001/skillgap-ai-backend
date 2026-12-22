# SkillGap AI — Backend (FastAPI)

Modular monolith: **routers** validate input and access → **services** hold business logic, scoring and transactions → **ai/** does extraction and matching → SQLAlchemy models. The AI layer only suggests; it never writes data or assigns permissions.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env                 # then set JWT_SECRET_KEY
python scripts/seed_all.py           # skills, careers, draft questions, resources
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API docs (when `DEBUG=true`): http://localhost:8000/docs
- Health check: `GET /health`
- Base URL: `/api/v1`

Default database is SQLite (`skillgap.db`) so it runs with no setup.

### PostgreSQL

```sql
CREATE DATABASE skillgap_db;
-- create a restricted application user and grant it access to this database
```
Then in `.env`:
```
DATABASE_URL=postgresql+psycopg2://skillgap:password@localhost:5432/skillgap_db
```
Or from the repo root: `docker compose up --build` (PostgreSQL + API).

On first start with an empty database, skills, careers, draft questions and resources are seeded automatically (`AUTO_SEED=true`). If resume upload ever shows 0 skills, the catalogue is probably empty or out of date: run `python scripts/seed_all.py` (safe to re-run; it adds missing skills without duplicating).

Tables are created automatically in development (`AUTO_CREATE_TABLES=true`). For production, set it to `false` and manage the schema with Alembic migrations (not yet generated; run `alembic init` / `alembic revision --autogenerate` against `app.database.base.Base`).

## Configuration (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `ENVIRONMENT` | `development` | `production` refuses to start with the default secret or `DEBUG=true` |
| `DEBUG` | `true` | Enables `/docs`; logs password-reset codes (dev only) |
| `DATABASE_URL` | `sqlite:///./skillgap.db` | SQLAlchemy URL |
| `JWT_SECRET_KEY` | insecure dev value | **Change it.** Signs access tokens |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Access-token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Rotating refresh-token lifetime |
| `MAX_UPLOAD_SIZE_MB` | `5` | Resume size limit |
| `STORAGE_DIR` | `storage` | Private resume storage root |
| `CORS_ORIGINS` | `*` | Comma-separated origins; restrict in production |
| `REQUIRE_REVIEWED_QUESTIONS` | `false` | Serve only questions flagged `reviewed` |
| `REQUIRE_VERIFIED_RESOURCES` | `false` | Serve only resources flagged `verified` |
| `RATE_LIMIT_ENABLED` | `true` | In-memory limits on auth and upload routes |
| `USE_SEMANTIC_MATCHING` | `false` | Sentence-BERT matching (needs `sentence-transformers`) |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | empty | Optional; unused by the MVP request path |

Never commit `.env`. Use a secret manager, HTTPS and `DEBUG=false` when deployed.

## AI chat assistant

Works out of the box, no API key. It answers from the student's own skill analysis and roadmap plus the curated skill topics, practice tasks and resource links (`app/services/chatbot_service.py`, `app/ai/rag_engine.py`). It can: summarise gaps and readiness, say what to learn next, explain a skill's study order and prerequisites, list curated resources, suggest practice tasks, and summarise the roadmap. Questions outside that scope get an honest "I can't answer that from the curated content", not a guess. Links come only from the resources table.

Optional Gemini wording: set `GEMINI_API_KEY` and `GEMINI_MODEL` (a model ID available to your account). Gemini only rephrases the grounded facts; its answer is discarded in favour of the built-in one if the call fails or it contains a link we did not supply. Only skill names and scores are sent, never resume text. The Gemini call is untested against the live API; verify it with your own key.

## Seed data and admin

```bash
python scripts/seed_all.py                       # everything (idempotent)
python scripts/seed_skills.py                    # skills + resources
python scripts/seed_careers.py                   # 5 roles with targets and weights
python scripts/seed_questions.py                 # draft question bank
python scripts/create_admin.py you@example.com   # create or promote an admin
```

> **The seeded content is a draft.** Skill targets, weights, questions and resource links were AI-written and are not expert-reviewed. Faculty should review them and an admin should verify the links; then set `REQUIRE_REVIEWED_QUESTIONS=true` and `REQUIRE_VERIFIED_RESOURCES=true`. Questions created through `POST /admin/questions` are marked reviewed automatically.

## Tests

```bash
python -m pytest
```
43 tests cover: scoring (including the specification example, 68.0% readiness / 100% coverage), skill extraction, authentication and refresh-token replay detection, ownership checks (one student cannot read another's data), answer-key secrecy, idempotent submission, roadmap prerequisite ordering, time-budget deferral, admin permissions and account deletion.

## Endpoints

All private routes need `Authorization: Bearer <access token>`. Errors share one shape:

```json
{ "error": { "code": "RESUME_INVALID", "message": "Upload a readable PDF within the size limit.", "request_id": "req-..." } }
```

| Area | Routes |
|---|---|
| Auth | `POST /auth/register` `login` `refresh` `logout` `forgot-password` `reset-password` |
| Profile | `GET/PUT/DELETE /users/me` |
| Resumes | `POST /resumes/upload` · `GET /resumes` · `GET/DELETE /resumes/{id}` · `GET /resumes/{id}/download` · `POST /resumes/{id}/analyze` |
| Skills | `GET /skills` · `GET /skills/me` · `PUT /skills/me/declared` · `POST /skills/me/not-learned` |
| Targets | `GET /careers` · `GET /careers/{id}` · `GET /careers/{id}/skills` · `POST /jobs/analyze` |
| Assessments | `POST /assessments/generate` · `POST /assessments/{id}/start` · `GET /assessments/{id}/questions` · `POST /assessments/attempts/{id}/submit` · `GET /assessments/attempts/{id}/result` · `GET /assessments/history` |
| Gaps | `POST /skill-gaps/analyze` · `GET /skill-gaps/latest` · `GET /skill-gaps/history` · `GET /skill-gaps/{id}` |
| Roadmaps | `POST /roadmaps/generate` · `GET /roadmaps` · `GET /roadmaps/latest` · `GET /roadmaps/{id}` · `PATCH /roadmaps/topics/{id}` |
| Learning | `GET /resources?skill_id=` · `GET /progress/dashboard` · `GET /progress/history` |
| Admin | `GET /admin/users` · `POST /admin/skills` `careers` `assessments` `questions` |
| Chat | `POST /chatbot/message` · `GET /chatbot/history` · `DELETE /chatbot/history` |
| Phase 2 stub | `GET /notifications` (empty list) |

Status codes: 201 created, 400/422 invalid input, 401/403 denied, 404 missing **or not yours**, 409 conflict, 429 rate limited.

## How scoring works

```
gap_i       = max(0, R_i − A_i)
shortfall_i = w_i × (1 − min(A_i / R_i, 1))
readiness   = 100 × Σ w·min(A/R, 1) / Σ w        # assessed required skills only
coverage    = 100 × Σ w(assessed) / Σ w(all required)
```
An unassessed skill is never scored as zero. With nothing assessed, `readiness` is `null`.

| Status | Meaning |
|---|---|
| `strong` | Assessed at or above target |
| `weak` | Assessed, below target |
| `unverified` | Listed or required, but no assessment evidence |
| `missing` | Confirmed "not learned", or assessed below 20 |

Priority orders items (confirmed or assessed shortfalls first, then unverified by weight, then met targets); it is not an extra score. Implementation: `app/utils/scoring.py`.

## Security notes

- Argon2id password hashing; short-lived JWT access tokens; hashed, rotating refresh tokens. Replaying a rotated token revokes all of that user's sessions.
- Login does equal work for unknown emails; forgot-password never reveals whether an account exists.
- Uploads: size limit, `%PDF-` signature check, sanitised filename, random storage name, per-user private folder, page limit, text-only parsing, download only through an ownership-checked endpoint.
- Answer keys are never sent before submission; grading is server-side; the question set is frozen per attempt.
- Logs hold method, path, status, latency and request id only: no bodies, tokens or resume text. Evidence snippets redact emails and phone numbers.
- Deleting an account removes database rows and the user's stored PDFs.

## Project layout

```
app/
  main.py                 app, middleware, lifespan
  core/                   config, security, dependencies, error handling
  database/               engine/session, init_db
  models/models.py        all tables (UUID string keys)
  schemas/schemas.py      request/response models
  api/v1/endpoints/       routers
  services/               business logic (auth, resumes, assessments, gaps, roadmaps, progress)
  ai/                     skill extraction, alias normalisation, job analysis, semantic matching
  middleware/             request id + logging, rate limiting
  utils/                  scoring, PDF and file validation, seed data
scripts/                  seed and admin scripts
tests/                    pytest suite
```

## Known limitations

- Alembic migrations are not generated; `create_all` is for development only.
- Password-reset email is a placeholder (`app/utils/email_utils.py`); wire up SMTP or a provider.
- Rate limiting is in-memory, per process; use Redis for multi-worker deployments.
- Extraction is a dictionary baseline with fuzzy fallback; there is no trained NER yet, and its precision and recall have not been measured.
- The repository layer is folded into services; models and schemas live in single files.
- Not implemented: notifications, PDF report export, background jobs, Gemini drafting of questions. The chat assistant is rule-and-retrieval based, so it handles the listed intents rather than open-ended conversation.
- Scores are educational estimates, not hiring or employability predictions.
