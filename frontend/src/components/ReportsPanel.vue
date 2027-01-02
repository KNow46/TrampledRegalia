<script setup lang="ts">
import { shallowRef } from 'vue'
import { useI18n } from 'vue-i18n'

import ReportView from '@/components/ReportView.vue'
import {
  fetchReport,
  type Report,
  type ReportSummary,
} from '@/services/reports'
import { serverDate } from '@/services/time'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{ worldId: number; reports: ReportSummary[] }>()
const emit = defineEmits<{
  /** A report has been opened. */
  seen: [reportId: number]
  close: []
}>()
const authStore = useAuthStore()
const { locale } = useI18n()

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

const date = (value: string) => serverDate(value).toLocaleString(locale.value)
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
      <button type="button" class="back" @click="report = null">
        ← {{ $t('reports.back') }}
      </button>
      <ReportView :key="report.id" :report="report" />
    </template>

    <p v-else-if="!reports.length" class="note">{{ $t('reports.empty') }}</p>
    <ul v-else>
      <li v-for="item in reports" :key="item.id">
        <button
          type="button"
          class="entry"
          :class="[item.outcome, { unseen: !item.seen }]"
          @click="open(item.id)"
        >
          <span class="line">
            <strong>{{ $t(`reports.outcome.${item.outcome}`) }}</strong>
            <small class="note">{{ date(item.finished_at) }}</small>
          </span>
          <span>
            {{ $t('reports.versus', { names: item.players.join(', ') }) }}
          </span>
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

h2 {
  font-family: var(--font-display);
  color: var(--color-heading);
  font-size: 1.2rem;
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

.back {
  border: 0;
  padding: 4px 0;
  background: none;
  color: var(--color-gold);
  cursor: var(--cursor-pointer);
}

ul {
  margin: 8px 0 0;
  padding: 0;
  list-style: none;
}

li {
  margin-block: 6px;
}

.entry {
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 6px 10px;
  border: 1px solid var(--color-border);
  border-left: 4px solid var(--color-muted);
  border-radius: 8px;
  background: rgb(0 0 0 / 22%);
  color: var(--color-text);
  cursor: var(--cursor-pointer);
  font: inherit;
  text-align: left;
}

.entry:hover {
  background: var(--color-wood-light);
}

.entry.victory {
  border-left-color: #ffd45c;
}

.entry.defeat {
  border-left-color: #c9453a;
}

.entry.unseen {
  border-top-color: var(--color-gold);
  border-right-color: var(--color-gold);
  border-bottom-color: var(--color-gold);
  background: var(--color-wood-light);
}

.line {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
}

.note {
  color: var(--color-muted);
  font-size: 0.85rem;
}
</style>
