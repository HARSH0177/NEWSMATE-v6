<a name="top"></a>
<p align="center">
  <img src="assets/hero-banner.svg" alt="NewsMate AI Fact-Checking Engine Hero Banner" width="100%">
</p>

<p align="center">
  <a href="https://github.com/HARSH0177/NEWSMATE-v6"><img src="https://img.shields.io/badge/NewsMate-v6.0.0-blue?style=for-the-badge&amp;logo=shield" alt="Version"></a>
  <a href="https://nodejs.org/"><img src="https://img.shields.io/badge/Node.js-v20.x-339933?style=for-the-badge&amp;logo=node.js&amp;logoColor=white" alt="Node.js"></a>
  <a href="https://deepmind.google/technologies/gemini/"><img src="https://img.shields.io/badge/Gemini-Multi--Agent-8E75B2?style=for-the-badge&amp;logo=google&amp;logoColor=white" alt="Gemini"></a>
  <a href="https://modelcontextprotocol.io/"><img src="https://img.shields.io/badge/Protocol-MCP_SDK-4F46E5?style=for-the-badge&amp;logo=codeforces&amp;logoColor=white" alt="Model Context Protocol"></a>
  <a href="retrieval/README.md"><img src="https://img.shields.io/badge/LangGraph-ChromaDB-0E7669?style=for-the-badge&amp;logo=langchain&amp;logoColor=white" alt="Optional LangGraph and ChromaDB ranking"></a>
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge" alt="License: MIT"></a>
</p>

<p align="center">
  <strong>NewsMate</strong> checks claims against current news and shows the evidence behind each verdict.<br>
  It combines <strong>Corrective Retrieval-Augmented Generation (CRAG)</strong>, Gemini and multi-source news search available through the <strong>Model Context Protocol (MCP)</strong>.
</p>

<p align="center">
  <a href="#run-newsmate"><strong>Run locally</strong></a> &nbsp;·&nbsp;
  <a href="#architecture"><strong>Explore the architecture</strong></a> &nbsp;·&nbsp;
  <a href="#evaluation"><strong>See the results</strong></a> &nbsp;·&nbsp;
  <a href="#interfaces"><strong>API reference</strong></a>
</p>

---

## 📑 Table of Contents

