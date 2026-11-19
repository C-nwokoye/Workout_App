import type {
  CompletedWorkout, Exercise, LogWorkoutInput, Options, UserProfile, WorkoutProgram,
} from './types'

// the Vite dev server forwards /api to FastAPI (see vite.config.ts)
const BASE = '/api'

// there is no login yet, so the app always acts as the default user
export const USER_ID = 1

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

// FastAPI errors look like {"detail": "..."} or, for validation errors, {"detail": [{"msg": "..."}, ...]}
function errorMessage(body: unknown, fallback: string): string {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join('; ')
  return fallback
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(BASE + path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(response.status, errorMessage(body, response.statusText))
  }
  return body as T
}

export const api = {
  getOptions: () => request<Options>('/options'),
  getExercises: () => request<Exercise[]>('/exercises'),
  getProfile: () => request<UserProfile>(`/users/${USER_ID}/profile`),
  saveProfile: (profile: UserProfile) =>
    request<UserProfile>(`/users/${USER_ID}/profile`, { method: 'PUT', body: JSON.stringify(profile) }),
  getCurrentProgram: () => request<WorkoutProgram>(`/users/${USER_ID}/program/current`),
  logDay: (dayId: number, input: LogWorkoutInput) =>
    request<{ id: number; status: string }>(`/users/${USER_ID}/program/days/${dayId}/log`, {
      method: 'POST',
      body: JSON.stringify(input),
    }),
  getHistory: () => request<CompletedWorkout[]>(`/users/${USER_ID}/history`),
}
