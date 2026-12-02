import { useState } from 'react'
import { api, ApiError } from '../api/client'
import type { User } from '../api/types'

export default function LoginForm({ onLoggedIn }: { onLoggedIn: (user: User) => void }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      onLoggedIn(await api.login(username, password))
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not reach the server.')
      setSubmitting(false)
    }
  }

  return (
    <main className="page">
      <h1>Log in</h1>
      <form onSubmit={submit} className="card">
        <label className="field">
          Username
          <input
            autoComplete="username" autoCapitalize="none" autoCorrect="off" required
            value={username} onChange={(e) => setUsername(e.target.value)}
          />
        </label>
        <label className="field">
          Password
          <input
            type="password" autoComplete="current-password" required
            value={password} onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        {error && <p className="error">{error}</p>}
        <button type="submit" className="primary wide" disabled={submitting}>
          {submitting ? 'Logging in…' : 'Log in'}
        </button>
      </form>
    </main>
  )
}
