import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import type { Workout, WorkoutProgram } from '../api/types'
import { formatDate, formatRest, label } from '../format'

export default function ProgramView({ onLogDay }: { onLogDay: (workout: Workout) => void }) {
  const [program, setProgram] = useState<WorkoutProgram | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.getCurrentProgram()
      .then(setProgram)
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Could not load the program.'))
  }, [])

  if (error) return <p className="error">{error}</p>
  if (!program) return <p className="muted">Loading…</p>

  return (
    <>
      <h1>This week</h1>
      {/* week_end is the moment the next week starts, not the last day of this one */}
      <p className="muted">Started {formatDate(program.week_start)} · next week starts {formatDate(program.week_end)}</p>

      {program.workouts.map((workout, i) => (
        <section key={workout.id} className={`card ${workout.completed ? 'done' : ''}`}>
          <header className="card-header">
            <div>
              <span className="eyebrow">Day {i + 1}</span>
              <h2>{label(workout.workout_type)}</h2>
            </div>
            {workout.completed
              ? <span className="badge">Logged</span>
              : <button className="primary" onClick={() => onLogDay(workout)}>Log</button>}
          </header>

          <ul className="exercise-list">
            {workout.exercises.map((we) => (
              <li key={we.id}>
                <div className="exercise-name">{we.exercise.name}</div>
                <div className="muted small">
                  {we.sets} × {we.min_reps}–{we.max_reps}
                  {we.recommended_weight != null && <> @ <strong>{we.recommended_weight}</strong></>}
                  {' · '}{formatRest(we.rest_seconds)}
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  )
}
