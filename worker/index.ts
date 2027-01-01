import { z } from 'zod'

interface CloudAI {
  run(
    model: string,
    input: { text: string[] },
    opts: { gateway: { id: string } },
  ): Promise<{ data: number[][] }>
}
interface Index {
  upsert(vectors: { id: string; values: number[]; namespace: string }[]): Promise<unknown>
  query(
    vector: number[],
    options: { topK: number; namespace: string },
  ): Promise<{ matches: { id: string; score: number }[] }>
}
export interface Bindings {
  SOURCES: R2Bucket
  BRIDGE_SECRET: string
  REMOTE_AI: string
  AI?: CloudAI
  INDEX?: Index
  GATEWAY_ID?: string
}

const row = z.strictObject({
  id: z.string().regex(/^[a-f0-9]{32}$/),
  access: z.enum(['reader', 'reviewer']),
  text: z.string().min(1).max(1200),
})
const call = z.strictObject({
  question: z.string().min(1).max(500),
  role: z.enum(['reader', 'reviewer']),
})
const describe = (data: object, status = 200) =>
  Response.json(data, { status, headers: { 'Cache-Control': 'no-store' } })

export async function remote(path: string, body: unknown, env: Bindings) {
  // There are deliberately no AI, Gateway or Vectorize bindings in local config.
  const { AI, INDEX, GATEWAY_ID } = env
  if (env.REMOTE_AI !== 'authorized' || !AI || !INDEX || !GATEWAY_ID)
    return describe({ error: 'disabled' }, 403)
  const vectors = async (texts: string[]) => {
    const result = await AI.run('@cf/baai/bge-m3', { text: texts }, { gateway: { id: GATEWAY_ID } })
    if (
      result.data.length !== texts.length ||
      !result.data.every((v) => v.length === 1024 && v.every((n) => Number.isFinite(n)))
    )
      throw Error('invalid embeddings')
    return result.data
  }
  if (path === '/cloud/index') {
    const { fragments } = z.strictObject({ fragments: z.array(row).min(1).max(8) }).parse(body)
    const output = await vectors(fragments.map((f) => f.text))
    await INDEX.upsert(
      fragments.map((f, i) => ({ id: f.id, values: output[i] ?? [], namespace: f.access })),
    )
    return describe({ accepted: fragments.length }, 202)
  }
  if (path === '/cloud/search') {
    const { role, question } = call.parse(body)
    const embedding = await vectors([question])
    const groups = role === 'reader' ? ['reader'] : ['reader', 'reviewer']
    const results = await Promise.all(
      groups.map((namespace) => INDEX.query(embedding[0] ?? [], { namespace, topK: 20 })),
    )
    return describe({ matches: results.flatMap((r) => r.matches).sort((a, b) => b.score - a.score) })
  }
  return describe({ error: 'not_found' }, 404)
}

export default {
  async fetch(req: Request, env: Bindings): Promise<Response> {
    const { pathname, hostname } = new URL(req.url)
    if (!['localhost', '127.0.0.1'].includes(hostname)) return describe({ error: 'local_only' }, 403)
    if (pathname === '/health') return describe({ service: 'atlasai-objects' })
    if (
      !env.BRIDGE_SECRET ||
      env.BRIDGE_SECRET.length < 32 ||
      req.headers.get('Authorization') !== `Bearer ${env.BRIDGE_SECRET}`
    ) {
      return describe({ error: 'unauthorized' }, 401)
    }
    try {
      if (req.method === 'POST' && pathname.startsWith('/cloud/'))
        return await remote(pathname, await req.json(), env)
      const key = pathname.match(/^\/objects\/([0-9a-f]{64})$/)?.[1]
      if (!key) return describe({ error: 'invalid_key' }, 400)
      const object = `documents/${key}`
      if (req.method === 'PUT') {
        const length = Number(req.headers.get('Content-Length'))
        if (length < 1 || length > 1048576) return describe({ error: 'size_limit' }, 413)
        const raw = await req.arrayBuffer()
        const bytes = new Uint8Array(await crypto.subtle.digest('SHA-256', raw))
        const actual = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
        if (key !== actual) return describe({ error: 'integrity' }, 422)
        await env.SOURCES.put(object, raw, { httpMetadata: { contentType: 'application/octet-stream' } })
        return describe({ stored: true })
      }
      if (req.method === 'GET') {
        const found = await env.SOURCES.get(object)
        if (!found) return describe({ error: 'not_found' }, 404)
        return new Response(found.body, {
          headers: {
            'Content-Type': 'application/octet-stream',
            'Cache-Control': 'no-store',
            'X-Content-Type-Options': 'nosniff',
          },
        })
      }
      return describe({ error: 'method_not_allowed' }, 405)
    } catch (err) {
      if (err instanceof z.ZodError || err instanceof SyntaxError)
        return describe({ error: 'invalid_input' }, 422)
      return describe({ error: 'provider_unavailable' }, 503)
    }
  },
} satisfies ExportedHandler<Bindings>
