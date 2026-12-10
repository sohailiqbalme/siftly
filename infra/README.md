# Infrastructure

Docker and deployment files for the whole system.

Inputs: service definitions. Outputs: containers for database, backend and frontend.

## Backend image — Compose-only build

`infra/Dockerfile.backend` is **not buildable with plain `docker build`**: it
contains `COPY --from=config ...`, which needs the named `config` build
context that only Compose supplies (`docker-compose.yml`
`additional_contexts: config: ./config`, the repo-root `config/` folder).
Build it through Compose only (`make dev` / `docker compose up --build`).
`docker build` without that context fails. The production frontend image
is `infra/Dockerfile.frontend-prod` (nginx runtime stage, build it with
`docker build -f infra/Dockerfile.frontend-prod -t siftly-frontend:prod .`
from the repo root, or run it through Compose as `frontend-prod`);
Compose is for local development and verification only (see
`docs/07-delivery/deployment.md`).
