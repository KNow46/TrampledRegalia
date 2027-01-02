<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, shallowRef } from 'vue'

import {
  buildRounds,
  effectsAt,
  projectilesAt,
  roundDuration,
  stacksAt,
} from '@/battle/replay'
import type { Report } from '@/services/reports'

const props = defineProps<{ report: Report }>()
const emit = defineEmits<{ close: [] }>()

const images = `${import.meta.env.BASE_URL}images/battle`
const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches

const rounds = computed(() => buildRounds(props.report))
// When every round begins, and last when the battle ends.
const starts = computed(() =>
  rounds.value.reduce(
    (times, item) => [...times, times.at(-1)! + roundDuration(item)],
    [0],
  ),
)
const duration = computed(() => starts.value.at(-1)!)
/** Milliseconds from the start of the battle. */
const elapsed = ref(0)
const playing = shallowRef(true)
const speed = shallowRef(1)
const dialog = shallowRef<HTMLDialogElement | null>(null)

const ended = computed(() => elapsed.value >= duration.value)
// The last round that has begun.
const roundIndex = computed(() => {
  const next = starts.value.findIndex((start) => start > elapsed.value)
  return Math.max(0, (next < 0 ? rounds.value.length : next) - 1)
})
const round = computed(() => rounds.value[roundIndex.value])
// At the very end the last round stays, with everything over.
const time = computed(() => elapsed.value - starts.value[roundIndex.value]!)

const stacks = computed(() =>
  round.value ? stacksAt(round.value, time.value, calm) : [],
)
const projectiles = computed(() =>
  round.value ? projectilesAt(round.value, time.value, calm) : [],
)
const effects = computed(() =>
  round.value ? effectsAt(round.value, time.value) : [],
)

// Said when the armies get to a new distance.
const announced = computed(() =>
  round.value && time.value < round.value.lead + 600 && round.value.lead
    ? round.value.stage
    : null,
)

const names = (ally: boolean) =>
  props.report.sides
    .filter((side) => side.ally === ally)
    .map((side) => side.nickname)
    .join(', ')

let frame = 0
let last = 0
function tick(now: number) {
  // A long gap, e.g. a hidden tab, does not skip a part of the battle.
  if (playing.value && last)
    elapsed.value = Math.min(
      duration.value,
      elapsed.value + Math.min(now - last, 100) * speed.value,
    )
  last = now
  frame = requestAnimationFrame(tick)
}

function toggle() {
  if (ended.value) {
    elapsed.value = 0
    playing.value = true
  } else {
    playing.value = !playing.value
  }
}

onMounted(() => {
  // A modal dialog keeps the focus inside and closes on Escape.
  dialog.value?.showModal()
  frame = requestAnimationFrame(tick)
})
onUnmounted(() => cancelAnimationFrame(frame))
</script>

<template>
  <Teleport to="body">
    <dialog
      ref="dialog"
      class="replay game-frame"
      :aria-label="$t('replay.title')"
      @close="emit('close')"
    >
      <header>
        <strong class="own">{{ names(true) }}</strong>
        <span v-if="round">
          {{
            $t('replay.round', {
              number: round.number,
              total: rounds.length,
            })
          }}
          <small class="note">
            {{ round.ranges.map((range) => $t(`ranges.${range}`)).join(', ') }}
          </small>
        </span>
        <strong class="enemy">{{ names(false) }}</strong>
      </header>

      <div
        class="field"
        :style="{ backgroundImage: `url(${images}/field.webp)` }"
      >
        <div
          v-for="item in stacks"
          :key="item.stack"
          class="stack"
          :class="[item.side, { hit: item.hit }]"
          :style="{
            left: `${item.x}%`,
            top: `${item.y}%`,
            height: `${item.height}%`,
            zIndex: Math.round(item.y),
            opacity: 1 - item.falling,
          }"
        >
          <!-- All three are there all the time, so that none of them flickers
               while it loads. -->
          <div
            class="figure"
            :style="{
              rotate: `${item.falling * (item.side === 'own' ? -40 : 40)}deg`,
            }"
          >
            <img
              v-for="index in 3"
              :key="index"
              :class="{ shown: item.frame === index - 1 }"
              :src="`${images}/units/${item.unitType}_${index}.webp`"
              alt=""
              draggable="false"
            />
          </div>
          <span
            v-if="item.lost"
            class="lost"
            :style="{
              translate: `-50% ${-item.rise * 100}%`,
              opacity: 1 - item.rise ** 3,
            }"
          >
            −{{ item.lost }}
          </span>
        </div>

        <!-- Apart from the stacks, so that no figure covers a number. -->
        <span
          v-for="item in stacks"
          :key="`count:${item.stack}`"
          class="count"
          :class="item.side"
          :style="{
            left: `${item.x}%`,
            top: `${item.y}%`,
            opacity: 1 - item.falling,
          }"
        >
          {{ item.count }}
          <span class="sr-only">{{ $t(`units.${item.unitType}`) }}</span>
        </span>

        <img
          v-for="item in projectiles"
          :key="item.id"
          class="flying"
          :src="`${images}/${item.image}.webp`"
          alt=""
          :style="{
            left: `${item.x}%`,
            top: `${item.y}%`,
            width: `${item.width}%`,
            rotate: `${item.angle}deg`,
          }"
        />
        <img
          v-for="item in effects"
          :key="item.id"
          class="flying"
          :src="`${images}/${item.image}.webp`"
          alt=""
          :style="{
            left: `${item.x}%`,
            top: `${item.y}%`,
            width: `${item.width}%`,
            opacity: item.opacity,
          }"
        />

        <p v-if="announced !== null" class="stage">
          {{ $t(`replay.stages.${announced}`) }}
        </p>
        <p v-if="ended" class="outcome">
          {{ $t(`reports.outcome.${report.outcome}`) }}
        </p>
      </div>

      <footer>
        <button type="button" class="button ghost" @click="toggle">
          {{
            $t(
              ended ? 'replay.again' : playing ? 'replay.pause' : 'replay.play',
            )
          }}
        </button>
        <button
          v-for="value in [1, 2, 4]"
          :key="value"
          type="button"
          class="button ghost"
          :class="{ chosen: speed === value }"
          :aria-pressed="speed === value"
          @click="speed = value"
        >
          {{ value }}×
        </button>
        <button
          type="button"
          class="button ghost"
          :disabled="ended"
          @click="elapsed = duration"
        >
          {{ $t('replay.skip') }}
        </button>
        <button type="button" class="button ghost" @click="dialog?.close()">
          {{ $t('upgrade.close') }}
        </button>
      </footer>
    </dialog>
  </Teleport>
