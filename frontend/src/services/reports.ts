import { apiFetch } from '@/services/api'

export type Outcome = 'victory' | 'defeat' | 'draw' | 'undecided'

export interface ReportSummary {
  id: number
  finished_at: string
  q: number
  r: number
  /** Nicknames of the enemies. */
  players: string[]
  outcome: Outcome
  seen: boolean
}

export interface Report extends ReportSummary {
  sides: {
    player_id: number
    /** On the side of this player, who is one of these too. */
    ally: boolean
    nickname: string
    units: Record<string, number>
    survivors: Record<string, number>
  }[]
  rounds: {
    number: number
    /** Who could attack. */
    ranges: string[]
    /** Armies that joined just before this round. */
    arrivals: { player_id: number; units: Record<string, number> }[]
    attacks: {
      player_id: number
      unit_type: string
      count: number
      target_id: number
      target_type: string
      damage: number
      /** Percent. */
      bonus: number
    }[]
    losses: { player_id: number; unit_type: string; amount: number }[]
  }[]
}

export const fetchReports = async (worldId: number, token: string | null) =>
  (
    await apiFetch<{ reports: ReportSummary[] }>(`/worlds/${worldId}/reports`, {
      token,
    })
  ).reports

/** Also marks it as seen. */
export const fetchReport = (
  worldId: number,
  reportId: number,
  token: string | null,
) => apiFetch<Report>(`/worlds/${worldId}/reports/${reportId}`, { token })
