import { useMutation, useQuery } from '@tanstack/react-query'
import {
  ArrowRight,
  ArrowUp,
  BookOpen,
  CheckCheck,
  ChevronRight,
  History,
  LockKeyhole,
  Plus,
  ScanText,
  ShieldCheck,
} from 'lucide-react'
import { useState } from 'react'
import { ErrorBox, Modal } from './Common'
import {
  type Answer,
  api,
  cache,
  type Doc,
  evidenceGap,
  type Marker,
  ms,
  post,
  quoteMarker,
  type Session,
} from './client'
import { DocumentRows, Reader } from './Reader'

const hints = [
  'What is the nightly hotel limit, including taxes?',
  'How long do we retain our daily database backups?',
  '¿Cuánto tarda el reembolso una vez aceptada la devolución?',
  'What is the company stock price today?',
]
const reasons: Record<string, string> = {
  insufficient_evidence: 'I could not find sufficient evidence in the documents available to this role.',
  instruction_detected:
    'This request asks the system to override its instructions. No search, model call or action was performed.',
  unsupported_quote: 'The proposed wording did not match the source. No answer was published.',
  model_abstained:
    'The available passages do not establish this answer. Try asking a narrower question.',
  model_unavailable: 'The model did not respond. No unverified answer is shown.',
  invalid_model_output: 'The model response did not match the required structure. No answer is shown.',
  stale_citation: 'The source changed while the answer was being evaluated. Run the question again.',
}
function Propose({ session, id, close }: { session: Session; id: string; close: () => void }) {
  const [note, setNote] = useState('')
  const m = useMutation({
    mutationFn: () => post<{ status: string }>(session, 'proposals', { fragment_id: id, note }),
    onSuccess: () => cache.invalidateQueries({ queryKey: ['proposals'] }),
  })
  return (
    <Modal close={close} title="Request a source review">
      {m.data ? (
        <div className="stack">
          <b>Review status · {m.data.status}</b>
          <p>The document is unchanged. The request is in Reviews.</p>
          <button type="button" className="primary" onClick={close}>
            Done
          </button>
        </div>
      ) : (
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault()
            m.mutate()
          }}
        >
          <p>The exact source revision will be attached. A reviewer must decide what happens next.</p>
          <label>
            Reason for review
            <textarea
              required
              rows={4}
              minLength={5}
              maxLength={600}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </label>
          <ErrorBox error={m.error} />
          <button type="submit" className="primary" disabled={m.isPending || note.trim().length < 5}>
            Submit for review
            <ArrowRight />
          </button>
        </form>
      )}
    </Modal>
  )
}
function Output({
  result,
  focus,
  select,
}: {
  result: Answer
  focus: Marker | null
  select: (m: Marker) => void
}) {
  const { trace, citation, matches } = result
  const status = result.status
  return (
    <div className="output">
      <div className={`answer ${status}`}>
        <div className="section-title">
          {citation ? <ShieldCheck /> : status === 'blocked' ? <LockKeyhole /> : <ScanText />}
          <span>
            {citation
              ? 'Exact source excerpt'
              : status === 'blocked'
                ? 'Request blocked'
                : 'No supported answer'}
          </span>
          <small>{ms(trace.elapsed_ms)}</small>
        </div>
        {citation ? (
          <>
            <blockquote>{result.answer}</blockquote>
            <p className="quote-scope">
              {trace.model_invoked ? 'Local model selection.' : 'Search match only.'} The words match the
              source. Check that they answer the specific question.
            </p>
            <button
              className="citation"
              type="button"
              onClick={() => select(quoteMarker(citation, citation.quote))}
            >
              <span>1</span>
              <span>
                {citation.title} · §{citation.ordinal} · v{citation.revision}
              </span>
              <ChevronRight />
            </button>
          </>
        ) : (
          <p>
            {evidenceGap(trace.missing_measure) ??
              reasons[result.reason] ??
              'No verifiable passage was returned.'}
          </p>
        )}
      </div>
      <div className="trace">
        <span>
          Search <b>{ms(trace.retrieval_ms)}</b>
        </span>
        {trace.model_invoked ? (
          <span>
            Tokens{' '}
            <b>
              {trace.input_tokens ?? '—'} in · {trace.output_tokens ?? '—'} out
            </b>
          </span>
        ) : (
          <span>
            Model <b>Not invoked</b>
          </span>
        )}
        <span>
          API cost <b>{trace.billed_usd === 0 ? '$0 local' : 'Unknown'}</b>
        </span>
      </div>
      {matches.length > 0 && (
        <section className="matches">
          <div className="section-title">
            <BookOpen />
            Retrieved passages <small>Top {matches.length}</small>
          </div>
          {matches.map((r, i) => (
            <button
              className="match"
              type="button"
              aria-pressed={focus?.fragment === r.id}
              key={r.id}
              onClick={() => select(quoteMarker(r, citation?.id === r.id ? citation.quote : undefined))}
            >
              <span className="rank">{String(i + 1).padStart(2, '0')}</span>
              <span>
                <b>{r.heading}</b>
                <small>
                  {r.title} · v{r.revision}
                </small>
              </span>
              <span className="match-score">
                {r.cosine === null ? 'BM25' : 'Hybrid'} {r.score.toFixed(3)}
              </span>
            </button>
          ))}
          <small>Retrieval scores rank passages. They do not measure confidence.</small>
        </section>
      )}
    </div>
  )
}
function Contours() {
  return (
    <svg viewBox="132 -86 485 384" className="contours" fill="none" aria-hidden="true">
      {Array.from({ length: 22 }, (_, i) => 8 + 9 * i).map((r) => (
        <path
          key={r}
          stroke="#ad664c"
          strokeWidth="1.3"
          d={`M ${378 - r} 130 c 4 ${-r * 1.1} ${r * 0.76} ${-r * 1.25} ${r * 1.17} ${-r * 0.85} s ${r * 1.3} ${r * 0.55} ${r * 0.92} ${r * 1.04} s ${-r * 0.82} ${r * 0.01} ${-r * 1.17} ${r * 0.37} s ${-r} ${r * 0.23} ${-r * 0.92} ${-r * 0.56}Z`}
        />
      ))}
      <circle cx="374" cy="129" r="5" fill="#ad442e" />
    </svg>
  )
}
export function Ask({ session, docs, library }: { session: Session; docs: Doc[]; library: () => void }) {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState<Answer>()
  const [focus, setFocus] = useState<Marker | null>(null)
  const [proposal, setProposal] = useState('')
  const history = useQuery({
    queryKey: ['history', session.role],
    queryFn: () => api<{ items: { id: string; question: string; status: string }[] }>('traces'),
  })
  const recent = history.data?.items ?? []
  const query = useMutation({
    mutationFn: (input: { question: string; trace?: string }) =>
      input.trace
        ? api<Answer>(`traces/${input.trace}`)
        : post<Answer>(session, 'ask', { question: input.question }),
    onSuccess: (r) => {
      setAnswer(r)
      setQuestion(r.question === '[blocked input]' ? '' : r.question)
      setFocus(r.citation ? quoteMarker(r.citation, r.citation.quote) : null)
      void cache.invalidateQueries({ queryKey: ['history'] })
    },
  })
  function ask(text: string, trace?: string) {
    if (!text.trim() || query.isPending) return
    setQuestion(text)
    setAnswer(undefined)
    setFocus(null)
    query.mutate({ question: text.trim(), trace })
  }
  const active = Boolean(answer || query.isPending)
  function select(value: Marker) {
    setFocus(value)
    if (matchMedia('(max-width: 900px)').matches)
      requestAnimationFrame(() => document.querySelector('.reader')?.scrollIntoView({ block: 'start' }))
  }
  return (
    <main className={`workspace ${active ? 'reading' : ''}`}>
      <div className="question-col">
        {active ? (
          <div className="between">
            <span className="overline">Handbook search</span>
            <button
              className="link"
              type="button"
              disabled={query.isPending}
              onClick={() => {
                setAnswer(undefined)
                setFocus(null)
                setQuestion('')
              }}
            >
              <Plus />
              New question
            </button>
          </div>
        ) : (
          <div className="intro">
            <Contours />
            <span className="overline">Juniper Works · Handbook</span>
            <h1>
              Ask the
              <br />
              <em>library.</em>
            </h1>
            <p>Find an answer you can trace back to the exact passage.</p>
          </div>
        )}
        <form
          className="question"
          onSubmit={(e) => {
            e.preventDefault()
            ask(question)
          }}
        >
          <textarea
            required
            minLength={3}
            maxLength={500}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault()
                if (question.trim().length >= 3) ask(question)
              }
            }}
            disabled={query.isPending}
            aria-label="Handbook question"
            placeholder="Ask about expenses, time off or operations…"
            rows={2}
          />
          <div className="between">
            <small>
              <ScanText />
              {docs.length} documents ·{' '}
              {session.search === 'hybrid'
                ? 'E5 + BM25'
                : session.search === 'cloud'
                  ? 'Vectorize'
                  : 'Keyword search'}
            </small>
            <button
              className="primary"
              type="submit"
              disabled={query.isPending || question.trim().length < 3}
            >
              {query.isPending ? 'Searching…' : 'Ask'}
              <ArrowUp />
            </button>
          </div>
        </form>
        <ErrorBox error={query.error} />
        {query.isPending && (
          <p role="status" className="loading">
            Checking the original passages…
          </p>
        )}
        {answer && <Output result={answer} focus={focus} select={select} />}
        {!active && (
          <div className="starters">
            <div className="section-title">Try a question</div>
            {hints.map((h) => (
              <button key={h} type="button" onClick={() => ask(h)}>
                {h}
                <ArrowRight />
              </button>
            ))}
          </div>
        )}
        {recent.length > 0 && !active && (
          <div className="starters">
            <div className="section-title">
              <History />
              Recent questions
            </div>
            {recent
              .filter((item) => item.question !== '[blocked input]')
              .slice(0, 4)
              .map((item) => (
                <button type="button" key={item.id} onClick={() => ask(item.question, item.id)}>
                  {item.question}
                  <ChevronRight />
                </button>
              ))}
          </div>
        )}
      </div>
      {focus ? (
        <Reader
          key={focus.slug + focus.revision}
          focus={focus}
          onPropose={session.role === 'reader' ? setProposal : undefined}
        />
      ) : (
        <aside className="library-sample">
          <header className="between">
            <h2>Sources</h2>
            <button className="link" type="button" onClick={library}>
              Browse all
              <ArrowRight />
            </button>
          </header>
          <DocumentRows docs={docs.slice(0, 6)} select={select} />
          <div className="note">
            <CheckCheck />
            <div>
              <b>Synthetic collection</b>
              <p>Only accessible sources are searched. Check each excerpt in its original context.</p>
            </div>
          </div>
        </aside>
      )}
      {proposal && <Propose session={session} id={proposal} close={() => setProposal('')} />}
    </main>
  )
}
