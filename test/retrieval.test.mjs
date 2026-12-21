import { test } from 'node:test';
import assert from 'node:assert/strict';
import https from 'node:https';
import { once, EventEmitter } from 'node:events';
import { Readable } from 'node:stream';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { SSEClientTransport } from '@modelcontextprotocol/sdk/client/sse.js';
import { rankEvidence } from '../rank-evidence.js';

const articles = ['Museum hours', 'Central Library', 'Weekend bus fares'].map((title, i) =>
  ({ title, url: 'https://example.org/' + i }));
const baseUrl = 'http://127.0.0.1:8081';
const stub = payload => ({ baseUrl, fetchImpl: async () => Response.json(payload) });

test('disabled ranking keeps the response contract', async () => {
  const out = await rankEvidence('bus', articles, { baseUrl: '', fetchImpl: assert.fail });
  assert.deepEqual(out, { results: articles });
});

test('empty results bypass ranking', async () => {
  const out = await rankEvidence('bus', [], { baseUrl, fetchImpl: assert.fail });
  assert.deepEqual(out.results, []);
});

test('promote only selected sources and keep all other sources in order', async () => {
  const out = await rankEvidence('bus', articles, stub({ route: 'prioritize', promote: [2] }));
  assert.deepEqual(out.results, [articles[2], articles[0], articles[1]]);
  assert.equal(out.retrieval.promoted, 1);
});

test('weak matches preserve order', async () => {
  const out = await rankEvidence('bus', articles, stub({ route: 'keep_order', promote: [] }));
  assert.equal(out.results, articles);
  assert.equal(out.retrieval.route, 'keep_order');
});

test('unknown, duplicate and out-of-range IDs cannot alter results', async () => {
  for (const promote of [[0, 0], [3], [-1], ['0'], [1.5], []]) {
    const out = await rankEvidence('bus', articles, stub({ route: 'prioritize', promote }));
    assert.equal(out.retrieval.route, 'unavailable');
    assert.equal(out.results, articles);
  }
});

test('outages, invalid JSON and timeouts preserve web search', async () => {
  for (const fetchImpl of [
    async () => new Response('', { status: 503 }),
    async () => new Response('invalid'),
    async () => { throw new Error('offline'); },
    async (_, { signal }) => {
      await new Promise(resolve => setTimeout(resolve, 15));
      signal.throwIfAborted();
      return Response.json({ route: 'keep_order', promote: [] });
    },
  ]) {
    const out = await rankEvidence('bus', articles, { baseUrl, fetchImpl, timeoutMs: 2 });
    assert.equal(out.retrieval.route, 'unavailable');
    assert.equal(out.results, articles);
  }
});

test('REST and MCP use the same ranking decision', { timeout: 30000 }, async t => {
  const old = process.env.NEWSMATE_RETRIEVAL_URL;
  const live = process.env.NEWSMATE_TEST_RANKER;
  process.env.NEWSMATE_RETRIEVAL_URL = live || baseUrl;
  t.after(() => {
    if (old === undefined) delete process.env.NEWSMATE_RETRIEVAL_URL;
    else process.env.NEWSMATE_RETRIEVAL_URL = old;
  });
  const xml = articles.map(x => '<item><title>' + x.title + '</title><link>' + x.url + '</link></item>').join('');
  t.mock.method(https, 'get', (url, options, cb) => {
    const stream = Readable.from([url.includes('news.google.com') ? xml : '{}']);
    stream.statusCode = 200;
    const req = new EventEmitter();
    req.setTimeout = () => {};
    queueMicrotask(() => cb(stream));
    return req;
  });
  const calls = [];
  if (!live) {
    const originalFetch = globalThis.fetch;
    t.mock.method(globalThis, 'fetch', async (url, options) => {
      if (String(url) !== baseUrl + '/rank') return originalFetch(url, options);
      calls.push(JSON.parse(options.body));
      return Response.json({ route: 'prioritize', promote: [2] });
    });
  }
  const { default: app } = await import('../mcp-server.js');
  const server = app.listen(0, '127.0.0.1');
  t.after(() => { server.closeAllConnections(); server.close(); });
  await once(server, 'listening');
  const host = 'http://127.0.0.1:' + server.address().port;
  const claim = 'Weekend bus fares';
  const request = body => fetch(host + '/mcp/search', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  assert.equal((await request({ queries: [5, '  '] })).status, 400);
  const rest = await (await request({ claim, queries: ['fares', 'public transit'] })).json();
  assert.equal(rest.retrieval.route, 'prioritize');
  assert.equal(rest.count, 3);
  assert.equal(rest.results[0].url, articles[2].url);
  const client = new Client({ name: 'newsmate-test', version: '1.0.0' });
  try {
    await client.connect(new SSEClientTransport(new URL(host + '/sse')));
    const result = await client.callTool({ name: 'search_news', arguments: { query: claim } });
    assert.deepEqual(JSON.parse(result.content[0].text), rest);
    if (!live) {
      assert.deepEqual(calls.map(x => x.claim), [claim, claim]);
      assert.equal(calls[0].documents.length, 3);
      assert.ok(!JSON.stringify(calls).includes('https://'));
    }
  } finally {
    await client.close();
  }
  delete process.env.NEWSMATE_RETRIEVAL_URL;
  const plain = await (await request({ query: 'fares' })).json();
  assert.equal(plain.results[0].url, articles[0].url);
  assert.ok(!('retrieval' in plain));
});
