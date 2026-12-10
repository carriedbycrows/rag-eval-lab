// Rank the chunks for one question with HebbMesh; print chunk ids, best first, as JSON.
// Usage: node tools/hebbmesh/retrieve.mjs <hebbmesh dir> <question> < chunks.jsonl
//
// Feeds the chunks to HebbMesh the way its own LoCoMo benchmark feeds dialogue
// turns (bench/benchmark_v1.7.mjs): one milestone line per chunk, the regulation
// as the "session", the same compile options, and learning off (reinforce: false).
// No HebbMesh setting is tuned for this corpus.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [engineDir, question] = process.argv.slice(2);
if (!engineDir || question === undefined) {
  console.error('usage: retrieve.mjs <hebbmesh dir> <question> < chunks.jsonl');
  process.exit(2);
}
const engineUrl = pathToFileURL(path.join(engineDir, 'src', 'engine_v1.7.mjs')).href;
const { compileNetwork, activateNetworkInMemory } = await import(engineUrl);

const chunks = fs
  .readFileSync(0, 'utf8')
  .split('\n')
  .filter((line) => line.trim())
  .map((line) => JSON.parse(line));

const lines = ['# AFS chunks\n'];
for (const c of chunks) {
  const text = c.text.replace(/\|/g, '/').replace(/\r?\n/g, ' ');
  lines.push(`- [${c.id}] ${text} | session: ${c.doc}`);
}

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rag-eval-lab-hebbmesh-'));
try {
  fs.writeFileSync(path.join(dir, 'milestones.md'), lines.join('\n'), 'utf8');
  const net = compileNetwork(dir, {
    fresh: true,
    noPersist: true,
    linkTemporalNext: true,
    temporalNextWeight: 0.72,
    buildPmi: true,
  });
  const res = activateNetworkInMemory(net, question, { topK: 10, reinforce: false });
  // Milestone codes are HITO-1, HITO-2, ... in line order.
  const ids = res.winners.map((w) => chunks[Number(w.code.slice('HITO-'.length)) - 1].id);
  console.log(JSON.stringify(ids));
} finally {
  fs.rmSync(dir, { recursive: true, force: true });
}
