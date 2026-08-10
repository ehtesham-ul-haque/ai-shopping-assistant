# Evaluation

Most portfolio RAG projects have no way to prove the retrieval actually works.
This one does — and that is the difference between a demo and an engineering project.

## What is measured

1. **Routing accuracy** — did the LLM pick the right tool for the question?
2. **Retrieval recall** — did the expected product appear in the results?
3. **Language parity** — do Bengali questions score as well as their English twins?
4. **No-tool discipline** — does the model answer general-knowledge questions
   ("what is OLED?") without pointlessly hitting the database?

## Running

```bash
cd backend
python ../eval/run_eval.py
```

`run_eval.py` is to be written in Phase 2 (see docs/03-phase-plan.md).
Keep it dependency-free: call the API with httpx, compare against
`golden_questions.json`, print a table with a pass rate.

## Interpreting results

- Routing accuracy below 80% usually means the tool *descriptions* are vague,
  not that the model is weak. Rewrite the descriptions in `services/tools.py` first.
- Recall failing only on Bengali questions means the embedding model is the problem.
- Recall failing on both languages means chunking is too coarse — reduce `CHUNK_SIZE`.
