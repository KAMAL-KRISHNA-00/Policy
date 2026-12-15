# PolicyClash

PolicyClash is a document-grounded insurance policy review prototype. It ingests text PDFs, extracts cited clauses, flags possible conflicts, checks them against a rule library, and provides sourced answers through a local API and React interface. An optional bounded agent can search evidence and propose tasks for approval.

```mermaid
flowchart LR
  U[PDF upload] --> I[Page ingest and chunking]
  I --> C[Clause extraction]
  C --> J[Conflict judge]
  J --> R[Rule check]
  R --> P[Resolution plan]
  I --> API[FastAPI]
  C --> API
  J --> API
  R --> API
  P --> API
  API --> UI[React and Vite UI]
  UI --> A[Optional tool-using agent]
  A --> API
```

## Setup

Install Python 3.11, Node.js, and Git. From the project root:

```bash
python -m venv .venv
# Activate .venv, then:
python -m pip install -r requirements.txt
```

Create an ignored `.env.local` in the project root and add `OPENAI_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, and `ALLOWED_RULE_DOMAINS` if using hosted models. The backend loads this file. Start it with `uvicorn main:app --reload`. In another terminal, run `cd frontend && npm install`, create `frontend/.env` with `VITE_API_URL=http://localhost:8000`, then run `npm run dev`. Open the Vite URL shown in the terminal. CrewAI is optional and uses its separate environment: see `crew/README.md`.

For Vercel, connect the repository with its root directory set to the repository root and use the **FastAPI** framework preset. The build command creates the React bundle, and FastAPI serves the UI and API from the same origin. Add provider keys as Vercel environment variables for hosted model calls. `.env.local` is only for local development. Vercel's local document and Chroma data uses temporary storage; use an external database and file store for durable production data.

## Screenshots

![Documents screen](screenshots/documents.png)

![Conflict review screen](screenshots/conflicts.png)

![Grounded chat screen](screenshots/chat.png)

## Evaluation

| Measure | Result |
|---|---|
| Retrieval hit@4 | Not measured |
| Conflict detection | Not measured: `conflicts.json` is missing |
| Clause quote verification | Not measured: `docs/clauses.jsonl` is missing |
| Retrieval configurations | Not measured: `langchain_text_splitters` is unavailable |
| Safety checks | Not measured: `openai` is unavailable |

The sample is tiny, with eight planted conflicts, so it cannot estimate production performance. See [`eval/results.md`](eval/results.md) for run details.

## Limits

This prototype is not legal advice. It extracts text PDFs only; scanned documents need OCR. Sample data is fictional. The evaluation set is small and currently lacks measured scores.

## Future work

- Add OCR support and verify page-level citations for scanned files.
- Expand the synthetic evaluation set and run repeatable retrieval and safety benchmarks.
- Add user authentication, document isolation, and durable job/action storage.
# Policy
