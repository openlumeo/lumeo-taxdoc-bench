// kyotofin classifier, vendor code unmodified, on our page texts. Reads JSONL {id, text} from argv[2], writes JSONL.
// Model pinned via jevBackend({model}) (argv[3]); the vendor default is the alias jev-latest.
// "as published": classifyPage's form (best() skips not_in_this_list).
// "rejection enabled (our modification)": argmax of the returned form probabilities over all options, including
// not_in_this_list. Both come from the same API call, so the variant adds no cost.
import { readFile } from 'node:fs/promises'
import { join } from 'node:path'
import { classifyPage, firstListCriteria, isCoverSheet, jevBackend, linesOf, type Criteria } from '../../vendor/tax-doc-classifier/src/index.ts'

const [inPath, model] = [process.argv[2], process.argv[3] ?? 'jev-1.13.0']
const root = new URL('../..', import.meta.url).pathname
const criteria = JSON.parse(await readFile(join(root, 'vendor/tax-doc-classifier/data/criteria.json'), 'utf8')) as Criteria
const firstList = firstListCriteria(criteria)
const backend = jevBackend({ model })
const items = (await readFile(inPath, 'utf8')).split('\n').filter(Boolean).map((l) => JSON.parse(l))
for (const it of items) {
  const lines = linesOf(it.text)
  if (isCoverSheet(lines)) { console.log(JSON.stringify({ id: it.id, skipped: 'cover_sheet' })); continue }
  const t0 = Date.now()
  try {
    const r = await classifyPage(lines, { backend, criteria, firstList })
    const probs = r.probabilities.form ?? {}
    const argmax = Object.entries(probs).sort((a, b) => b[1] - a[1])[0]
    console.log(JSON.stringify({ id: it.id, published: r.form, published_confidence: r.formConfidence, gated: r.gated,
      kind: r.kind, rejection: argmax ? argmax[0] : r.form, rejection_p: argmax ? argmax[1] : null,
      input_tokens: r.inputTokens, calls: r.calls, latency_ms: Date.now() - t0 }))
  } catch (e) {
    console.log(JSON.stringify({ id: it.id, error: String(e) }))
  }
}
