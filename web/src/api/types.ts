// TypeScript versions of the Pydantic schemas in api/schemas.py.
// Enums arrive as their string values; Python sets arrive as arrays.

export type TrainingGoal = 'strength' | 'hypertrophy' | 'strength_hypertrophy'
export type ExperienceLevel = 'beginner' | 'intermediate' | 'advanced'
export type Equipment = string
export type MuscleGroup = string
export type WorkoutType = string

export interface User {
  id: number
  username: string
  created_at: string
}

export interface Exercise {
  id: string
  name: string
  primary_muscle: MuscleGroup
  strength_suitability: string
  hypertrophy_suitability: string
  exercise_type: 'isolation' | 'compound'
  movement_pattern: string
  secondary_muscles: MuscleGroup[]
  equipment_required: Equipment[]
}

export interface Options {
  goals: TrainingGoal[]
  experience_levels: ExperienceLevel[]
  equipment: Equipment[]
}

export interface UserProfile {
  goal: TrainingGoal
  experience: ExperienceLevel
  days_per_week: number
  max_workout_minutes: number
  available_equipment: Equipment[]
  excluded_exercise_ids: string[]
  avoided_exercise_ids: string[]
  preferred_exercise_ids: string[]
}

export interface PrescribedExercise {
  exercise: Exercise
  emphasis: TrainingGoal
  sets: number
  min_reps: number
  max_reps: number
  rest_seconds: number
  recommended_weight: number | null
}

export interface WorkoutExercise extends PrescribedExercise {
  id: number // the program exercise id, used when logging
}

export interface Workout {
  id: number // the program day id, used when logging
  workout_type: WorkoutType
  completed: boolean
  exercises: WorkoutExercise[]
}

export interface WorkoutProgram {
  id: number
  week_start: string
  week_end: string
  workouts: Workout[]
}

export interface CompletedSet {
  reps: number
  weight: number
}

export interface CompletedWorkout {
  id: number
  program_day_id: number | null
  completed_at: string
  workout: { workout_type: WorkoutType; exercises: PrescribedExercise[] }
  completed_exercises: { workout_exercise: PrescribedExercise; completed_sets: CompletedSet[] }[]
}

export interface LogWorkoutInput {
  exercises: { program_exercise_id: number; completed_sets: CompletedSet[] }[]
  completed_at?: string
}
