import { describe, expect, it, vi } from 'vitest'
import worker, { type Bindings, remote } from './index'

function fake() {
  const run = vi.fn().mockResolvedValue({ data: [Array(1024).fill(0.01)] })
  const query = vi.fn().mockResolvedValue({ matches: [] })
  const upsert = vi.fn().mockResolvedValue({})
  const env = {
    BRIDGE_SECRET: crypto.randomUUID(),
    REMOTE_AI: 'authorized',
    AI: { run },
    INDEX: { query, upsert },
    GATEWAY_ID: 'test-only',
    SOURCES: {} as R2Bucket,
  }
  return { env, run, query, upsert }
}

describe('cloud boundary', () => {
  it('denies remote inference by default and requires a service secret for R2', async () => {
    const { env, run } = fake()
    env.REMOTE_AI = 'disabled'
    expect((await remote('/cloud/search', {}, env)).status).toBe(403)
    expect(run).not.toHaveBeenCalled()
    expect(
      (await worker.fetch(new Request(`http://localhost/objects/${'1'.repeat(64)}`), env)).status,
    ).toBe(401)
  })
  it('isolates vector namespaces before query and routes embeddings through the configured gateway', async () => {
    const { env, run, query } = fake()
    await remote('/cloud/search', { question: 'test', role: 'reader' }, env)
    expect(run).toHaveBeenCalledWith(
      '@cf/baai/bge-m3',
      { text: ['test'] },
      { gateway: { id: 'test-only' } },
    )
    expect(query).toHaveBeenCalledTimes(1)
    expect(query.mock.calls[0]?.[1]).toEqual({ namespace: 'reader', topK: 20 })
    await remote('/cloud/search', { question: 'test', role: 'reviewer' }, env)
    expect(query).toHaveBeenCalledTimes(3)
    expect(query.mock.calls[2]?.[1].namespace).toBe('reviewer')
  })
  it('keeps a restricted fragment in the restricted namespace', async () => {
    const { env, upsert } = fake()
    const res = await remote(
      '/cloud/index',
      { fragments: [{ id: 'b'.repeat(32), text: 'test', access: 'reviewer' }] },
      env,
    )
    expect(res.status).toBe(202)
    expect(upsert.mock.calls[0]?.[0][0].namespace).toBe('reviewer')
  })
  it('refuses an upload whose identifier does not match the received bytes', async () => {
    const { env } = fake()
    const req = new Request(`http://localhost/objects/${'0'.repeat(64)}`, {
      method: 'PUT',
      headers: { Authorization: `Bearer ${env.BRIDGE_SECRET}`, 'Content-Length': '4' },
      body: 'test',
    })
    expect((await worker.fetch(req, env as Bindings)).status).toBe(422)
  })
})
