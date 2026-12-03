import type { ReactNode } from 'react'

type Props = {
  children: ReactNode
  className?: string
  padded?: boolean
}

export function Panel({ children, className = '', padded = true }: Props) {
  return (
    <section className={['panel', padded ? 'pad' : '', className].filter(Boolean).join(' ')}>
      {children}
    </section>
  )
}
