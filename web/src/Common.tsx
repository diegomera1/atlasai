import { X } from 'lucide-react'
import { type ReactNode, useEffect, useId, useRef } from 'react'
export function ErrorBox({ error }: { error: unknown }) {
  return error ? (
    <div className="error" role="alert">
      {error instanceof Error ? error.message : 'Unable to load this item.'}
    </div>
  ) : null
}
export function Modal({
  close,
  title,
  children,
}: {
  close: () => void
  title: string
  children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const heading = useId()
  useEffect(() => {
    const node = ref.current
    node?.showModal()
    return () => node?.close()
  }, [])
  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault()
        close()
      }}
      aria-labelledby={heading}
    >
      <div className="modal-head">
        <h2 id={heading}>{title}</h2>
        <button type="button" className="icon" aria-label="Close dialog" onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  )
}
