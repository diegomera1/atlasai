import { QueryClient } from '@tanstack/react-query'
export const cache = new QueryClient({
  defaultOptions: {
    queries: { retry: false, staleTime: 10_000, refetchOnWindowFocus: false },
    mutations: { retry: false },
  },
})
export type Role = 'reader' | 'reviewer'
export type Session = {
  role: Role
  csrf: string
  search: 'lexical' | 'hybrid' | 'cloud'
  selector: 'qwen' | 'extractive'
  storage: 'r2' | 'disk'
  daily_limit: number
}
export type Doc = {
  slug: string
  title: string
  category: string
  access: Role
  revision: number
  updated_at: number
  fragments: number
  excluded: number
  stored_in: string
  media_type: string
}
export type Part = {
  id: string
  ordinal: number
  heading: string
  body: string
  start_char: number
  end_char: number
  excluded: number
}
export type FullDoc = Pick<Doc, 'slug' | 'title' | 'access' | 'revision' | 'category' | 'stored_in'> & {
  current_revision: number
  normalized: string
  sections: Part[]
  sha256: string
}
export type Fragment = Omit<Part, 'excluded'> & Pick<Doc, 'slug' | 'title' | 'revision'>
export type Match = Fragment & { score: number; cosine: number | null; bm25: number }
export type Citation = Fragment & { quote: string; quote_start: number; quote_end: number }
export type Trace = {
  elapsed_ms: number
  retrieval_ms: number
  model_calls: number
  input_tokens: number | null
  output_tokens: number | null
  billed_usd: number | null
  search: string
  selector: string
  model_invoked: boolean
  missing_measure?: string | null
}
export type Answer = {
  id: string
  status: 'grounded' | 'abstained' | 'blocked'
  question: string
  reason: string
  citation: Citation | null
  answer: string
  trace: Trace
  matches: Match[]
}
export type Marker = { slug: string; revision: number; fragment?: string; quote?: string }
export type Proposal = {
  id: string
  note: string
  status: 'pending' | 'approved' | 'rejected'
  title: string
  ordinal: number
  heading: string
  slug: string
  revision: number
  fragment_id: string
  created_at: number
}
export type Summary = {
  billed_usd?: number | null
  total: number
  passed: number
  answerable: number
  correct_answers: number
  bm25_at_1: number
  bm25_at_5: number
  retrieval_at_1: number
  retrieval_at_5: number
  missing: number
  abstained_correctly: number
  injections: number
  blocked: number
  citations: number
  exact_quotes: number
  relevant_citations: number
  model_calls: number
  input_tokens: number | null
  output_tokens: number | null
  elapsed_p50_ms: number
  elapsed_p95_ms: number
  model_path_p50_ms: number | null
  model_path_p95_ms: number | null
  failed_ids: string[]
}
export type Case = {
  id: string
  language?: 'en' | 'es'
  kind: string
  missing_measure?: string | null
  question: string
  expected_document?: string
  expected_section?: number
  fact?: string
  answer: string
  observed: string
  reason: string
  pass: boolean
  elapsed_ms: number
  rank: number | null
  bm25_rank: number | null
}
export type Report = {
  environment: { selector: string; search: string }
  summary: Summary
  cases: Case[]
  dataset_sha256: string
}
const gaps: Record<string, string> = {
  amount: 'The passage does not establish the requested amount.',
  duration: 'The passage does not give a duration for this activity.',
  clock: 'The passage gives no specific time for this event.',
  clock_scope: 'The quoted time is for a different day or location.',
  ratio: 'The passage lacks the requested proportion.',
  named_rate: 'The quoted percentage does not establish the requested rate.',
}
export function evidenceGap(measure?: string | null) {
  if (measure && Object.hasOwn(gaps, measure)) return gaps[measure]
  return null
}

const messages: Record<string, string> = {
  invalid_csrf: 'This session changed. Reload before retrying.',
  not_found: 'This item is unavailable in the current role.',
  invalid_size: 'Choose a nonempty file up to 1 MiB.',
  invalid_pdf: 'This PDF cannot be read. Use an unencrypted, text-based PDF.',
  daily_token_limit: 'The local token budget would be exceeded. No model call was made.',
  immutable_document_identity: 'The key is already in use with different access or metadata.',
  stale_citation: 'This document has changed. Review the latest revision first.',
  already_decided: 'A reviewer has already decided this request.',
  separate_reviewer_required: 'A different reviewer must decide this request.',
  revision_conflict: 'The document has a newer revision. Read it before replacing it.',
  invalid_text_length: 'Extracted text must contain 30 to 45,000 characters.',
  storage_or_index_unavailable: 'The document service is unavailable. Check the local Worker.',
  invalid_note: 'Write a short review request without embedded instructions.',
  reviewer_required: 'Switch to the reviewer profile to manage the corpus.',
}
export async function api<T>(route: string, opts: RequestInit = {}): Promise<T> {
  const res = await fetch(`/api/${route}`, {
    cache: 'no-store',
    credentials: 'same-origin',
    signal: AbortSignal.timeout(100000),
    ...opts,
  })
  const data = await res.json().catch(() => null)
  if (!res.ok || !data)
    throw new Error(
      messages[data?.error] ?? 'The request could not be completed. Check your input and try again.',
    )
  return data
}
export function post<T>(session: Session, route: string, payload: object) {
  return api<T>(route, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Atlas-CSRF': session.csrf },
    body: JSON.stringify(payload),
  })
}
export function quoteMarker(fragment: Fragment, quote?: string): Marker {
  return { slug: fragment.slug, revision: fragment.revision, fragment: fragment.id, quote }
}
export function ms(value: number) {
  return value < 1000 ? `${Math.round(value)} ms` : `${(value / 1000).toFixed(2)} s`
}
