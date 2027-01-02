<script setup lang="ts">
import { shallowRef } from 'vue'
import { useI18n } from 'vue-i18n'

import {
  fetchReport,
  type Report,
  type ReportSummary,
} from '@/services/reports'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{ worldId: number; reports: ReportSummary[] }>()
const emit = defineEmits<{
  /** A report has been opened. */
  seen: [reportId: number]
  close: []
}>()
const authStore = useAuthStore()
const { t, locale } = useI18n()

const report = shallowRef<Report | null>(null)
const errorMessage = shallowRef('')

async function open(id: number) {
  errorMessage.value = ''
  try {
    report.value = await fetchReport(props.worldId, id, authStore.token)
    emit('seen', id)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : String(error)
  }
}

const date = (value: string) =>
  // The server's times are UTC without saying so.
  new Date(/[Z+]/.test(value) ? value : `${value}Z`).toLocaleString(
    locale.value,
  )

const name = (playerId: number) =>
  report.value?.sides.find((side) => side.player_id === playerId)?.nickname

const unitList = (units: Record<string, number>) =>
  Object.entries(units)
    .map(([unitType, amount]) => `${amount}× ${t(`units.${unitType}`)}`)
    .join(', ') || t('reports.nobody')

const percent = (bonus: number) =>
  bonus ? ` (${bonus > 0 ? '+' : ''}${bonus}%)` : ''
</script>

<template>
  <section class="reports-panel game-frame" aria-labelledby="reports-title">
    <button
      type="button"
      class="close"
      :aria-label="$t('upgrade.close')"
      @click="emit('close')"
    >
      ✕
    </button>
    <h2 id="reports-title">{{ $t('reports.title') }}</h2>
    <p v-if="errorMessage" class="alert error">{{ errorMessage }}</p>

    <template v-if="report">
      <button type="button" class="button ghost" @click="report = null">
        {{ $t('reports.back') }}
      </button>
      <h3>
        {{ $t(`reports.outcome.${report.outcome}`) }} ·
        {{ date(report.finished_at) }}
      </h3>
      <template v-for="ally in [true, false]" :key="String(ally)">
        <h3>{{ $t(ally ? 'reports.ownSide' : 'reports.otherSide') }}</h3>
        <ul>
          <li
            v-for="side in report.sides.filter((item) => item.ally === ally)"
            :key="side.player_id"
          >
            <strong>{{ side.nickname }}</strong>
            <div>
              {{ $t('reports.brought', { units: unitList(side.units) }) }}
            </div>
            <div>
              {{ $t('reports.left', { units: unitList(side.survivors) }) }}
            </div>
          </li>
        </ul>
      </template>

      <template v-for="round in report.rounds" :key="round.number">
        <h3>{{ $t('reports.round', { number: round.number }) }}</h3>
        <p
          v-for="(arrival, index) in round.arrivals"
          :key="index"
          class="arrival"
        >
          {{
            $t('reports.arrives', {
              name: name(arrival.player_id),
              units: unitList(arrival.units),
            })
          }}
        </p>
        <p class="note">
          {{ $t('reports.attacking') }}
          {{ round.ranges.map((range) => $t(`ranges.${range}`)).join(', ') }}
        </p>
        <p v-if="!round.attacks.length" class="note">
          {{ $t('reports.noAttacks') }}
        </p>
        <ul>
          <li v-for="(attack, index) in round.attacks" :key="index">
            {{ name(attack.player_id) }}: {{ attack.count }}×
            {{ $t(`units.${attack.unit_type}`) }} →
            {{ name(attack.target_id) }}:
            {{ $t(`units.${attack.target_type}`) }},
            {{ $t('reports.damage', { damage: attack.damage })
            }}{{ percent(attack.bonus) }}
          </li>
        </ul>
        <ul class="losses">
          <li v-for="(loss, index) in round.losses" :key="index">
            {{
              $t('reports.loses', {
                name: name(loss.player_id),
                units: `${loss.amount}× ${$t(`units.${loss.unit_type}`)}`,
              })
            }}
          </li>
        </ul>
      </template>
    </template>

    <p v-else-if="!reports.length" class="note">{{ $t('reports.empty') }}</p>
    <ul v-else>
      <li v-for="item in reports" :key="item.id">
        <button
          type="button"
          class="entry"
          :class="{ unseen: !item.seen }"
          @click="open(item.id)"
        >
          {{ $t(`reports.outcome.${item.outcome}`) }} ·
          {{ item.players.join(', ') }}
          <small class="note">{{ date(item.finished_at) }}</small>
        </button>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.reports-panel {
  position: absolute;
  z-index: 48;
  top: 112px;
  right: 12px;
  width: min(100% - 24px, 420px);
  max-height: calc(100dvh - 210px);
  overflow-y: auto;
  padding: 12px 16px 16px;
  border-radius: 12px;
}

h2,
h3 {
  font-family: var(--font-display);
  color: var(--color-heading);
}

h2 {
  font-size: 1.2rem;
}

h3 {
  margin-top: 12px;
  font-size: 1rem;
}

.close {
  position: absolute;
  top: 8px;
  right: 10px;
  border: 0;
  background: none;
  color: var(--color-muted);
  font-size: 1.1rem;
}

ul {
  margin: 4px 0;
  padding: 0;
  list-style: none;
}

li {
  margin-block: 4px;
  font-size: 0.9rem;
}

.arrival {
  color: var(--color-heading);
  font-weight: 700;
}

.losses {
  color: #ff9d85;
}

.entry {
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 6px 10px;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background: none;
  color: var(--color-text);
  font: inherit;
  text-align: left;
}

.entry.unseen {
  border-color: var(--color-gold);
  background: var(--color-wood-light);
  font-weight: 700;
}

.note {
  color: var(--color-muted);
  font-size: 0.85rem;
}
</style>
