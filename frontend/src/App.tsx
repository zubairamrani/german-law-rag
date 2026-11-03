import { useEffect, useState } from 'react'
import {
  ask,
  askStream,
  getDocuments,
  getMe,
  login,
  logout,
  type AskResponse,
  type Details,
  type Documents,
  type Me,
  type Source,
  type StreamEvent,
} from './api'
import { DocumentsPanel } from './DocumentsPanel'
import { EXAMPLES, type Example } from './examples'

export default function App() {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState<AskResponse | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [active, setActive] = useState<number | null>(null)
  const [showDetails, setShowDetails] = useState(() => readFlag('showDetails'))
  const [useReranker, setUseReranker] = useState(() => readFlag('useReranker', true))
  const [streaming, setStreaming] = useState(() => readFlag('streaming', true))
  // Where a streamed answer is: waiting for sources, waiting for the LLM, thinking, writing.
  const [phase, setPhase] = useState<'search' | 'llm' | 'thinking' | 'writing'>('search')
  const [me, setMe] = useState<Me | null>(null)
  const [docs, setDocs] = useState<Documents | null>(null)
  const [example, setExample] = useState<Example | null>(null)

  // Also fetches the CSRF cookie that every POST needs.
  useEffect(() => {
    getMe().then(setMe, showError)
  }, [])

  // What's visible depends on who is logged in, so reload the panel on every user switch.
  useEffect(() => {
    if (me) getDocuments().then(setDocs, showError)
  }, [me])

  // Seconds counter while waiting: answers take 30-60 s locally.
  useEffect(() => {
    if (!loading) return
    const started = Date.now()
    const id = setInterval(() => setElapsed(Math.round((Date.now() - started) / 1000)), 1000)
    return () => clearInterval(id)
  }, [loading])

  function showError(err: unknown) {
    setError(err instanceof Error ? err.message : String(err))
  }

  function toggleDetails(on: boolean) {
    setShowDetails(on)
    writeFlag('showDetails', on)
  }

  function toggleReranker(on: boolean) {
    setUseReranker(on)
    writeFlag('useReranker', on)
  }

  function toggleStreaming(on: boolean) {
    setStreaming(on)
    writeFlag('streaming', on)
  }

  function onStreamEvent(e: StreamEvent) {
    switch (e.type) {
      case 'sources':
        setResult({ answer: '', no_answer: false, details: e.details, sources: e.sources })
        setPhase('llm')
        break
      case 'thinking':
        setPhase('thinking')
        break
      case 'delta':
        setPhase('writing')
        setResult((r) => r && { ...r, answer: r.answer + e.text })
        break
      case 'done':
        // Citations are only final now: mark which sources the answer actually cites.
        setResult(
          (r) =>
            r && {
              answer: e.answer,
              no_answer: e.no_answer,
              details: e.details,
              sources: r.sources.map((s) => ({ ...s, cited: e.cited.includes(s.n) })),
            },
        )
        break
      case 'error':
        throw new Error(e.message)
    }
  }

  async function switchUser(username: string) {
    setResult(null)
    setError('')
    try {
      setMe(username ? await login(username) : await logout())
    } catch (err) {
      showError(err)
    }
  }

  async function run(q: string) {
    if (!q.trim() || loading) return
    setLoading(true)
    setElapsed(0)
    setError('')
    setResult(null)
    setActive(null)
    setPhase('search')
    try {
      if (streaming) await askStream(q, useReranker, onStreamEvent)
      else setResult(await ask(q, useReranker))
    } catch (err) {
      showError(err)
    } finally {
      setLoading(false)
    }
  }

  function runExample(ex: Example) {
    setQuestion(ex.question)
    setExample(ex)
    run(ex.question)
  }

  function showSource(n: number) {
    setActive(n)
    document.getElementById(`source-${n}`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }

  return (
    <div className="page">
      <header>
        <h1>Gesetze fragen</h1>
        <div className="controls">
          {me && (
            <label className="toggle" title="Bestimmt, welche Mandatsdokumente durchsucht werden.">
              Nutzer
              <select value={me.user ?? ''} disabled={loading} onChange={(e) => switchUser(e.target.value)}>
                <option value="">nicht angemeldet</option>
                {me.demo_users.map((u) => (
                  <option key={u} value={u}>
                    {u}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label className="toggle" title="Aus: schneller (~25 s weniger auf CPU), aber schlechteres Ranking und kein Relevanz-Gate.">
            <input
              type="checkbox"
              checked={useReranker}
              disabled={loading}
              onChange={(e) => toggleReranker(e.target.checked)}
            />
            Reranker
          </label>
          <label className="toggle" title="An: Quellen und Antworttext erscheinen, sobald sie da sind. Gesamtzeit gleich.">
            <input
              type="checkbox"
              checked={streaming}
              disabled={loading}
              onChange={(e) => toggleStreaming(e.target.checked)}
            />
            Streaming
          </label>
          <label className="toggle">
            <input type="checkbox" checked={showDetails} onChange={(e) => toggleDetails(e.target.checked)} />
            Details
          </label>
        </div>
      </header>

      <div className="layout">
        <main>
          {me && (
            <p className="muted scope">
              {me.user ? `Angemeldet als ${me.user}` : 'Nicht angemeldet'} · durchsucht: öffentliche Gesetze
              {me.matters.length > 0 && <> + {me.matters.join(', ')}</>}
            </p>
          )}

          <div className="examples">
            {EXAMPLES.map((ex) => (
              <button key={ex.label} className="chip" disabled={loading} title={ex.question} onClick={() => runExample(ex)}>
                {ex.label}
              </button>
            ))}
          </div>
          {example && example.question === question && <p className="hint">Zeigt: {example.shows}</p>}

          <form
            onSubmit={(e) => {
              e.preventDefault()
              run(question)
            }}
          >
            <textarea
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  run(question)
                }
              }}
              placeholder="Eigene Frage, z. B. Wann kann ein Arbeitgeber fristlos kündigen?"
              rows={3}
            />
            <button disabled={loading || !question.trim()}>{loading ? 'Suche …' : 'Fragen'}</button>
          </form>

          {loading && !(streaming && phase === 'writing') && (
            <p className="muted">
              {!streaming || phase === 'search'
                ? `${useReranker ? 'Hybrid-Suche → Reranker' : 'Hybrid-Suche'}${streaming ? '' : ' → LLM'}`
                : phase === 'thinking'
                  ? 'Modell denkt nach'
                  : 'Quellen gefunden, LLM startet'}{' '}
              … {elapsed} s
            </p>
          )}
          {error && <p className="error">Fehler: {error}</p>}

          {result && (
            <>
              {result.details.confidence === 'low' && !result.no_answer && (
                <p className="uncertain">
                  ⚠ Unsichere Quellenlage: Die gefundenen Quellen passen nur schwach zur Frage. Zitate besonders
                  sorgfältig prüfen.
                </p>
              )}
              <section className={result.no_answer ? 'answer no-answer' : 'answer'}>
                <AnswerText text={result.answer} onCite={showSource} typing={loading && streaming} />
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

        <DocumentsPanel docs={docs} />
      </div>
    </div>
  )
}

/** Answer text: "[n]" becomes a button that jumps to source n, "**x**" becomes bold. */
function AnswerText({ text, onCite, typing }: { text: string; onCite: (n: number) => void; typing: boolean }) {
  return (
    <p>
      {text.split(/(\[\d+\]|\*\*[^*]+\*\*)/).map((part, i) => {
        const cite = part.match(/^\[(\d+)\]$/)
        if (cite) {
          return (
            <button key={i} className="cite" onClick={() => onCite(Number(cite[1]))}>
              {cite[1]}
            </button>
          )
        }
        const bold = part.match(/^\*\*([^*]+)\*\*$/)
        return bold ? <strong key={i}>{bold[1]}</strong> : part
      })}
      {typing && <span className="cursor">▍</span>}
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
        {showScore && s.score !== null && <span className="score">{s.score.toFixed(3)}</span>}
        <strong>{label}</strong> {s.title}
        {s.matter && <span className="badge matter">Mandat {s.matter}</span>}
        {s.cited && <span className="badge">zitiert</span>}
      </div>
      {active && (
        <div className="source-body">
          <p>{s.content}</p>
          {s.url && (
            <a href={s.url} target="_blank" rel="noreferrer">
              Amtlicher Text auf gesetze-im-internet.de ↗
            </a>
          )}
        </div>
      )}
    </li>
  )
}

const CONFIDENCE_LABEL: Record<Details['confidence'], string> = {
  none: 'gestoppt, LLM nicht aufgerufen',
  low: 'unsicher, LLM aufgerufen',
  high: 'sicher, LLM aufgerufen',
  unknown: 'aus – ohne Reranker gibt es keinen kalibrierten Score, nur die NO_ANSWER-Regel im Prompt schützt',
}

/** What happened behind the answer: gate decision, models, time per stage, tokens. */
function DetailsPanel({ details: d, topScore }: { details: Details; topScore?: number | null }) {
  const total = Object.values(d.timings).reduce((a, b) => a + b, 0)
  return (
    <section className="details">
      <dl>
        <dt>Relevanz-Gate</dt>
        <dd>
          {CONFIDENCE_LABEL[d.confidence]}
          {d.reranker && (
            <>
              {' '}
              – bester Score {topScore?.toFixed(3) ?? '–'} (Stopp unter {d.stop_threshold}, sicher ab{' '}
              {d.confident_threshold})
            </>
          )}
        </dd>
        <dt>Pipeline</dt>
        <dd>
          Hybrid-Suche ({d.candidates} {d.reranker ? 'Kandidaten' : 'Quellen'}) →{' '}
          {d.reranker ? `${d.reranker} → ` : ''}
          {d.confidence === 'none' ? 'Gate' : d.llm}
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
function readFlag(key: string, fallback = false): boolean {
  try {
    const value = localStorage.getItem(key)
    return value === null ? fallback : value === '1'
  } catch {
    return fallback
  }
}

function writeFlag(key: string, on: boolean) {
  try {
    localStorage.setItem(key, on ? '1' : '0')
  } catch {
    // ignore
  }
}
