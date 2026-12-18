import { CircleHelp } from 'lucide-react'
import type { Status } from './api'

function Glyph({ path }: { path: string }) {
  return (
    <svg
      className="ico"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={path} />
    </svg>
  )
}

export function Turnstile() {
  return <Glyph path="M7 5v14M7 12h11" />
}

export function NotTurnstile() {
  return <Glyph path="M7 5v14M7 12h11M15.5 7l-4 10" />
}

export function StatusGlyph({ status }: { status: Status }) {
  if (status === 'proved') return <Turnstile />
  return status === 'failed' ? <NotTurnstile /> : <CircleHelp className="ico" />
}
