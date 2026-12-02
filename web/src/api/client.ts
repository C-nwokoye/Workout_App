import type {
  CompletedWorkout, Exercise, LogWorkoutInput, Options, User, UserProfile, WorkoutProgram,
} from './types'

// the Vite dev server forwards /api to FastAPI (see vite.config.ts)
const BASE = '/api'

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

// App registers this so any request that finds the session gone (401) sends the user back to the login screen
let onUnauthorized: () => void = () => {}
export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler
}

// FastAPI errors look like {"detail": "..."} or, for validation errors, {"detail": [{"msg": "..."}, ...]}
function errorMessage(body: unknown, fallback: string): string {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join('; ')
  return fallback
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  // the session cookie is sent automatically because the API is on the same origin as the page
  const response = await fetch(BASE + path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    // a failed login is also a 401, but that's a wrong password, not an expired session
    if (response.status === 401 && path !== '/auth/login') onUnauthorized()
    throw new ApiError(response.status, errorMessage(body, response.statusText))
  }
  return body as T
}

export const api = {
  login: (username: string, password: string) =>
    request<User>('/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) }),
  logout: () => request<null>('/auth/logout', { method: 'POST' }),
  getMe: () => request<User>('/auth/me'),
  getOptions: () => request<Options>('/options'),
  getExercises: () => request<Exercise[]>('/exercises'),
  getProfile: () => request<UserProfile>('/me/profile'),
  saveProfile: (profile: UserProfile) =>
    request<UserProfile>('/me/profile', { method: 'PUT', body: JSON.stringify(profile) }),
  getCurrentProgram: () => request<WorkoutProgram>('/me/program/current'),
  logDay: (dayId: number, input: LogWorkoutInput) =>
    request<{ id: number; status: string }>(`/me/program/days/${dayId}/log`, {
      method: 'POST',
      body: JSON.stringify(input),
    }),
  getHistory: () => request<CompletedWorkout[]>('/me/history'),
}
