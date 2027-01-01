import { QueryClientProvider, useMutation, useQuery } from '@tanstack/react-query'
import {
  ChartNoAxesColumn,
  ChevronDown,
  ClipboardCheck,
  LibraryBig,
  Search,
  UserRound,
} from 'lucide-react'
import { useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Ask } from './Ask'
import { ErrorBox } from './Common'
import { api, cache, type Doc, post, type Role, type Session } from './client'
import { Evaluation } from './Evaluation'
import { Library, Reviews } from './Library'
import '@fontsource-variable/manrope'
import '@fontsource-variable/newsreader'
import '@fontsource-variable/newsreader/wght-italic.css'
import './style.css'
import './reports.css'

const tabs = [
  { name: 'Ask', icon: Search },
  { name: 'Library', icon: LibraryBig },
  { name: 'Evaluations', icon: ChartNoAxesColumn },
  { name: 'Reviews', icon: ClipboardCheck },
] as const
type Tab = (typeof tabs)[number]['name']
function Workspace({ session }: { session: Session }) {
  const [tab, setTab] = useState<Tab>('Ask')
  const docs = useQuery({
    queryKey: ['library', session.role],
    queryFn: () => api<{ documents: Doc[] }>('documents'),
  })
  const swap = useMutation({
    mutationFn: (role: Role) => post<Session>(session, 'session', { role }),
    onSuccess: async (value) => {
      await cache.cancelQueries()
      cache.removeQueries({ predicate: (entry) => entry.queryKey[0] !== 'session' })
      cache.setQueryData(['session'], value)
    },
  })
  const list = docs.data?.documents ?? []
  return (
    <>
      <header className="main-nav">
        <div className="nav-inner">
          <button type="button" className="brand" onClick={() => setTab('Ask')}>
            <img src="/compass.svg" alt="" width={40} height={40} />
            Atlas<span>AI</span>
          </button>
          <nav aria-label="Workspace">
            {tabs.map(({ icon: Icon, name }) => (
              <button
                key={name}
                type="button"
                aria-current={name === tab ? 'page' : undefined}
                onClick={() => setTab(name)}
              >
                <Icon size={16} />
                {name}
              </button>
            ))}
          </nav>
          <div className="tools">
            <span className="live">
              <i />
              {session.selector === 'qwen' ? 'Local Qwen' : 'Extractive'}
            </span>
            <label className="role">
              <UserRound size={17} />
              {session.role === 'reviewer' ? 'Reviewer' : 'Reader'}
              <ChevronDown size={15} />
              <select
                value={session.role}
                disabled={swap.isPending}
                aria-label="Demo role"
                onChange={(e) => swap.mutate(e.target.value as Role)}
              >
                <option value="reader">Reader</option>
                <option value="reviewer">Reviewer</option>
              </select>
            </label>
          </div>
        </div>
      </header>
      <ErrorBox error={docs.error || swap.error} />
      {docs.isPending ? (
        <div className="splash" role="status">
          Opening index…
        </div>
      ) : (
        <>
          {tab === 'Ask' && <Ask session={session} docs={list} library={() => setTab('Library')} />}
          {tab === 'Library' && <Library session={session} docs={list} />}
          {tab === 'Reviews' && <Reviews session={session} />}
          {tab === 'Evaluations' && <Evaluation />}
        </>
      )}
      <footer>
        AtlasAI · Demo roles · Synthetic documents ·{' '}
        {session.storage === 'r2' ? 'Local R2' : 'Local disk'} ·{' '}
        {session.selector === 'qwen' ? 'Model runs on this computer' : 'Search-only fallback'}
      </footer>
    </>
  )
}
function App() {
  const boot = useQuery({
    queryKey: ['session'],
    queryFn: () => api<Session>('session'),
    staleTime: Infinity,
  })
  if (!boot.data)
    return (
      <main className="splash">
        {boot.error ? (
          <>
            <ErrorBox error={boot.error} />
            <button type="button" className="link" onClick={() => void boot.refetch()}>
              Retry
            </button>
          </>
        ) : (
          'Opening AtlasAI…'
        )}
      </main>
    )
  return <Workspace key={boot.data.role} session={boot.data} />
}
const root = document.getElementById('root')
if (!root) throw Error('Missing app root')
createRoot(root).render(
  <QueryClientProvider client={cache}>
    <App />
  </QueryClientProvider>,
)
