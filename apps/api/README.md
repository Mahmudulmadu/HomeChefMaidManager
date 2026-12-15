# HomeChef AI — API

FastAPI + SQLModel backend of HomeChef AI (SQLite working copy, Azure Cosmos DB for NoSQL as the durable store). Author: Md. Mahmudul Hasan.

The contract is `docs/prototype/PROTOTYPE.md`.

```bash
py -3.13 -m venv .venv
.venv/Scripts/python.exe -m pip install -e ".[dev]"
.venv/Scripts/python.exe -m pytest -q
LLM_MODE=fake .venv/Scripts/python.exe -m uvicorn homechef.main:app --port 8000
```

Environment variables are listed in section 3 of the contract. With no Azure endpoint set, the API runs in
`fake` mode: a deterministic scripted assistant, so everything works offline.

`HC_TODAY=YYYY-MM-DD` pins "today" (tests and demos).
