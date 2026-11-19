import { useEffect, useState } from 'react'
import { api, ApiError } from './api/client'
import type { Workout } from './api/types'
import HistoryView from './components/HistoryView'
import LogWorkout from './components/LogWorkout'
import ProfileForm from './components/ProfileForm'
import ProgramView from './components/ProgramView'

type Tab = 'week' | 'history' | 'profile'

export default function App() {
  const [tab, setTab] = useState<Tab>('week')
  // null until we know whether the user has saved a profile yet
  const [hasProfile, setHasProfile] = useState<boolean | null>(null)
  const [loggingDay, setLoggingDay] = useState<Workout | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.getProfile()
      .then(() => setHasProfile(true))
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404) setHasProfile(false)
        else setError(e instanceof ApiError ? e.message : 'Could not reach the server. Is it running?')
      })
  }, [])

  if (error) return <main className="page"><p className="error">{error}</p></main>
  if (hasProfile === null) return <main className="page"><p className="muted">Loading…</p></main>

  // first visit: the program can't be generated until there is a profile
  if (!hasProfile) {
    return (
      <main className="page">
        <h1>Welcome</h1>
        <p className="muted">Set up your profile and we'll build your first week.</p>
        <ProfileForm onSaved={() => setHasProfile(true)} />
      </main>
    )
  }

  if (loggingDay) {
    return (
      <main className="page">
        <LogWorkout workout={loggingDay} onDone={() => setLoggingDay(null)} />
      </main>
    )
  }

  return (
    <>
      <main className="page">
        {tab === 'week' && <ProgramView onLogDay={setLoggingDay} />}
        {tab === 'history' && <HistoryView />}
        {tab === 'profile' && (
          <>
            <h1>Profile</h1>
            <ProfileForm onSaved={() => setTab('week')} />
          </>
        )}
      </main>
      <nav className="tabs">
        {(['week', 'history', 'profile'] as const).map((t) => (
          <button key={t} className={t === tab ? 'active' : ''} onClick={() => setTab(t)}>
            {t === 'week' ? 'This week' : t === 'history' ? 'History' : 'Profile'}
          </button>
        ))}
      </nav>
    </>
  )
}
