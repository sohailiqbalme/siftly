# Module template

Copy this folder to start a new module (`mN_<name>`). Vertical-slice layout:
`__init__.py` (re-exports `api.py`), `api.py` (public Python door), `router.py` (`/api/v1/...`),
`schemas.py`, `models.py`, `repository.py`, `domain/` (1 file = 1 job), `adapters/`.
