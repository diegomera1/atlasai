import { useQuery } from '@tanstack/react-query'
import { ChartNoAxesColumn, Check, ChevronDown, X } from 'lucide-react'
import { useState } from 'react'
import { ErrorBox } from './Common'
import { api, evidenceGap, ms, type Report } from './client'

function describe(key: string) {
  if (key.startsWith('observatory-')) {
    return 'The first run on six synthetic observatory documents missed six questions. The same 12 bilingual pairs were reused to check the revision.'
  }
  if (key.startsWith('cooperative-')) {
    return 'Twelve paired questions on a fictional bicycle cooperative. The first two errors helped refine checks for proportions and waiting times.'
  }
  if (key.startsWith('studio-')) {
    return 'Six synthetic print-studio documents were kept separate from the handbook. This run uses 12 questions, each asked in both English and Spanish.'
  }
  if (key.startsWith('paired-')) {
    return 'Eight answerable questions and eight missing facts, each in English and Spanish. These handbook cases guided the second round of development.'
  }
  if (key.startsWith('holdout-') || key === 'added-regression') {
    return 'Twelve questions on the same fictional handbook. They were set aside during the original development and later reused to check for regressions.'
  }
  return 'Thirty questions used during initial development on the synthetic handbook. The first runs are preserved, including their failed cases.'
}

export function Evaluation() {
  const [requested, choose] = useState('')
  const [failures, failOnly] = useState(false)
  const [language, limit] = useState('all')
  const query = useQuery({
    queryKey: ['reports'],
    queryFn: () =>
      api<{ reports: Record<string, Report>; labels: Record<string, string> }>('evaluation'),
  })
  const labels = query.data?.labels ?? {}
  const set = Object.hasOwn(labels, requested) ? requested : (Object.keys(labels)[0] ?? '')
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
    v.injections
      ? ['Instructions blocked', ratio(v.blocked, v.injections), 'Defined test patterns only']
      : ['Relevant citations', ratio(v.relevant_citations, v.citations), 'Against labeled sources'],
  ]
  const bilingual = report.cases.every((c) => c.language)
  const cases = report.cases.filter(
    (c) => (!failures || !c.pass) && (!bilingual || language === 'all' || c.language === language),
  )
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
            limit('all')
          }}
        >
          {Object.entries(labels).map(([k, label]) => (
            <option value={k} key={k}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <p className="muted">{describe(set)} Results describe this recorded run only.</p>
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
            Paid APIs{' '}
            <b>
              {v.billed_usd === 0 ? '$0 local' : v.billed_usd == null ? 'Unknown' : `$${v.billed_usd}`}
            </b>
          </div>
        </section>
      </div>
      {bilingual && (
        <section className="lang-totals" aria-label="Results by language">
          {(['en', 'es'] as const).map((lang) => {
            const items = report.cases.filter((c) => c.language === lang)
            const match = (kind: string) => {
              const rows = items.filter((c) => c.kind === kind)
              return ratio(rows.filter((c) => c.pass).length, rows.length)
            }
            return (
              <div key={lang}>
                <strong>{lang === 'en' ? 'English' : 'Spanish'}</strong>
                <span>
                  Answers <b>{match('answer')}</b>
                </span>
                <span>
                  Abstentions <b>{match('missing')}</b>
                </span>
              </div>
            )
          })}
        </section>
      )}
      <div className="between wrap case-heading">
        <h2>Individual results</h2>
        {bilingual && (
          <select
            value={language}
            onChange={(e) => limit(e.target.value)}
            aria-label="Question language"
          >
            <option value="all">Both languages</option>
            <option value="en">English</option>
            <option value="es">Spanish</option>
          </select>
        )}
        <label className="check">
          <input type="checkbox" checked={failures} onChange={(e) => failOnly(e.target.checked)} />
          Failed only
        </label>
      </div>
      <p className="case-count" role="status">
        Showing {cases.length} of {v.total} questions. Totals above cover the full run.
      </p>
      {cases.length === 0 && <p>No failed cases in this selection.</p>}
      {cases.map((r) => (
        <details className="case" key={r.id}>
          <summary>
            <span className={r.pass ? 'pass' : 'fail'}>
              {r.pass ? <Check size={15} /> : <X size={15} />}
              {r.id}
            </span>
            <b lang={r.language}>{r.question}</b>
            <small>{ms(r.elapsed_ms)}</small>
            <ChevronDown size={15} />
          </summary>
          <div>
            <p>{r.answer || evidenceGap(r.missing_measure) || 'No answer returned.'}</p>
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
