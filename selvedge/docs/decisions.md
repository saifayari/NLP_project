# Decisions

- **pandas instead of Polars.** The brief originally specified Polars, but the
  project owner explicitly asked to use pandas. The pipeline therefore uses
  pandas DataFrames; all other stack choices are unchanged.
- **Python 3.11 for the project venv.** Python 3.14 is installed on the
  development machine, but 3.11 is the oldest supported version in the target
  range and has the broadest wheel compatibility for the scientific stack.
- **PostgreSQL host port 55433.** Port 5432 is already occupied by unrelated
  local containers. Inside Docker Compose the database still listens on 5432;
  only the host mapping changes. Override it with `POSTGRES_PORT`.
- **Local secrets live in `.env`.** Only `.env.example` is committed.
- **Project location.** Selvedge lives in `selvedge/` inside the existing
  workspace repository; unrelated projects are left untouched.
