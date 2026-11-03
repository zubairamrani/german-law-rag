export type Source = {
  n: number
  cited: boolean
  law: string
  section: string
  absatz: string
  title: string
  content: string
  url: string
}

export type AskResponse = {
  answer: string
  no_answer: boolean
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
