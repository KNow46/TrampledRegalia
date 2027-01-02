<script setup lang="ts">
// One report: what matters at first sight, the course of the battle on demand.
import { computed, shallowRef } from 'vue'
import { useI18n } from 'vue-i18n'

import BattleReplay from '@/components/BattleReplay.vue'
import type { Report } from '@/services/reports'
import { serverDate } from '@/services/time'

const props = defineProps<{ report: Report }>()
const { t, locale } = useI18n()

const watching = shallowRef(false)
const detailed = shallowRef(false)

const images = `${import.meta.env.BASE_URL}images/units/icons`

const date = computed(() =>
  serverDate(props.report.finished_at).toLocaleString(locale.value),
)

const total = (units: Record<string, number>) =>
  Object.values(units).reduce((sum, amount) => sum + amount, 0)

const sides = computed(() =>
  [true, false].map((ally) => ({
    ally,
    players: props.report.sides
      .filter((side) => side.ally === ally)
      .map((side) => ({
        id: side.player_id,
        nickname: side.nickname,
        lost: total(side.units) - total(side.survivors),
        brought: total(side.units),
        units: Object.entries(side.units).map(([type, brought]) => ({
          type,
          brought,
          left: side.survivors[type] ?? 0,
        })),
      })),
  })),
)

const player = (playerId: number) =>
  props.report.sides.find((side) => side.player_id === playerId)

const unitList = (units: Record<string, number>) =>
  Object.entries(units)
    .map(([unitType, amount]) => `${amount}× ${t(`units.${unitType}`)}`)
    .join(', ')

function strikes(attacks: Report['rounds'][number]['attacks']) {
  const byAttacker = new Map<string, typeof attacks>()
  for (const attack of attacks) {
    const key = `${attack.player_id}:${attack.unit_type}`
    byAttacker.set(key, [...(byAttacker.get(key) ?? []), attack])
  }
  return [...byAttacker.values()]
}

const rounds = computed(() =>
  props.report.rounds.map((round) => {
    const lost = (ally: boolean) =>
      round.losses
        .filter((loss) => player(loss.player_id)?.ally === ally)
        .reduce((sum, loss) => sum + loss.amount, 0)
    return {
      ...round,
      // One entry for the units of a type of one player, whatever they hit.
      strikes: strikes(round.attacks),
      // The same names as in the replay.
      stage: round.ranges.includes('melee')
        ? 2
        : round.ranges.includes('medium')
          ? 1
          : 0,
      ownLost: lost(true),
      enemyLost: lost(false),
    }
  }),
)

const percent = (bonus: number) =>
  bonus ? ` (${bonus > 0 ? '+' : ''}${bonus}%)` : ''
</script>

<template>
  <header class="result" :class="report.outcome">
    <strong>{{ $t(`reports.outcome.${report.outcome}`) }}</strong>
    <span>{{
      $t('reports.versus', { names: report.players.join(', ') })
    }}</span>
    <small>
      {{ date }} ·
      {{ $t('reports.rounds', { number: report.rounds.length }) }}
    </small>
  </header>

  <section
    v-for="side in sides"
    :key="String(side.ally)"
    class="side"
    :class="{ enemy: !side.ally }"
  >
    <h3>{{ $t(side.ally ? 'reports.ownSide' : 'reports.otherSide') }}</h3>
    <div v-for="item in side.players" :key="item.id" class="player">
      <p class="who">
        <strong>{{ item.nickname }}</strong>
        <span :class="{ fallen: item.lost }">
          {{
            item.lost
              ? $t('reports.lost', { lost: item.lost, total: item.brought })
              : $t('reports.noLosses')
          }}
        </span>
      </p>
      <ul class="units">
        <li
          v-for="unit in item.units"
          :key="unit.type"
          :class="{ gone: !unit.left }"
          :title="$t(`units.${unit.type}`)"
        >
          <img
            :src="`${images}/${unit.type}.webp`"
            :alt="$t(`units.${unit.type}`)"
          />
          <span
            ><strong>{{ unit.left }}</strong> / {{ unit.brought }}</span
          >
        </li>
      </ul>
    </div>
  </section>
  <p class="note legend">{{ $t('reports.legend') }}</p>

  <div v-if="report.rounds.length" class="actions">
    <button type="button" class="button" @click="watching = true">
      {{ $t('reports.watch') }}
    </button>
    <button
      type="button"
      class="button ghost"
      :aria-expanded="detailed"
      @click="detailed = !detailed"
    >
      {{ $t(detailed ? 'reports.hideDetails' : 'reports.details') }}
    </button>
  </div>
  <BattleReplay v-if="watching" :report="report" @close="watching = false" />

  <div v-if="detailed" class="rounds">
    <details v-for="round in rounds" :key="round.number">
      <summary>
        <span>
          {{ $t('reports.round', { number: round.number }) }}
          <small class="note">
            {{ $t(`replay.stages.${round.stage}`) }}
          </small>
        </span>
        <span class="score">
          <span v-if="round.ownLost" class="own">−{{ round.ownLost }}</span>
          <span v-if="round.enemyLost" class="foe">−{{ round.enemyLost }}</span>
        </span>
      </summary>
      <p
        v-for="(arrival, index) in round.arrivals"
        :key="index"
        class="arrival"
      >
        {{
          $t('reports.arrives', {
            name: player(arrival.player_id)?.nickname,
            units: unitList(arrival.units),
          })
        }}
      </p>
      <ul>
        <li v-for="(loss, index) in round.losses" :key="index" class="loss">
          {{
            $t('reports.loses', {
              name: player(loss.player_id)?.nickname,
              units: `${loss.amount}× ${$t(`units.${loss.unit_type}`)}`,
            })
          }}
        </li>
      </ul>
      <p v-if="round.attacks.length" class="note">
        {{ $t('reports.damageDealt') }}
      </p>
      <p v-else class="note">
        {{ $t('reports.noAttacks') }}
      </p>
      <ul>
        <li
          v-for="(strike, index) in round.strikes"
          :key="index"
          class="strike"
          :class="{ enemy: !player(strike[0]!.player_id)?.ally }"
        >
          <img :src="`${images}/${strike[0]!.unit_type}.webp`" alt="" />
          <div>
            <strong>
              {{ strike[0]!.count }}× {{ $t(`units.${strike[0]!.unit_type}`) }}
            </strong>
            <small class="note">{{
              player(strike[0]!.player_id)?.nickname
            }}</small>
            <div class="targets">
              <span v-for="attack in strike" :key="attack.target_type">
                {{ $t(`units.${attack.target_type}`) }}
                <strong>{{ attack.damage }}</strong
                >{{ percent(attack.bonus) }}
              </span>
            </div>
          </div>
        </li>
      </ul>
    </details>
  </div>
