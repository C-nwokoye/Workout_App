import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import type { CompletedWorkout } from '../api/types'
import { formatDate, label } from '../format'

export default function HistoryView() {
  const [history, setHistory] = useState<CompletedWorkout[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.getHistory()
      // the API returns oldest first; show the most recent workout at the top
      .then((workouts) => setHistory([...workouts].reverse()))
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Could not load history.'))
  }, [])

  if (error) return <p className="error">{error}</p>
  if (!history) return <p className="muted">Loading…</p>

  return (
    <>
      <h1>History</h1>
      {history.length === 0 && <p className="muted">No workouts logged yet.</p>}

      {history.map((cw) => (
        <section key={cw.id} className="card">
          <header className="card-header">
            <div>
              <span className="eyebrow">{formatDate(cw.completed_at)}</span>
              <h2>{label(cw.workout.workout_type)}</h2>
            </div>
          </header>
          <ul className="exercise-list">
            {cw.completed_exercises.map((ce, i) => (
              <li key={i}>
                <div className="exercise-name">{ce.workout_exercise.exercise.name}</div>
                <div className="muted small">
                  {ce.completed_sets.map((s) => `${s.weight} × ${s.reps}`).join(', ')}
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  )
}
