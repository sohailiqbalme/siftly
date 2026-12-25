# FE-02 runbook — connected frontend, no demo mode

Prerequisite: existing backend running through its documented local path
(Docker compose on a Docker machine, or uvicorn with DATABASE_URL set).
Frontend:
  cd ~/workspace/siftly-frontend-195/frontend
  npm install --ignore-scripts   # only if node_modules absent
  npm run dev                    # Vite dev server, proxies /api to backend
Production preview:
  npm run build && npm run preview -- --port 5196 --host 127.0.0.1
Smoke checks: landing loads; search a covered ticker (honest unavailable
notice if provider down); sign in; open company; open a figure evidence
trace; assistant asks and abstains without evidence; #/demo195/01 shows
the ordinary not-found page. There is no demo flag; setting VITE_DEMO_195
has no effect. No secrets in frontend env; session is httpOnly cookie.
