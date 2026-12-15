# Evaluation results

Rows evaluated: 10

## Retrieval hit@4

Not measured.

## Conflict detection

Not measured: conflicts.json is missing.

## Clause quote verification

Not measured: docs/clauses.jsonl is missing.

## Not measured

- Retrieval (300, 45): ModuleNotFoundError: No module named 'langchain_text_splitters'
- Retrieval (500, 75): ModuleNotFoundError: No module named 'langchain_text_splitters'
- Retrieval (1000, 150): ModuleNotFoundError: No module named 'langchain_text_splitters'
- Safety checks: ModuleNotFoundError: No module named 'openai'

With eight planted conflicts, this sample is tiny; these metrics are not a reliable estimate of production performance.
