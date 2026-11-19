import { useState } from 'react'
import { api, ApiError } from '../api/client'
import type { Workout } from '../api/types'
import { label } from '../format'

// inputs are kept as strings while typing so a half-typed value like "" or "62." isn't lost
interface SetInput {
  reps: string
  weight: string
}

export default function LogWorkout({ workout, onDone }: { workout: Workout; onDone: () => void }) {
  // one row per prescribed set, with the weight prefilled from the recommendation
  const [sets, setSets] = useState<Record<number, SetInput[]>>(() =>
    Object.fromEntries(workout.exercises.map((we) => [
      we.id,
      Array.from({ length: we.sets }, () => ({ reps: '', weight: we.recommended_weight?.toString() ?? '' })),
    ])),
  )
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  function updateSet(exerciseId: number, index: number, field: keyof SetInput, value: string) {
    setSets((prev) => ({
      ...prev,
      [exerciseId]: prev[exerciseId].map((s, i) => (i === index ? { ...s, [field]: value } : s)),
    }))
  }

  function addSet(exerciseId: number) {
    setSets((prev) => {
      const rows = prev[exerciseId]
      const last = rows[rows.length - 1]
      return { ...prev, [exerciseId]: [...rows, { reps: '', weight: last?.weight ?? '' }] }
    })
  }

  function removeSet(exerciseId: number) {
    setSets((prev) => ({ ...prev, [exerciseId]: prev[exerciseId].slice(0, -1) }))
  }

  async function submit() {
    // a set counts once reps are entered; an exercise with no counted sets is treated as skipped
    const exercises = workout.exercises
      .map((we) => ({
        program_exercise_id: we.id,
        completed_sets: sets[we.id]
          .filter((s) => s.reps.trim() !== '')
          .map((s) => ({ reps: Number(s.reps), weight: Number(s.weight || 0) })),
      }))
      .filter((e) => e.completed_sets.length > 0)

    if (exercises.length === 0) {
      setError('Enter reps for at least one set.')
      return
    }

    setSaving(true)
    setError(null)
    try {
      await api.logDay(workout.id, { exercises })
      onDone()
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not save the workout.')
      setSaving(false)
    }
  }

  return (
    <>
      <button className="link" onClick={onDone}>← Back</button>
      <h1>{label(workout.workout_type)}</h1>
      <p className="muted">Fill in what you did. Exercises left blank are recorded as skipped.</p>

      {workout.exercises.map((we) => (
        <section key={we.id} className="card">
          <h2>{we.exercise.name}</h2>
          <p className="muted small">
            Target {we.sets} × {we.min_reps}–{we.max_reps}
            {we.recommended_weight != null && <> @ {we.recommended_weight}</>}
          </p>

          <div className="set-grid">
            <span className="small muted">Set</span>
            <span className="small muted">Weight</span>
            <span className="small muted">Reps</span>
            {sets[we.id].map((s, i) => (
              <SetRow
                key={i}
                index={i}
                set={s}
                repsPlaceholder={`${we.min_reps}–${we.max_reps}`}
                onChange={(field, value) => updateSet(we.id, i, field, value)}
              />
            ))}
          </div>

          <div className="row">
            <button onClick={() => addSet(we.id)}>+ Set</button>
            {sets[we.id].length > 0 && <button onClick={() => removeSet(we.id)}>− Set</button>}
          </div>
        </section>
      ))}

      {error && <p className="error">{error}</p>}
      <button className="primary wide" disabled={saving} onClick={submit}>
        {saving ? 'Saving…' : 'Save workout'}
      </button>
    </>
  )
}

function SetRow({ index, set, repsPlaceholder, onChange }: {
  index: number
  set: SetInput
  repsPlaceholder: string
  onChange: (field: keyof SetInput, value: string) => void
}) {
  return (
    <>
      <span className="set-number">{index + 1}</span>
      <input
        type="number" inputMode="decimal" min="0" step="any" placeholder="0"
        value={set.weight} onChange={(e) => onChange('weight', e.target.value)}
      />
      <input
        type="number" inputMode="numeric" min="0" step="1" placeholder={repsPlaceholder}
        value={set.reps} onChange={(e) => onChange('reps', e.target.value)}
      />
    </>
  )
}
