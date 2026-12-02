import { useEffect, useState } from 'react'
import { api, ApiError, setUnauthorizedHandler } from './api/client'
import type { User, Workout } from './api/types'
import HistoryView from './components/HistoryView'
import LogWorkout from './components/LogWorkout'
import LoginForm from './components/LoginForm'
import ProfileForm from './components/ProfileForm'
import ProgramView from './components/ProgramView'

type Tab = 'week' | 'history' | 'profile'

export default function App() {
  // undefined while checking for an existing session, null when logged out
  const [user, setUser] = useState<User | null | undefined>(undefined)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null))
    api.getMe()
      .then(setUser)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 401) setUser(null)
        else setError('Could not reach the server. Is it running?')
      })
  }, [])

  if (error) return <main className="page"><p className="error">{error}</p></main>
  if (user === undefined) return <main className="page"><p className="muted">Loading…</p></main>
  if (user === null) return <LoginForm onLoggedIn={setUser} />

  // keyed by user so logging in as someone else starts from a clean slate
  return <LoggedInApp key={user.id} user={user} onLoggedOut={() => setUser(null)} />
}

function LoggedInApp({ user, onLoggedOut }: { user: User; onLoggedOut: () => void }) {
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
        else if (!(e instanceof ApiError && e.status === 401)) setError('Could not reach the server. Is it running?')
      })
  }, [])

  async function logOut() {
    await api.logout().catch(() => {}) // logged out locally either way
    onLoggedOut()
  }

  if (error) return <main className="page"><p className="error">{error}</p></main>
  if (hasProfile === null) return <main className="page"><p className="muted">Loading…</p></main>

  // first visit: the program can't be generated until there is a profile
  if (!hasProfile) {
    return (
      <main className="page">
        <h1>Welcome, {user.username}</h1>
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
            <div className="card-header">
              <h1>Profile</h1>
              <button onClick={logOut}>Log out</button>
            </div>
            <p className="muted">Logged in as {user.username}</p>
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
