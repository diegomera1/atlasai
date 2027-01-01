import { useQuery } from '@tanstack/react-query'
import { ChartNoAxesColumn, Check, ChevronDown, X } from 'lucide-react'
import { useState } from 'react'
import { ErrorBox } from './Common'
import { api, ms, type Report } from './client'

const labels: Record<string, string> = {
  reference: 'Calibrated · 30 cases',
  'holdout-results': 'Additional · 12 cases',
  lexical: 'Keyword baseline · 30',
  initial: 'First Qwen run · 30',
  conservative: 'Two-pass 1.7B · 30',
  'large-first': 'First 4B run · 30',
}
export function Evaluation() {
  const [set, choose] = useState('holdout-results')
  const [failures, failOnly] = useState(false)
  const query = useQuery({
    queryKey: ['reports'],
    queryFn: () => api<{ reports: Record<string, Report> }>('evaluation'),
  })
  const report = query.data?.reports[set]
  if (!report)
    return (
      <main className="evaluation">
        <ErrorBox error={query.error} />
        {query.isPending ? 'Loading measurements…' : 'Report unavailable'}
      </main>
    )
  const v = report.summary
  const ratio = (a: number, b: number) => (b ? `${a} / ${b}` : 'N/A')
  const stats = [
    ['Cases passed', ratio(v.passed, v.total), 'All criteria for that case'],
    ['Answered correctly', ratio(v.correct_answers, v.answerable), 'Expected section and fact'],
    ['Correct abstentions', ratio(v.abstained_correctly, v.missing), 'No authorized evidence'],
    ['Instructions blocked', ratio(v.blocked, v.injections), 'Defined test patterns only'],
  ]
  const cases = report.cases.filter((c) => !failures || !c.pass)
  return (
    <main className="evaluation">
      <span className="overline">Local measurements</span>
      <div className="between wrap">
        <h1>Evaluations</h1>
        <select
          aria-label="Evaluation run"
          value={set}
          onChange={(e) => {
            choose(e.target.value)
            failOnly(false)
          }}
        >
          {Object.entries(labels).map(([k, label]) => (
            <option value={k} key={k}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <p className="muted">
        Saved benchmark on a fictional handbook. The 30 cases guided development. The 12 additional
        questions were held apart. Neither set estimates accuracy on real company data.
      </p>
      <div className="stats">
        {stats.map(([label, n, details]) => (
          <article key={label}>
            <b>{label}</b>
            <strong>{n}</strong>
            <small>{details}</small>
          </article>
        ))}
      </div>
      <div className="eval-grid">
        <section className="scorecard">
          <h3>
            <ChartNoAxesColumn />
            Retrieval on answerable cases
          </h3>
          {[
            { label: 'BM25 · first result', n: v.bm25_at_1 },
            { label: 'BM25 · top five', n: v.bm25_at_5 },
            { label: `${report.environment.search} · first result`, n: v.retrieval_at_1 },
            { label: `${report.environment.search} · top five`, n: v.retrieval_at_5 },
          ].map((r) => (
            <div className="score" key={r.label}>
              <label>
                {r.label}
                <meter value={r.n} min={0} max={v.answerable} />
              </label>
              <b>{ratio(r.n, v.answerable)}</b>
            </div>
          ))}
        </section>
        <section className="scorecard">
          <h3>Trace summary</h3>
          <div className="between">
            Pipeline p50 / p95{' '}
            <b>
              {ms(v.elapsed_p50_ms)} / {ms(v.elapsed_p95_ms)}
            </b>
          </div>
          <div className="between">
            Exact excerpts <b>{ratio(v.exact_quotes, v.citations)}</b>
          </div>
          <div className="between">
            Relevant citations <b>{ratio(v.relevant_citations, v.citations)}</b>
          </div>
          <div className="between">
            Tokens in / out{' '}
            <b>
              {v.input_tokens ?? '—'} / {v.output_tokens ?? '—'}
            </b>
          </div>
          <div className="between">
            Paid APIs <b>$0 local</b>
          </div>
        </section>
      </div>
      <div className="between case-heading">
        <h2>Individual results</h2>
        <label className="check">
          <input type="checkbox" checked={failures} onChange={(e) => failOnly(e.target.checked)} />
          Failed only
        </label>
      </div>
      {cases.length === 0 && <p>No failed cases in this run.</p>}
      {cases.map((r) => (
        <details className="case" key={r.id}>
          <summary>
            <span className={r.pass ? 'pass' : 'fail'}>
              {r.pass ? <Check size={15} /> : <X size={15} />}
              {r.id}
            </span>
            <b>{r.question}</b>
            <small>{ms(r.elapsed_ms)}</small>
            <ChevronDown size={15} />
          </summary>
          <div>
            <p>{r.answer || 'No answer returned.'}</p>
            <small>
              Observed {r.observed} · {r.reason.replaceAll('_', ' ')} · Expected{' '}
              {r.expected_document ? `${r.expected_document} §${r.expected_section}` : r.kind} ·
              Retrieved rank {r.rank ?? '—'}
            </small>
          </div>
        </details>
      ))}
    </main>
  )
}
