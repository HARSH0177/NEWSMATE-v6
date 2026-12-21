![NewsMate | Claim verification and evidence retrieval](assets/hero-banner.svg)

NewsMate checks a claim against news search results. The browser plans queries, reviews the evidence with Gemini and presents a verdict with sources. The same search is available through a REST endpoint and the Model Context Protocol (MCP) tool `search_news`.

**[Run locally](#run-newsmate) · [Enable ranking](retrieval/README.md) · [API](#interfaces) · [Evaluation](#evaluation)**

## How a claim is checked

1. Gemini extracts a claim and proposes search terms.
2. The server searches configured providers in parallel and removes duplicate URLs. The optional ranker can change the order of the results.
3. The browser supplies up to 15 articles to the evidence analysis step. Its corrective RAG checks can change a low-confidence verdict to `UNVERIFIED` when no evidence is found.
4. A final model call writes the report. Check the cited sources before relying on a verdict. A model can give a confident answer even without live evidence.

## Optional semantic ranking

With [the local Python service](retrieval/README.md) enabled, NewsMate compares the claim with the titles and snippets returned by its news providers. MiniLM embeds overlapping passages, ChromaDB retrieves the closest passages and LangGraph chooses whether to move up to three matching articles to the front. All other articles keep their relative order. This can change which sources reach the browser's 15-article analysis window.

The service is **off by default**. The ranker runs after web search. If the strongest match is weak or the service times out, the original search order is preserved. Similarity measures topic overlap. Both a correction and the original story can match the same claim.

[Run the 16-claim retrieval experiment](retrieval/README.md#reproduce-the-retrieval-experiment) to compare source ranking and abstentions. Those synthetic examples are separate from the [40-claim verdict benchmark](eval/README.md). No improvement in verdict accuracy has been established.

## Run NewsMate

Install Node.js 20 or later and use `npm ci` to install dependencies. Set `GEMINI_API_KEY` or `GEMINI_API_KEYS` in the server environment before starting the application. NewsAPI and GNews use `NEWS_API_KEY` and `GNEWS_API_KEY` when configured. Leave secrets out of Git. The [example environment file](.env.example) lists the settings. With Node 20.10 or later, you can load a local `.env` file by starting the server with `node --env-file=.env mcp-server.js`.

```sh
npm ci
npm test
npm start
```

Open [localhost:3000](http://localhost:3000) and enter a claim. The optional Python ranker requires a separate process. See [setup and tests](retrieval/README.md).

## Interfaces

| Interface | Purpose |
| --- | --- |
| `GET /health` | Check the Node process |
| `POST /mcp/search` | Search by `query` or `queries`, with an optional `claim` for ranking |
| `GET /sse` and `POST /messages` | Connect an MCP client and call `search_news` with `query` and optional `maxResults` |
| `POST /api/gemini` | Forward browser model requests using the configured key |
| `GET /trending` | Retrieve headlines with a fallback list |

When ranking is enabled, the search response includes `retrieval.route`. The available values are `prioritize`, `keep_order` and `unavailable`. The API preserves the original provider metadata. Only the order can change. The ranking service is intended for a trusted private network. Protect the model proxy and restrict access before making a deployment public.

## Evaluation

- `npm test` checks JavaScript behavior and uses controlled provider responses. Set `NEWSMATE_TEST_RANKER` to the local service URL for an integration check with real embeddings.
- `python benchmark.py` in `retrieval/` measures document retrieval and routing on fictional examples without Gemini. The cutoff is tuned on ten development claims. Sixteen additional claims are used for testing.
- The separate historical `npm run eval` script uses Gemini and network search. Set `MCP_SERVER_URL` to the full endpoint, for example `http://127.0.0.1:3000/mcp/search`, before running it against your local server. Review the model names, checkpoint and API costs first.

See [retrieval results and failure cases](retrieval/README.md#local-reference-run) for a comparison of two MiniLM models and two chunk sizes.

Read the [original v6 project notes and benchmark](https://github.com/HARSH0177/NEWSMATE-v6/blob/b2de683757feec8f87283470b9ae175bd0628cba/README.md) for historical context.

## License

[MIT](LICENSE) · Harsh Ambule
