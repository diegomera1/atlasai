import { useMutation, useQuery } from '@tanstack/react-query'
import {
  ArrowRight,
  ChevronRight,
  CloudUpload,
  FilePenLine,
  LockKeyhole,
  NotebookPen,
} from 'lucide-react'
import { useState } from 'react'
import { ErrorBox, Modal } from './Common'
import {
  api,
  cache,
  type Doc,
  type Marker,
  type Proposal,
  post,
  type Role,
  type Session,
} from './client'
import { DocumentRows, Reader } from './Reader'

function Ingest({
  session,
  doc,
  close,
  done,
}: {
  session: Session
  doc?: Doc
  close: () => void
  done: (m: Marker) => void
}) {
  const [file, setFile] = useState<File>()
  const [title, setTitle] = useState(doc?.title ?? '')
  const [access, setAccess] = useState<Role>(doc?.access ?? 'reader')
  const upload = useMutation({
    mutationFn: () => {
      if (!file || file.size > 1048576 || !file.size) throw Error('Choose a non-empty file under 1 MiB.')
      const slug =
        doc?.slug ??
        title
          .toLowerCase()
          .normalize('NFD')
          .replace(/\p{M}/gu, '')
          .replace(/[^a-z0-9]+/g, '-')
          .slice(0, 48)
          .replace(/-$/, '')
      if (slug.length < 2) throw Error('Use a title containing at least two Latin letters.')
      const fmt = file.name.toLowerCase().split('.').at(-1)
      if (!fmt || !['md', 'pdf', 'txt'].includes(fmt)) throw Error('Choose a TXT, Markdown or PDF file.')
      const headers = {
        'X-Atlas-CSRF': session.csrf,
        'Content-Type':
          fmt === 'md' ? 'text/markdown' : fmt === 'pdf' ? 'application/pdf' : 'text/plain',
      }
      const query = new URLSearchParams({
        title,
        access,
        expected_revision: String(doc?.revision ?? 0),
        category: doc?.category ?? 'Uploaded',
      })
      return api<Marker>(`documents/${slug}?${query}`, { method: 'POST', headers, body: file })
    },
    onSuccess: async (m) => {
      await cache.invalidateQueries({ queryKey: ['library'] })
      done(m)
    },
  })
  return (
    <Modal close={close} title={doc ? 'Upload a revision' : 'Add a document'}>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          upload.mutate()
        }}
      >
        <p>
          Use only synthetic documents you are allowed to process. Existing revisions remain available to
          authorized readers.
        </p>
        <label>
          Document title
          <input
            required
            disabled={!!doc}
            minLength={2}
            maxLength={110}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
        </label>
        <label>
          Visibility
          <select disabled={!!doc} value={access} onChange={(e) => setAccess(e.target.value as Role)}>
            <option value="reader">All demo readers</option>
            <option value="reviewer">Reviewers only</option>
          </select>
        </label>
        <label>
          Source file
          <input
            type="file"
            required
            accept=".pdf,.txt,.md"
            onChange={(e) => setFile(e.target.files?.[0])}
          />
        </label>
        <small>
          UTF-8 text, Markdown or text PDF · Up to 1 MiB, 15 pages, 45,000 extracted characters.
        </small>
        <ErrorBox error={upload.error} />
        <button type="submit" className="primary" disabled={!file || upload.isPending}>
          {upload.isPending ? 'Indexing…' : 'Index document'}
          <CloudUpload />
        </button>
      </form>
    </Modal>
  )
}

