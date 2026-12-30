# Memory Service

**Long-term memory for AI agents.** The service reads a conversation, extracts facts about the user, keeps them up to date, and returns only the context that the next answer needs.

[![CI](https://github.com/BeketML/memory-service/actions/workflows/ci.yml/badge.svg)](https://github.com/BeketML/memory-service/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Qdrant](https://img.shields.io/badge/Qdrant-1.13-DC244C)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

An agent forgets everything when the conversation ends. A simple fix is to put old messages in a vector database. But then "I work at Stripe" and "I just joined Notion" are both found, and the agent does not know which one is true.

This service solves that problem:

- **Facts change, history stays.** A new fact replaces the old one. The old one is kept, with links in both directions.
- **One current value.** A database index guarantees that a user has only one active value for each fact.
- **Hybrid search.** Dense vectors find the meaning, BM25 finds exact words, and ColBERT orders the results.
- **Token budget.** The context starts with the most important facts and stays within the requested size.
- **No delay for reads.** When `POST /turns` returns, the new facts are ready for recall.

## Example

```bash
curl -X POST localhost:8080/turns -H 'Content-Type: application/json' -d '{
  "session_id": "s1", "user_id": "ann", "timestamp": "2025-03-15T10:30:00Z",
  "messages": [{"role": "user", "content": "I just moved to Berlin from NYC. Walking Biscuit here is great!"}]
}'
```

A question in another session:

```bash
curl -X POST localhost:8080/recall -H 'Content-Type: application/json' -d '{
  "query": "Where does the user live?", "session_id": "s2", "user_id": "ann", "max_tokens": 512
}'
```

The response has this form. The exact words and dates depend on the language model and the time of the request:

```json
{
  "context": "## Known facts about this user\n- User lives in Berlin. (as of 2026-06-02)\n- User has a pet named Biscuit. (as of 2026-06-02)",
  "citations": []
}
```

`citations` lists the source turns of memories that came from the search. Stable facts come directly from PostgreSQL, so they have no citation.

## Architecture

```mermaid
flowchart LR
    Agent([AI agent])

    subgraph Service["Memory Service (FastAPI)"]
        direction TB
        Extract["Extract facts<br/>(LLM)"] --> Reconcile["Reconcile<br/>add, replace, skip"]
        Rewrite["Rewrite query"] --> Search["Hybrid search"] --> Assemble["Assemble context<br/>within token budget"]
    end

    PG[("PostgreSQL<br/>source of truth")]
    QD[("Qdrant<br/>search index")]

    Agent -- "POST /turns" --> Extract
    Agent -- "POST /recall" --> Rewrite
    Assemble -- "context + citations" --> Agent
    Reconcile -- "1. commit" --> PG
    Reconcile -- "2. index" --> QD
    PG -- "stable facts" --> Assemble
    QD -- "relevant memories" --> Search
```

PostgreSQL answers the question "What is true now?" Qdrant answers "What is relevant?" The index contains no unique data, so `POST /admin/reindex` can fill it again from PostgreSQL.

### How facts change

The language model gives each fact a normalized key, such as `location.city`. Two facts with the same key describe the same thing. Thus, a contradiction is a simple lookup and not a guess by similarity.

| Situation | Action |
|---|---|
| The key is new | Insert the memory |
| The key exists, the value is the same | Update the confidence |
| The key exists, the value is different | Deactivate the old memory, insert the new one, link them |

The rule is also in the database, so an error in the code cannot break it:

```sql
CREATE UNIQUE INDEX uniq_active_scalar_fact ON memories (user_id, key)
    WHERE active = TRUE AND type IN ('fact', 'preference');
```

### How recall works

| Priority | Source | Content |
|---|---|---|
| 1 | PostgreSQL | Active facts and preferences, at most half of the budget |
| 2 | Qdrant | Memories relevant to the query, best matches first |
| 3 | PostgreSQL | The last three turns of the session, if there is space |

Complex questions, such as "What city does the user with the dog named Biscuit live in?", are first divided into simpler queries.

## Quick start

You need Docker and an OpenAI API key.

```bash
git clone https://github.com/BeketML/memory-service.git
cd memory-service
cp .env.example .env          # set OPENAI_API_KEY
docker compose up -d --build  # the first build downloads the search models

# wait for the migrations and the models, then print {"status": "ok"}
curl --retry 30 --retry-delay 2 --retry-all-errors localhost:8080/health
```

Interactive API documentation: <http://localhost:8080/docs>.

## API

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/turns` | Save a conversation turn and extract memories |
| `POST` | `/recall` | Get context for a prompt, with a token limit |
| `POST` | `/search` | Get ranked memories of a user or a session |
| `GET` | `/users/{user_id}/memories` | See all memories, including replaced ones |
| `DELETE` | `/sessions/{session_id}` | Delete a session, its turns and the memories from them |
| `DELETE` | `/users/{user_id}` | Delete all data of a user |
| `POST` | `/admin/reindex` | Fill the search index from PostgreSQL |
| `GET` | `/health` | Check PostgreSQL and Qdrant |

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | | Embeddings, and extraction with OpenAI |
| `LLM_PROVIDER` | `openai` | `openai`, `anthropic` or `ollama` |
| `LLM_MODEL` | `gpt-4o` | Model for extraction |
| `MEMORY_AUTH_TOKEN` | | If set, requests need `Authorization: Bearer <token>` |
| `RELEVANCE_FLOOR` | `0.3` | Minimum raw ColBERT score of a memory in `/recall` |
| `TIER1_BUDGET_FRACTION` | `0.5` | Part of the budget for stable facts |

All settings: [`src/config.py`](src/config.py) and [`.env.example`](.env.example).

## When something fails

| Failure | Result |
|---|---|
| The language model does not answer | The turn is saved, with a simple fallback memory |
| Qdrant or the embedding API is down during `POST /turns` | The facts are saved in PostgreSQL. Run `/admin/reindex` later |
| Qdrant is down during `POST /recall` | The response still contains the stable facts |
| Qdrant is down during a deletion | `503`, so that the caller repeats the request |

## Benchmark

The benchmark sends scripted conversations to a running service and checks the answers.

<!-- BENCHMARK_START -->

Last run: 2026-06-02 13:50:45 UTC. Overall: **52/56 (93%)**.

| Category | Passed | What it checks |
|---|---|---|
| Recall Quality | 8/10 | Recall contains the facts that the question needs |
| Fact Evolution | 6/6 | A new fact replaces the old one, and the history stays |
| Multi-hop Recall | 3/3 | Questions that connect two memories, for example a pet and a city |
| Noise Resistance | 5/5 | Off-topic questions do not produce invented facts |
| Extraction Quality | 6/6 | Memories are typed rows, not raw message text |
| Persistence (restart) | 1/1 | Memories stay after a container restart |
| Cross-session Scoping | 4/4 | Sessions of one user share memories, different users do not |
| Robustness | 6/8 | Bad input gives a 4xx response, and the service continues to work |
| Correctness (sync) | 4/4 | Data is available immediately after `POST /turns` |
| Contract Compliance | 9/9 | Status codes and response shapes of the endpoints |

<!-- BENCHMARK_END -->

These results are from the version before the fixes in [v7](CHANGELOG.md). The benchmark was not repeated after them. The conversations were written for this project, so the numbers are not comparable with other systems.

## Development

```bash
pip install -r requirements-dev.txt
pytest                      # unit tests, no services necessary
ruff check .

docker compose up -d        # integration tests need the running service and an API key
pytest tests/integration
```

```text
src/
  api/              HTTP routes and authentication
  extraction/       prompt, language model providers, parser
  evolution/        rules for new, repeated and changed facts
  retrieval/        embeddings, Qdrant queries, query rewriting
  assembly/         token budget and context format
  storage/          PostgreSQL models and the Qdrant collection
tests/unit/         run in CI
tests/integration/  run against a live service
e2e/                Playwright API tests
```

More details: [design document](docs/memory-service-design.md), [database schema and diagrams](docs/db-schema-and-diagrams.md), [changelog](CHANGELOG.md).

## Limitations

- The quality depends on the language model. If one message contains many facts, the model can miss some of them.
- `POST /turns` waits for the language model, so it can take seconds.
- The ColBERT score is a sum over the words of the query, not a value from 0 to 1. The default relevance floor removes only very weak matches.
- One shared token protects the whole API. The service does not check that a caller can read a specific `user_id`.
- The keys are free text from the model. Two different keys for the same fact create two memories.

## License

[MIT](LICENSE). The project started as a take-home assignment.
