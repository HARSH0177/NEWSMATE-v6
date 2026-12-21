'use strict';

// A sidecar may prioritize existing results. It cannot supply URLs, text or verdicts.
const { z } = require('zod');
const ranking = z.discriminatedUnion('route', [
  z.object({ route: z.literal('keep_order'), promote: z.array(z.number()).length(0) }),
  z.object({ route: z.literal('prioritize'), promote: z.array(z.number().int().nonnegative()).min(1).max(3) }),
]);

async function rankEvidence(claim, articles, {
  baseUrl = process.env.NEWSMATE_RETRIEVAL_URL,
  fetchImpl = globalThis.fetch,
  timeoutMs = 3000,
} = {}) {
  const unchanged = route => ({ results: articles, ...(route && { retrieval: { route } }) });
  if (!baseUrl) return unchanged();
  if (!articles.length || typeof claim !== 'string' || !claim.trim()) return unchanged('keep_order');

  try {
    const documents = articles.map(({ title, description }) =>
      [title, description].filter(Boolean).join(' ').trim().slice(0, 1600));
    const response = await fetchImpl(new URL('/rank', baseUrl), {
      method: 'POST',
      redirect: 'error',
      signal: AbortSignal.timeout(timeoutMs),
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ claim: claim.trim().slice(0, 1600), documents }),
    });
    if (!response.ok) return unchanged('unavailable');
    const { route, promote } = ranking.parse(await response.json());
    if (route === 'keep_order') return unchanged(route);
    const selected = new Set(promote);
    if (selected.size !== promote.length || promote.some(i => i >= articles.length)) {
      return unchanged('unavailable');
    }
    return {
      results: [...promote.map(i => articles[i]), ...articles.filter((_, i) => !selected.has(i))],
      retrieval: { route, promoted: promote.length },
    };
  } catch {
    // A timeout or malformed response must not turn live results into an empty search.
    return unchanged('unavailable');
  }
}

module.exports = { rankEvidence };
