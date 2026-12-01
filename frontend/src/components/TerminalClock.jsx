import { useEffect, useState } from 'react'
import { formatDateTimeFull } from '../lib/format'

export default function TerminalClock() {
  const [now, setNow] = useState(() => new Date())

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000)
    return () => window.clearInterval(timer)
  }, [])

  return (
    <span className="terminal-clock" title="Asia/Shanghai">
      {formatDateTimeFull(now)} CST
    </span>
  )
}
