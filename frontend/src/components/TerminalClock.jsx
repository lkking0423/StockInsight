import { useEffect, useState } from 'react'
import { formatDateTimeFull } from '../lib/format'

export default function TerminalClock() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])
  return <span>北京时间　{formatDateTimeFull(now).slice(-8)}</span>
}
