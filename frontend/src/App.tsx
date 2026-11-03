import { useState } from 'react'
import { ask, type AskResponse, type Details, type Source } from './api'

export default function App() {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState<AskResponse | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [active, setActive] = useState<number | null>(null)
  const [showDetails, setShowDetails] = useState(() => readFlag('showDetails'))

  function toggleDetails(on: boolean) {
    setShowDetails(on)
    writeFlag('showDetails', on)
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    if (!question.trim() || loading) return
    setLoading(true)
    setError('')
    setResult(null)
    setActive(null)
    try {
      setResult(await ask(question))
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setLoading(false)
    }
  }

  function showSource(n: number) {
    setActive(n)
    document.getElementById(`source-${n}`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }

  return (
    <main>
      <header>
        <h1>Gesetze fragen</h1>
        <label className="toggle">
          <input type="checkbox" checked={showDetails} onChange={(e) => toggleDetails(e.target.checked)} />
          Details
        </label>
      </header>
      <form onSubmit={submit}>
        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && submit(e)}
          placeholder="z. B. Wann kann ein Arbeitgeber fristlos kündigen?"
          rows={3}
        />
        <button disabled={loading || !question.trim()}>{loading ? 'Suche …' : 'Fragen'}</button>
      </form>

      {loading && <p className="muted">Quellen suchen und Antwort erzeugen (lokal ca. 15–30 s) …</p>}
      {error && <p className="error">Fehler: {error}</p>}

      {result && (
        <>
          <section className={result.no_answer ? 'answer no-answer' : 'answer'}>
            <AnswerText text={result.answer} onCite={showSource} />
          </section>
          {showDetails && <DetailsPanel details={result.details} topScore={result.sources[0]?.score} />}
          <h2>Quellen</h2>
          <ol className="sources">
            {result.sources.map((s) => (
              <SourceItem
                key={s.n}
                source={s}
                active={active === s.n}
                showScore={showDetails}
                onToggle={() => setActive(active === s.n ? null : s.n)}
              />
            ))}
          </ol>
        </>
      )}
    </main>
  )
}

/** Answer text with every "[n]" turned into a button that jumps to source n. */
function AnswerText({ text, onCite }: { text: string; onCite: (n: number) => void }) {
  return (
    <p>
      {text.split(/(\[\d+\])/).map((part, i) => {
        const m = part.match(/^\[(\d+)\]$/)
        return m ? (
          <button key={i} className="cite" onClick={() => onCite(Number(m[1]))}>
            {m[1]}
          </button>
        ) : (
          part
        )
      })}
    </p>
  )
}

function SourceItem({
  source: s,
  active,
  showScore,
  onToggle,
}: {
  source: Source
  active: boolean
  showScore: boolean
  onToggle: () => void
}) {
  const label = `${s.law} ${s.section}${s.absatz ? ` Abs. ${s.absatz}` : ''}`
  return (
    <li id={`source-${s.n}`} className={active ? 'active' : ''}>
      <div className="source-head" onClick={onToggle}>
        <span className="num">[{s.n}]</span>
        {showScore && <span className="score">{s.score.toFixed(3)}</span>}
        <strong>{label}</strong> {s.title}
        {s.cited && <span className="badge">zitiert</span>}
      </div>
      {active && (
        <div className="source-body">
          <p>{s.content}</p>
          <a href={s.url} target="_blank" rel="noreferrer">
            Amtlicher Text auf gesetze-im-internet.de ↗
          </a>
        </div>
      )}
    </li>
  )
}

/** What happened behind the answer: gate decision, models, time per stage, tokens. */
function DetailsPanel({ details: d, topScore }: { details: Details; topScore?: number }) {
  const total = Object.values(d.timings).reduce((a, b) => a + b, 0)
  return (
    <section className="details">
      <dl>
        <dt>Relevanz-Gate</dt>
        <dd>
          {d.gated ? 'gestoppt – LLM nicht aufgerufen' : 'bestanden – LLM aufgerufen'} (bester Score{' '}
          {topScore?.toFixed(3) ?? '–'}, Schwelle {d.threshold})
        </dd>
        <dt>Pipeline</dt>
        <dd>
          Hybrid-Suche ({d.candidates} Kandidaten) → {d.reranker} → {d.gated ? 'Gate' : d.llm}
        </dd>
        <dt>Zeit</dt>
        <dd>
          {Object.entries(d.timings)
            .map(([stage, sec]) => `${stage} ${sec.toFixed(1)} s`)
            .join(' · ')}{' '}
          (gesamt {total.toFixed(1)} s)
        </dd>
        {d.usage.prompt_tokens !== undefined && (
          <>
            <dt>Tokens</dt>
            <dd>
              {d.usage.prompt_tokens} Prompt · {d.usage.completion_tokens} Antwort
            </dd>
          </>
        )}
      </dl>
    </section>
  )
}

// localStorage can throw (private mode, blocked storage); the toggle then just isn't remembered.
function readFlag(key: string): boolean {
  try {
    return localStorage.getItem(key) === '1'
  } catch {
    return false
  }
}

function writeFlag(key: string, on: boolean) {
  try {
    localStorage.setItem(key, on ? '1' : '0')
  } catch {
    // ignore
  }
}