</template>

<style scoped>
.result {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-top: 10px;
  padding: 10px;
  border: 1px solid var(--color-border);
  border-radius: 10px;
  background: rgb(0 0 0 / 30%);
  text-align: center;
}

.result strong {
  font-family: var(--font-display);
  font-size: 1.6rem;
  line-height: 1.2;
}

.result small {
  color: var(--color-muted);
}

.result.victory {
  border-color: var(--color-gold);
}

.result.victory strong {
  color: #ffd45c;
}

.result.defeat {
  border-color: #a8342a;
}

.result.defeat strong {
  color: #ff8a70;
}

.side {
  margin-top: 10px;
  padding: 8px 10px;
  border-left: 4px solid #3f86d6;
  border-radius: 8px;
  background: rgb(0 0 0 / 22%);
}

.side.enemy {
  border-left-color: #c9453a;
}

h3 {
  color: var(--color-muted);
  font-size: 0.75rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.player + .player {
  margin-top: 8px;
}

.who {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

.who span {
  color: var(--color-muted);
  font-size: 0.85rem;
}

.who span.fallen,
.loss,
.foe {
  color: #ff9d85;
}

ul {
  margin: 4px 0 0;
  padding: 0;
  list-style: none;
}

.units {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(86px, 1fr));
  gap: 4px;
}

.units li {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 3px 6px;
  border-radius: 6px;
  background: rgb(255 255 255 / 7%);
  font-size: 0.85rem;
  white-space: nowrap;
}

.units li.gone {
  opacity: 0.5;
}

.units li.gone img {
  filter: grayscale(1);
}

.units img {
  width: 28px;
  height: 28px;
  object-fit: contain;
}

.units strong {
  font-size: 1rem;
}

.legend {
  margin-top: 4px;
  text-align: right;
}

.actions {
  display: flex;
  justify-content: center;
  gap: 8px;
  margin-top: 10px;
}

.rounds {
  margin-top: 10px;
}

details {
  border-top: 1px solid var(--color-border);
  padding: 4px 0;
}

summary {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  cursor: var(--cursor-pointer);
}

summary small {
  margin-left: 4px;
}

.score {
  display: flex;
  gap: 10px;
  font-weight: 700;
}

.own {
  color: #8cc4ff;
}

details li {
  margin-block: 3px;
  font-size: 0.85rem;
}

.strike {
  display: flex;
  gap: 8px;
  padding: 4px 8px;
  border-left: 3px solid #3f86d6;
  border-radius: 6px;
  background: rgb(0 0 0 / 22%);
}

.strike.enemy {
  border-left-color: #c9453a;
}

.strike img {
  width: 30px;
  height: 30px;
  object-fit: contain;
}

.targets {
  display: flex;
  flex-wrap: wrap;
  column-gap: 12px;
}

.strike small {
  margin-left: 6px;
}

.actions .button {
  flex: 1;
}

.arrival {
  color: var(--color-heading);
  font-weight: 700;
}

.note {
  color: var(--color-muted);
  font-size: 0.8rem;
}
</style>