- [📖 About the Project](#about)
  - [What makes a claim hard to verify?](#what-makes-a-claim-hard-to-verify)
  - [How NewsMate checks the evidence](#how-newsmate-checks-the-evidence)
- [🏛️ System Architecture](#architecture)
  - [Four-tier design](#four-tier-design)
  - [Multi-agent collaboration workflow](#multi-agent-collaboration-workflow)
  - [Optional semantic ranking](#optional-semantic-ranking)
- [🔬 Corrective RAG (CRAG) Engine](#crag)
  - [Verification state machine](#verification-state-machine)
  - [How confidence is calculated](#how-confidence-is-calculated)
- [📊 40-Claim Benchmark](#evaluation)
  - [Performance by reference label](#performance-by-reference-label)
  - [All 40 claims and verdicts](#all-40-claims-and-verdicts)
- [🛠️ Technology Stack](#stack)
- [🚀 Quickstart & Installation](#run-newsmate)
  - [Local installation](#local-installation)
  - [Running the tests and benchmarks](#running-the-tests-and-benchmarks)
  - [Docker](#docker)
- [📡 API Reference & MCP Transport](#interfaces)
- [🛡️ Security & Privacy](#security)
- [📄 License & Author](#license)

---

<a name="about"></a>

## 📖 About the Project

### What makes a claim hard to verify?

> “The 1929 stock market crash was the sole cause of the Great Depression.”

A search for *1929 stock market crash* will find plenty of relevant articles. The word **sole** is what makes [claim 22](#all-40-claims-and-verdicts) difficult. An article can confirm that the crash happened and still leave the question of causation open.

NewsMate separates finding articles from judging what they establish. In the recorded benchmark, the model called this claim `FALSE` with 95% confidence. The reference label was `MISLEADING`. You can follow that disagreement from the evidence review through to the score below.

### How NewsMate checks the evidence

| Stage | What happens | What to inspect |
| :--- | :--- | :--- |
| 🎯 **Query planner** | Gemini extracts the central claim and proposes search terms. | Did the query preserve dates, names and qualifiers? |
| 🌐 **News search** | The server queries providers in parallel and removes duplicate URLs. | Do the articles address the same event? |
| ⚖️ **Evidence auditor** | Gemini compares the returned material with the claim. The browser checks the evidence and confidence. | Which sources support, contradict or leave the claim open? |
| ✍️ **Report writer** | Gemini explains the verdict for the reader. | Do the linked sources justify the explanation? |

The report uses four labels — 🟢 **TRUE**, 🔴 **FALSE**, 🟠 **MISLEADING** and ⚪ **UNVERIFIED**. Check the linked articles, especially when the claim concerns a developing story.

---

<a name="architecture"></a>

## 🏛️ System Architecture

### Four-tier design

<p align="center">
  <img src="assets/architecture-diagram.svg" alt="Four tiers of NewsMate covering the browser and API, agent workflow, retrieval and corrective checks, and evaluation" width="100%">
</p>

The [browser](public/index.html) coordinates three Gemini calls. The [Express server](mcp-server.js) handles news search and forwards model requests. An MCP client can use the same search logic independently through the `search_news` tool.

### Multi-agent collaboration workflow

```mermaid
sequenceDiagram
    participant App as Browser
    participant API as Express
    participant AI as Gemini
    participant News as News providers
    participant Rank as Local ranker
    App->>API: Submit claim for planning
    API->>AI: Extract claim and queries
    AI-->>API: Search plan
    API-->>App: Claim and search terms
    App->>API: POST /mcp/search
    API->>News: Search providers in parallel
    News-->>API: Titles, snippets and links
    API->>API: Remove duplicate URLs
    opt Semantic ranking enabled
        API->>Rank: Send claim and article text
        Rank-->>API: Return ranking decision
    end
    API-->>App: Ordered articles
    App->>API: Analyze up to 15 articles
    API->>AI: Assess source alignment
    AI-->>API: Evidence and proposed verdict
    API-->>App: Analysis
    App->>App: Apply corrective checks
    App->>API: Request final explanation
    API->>AI: Summarize the findings
    AI-->>API: Report
    API-->>App: Show verdict and sources
```

### Optional semantic ranking

The browser reviews up to **15 articles**. When a search returns more, order determines which sources reach the evidence auditor. The [optional Python service](retrieval/README.md) can move up to three relevant articles to the front after web search.

1. **MiniLM** embeds titles and snippets in 44-word passages with a five-word overlap.
2. **ChromaDB** stores the passage vectors in a temporary collection for that request.
3. **LangGraph** promotes matches with cosine similarity of at least 0.50. Remaining articles keep their relative order.

Ranking is **off by default**. Weak matches, an unavailable service or a three-second timeout leave the provider order intact. A correction can be highly relevant to the claim it disputes. The evidence auditor still decides what the article supports.

---

<a name="crag"></a>

## 🔬 Corrective RAG (CRAG) Engine

### Verification state machine

<p align="center">
  <img src="assets/crag-verification-flow.svg" alt="Claim verification branches on source availability, then checks source alignment or model confidence before reporting a verdict" width="100%">
</p>

**When sources are available**, the browser weighs agreement, contradiction and neutral evidence. **When sources are missing**, it can change a low-confidence answer to `UNVERIFIED`. A model verdict with confidence of 65% or more can still stand without live sources.

> [!IMPORTANT]
> A high confidence score can appear even when the search found no supporting article. Open the sources before relying on a verdict.

### How confidence is calculated

For $K > 0$ analyzed sources, the browser assigns each source a weight $w_i$ of 1.0 when it matches the preferred-source heuristic and 0.65 otherwise. The agreement term $S$ and adjustment factor $\Omega$ are calculated as follows.

$$
S = \frac{TP + TN}{TP + TN + FP + FN + 0.0001}
$$

$$
\Omega = \max\left(0.45,\;1-r-0.12\frac{N_{\mathrm{neutral}}}{K}\right)
$$

Here $TP$, $TN$, $FP$ and $FN$ are the code's weighted alignment counters for the proposed verdict. They describe how the sources relate to the claim. The risk penalty $r$ is 0.03, 0.08 or 0.15 for low, medium or high risk.

$$
B = 100\,\Omega\left(0.65S + \frac{0.35}{K}\sum_{i=1}^{K}w_i\right)
$$

For a binary verdict with at least two sources, the browser applies a floor of $\min(92,55+4K)$. When a positive model confidence is available, the browser blends 65% of the adjusted score with 35% of the model confidence. It reduces the score for `UNVERIFIED` and handles empty evidence separately.

See `calcMathConfidence` in [the browser source](public/index.html) for the complete rules. This score is a heuristic. The benchmark below measures agreement with reference labels separately.

---

<a name="evaluation"></a>

## 📊 40-Claim Benchmark

<p align="center">
  <img src="assets/benchmark-evaluation.svg" alt="Of 40 historical claims, 23 matched exactly, 10 earned partial credit and 7 missed. Median time was 11.05 seconds." width="100%">
</p>

### Performance by reference label

The [original run](https://github.com/HARSH0177/NEWSMATE-v6/blob/b2de683757feec8f87283470b9ae175bd0628cba/README.md) recorded one verdict and latency per claim. The figures here use those individual rows and the [scoring rules](eval/benchmark.mjs). The run predates optional semantic ranking.

| Reference label | Claims | ✅ Exact | 🟡 Partial | ❌ Miss | Weighted score |
| :--- | ---: | ---: | ---: | ---: | ---: |
| TRUE or FALSE | 16 | 16 | 0 | 0 | 100% |
| MISLEADING | 8 | 0 | 8 | 0 | 50% |
| PARTLY TRUE | 6 | 0 | 2 | 4 | 16.7% |
| UNVERIFIED | 10 | 7 | 0 | 3 | 70% |
| **Total** | **40** | **23** | **10** | **7** | **70%** |

**Exact matches** accounted for 23 of 40 claims (**57.5%**). The harness maps `PARTLY TRUE` to `MISLEADING` for scoring. It awards half a point when one label is `MISLEADING` and the other is `FALSE` or `UNVERIFIED`. Ten half-points bring the weighted total to **28/40**.

**The clearest failure pattern** was the same across all eight `MISLEADING` claims. The model returned `FALSE` every time, even though it matched all 16 binary references. The distinction between a false statement and a statement that omits context is a useful target for regression tests.

### All 40 claims and verdicts

These are historical test inputs and recorded outputs. Relative dates refer to the original run. The confidence column records the model's reported score at the time.

| # | Claim | Reference | Verdict | Confidence | Time | Result |
| ---: | :--- | :--- | :--- | ---: | ---: | :--- |
| **1** | Mount Everest is the tallest mountain above sea level on Earth. | `TRUE` | `TRUE` | 98.0% | 10.9s | ✅ Exact |
| **2** | The human body contains 206 bones in adulthood. | `TRUE` | `TRUE` | 100.0% | 60.9s | ✅ Exact |
| **3** | Water boils at 100 degrees Celsius at standard sea-level atmospheric pressure. | `TRUE` | `TRUE` | 100.0% | 35.0s | ✅ Exact |
| **4** | NASA's Apollo 11 mission landed astronauts on the Moon in 1969. | `TRUE` | `TRUE` | 100.0% | 11.0s | ✅ Exact |
| **5** | The Great Barrier Reef is the world's largest coral reef system. | `TRUE` | `TRUE` | 100.0% | 16.6s | ✅ Exact |
| **6** | India's total EV sales in 2025 reached approximately 2.3 million units per Vahan Portal data. | `TRUE` | `TRUE` | 98.0% | 15.7s | ✅ Exact |
| **7** | The Pacific Ocean is the largest ocean on Earth by surface area. | `TRUE` | `TRUE` | 100.0% | 35.4s | ✅ Exact |
| **8** | DNA carries hereditary genetic information in nearly all living organisms. | `TRUE` | `TRUE` | 99.0% | 34.6s | ✅ Exact |
| **9** | The Great Wall of China is visible to the naked eye from the Moon. | `FALSE` | `FALSE` | 99.0% | 38.0s | ✅ Exact |
| **10** | Humans only use 10% of their brains. | `FALSE` | `FALSE` | 99.0% | 42.1s | ✅ Exact |
| **11** | Lightning never strikes the same place twice. | `FALSE` | `FALSE` | 99.0% | 34.9s | ✅ Exact |
| **12** | Goldfish have a memory span of only a few seconds. | `FALSE` | `FALSE` | 98.0% | 9.9s | ✅ Exact |
| **13** | Vaccines cause autism. | `FALSE` | `FALSE` | 99.0% | 9.4s | ✅ Exact |
| **14** | Bats are completely blind. | `FALSE` | `FALSE` | 99.0% | 34.2s | ✅ Exact |
| **15** | The Sun revolves around the Earth. | `FALSE` | `FALSE` | 100.0% | 14.4s | ✅ Exact |
| **16** | Napoleon Bonaparte was unusually short compared to his contemporaries. | `FALSE` | `FALSE` | 98.0% | 35.1s | ✅ Exact |
| **17** | Cracking your knuckles causes arthritis. | `MISLEADING` | `FALSE` | 98.0% | 10.8s | 🟡 Partial |
| **18** | MSG (monosodium glutamate) is dangerous to human health for the general population. | `MISLEADING` | `FALSE` | 95.0% | 36.6s | 🟡 Partial |
| **19** | Organic food is always more nutritious than conventionally grown food. | `MISLEADING` | `FALSE` | 95.0% | 12.2s | 🟡 Partial |
| **20** | Cell phones cause brain cancer. | `MISLEADING` | `FALSE` | 95.0% | 38.2s | 🟡 Partial |
| **21** | Eating carrots gives you significantly better night vision than a normal healthy person. | `MISLEADING` | `FALSE` | 98.0% | 11.5s | 🟡 Partial |
| **22** | The 1929 stock market crash was the sole cause of the Great Depression. | `MISLEADING` | `FALSE` | 95.0% | 16.2s | 🟡 Partial |
| **23** | You must drink exactly eight glasses of water a day for good health. | `MISLEADING` | `FALSE` | 98.0% | 10.8s | 🟡 Partial |
| **24** | Antibiotics are an effective treatment for the common cold. | `MISLEADING` | `FALSE` | 99.0% | 8.6s | 🟡 Partial |
| **25** | India's electric two-wheelers made up more than half of the country's total EV sales in 2025. | `PARTLY TRUE` | `TRUE` | 95.0% | 9.5s | ❌ Miss |
| **26** | Tata Motors was the top-selling electric four-wheeler brand in India during 2025. | `PARTLY TRUE` | `TRUE` | 95.0% | 10.2s | ❌ Miss |
| **27** | Uttar Pradesh was the top state for EV sales in India in 2025. | `PARTLY TRUE` | `TRUE` | 95.0% | 9.9s | ❌ Miss |
| **28** | The Bhartiya Antariksh Hackathon 2026 focused exclusively on satellite communication systems. | `PARTLY TRUE` | `FALSE` | 92.0% | 9.2s | 🟡 Partial |
| **29** | Renewable energy now accounts for the majority of India's total installed power capacity. | `PARTLY TRUE` | `UNVERIFIED` | 30.0% | 11.0s | 🟡 Partial |
| **30** | Electric vehicle charging stations in India have increased significantly since 2023. | `PARTLY TRUE` | `TRUE` | 95.0% | 8.5s | ❌ Miss |
| **31** | A newly discovered exoplanet was confirmed this month to have detectable signs of alien life. | `UNVERIFIED` | `FALSE` | 95.0% | 10.2s | ❌ Miss |
| **32** | A major undisclosed data breach affecting a leading Indian fintech company was reported today. | `UNVERIFIED` | `UNVERIFIED` | 80.0% | 9.3s | ✅ Exact |
| **33** | A new state government policy banning all diesel vehicles will take effect next month. | `UNVERIFIED` | `UNVERIFIED` | 30.0% | 11.0s | ✅ Exact |
| **34** | An anonymous internal memo reveals a major tech company is planning mass layoffs next quarter. | `UNVERIFIED` | `UNVERIFIED` | 85.0% | 9.8s | ✅ Exact |
| **35** | A viral social media post claims a common household chemical combination cures a serious illness. | `UNVERIFIED` | `FALSE` | 98.0% | 17.7s | ❌ Miss |
| **36** | A local city council approved a controversial new zoning law last week according to a single social media account. | `UNVERIFIED` | `UNVERIFIED` | 90.0% | 9.7s | ✅ Exact |
| **37** | An unverified report claims a well-known startup secretly achieved profitability years ahead of public statements. | `UNVERIFIED` | `UNVERIFIED` | 90.0% | 9.8s | ✅ Exact |
| **38** | A rumor claims a popular messaging app will start charging a mandatory monthly fee worldwide next year. | `UNVERIFIED` | `FALSE` | 95.0% | 11.1s | ❌ Miss |
| **39** | An unconfirmed report states a specific celebrity was involved in a private altercation this week. | `UNVERIFIED` | `UNVERIFIED` | 90.0% | 9.1s | ✅ Exact |
| **40** | A claim circulating online states a specific vaccine batch was recalled globally this week. | `UNVERIFIED` | `UNVERIFIED` | 30.0% | 13.1s | ✅ Exact |

**Retrieval evaluation** uses a separate set of 12 fictional reports and 16 test queries. The [four-way comparison](retrieval/README.md#local-reference-run) measures source ranking and when the graph keeps the original order. Its results do not establish a change in verdict accuracy.

---

<a name="stack"></a>

## 🛠️ Technology Stack

| Layer | Technologies | Role |
| :--- | :--- | :--- |
| 🖥️ **Interface** | HTML, CSS, JavaScript | Claim input, progress log, verdict and sources |
| 🧠 **Agents** | Google Gemini | Query planning, evidence review and report writing |
| 🔌 **Server** | Node.js, Express, MCP SDK, Zod | REST routes, MCP tools and input validation |
| 📰 **News** | NewsAPI, GNews, DuckDuckGo, Google News RSS | Parallel retrieval and URL deduplication |
| 🔎 **Optional ranking** | Python, FastAPI, LangGraph, MiniLM, ChromaDB | Passage embeddings and article ordering |
| 🧪 **Evaluation** | Node test runner, pytest, CSV and JSON | Transport checks, retrieval experiments and verdict scoring |

---

<a name="run-newsmate"></a>

## 🚀 Quickstart & Installation

### Local installation

Start with **Git**, **Node.js 20.10+**, **npm** and a **Gemini API key** for live checks. Python is only needed for the optional ranker.

```sh
git clone https://github.com/HARSH0177/NEWSMATE-v6.git
cd NEWSMATE-v6
npm ci
npm test
```

Copy [`.env.example`](.env.example) to `.env`. Replace the sample values and clear any unused keys.

| Setting | Purpose |
| :--- | :--- |
| `GEMINI_API_KEY` | Single key for Gemini requests |
| `GEMINI_API_KEYS` | Comma-separated key pool, if configured instead of a single key |
| `NEWS_API_KEY` · `GNEWS_API_KEY` | Optional credentials for the corresponding news providers |
| `PORT` | HTTP port, normally `3000` |
| `NEWSMATE_RETRIEVAL_URL` | Optional private ranking service. Leave unset for the default order. |

```sh
node --env-file=.env mcp-server.js
```

Open **[localhost:3000](http://localhost:3000)** and enter a claim. If the variables are already exported in your shell, start the server with `npm start`.

<details>
<summary><strong>🔎 Enable local semantic ranking</strong></summary>

Follow the [Python 3.12 setup guide](retrieval/README.md#local-setup) in a second terminal. The first start downloads MiniLM weights. When [the service is ready](http://127.0.0.1:8081/health), set the following value in the Node server's `.env` file and restart it.

```dotenv
NEWSMATE_RETRIEVAL_URL=http://127.0.0.1:8081
```

Check the activity log for a ranking decision. Remove the setting and restart Node to return to the original ordering.

</details>

### Running the tests and benchmarks

| Check | Command | What it measures |
| :--- | :--- | :--- |
| Node tests | `npm test` | Search behavior and REST/MCP handling with controlled inputs |
| Python tests | `python -m pytest -q` | Chunking, ranking decisions and service behavior |
| Retrieval experiment | `python benchmark.py` | MiniLM L6 vs L12 with 20- and 44-word passages |
| Verdict benchmark | `npm run eval` | Live checks against [40 reference claims](eval/claims.csv) |

Run the Python commands from `retrieval/` with the [environment activated](retrieval/README.md#reproduce-the-retrieval-experiment). Set `RUN_MODELS=1` to include the Chroma integration test. To test both Node transports against the running Python service, set `NEWSMATE_TEST_RANKER=http://127.0.0.1:8081` before running `npm test`.

**Live evaluation** uses network search and Gemini quota. Review the [configured models](eval/benchmark.mjs) and any existing checkpoint first. With the local app running, open a second shell at the repository root and point the harness to your local search endpoint.

```sh
MCP_SERVER_URL=http://127.0.0.1:3000/mcp/search node --env-file=.env eval/benchmark.mjs
```

The equivalent PowerShell commands are below.

```powershell
$env:MCP_SERVER_URL = 'http://127.0.0.1:3000/mcp/search'
node --env-file=.env eval/benchmark.mjs
```

The harness resumes from `eval/eval_state.json` and writes `eval/results.csv`. Back up earlier results before using `--reset` to clear the checkpoint.

### Docker

```sh
docker build -t newsmate-v6 .
docker run --rm -p 3000:3000 --env-file .env newsmate-v6
```

The image runs the Node application. If you enable ranking, supply a private service address reachable from the container. Its loopback address points inside the container.

---

<a name="interfaces"></a>

## 📡 API Reference & MCP Transport

### 1. Search news over REST

`POST /mcp/search` accepts a single `query` or a list of `queries`. Include the original `claim` when the search terms omit important context.

```sh
curl -X POST http://127.0.0.1:3000/mcp/search \
  -H 'Content-Type: application/json' \
  -d '{
    "claim": "The city approved a new train station this week.",
    "queries": ["city council train station approval", "rail station council vote"],
    "maxResults": 8
  }'
```

The response contains search results. When ranking is configured, `retrieval.route` explains how the server ordered the articles.

| Route | Meaning |
| :--- | :--- |
| 🟢 `prioritize` | The ranker selected matching articles to move forward. |
| 🔵 `keep_order` | The strongest match fell below the cutoff. |
| 🟠 `unavailable` | The service timed out, was unavailable or returned an invalid response. The original order was preserved. |

### 2. Call the MCP tool

Connect an MCP client to `GET /sse` and use the message endpoint advertised by the server. Call **`search_news`** with a query and an optional result limit.

```json
{
  "name": "search_news",
  "arguments": {
    "query": "city council train station approval",
    "maxResults": 8
  }
}
```

The MCP tool uses the query for ranking. Both interfaces retain the provider's article metadata.

### 3. Supporting endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | Check the Node server |
| `GET` | `/trending` | Retrieve headlines with a fallback list |
| `POST` | `/messages` | Deliver messages for the MCP session |
| `POST` | `/api/gemini` | Forward the browser's model requests using the server's credentials |

---

<a name="security"></a>

## 🛡️ Security & Privacy

- **Credentials** — Keep API keys in the server environment or a local `.env` file. Keep them out of commits, screenshots and benchmark reports.
- **Access** — Restrict the Gemini proxy before exposing the app publicly. The optional ranking service has no built-in authentication. Keep it on a private network.
- **Claim data** — Search terms and claim text can reach external providers. Avoid private or confidential information. The local ranker deletes its temporary collection after each request.

---

<a name="license"></a>

## 📄 License & Author

NewsMate is distributed under the [**MIT License**](LICENSE).

<p align="center">
  Built by <a href="https://github.com/HARSH0177"><strong>Harsh Ambule</strong></a>
  &nbsp;·&nbsp; <a href="https://github.com/HARSH0177/NEWSMATE-v6">NewsMate v6</a>
  &nbsp;·&nbsp; <a href="#top">Back to top ↑</a>
</p>
