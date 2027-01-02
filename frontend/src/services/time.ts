/** 75 -> "1:15", 3700 -> "1:01:40". */
export function formatDuration(seconds: number): string {
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  const pad = (value: number) => String(value).padStart(2, '0')
  const rest = pad(seconds % 60)
  return hours ? `${hours}:${pad(minutes)}:${rest}` : `${minutes}:${rest}`
}

/** The server's times are UTC without saying so. */
export const serverDate = (value: string) =>
  new Date(/[Z+]/.test(value) ? value : `${value}Z`)
