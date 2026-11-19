// "upper_strength" -> "Upper Strength"
export function label(value: string): string {
  return value
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ')
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' })
}

export function formatRest(seconds: number): string {
  return seconds >= 60 ? `${Math.round(seconds / 60 * 10) / 10} min rest` : `${seconds}s rest`
}
