import { useQuery } from '@tanstack/react-query'
import { BookMarked, ChevronRight, Download, FileCheck2, FileText, LockKeyhole } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { ErrorBox } from './Common'
import { api, type Doc, type FullDoc, type Marker } from './client'

function Highlight({ text, quote }: { text: string; quote?: string }) {
  if (!quote || !text.includes(quote)) return <>{text}</>
  const start = text.indexOf(quote)
  return (
    <>
      {text.slice(0, start)}
      <mark>{quote}</mark>
      {text.slice(start + quote.length)}
    </>
  )
}
export function Reader({ focus, onPropose }: { focus: Marker; onPropose?: (fragment: string) => void }) {
  const { data, error } = useQuery({
    queryKey: ['source', focus.slug, focus.revision],
    queryFn: () => api<FullDoc>(`documents/${focus.slug}?revision=${focus.revision}`),
  })
  const section = useRef<HTMLElement>(null)
  useEffect(() => {
    if (data && focus.fragment) section.current?.scrollIntoView({ block: 'nearest' })
  }, [data, focus.fragment])
  if (error) return <ErrorBox error={error} />
  if (!data) return <p role="status">Opening document…</p>
  return (
    <div className="reader">
      <div className="reader-bar">
        <FileCheck2 />
        <span>Document viewer</span>
        <a
          href={`/api/documents/${data.slug}/file?revision=${data.revision}`}
          download
          aria-label="Download this revision"
        >
          <Download />
        </a>
      </div>
      <div className="page-paper">
        <div className="overline">
          {data.category} · v{data.revision}
          {data.revision !== data.current_revision ? ' · historical' : ''}
        </div>
        <h2>{data.title}</h2>
        <small>
          {data.sections.length} sections · {data.stored_in === 'r2' ? 'Local R2' : 'Local disk'} ·{' '}
          {data.sha256.slice(0, 9)}
        </small>
        {data.sections.map((s) => {
          const active = s.id === focus.fragment
          return (
            <section
              key={s.id}
              ref={active ? section : undefined}
              className={active ? 'excerpt target' : 'excerpt'}
            >
              <h3>
                <span>§{s.ordinal}</span>
                {s.heading}
              </h3>
              {s.excluded ? (
                <p className="alert">
                  Excluded from retrieval because the passage contains instruction-like text.
                </p>
              ) : (
                <p>
                  <Highlight text={s.body} quote={active ? focus.quote : undefined} />
                </p>
              )}
              {active && (
                <small>
                  Source characters {s.start_char}–{s.end_char} · v{data.revision}
                </small>
              )}
              {active && onPropose && data.current_revision === data.revision && (
                <button type="button" className="link" onClick={() => onPropose(s.id)}>
                  <BookMarked /> Request review
                </button>
              )}
            </section>
          )
        })}
      </div>
    </div>
  )
}
export function DocumentRows({
  docs,
  select,
  current,
}: {
  docs: Doc[]
  select: (m: Marker) => void
  current?: string
}) {
  return (
    <div className="doc-rows">
      {docs.map((x) => (
        <button
          type="button"
          aria-pressed={x.slug === current}
          key={x.slug}
          onClick={() => select({ slug: x.slug, revision: x.revision })}
        >
          <span className="file-icon">{x.access === 'reviewer' ? <LockKeyhole /> : <FileText />}</span>
          <span>
            <b>{x.title}</b>
            <small>
              {x.category} · v{x.revision} · {x.fragments} sections
            </small>
          </span>
          <ChevronRight />
        </button>
      ))}
      {!docs.length && <p className="muted">No matching documents.</p>}
    </div>
  )
}
