<script setup lang="ts">
import { computed, ref } from 'vue'

import type { PlayerRelation, Stance } from '@/services/relations'

const props = defineProps<{
  relations: PlayerRelation[]
  pending: boolean
  errorMessage: string
}>()
const emit = defineEmits<{
  declare: [nickname: string, stance: Stance]
  withdraw: [playerId: number]
  close: []
}>()

const nickname = ref('')

function declare(stance: Stance) {
  const name = nickname.value.trim()
  if (name) emit('declare', name, stance)
}

const groups = computed(() =>
  [
    {
      title: 'relations.enemies',
      players: props.relations.filter((item) => item.relation === 'enemy'),
    },
    {
      title: 'relations.allies',
      players: props.relations.filter((item) => item.relation === 'ally'),
    },
    // Alliances that only one side has declared so far.
    {
      title: 'relations.offers',
      players: props.relations.filter((item) => item.relation === 'neutral'),
    },
  ].filter(({ players }) => players.length),
)

/** What explains why the player is on the list. */
function note({ relation, declared }: PlayerRelation) {
  if (relation === 'neutral') {
    return declared ? 'relations.waiting' : 'relations.offered'
  }
  if (relation === 'enemy' && declared !== 'enemy') {
    return 'relations.declaredByThem'
  }
  return null
}
</script>

<template>
  <section class="relations-panel game-frame" aria-labelledby="relations-title">
    <button
      type="button"
      class="close"
      :aria-label="$t('upgrade.close')"
      @click="emit('close')"
    >
      ✕
    </button>
    <h2 id="relations-title">{{ $t('relations.title') }}</h2>

    <form @submit.prevent>
      <input
        v-model="nickname"
        maxlength="50"
        :placeholder="$t('relations.nickname')"
        :aria-label="$t('relations.nickname')"
      />
      <div class="actions">
        <button
          type="button"
          class="button"
          :disabled="pending || !nickname.trim()"
          @click="declare('ally')"
        >
          {{ $t('relations.ally') }}
        </button>
        <button
          type="button"
          class="button ghost"
          :disabled="pending || !nickname.trim()"
          @click="declare('enemy')"
        >
          {{ $t('relations.enemy') }}
        </button>
      </div>
    </form>
    <p v-if="errorMessage" class="alert error">{{ errorMessage }}</p>

    <p v-if="!groups.length" class="note">{{ $t('relations.empty') }}</p>
    <template v-for="group in groups" :key="group.title">
      <h3>{{ $t(group.title) }}</h3>
      <ul>
        <li v-for="item in group.players" :key="item.player_id">
          <span>
            <strong>{{ item.nickname }}</strong>
            <small v-if="note(item)" class="note">{{ $t(note(item)!) }}</small>
          </span>
          <!-- An offer received: accepting it makes the alliance. -->
          <button
            v-if="item.received === 'ally' && !item.declared"
            type="button"
            class="button"
            :disabled="pending"
            @click="emit('declare', item.nickname, 'ally')"
          >
            {{ $t('relations.accept') }}
          </button>
          <button
            v-if="item.declared"
            type="button"
            class="button ghost"
            :disabled="pending"
            @click="emit('withdraw', item.player_id)"
          >
            {{ $t('relations.withdraw') }}
          </button>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.relations-panel {
  position: absolute;
  z-index: 47;
  top: 112px;
  right: 12px;
  width: min(100% - 24px, 320px);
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

input {
  width: 100%;
  margin-block: 6px 8px;
}

.actions {
  display: flex;
  gap: 8px;
}

ul {
  margin: 4px 0 0;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-block: 4px;
}

li span {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  overflow-wrap: anywhere;
}

.note {
  color: var(--color-muted);
  font-size: 0.85rem;
}
</style>
