# AI Front Desk OS — Step 9 (final): Docker + CV packaging

Final step: package everything so anyone can run it, and package *you*
so the project works on your CV.

## What's new

- `Dockerfile` + `docker-compose.yml` — API on **8000**, dashboard on
  **8501**, shared data volume, healthchecks, non-root user.
- `.dockerignore` — keeps `.venv`, `.env`, and runtime data out of the image.
- `README.md` — the final project README (architecture, features, run
  instructions, honest scope). This is the GitHub/portfolio front page.
- `CV-BULLETS-AND-INTERVIEW.md` — copy-paste CV entry, portfolio
  description, interview talking points.
- `DEMO-VIDEO-SCRIPT.md` — 90-second recording script + checklist.

## Run with Docker (if Docker Desktop is installed)

PowerShell inside the folder where `main.py` is:

```powershell
docker compose up --build
```

First build takes a few minutes (installs Python packages). Then:

- API: http://localhost:8000/health → `{"status":"ok",...,"step":9}`
- Dashboard: http://localhost:8501

In a second terminal, send demo leads into the Docker API:

```powershell
.venv\Scripts\Activate.ps1
python test_client.py
```

Then Refresh the dashboard — leads appear (shared volume).
Stop: Ctrl+C in the compose terminal, then `docker compose down`.

No Docker? Everything still runs the Step 6–8 way with plain Python —
see `README.md`. Docker is packaging proof, not a requirement.

## Final checklist (CV-ready)

- [ ] Run `python main.py` once, screenshot Parts B + E (pause + memory)
- [ ] Run API + test client, screenshot follow-up lines
- [ ] Screenshot dashboard metrics + leads table
- [ ] Record 90-second demo using `DEMO-VIDEO-SCRIPT.md`
- [ ] Add CV entry from `CV-BULLETS-AND-INTERVIEW.md`
- [ ] Optional: push folder to GitHub (check `.env` is NOT included),
      link repo + demo video on portfolio/CV

Honest line for interviews: "Self-built end-to-end LangGraph system on
demo clinic data; TF-IDF starter RAG and local calendar/CRM behind
production-ready interfaces — I can walk you through every upgrade path."