export function Library({ session, docs }: { session: Session; docs: Doc[] }) {
  const [filter, setFilter] = useState('')
  const [focus, select] = useState<Marker | null>(null)
  const [editing, setEditing] = useState<'new' | 'version' | null>(null)
  const visible = docs.filter((d) =>
    `${d.title} ${d.category}`.toLowerCase().includes(filter.trim().toLowerCase()),
  )
  const current = focus ?? visible[0]
  const item = docs.find((d) => d.slug === current?.slug)
  return (
    <main className="workspace library">
      <div className="question-col">
        <span className="overline">Document register</span>
        <div className="between">
          <h1>Library</h1>
          {session.role === 'reviewer' && (
            <button className="primary" type="button" onClick={() => setEditing('new')}>
              <CloudUpload />
              Add document
            </button>
          )}
        </div>
        <p className="muted">
          {docs.length} visible documents · {docs.reduce((n, d) => n + d.fragments - d.excluded, 0)}{' '}
          searchable passages
        </p>
        <input
          type="search"
          aria-label="Filter documents"
          placeholder="Search by title or category"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value)
            select(null)
          }}
        />
        <DocumentRows
          docs={visible}
          current={current?.slug}
          select={(m) => {
            select(m)
            if (innerWidth < 901)
              requestAnimationFrame(() => document.querySelector('.reader')?.scrollIntoView())
          }}
        />
      </div>
      {current && (
        <div>
          {item && session.role === 'reviewer' && (
            <button className="link new-version" type="button" onClick={() => setEditing('version')}>
              <FilePenLine />
              New revision for {item.title}
            </button>
          )}
          <Reader key={current.slug + current.revision} focus={current} />
        </div>
      )}
      {editing && (
        <Ingest
          session={session}
          close={() => setEditing(null)}
          doc={editing === 'version' ? item : undefined}
          done={(m) => {
            setEditing(null)
            setFilter('')
            select(m)
          }}
        />
      )}
    </main>
  )
}

export function Reviews({ session }: { session: Session }) {
  const q = useQuery({
    queryKey: ['proposals', session.role],
    queryFn: () => api<{ items: Proposal[] }>('proposals'),
    refetchInterval: 7000,
  })
  const [selected, setSelected] = useState<string>()
  const [decision, setDecision] = useState<'approve' | 'reject' | null>(null)
  const [confirmed, setConfirmed] = useState(false)
  const active = q.data?.items.find((x) => x.id === selected) ?? q.data?.items[0]
  const mutate = useMutation({
    mutationFn: (id: string) => post(session, `proposals/${id}/decision`, { decision, confirmed }),
    onSuccess: async () => {
      setDecision(null)
      setConfirmed(false)
      await q.refetch()
    },
  })
  const reviewer = session.role === 'reviewer'
  return (
    <main className="workspace library">
      <div className="question-col">
        <span className="overline">Human oversight</span>
        <h1>Reviews</h1>
        <p className="muted">
          {reviewer
            ? 'Decide pending requests after checking the original. Approval records a decision only.'
            : 'Ask a question, open the cited passage and request a review. Only your own requests appear here.'}
        </p>
        <ErrorBox error={q.error} />
        {q.data?.items.length === 0 && (
          <div className="note">
            <NotebookPen />
            <p>No review requests yet.</p>
          </div>
        )}
        <div className="review-list">
          {q.data?.items.map((r) => (
            <button
              type="button"
              key={r.id}
              aria-pressed={r.id === active?.id}
              onClick={() => setSelected(r.id)}
            >
              <span className="between">
                <span className={`state ${r.status}`}>{r.status}</span>
                <small>
                  {r.title} · v{r.revision}
                </small>
              </span>
              <b>{r.note}</b>
              <span className="between">
                <small>
                  §{r.ordinal} · {r.heading}
                </small>
                <ChevronRight />
              </span>
            </button>
          ))}
        </div>
      </div>
      {active && (
        <div>
          {reviewer && active.status === 'pending' && (
            <div className="review-actions">
              <button
                type="button"
                className="outline"
                onClick={() => {
                  setSelected(active.id)
                  setDecision('reject')
                }}
              >
                Reject
              </button>
              <button
                type="button"
                className="primary"
                onClick={() => {
                  setSelected(active.id)
                  setDecision('approve')
                }}
              >
                Review for approval
                <ArrowRight />
              </button>
            </div>
          )}
          <Reader
            key={active.id}
            focus={{ slug: active.slug, revision: active.revision, fragment: active.fragment_id }}
          />
        </div>
      )}
      {decision && active && (
        <Modal
          title={decision === 'approve' ? 'Approve this review?' : 'Reject this review?'}
          close={() => {
            setDecision(null)
            setConfirmed(false)
            mutate.reset()
          }}
        >
          <div className="stack">
            <p>{active.note}</p>
            <p className="muted">
              {active.title} · v{active.revision} · §{active.ordinal}
            </p>
            <label className="check">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(e) => setConfirmed(e.target.checked)}
              />
              I reviewed this exact source revision.
            </label>
            <ErrorBox error={mutate.error} />
            <button
              type="button"
              className="primary"
              disabled={!confirmed || mutate.isPending}
              onClick={() => mutate.mutate(active.id)}
            >
              <LockKeyhole />
              Confirm decision
            </button>
          </div>
        </Modal>
      )}
    </main>
  )
}
