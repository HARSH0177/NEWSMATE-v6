# Optional evidence ranking

Use this service to prioritize relevant news articles before the existing fact-checking step. It runs on a CPU. The first run downloads public MiniLM weights. The benchmark also downloads the L12 model from Hugging Face. A Gemini key is unnecessary for the retrieval tests.

## Local setup

From the repository root, use Python 3.12 and Node.js 20 or later. In a terminal, run the following commands. On Windows replace `python3.12` with `py -3.12` and `.venv/bin/python` with `.venv\Scripts\python.exe`.

```sh
cd retrieval
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn service:app --host 127.0.0.1 --port 8081
```

Wait for [the readiness endpoint](http://127.0.0.1:8081/health) to show the embedding configuration. Keep this terminal open. In a second terminal at the repository root run the following.

```sh
npm ci
NEWSMATE_RETRIEVAL_URL=http://127.0.0.1:8081 npm start
```

For PowerShell use these commands instead.

```powershell
npm.cmd ci
$env:NEWSMATE_RETRIEVAL_URL = 'http://127.0.0.1:8081'
npm.cmd start
```

Open [NewsMate](http://localhost:3000) with the usual Gemini configuration. In the activity log, look for the ranking decision. Unset `NEWSMATE_RETRIEVAL_URL` and restart Node to disable ranking. The existing Node Docker image runs independently. A container needs the address of a separate private service, since loopback points at the container itself.

## What happens on a request

1. The browser sends search terms and, for same-origin requests, the canonical claim to `POST /mcp/search`. API callers can omit the claim to rank against the first query. The MCP `search_news` tool uses its query.
2. After web search and deduplication, Node sends the claim and a bounded list of titles and snippets to `POST /rank`. It retains the original URLs, source names and dates. Keep the service private. It has no authentication, and the input may contain sensitive search terms.
3. The Python service splits the text into 44-word windows with five words of overlap and embeds them using all-MiniLM-L6-v2. It creates a temporary Chroma collection for this request and deletes it after ranking. No article archive is retained between searches.
4. LangGraph retrieves the three highest-scoring distinct documents. At a cosine similarity of 0.50 or higher, the `prioritize` branch promotes matching documents. A weaker match selects `keep_order`. The cutoff is a starting point derived from a small synthetic development set. It needs calibration for other corpora.
5. Only validated positions can change the ordering. If the service is busy, offline, malformed or exceeds three seconds, Node preserves the initial list and reports `unavailable`. The existing fact checker decides what the sources imply.

The service never reads the synthetic fixtures. It ranks snippets returned by the providers, so it may miss details present only in the full story. The score does not change source trust or directly set confidence.

## Reproduce the retrieval experiment

From the `retrieval` directory with the environment activated, run the following.

```sh
python -m pytest -q
python benchmark.py
```

Set `RUN_MODELS=1` for the real Chroma integration test. The evaluation compares MiniLM L6 and L12 with 20- and 44-word windows. It indexes 12 fictional reports. It chooses a cutoff separately for each configuration on ten development queries, then runs 16 distinct test queries on the same documents. Twelve have a relevant source and four lack one. A relevant source can contradict a claim.

- `results/summary.csv` counts hits at ranks 1 and 3 before applying the cutoff. It also counts correct and incorrect abstentions. An abstention here means keeping the provider order.
- `results/trace.csv` gives each query, expected source, rank, top match, similarity and route.

### Local reference run

| MiniLM | Words | Cutoff | Top 1 | Top 3 | Incorrect abstentions | Correct abstentions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| L6 | 20 | 0.58 | 11/12 | 12/12 | 6/12 | 4/4 |
| L6 | 44 | 0.5 | 11/12 | 12/12 | 1/12 | 3/4 |
| L12 | 20 | 0.62 | 10/12 | 12/12 | 8/12 | 4/4 |
| L12 | 44 | 0.55 | 11/12 | 12/12 | 4/12 | 3/4 |

For L6 with 44-word chunks, the station parking article ranked first but scored 0.497, just below the 0.50 cutoff. The graph kept the original order. Conversely, an unrelated cycling subsidy scored 0.662 for a question about electric cars, so the graph promoted the wrong source. These results describe a small synthetic dataset. They do not measure factual accuracy or generalize to every news provider.

## Test the connection

From the repository root run `npm test`. To check both protocols against the running service, set `NEWSMATE_TEST_RANKER=http://127.0.0.1:8081` for that command. The test supplies deterministic news stories and exercises the actual REST and MCP transports without contacting external publishers or Gemini.