</template>

<style scoped>
.replay {
  /* As wide as fits with the header and the buttons on the screen. */
  width: min(96vw, 1200px, (100dvh - 150px) * 16 / 9 + 24px);
  max-width: none;
  max-height: none;
  margin: auto;
  padding: 10px 12px;
  border-radius: 12px;
  color: var(--color-text);
}

.replay::backdrop {
  background: rgb(0 0 0 / 70%);
}

header {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  gap: 8px;
  margin-bottom: 8px;
  font-family: var(--font-display);
  text-align: center;
}

header .own {
  color: #6fb4ff;
  text-align: left;
}

header .enemy {
  color: #ff8a70;
  text-align: right;
}

.note {
  display: block;
  color: var(--color-muted);
  font-size: 0.8rem;
}

.field {
  position: relative;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  container-type: size;
  border-radius: 8px;
  background-position: center;
  background-size: cover;
  user-select: none;
}

.stack {
  position: absolute;
  /* `left` and `top` say where the feet are. */
  translate: -50% -100%;
}

.figure {
  position: relative;
  height: 100%;
  transform-origin: 50% 100%;
}

/* The first picture gives the size; the other two lie on it. */
.figure img {
  position: absolute;
  top: 0;
  left: 0;
  height: 100%;
  max-width: none;
  visibility: hidden;
  filter: drop-shadow(0 0.4cqh 0.4cqh rgb(0 0 0 / 55%));
}

.figure img:first-child {
  position: static;
  display: block;
}

.figure img.shown {
  visibility: visible;
}

.stack.enemy .figure img {
  scale: -1 1;
}

.stack.hit .figure img {
  filter: sepia(0.5) saturate(2) hue-rotate(-25deg)
    drop-shadow(0 0 0.8cqh #ff3b1f);
}

.count {
  position: absolute;
  z-index: 150;
  translate: -50% -60%;
  min-width: 2.4em;
  padding: 0 0.4em;
  border: 1px solid #f0e0bb;
  border-radius: 0.3em;
  background: #2760a8;
  color: #fff;
  font-size: 1.8cqw;
  font-weight: 700;
  text-align: center;
}

.count.enemy {
  background: #a8342a;
}

.lost {
  position: absolute;
  top: 30%;
  left: 50%;
  z-index: 1;
  color: #fff;
  font-size: 3.4cqw;
  font-weight: 900;
  text-shadow:
    0 0 3px #b00,
    0 0 6px #b00,
    0 2px 3px #000;
}

.flying {
  position: absolute;
  z-index: 200;
  max-width: none;
  translate: -50% -50%;
  pointer-events: none;
}

.stage {
  position: absolute;
  z-index: 300;
  top: 14%;
  left: 50%;
  translate: -50% -50%;
  color: #f0e0bb;
  font-family: var(--font-display);
  font-size: 3.5cqw;
  font-weight: 700;
  white-space: nowrap;
  text-shadow:
    0 2px 4px #000,
    0 0 12px #000;
}

.outcome {
  position: absolute;
  z-index: 300;
  top: 22%;
  left: 50%;
  translate: -50% -50%;
  color: #ffd45c;
  font-family: var(--font-display);
  font-size: 7cqw;
  font-weight: 700;
  white-space: nowrap;
  text-shadow:
    0 2px 4px #000,
    0 0 16px #000;
}

footer {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px;
  margin-top: 8px;
}

.chosen {
  border-color: var(--color-gold);
}

.sr-only {
  position: absolute;
  overflow: hidden;
  width: 1px;
  height: 1px;
  clip-path: inset(50%);
  white-space: nowrap;
}
</style>
