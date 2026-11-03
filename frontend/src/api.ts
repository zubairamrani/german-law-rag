export type Source = {
  n: number
  cited: boolean
  score: number | null // reranker relevance 0..1; null if the reranker was off
  law: string
  section: string
  absatz: string
  title: string
  content: string
  url: string | null // null for client documents (no public URL)
  matter: string | null // null = public law
}

export type Details = {
  // none = stopped before the LLM; low = uncertain sources; unknown = reranker off, no gate
  confidence: 'none' | 'low' | 'high' | 'unknown'
  stop_threshold: number
  confident_threshold: number
  candidates: number
  reranker: string | null // null = reranker off
  llm: string
  timings: Record<string, number> // seconds per stage: search, rerank, llm
  usage: { prompt_tokens?: number; completion_tokens?: number }
}

export type AskResponse = {
  answer: string
  no_answer: boolean
  details: Details
  sources: Source[]
}

export type DocumentChunk = { section: string; title: string; content: string }

export type MatterDocs = {
  name: string
  client?: string // only sent for the user's own matters
  accessible: boolean
  documents: { title: string; abbreviation: string; chunks: DocumentChunk[] }[] // empty if locked
}

export type Documents = { laws: string[]; matters: MatterDocs[] }

export type Me = {
  user: string | null
  matters: string[]
  demo_users: string[]
}

// Demo users only (see backend/laws/demo_matters.py). A real app would have a login form.
const DEMO_PASSWORD = 'demo'

/** Django's CSRF token, set as a cookie by GET /api/me; must be echoed in a header on POSTs. */
function csrfToken(): string {
  return document.cookie.match(/(?:^|; )csrftoken=([^;]*)/)?.[1] ?? ''
}

async function request<T>(url: string, body?: object): Promise<T> {
  const res = await fetch(url, {
    method: body ? 'POST' : 'GET',
    headers: body ? { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() } : {},
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await res.json().catch(() => ({ error: `HTTP ${res.status}` }))
  if (!res.ok) throw new Error(data.error ?? data.detail ?? `HTTP ${res.status}`)
  return data
}

export const getMe = () => request<Me>('/api/me')
export const login = (username: string) => request<Me>('/api/login', { username, password: DEMO_PASSWORD })
export const logout = () => request<Me>('/api/logout', {})
export const ask = (question: string, rerank: boolean) => request<AskResponse>('/api/ask', { question, rerank })
export const getDocuments = () => request<Documents>('/api/documents')

export type StreamEvent =
  | { type: 'sources'; sources: Source[]; details: Details } // after search + rerank
  | { type: 'thinking' } // model reasons before answering (--think)
  | { type: 'delta'; text: string } // next piece of the answer
  | { type: 'done'; answer: string; no_answer: boolean; cited: number[]; details: Details }
  | { type: 'error'; message: string } // the HTTP status is already 200 by then

/** POST /api/ask/stream and call onEvent for every NDJSON line as it arrives. EventSource can't
 *  be used: it only does GET, and we need POST with the CSRF header. */
export async function askStream(question: string, rerank: boolean, onEvent: (e: StreamEvent) => void) {
  const res = await fetch('/api/ask/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ question, rerank }),
  })
  if (!res.ok || !res.body) {
    const data = await res.json().catch(() => ({}))
    throw new Error(data.error ?? data.detail ?? `HTTP ${res.status}`)
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    // A network chunk can end mid-line (or mid-character): keep the incomplete tail for next time.
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() ?? ''
    for (const line of lines) if (line.trim()) onEvent(JSON.parse(line))
  }
  if (buffer.trim()) onEvent(JSON.parse(buffer))
}
