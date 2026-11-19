import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import type { Exercise, Options, UserProfile } from '../api/types'
import { label } from '../format'

// how the user feels about an exercise; maps onto the profile's three id lists
type Preference = 'neutral' | 'preferred' | 'avoided' | 'excluded'

const PREFERENCE_FIELDS = {
  preferred: 'preferred_exercise_ids',
  avoided: 'avoided_exercise_ids',
  excluded: 'excluded_exercise_ids',
} as const

function preferenceOf(profile: UserProfile, exerciseId: string): Preference {
  for (const [preference, field] of Object.entries(PREFERENCE_FIELDS)) {
    if (profile[field].includes(exerciseId)) return preference as Preference
  }
  return 'neutral'
}

export default function ProfileForm({ onSaved }: { onSaved: () => void }) {
  const [options, setOptions] = useState<Options | null>(null)
  const [exercises, setExercises] = useState<Exercise[]>([])
  const [profile, setProfile] = useState<UserProfile | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  // load the form choices and the saved profile together; a 404 just means there is no profile yet
  useEffect(() => {
    Promise.all([
      api.getOptions(),
      api.getExercises(),
      api.getProfile().catch((e) => (e instanceof ApiError && e.status === 404 ? null : Promise.reject(e))),
    ])
      .then(([opts, exs, saved]) => {
        setOptions(opts)
        setExercises(exs)
        setProfile(saved ?? {
          goal: 'strength_hypertrophy',
          experience: 'beginner',
          days_per_week: 5,
          max_workout_minutes: 60,
          available_equipment: opts.equipment,
          excluded_exercise_ids: [],
          avoided_exercise_ids: [],
          preferred_exercise_ids: [],
        })
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Could not load the form.'))
  }, [])

  if (!profile || !options) return error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>

  // a shorthand for replacing one field of the profile
  const set = <K extends keyof UserProfile>(key: K, value: UserProfile[K]) =>
    setProfile({ ...profile, [key]: value })

  function toggleEquipment(item: string) {
    const has = profile!.available_equipment.includes(item)
    set('available_equipment', has
      ? profile!.available_equipment.filter((e) => e !== item)
      : [...profile!.available_equipment, item])
  }

  function setPreference(exerciseId: string, preference: Preference) {
    const next = { ...profile! }
    for (const [p, field] of Object.entries(PREFERENCE_FIELDS)) {
      const without = next[field].filter((id) => id !== exerciseId)
      next[field] = p === preference ? [...without, exerciseId] : without
    }
    setProfile(next)
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setSaving(true)
    setError(null)
    try {
      await api.saveProfile(profile!)
      onSaved()
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not save the profile.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={submit}>
      <section className="card">
        <label className="field">
          Goal
          <select value={profile.goal} onChange={(e) => set('goal', e.target.value as UserProfile['goal'])}>
            {options.goals.map((g) => <option key={g} value={g}>{label(g)}</option>)}
          </select>
        </label>

        <label className="field">
          Experience
          <select
            value={profile.experience}
            onChange={(e) => set('experience', e.target.value as UserProfile['experience'])}
          >
            {options.experience_levels.map((x) => <option key={x} value={x}>{label(x)}</option>)}
          </select>
        </label>

        <div className="row">
          <label className="field">
            Days per week
            <input
              type="number" inputMode="numeric" min={1} max={7} value={profile.days_per_week}
              onChange={(e) => set('days_per_week', Number(e.target.value))}
            />
          </label>
          <label className="field">
            Minutes per workout
            <input
              type="number" inputMode="numeric" min={1} value={profile.max_workout_minutes}
              onChange={(e) => set('max_workout_minutes', Number(e.target.value))}
            />
          </label>
        </div>
        <p className="muted small">Only 5-day programs are available right now.</p>
      </section>

      <section className="card">
        <h2>Equipment</h2>
        <div className="chips">
          {options.equipment.map((item) => (
            <label key={item} className={`chip ${profile.available_equipment.includes(item) ? 'on' : ''}`}>
              <input
                type="checkbox"
                checked={profile.available_equipment.includes(item)}
                onChange={() => toggleEquipment(item)}
              />
              {label(item)}
            </label>
          ))}
        </div>
      </section>

      <section className="card">
        <h2>Exercises</h2>
        <p className="muted small">
          Preferred ones are picked first, avoided ones last, and excluded ones never.
        </p>
        <ul className="exercise-list">
          {exercises.map((ex) => (
            <li key={ex.id} className="pref-row">
              <div>
                <div className="exercise-name">{ex.name}</div>
                <div className="muted small">{label(ex.primary_muscle)}</div>
              </div>
              <select
                value={preferenceOf(profile, ex.id)}
                onChange={(e) => setPreference(ex.id, e.target.value as Preference)}
              >
                <option value="neutral">—</option>
                <option value="preferred">Preferred</option>
                <option value="avoided">Avoided</option>
                <option value="excluded">Excluded</option>
              </select>
            </li>
          ))}
        </ul>
      </section>

      {error && <p className="error">{error}</p>}
      <button type="submit" className="primary wide" disabled={saving}>
        {saving ? 'Saving…' : 'Save profile'}
      </button>
    </form>
  )
}
