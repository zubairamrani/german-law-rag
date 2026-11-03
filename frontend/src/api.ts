export type Source = {
  n: number
  cited: boolean
  score: number // reranker relevance, 0..1
  law: string
  section: string
  absatz: string
  title: string
  content: string
  url: string
}

export type Details = {
  gated: boolean // true = relevance gate answered without calling the LLM
  threshold: number
  candidates: number
  reranker: string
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

export async function ask(question: string): Promise<AskResponse> {
  const res = await fetch('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  })
  const data = await res.json()
  if (!res.ok) throw new Error(data.error ?? `HTTP ${res.status}`)
  return data
}
