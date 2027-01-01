<script setup lang="ts">
import { onBeforeUnmount, onMounted, shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { fetchResources, RESOURCES, type Resources } from '@/services/worlds'
import { useAuthStore } from '@/stores/auth'

// Raise `version` to load the amounts again.
const props = defineProps<{ worldId: number; version?: number }>()
const emit = defineEmits<{ loaded: [resources: Resources] }>()
const authStore = useAuthStore()
const { locale } = useI18n()
const resources = shallowRef<Resources | null>(null)

const iconUrl = (name: string) =>
  `${import.meta.env.BASE_URL}images/resources/${name}.png`

// Large amounts are shortened (125 tys.) so that the bar fits on a phone.
const format = (value: number) =>
  new Intl.NumberFormat(locale.value, {
    notation: value >= 100_000 ? 'compact' : 'standard',
  }).format(value)

async function load() {
  try {
    resources.value = await fetchResources(props.worldId, authStore.token)
    emit('loaded', resources.value)
  } catch (error) {
    // The view stays usable without the bar.
    console.error(error)
  }
}

onMounted(load)
// Production adds to the amounts all the time.
const timer = window.setInterval(load, 15_000)
onBeforeUnmount(() => window.clearInterval(timer))
watch(() => props.version, load)
</script>

<template>
  <ul v-if="resources" class="resource-bar game-frame">
    <li v-for="name in RESOURCES" :key="name" :title="$t(`resources.${name}`)">
      <img
        :src="iconUrl(name)"
        :alt="$t(`resources.${name}`)"
        draggable="false"
      />
      <span class="values">
        <strong>{{ format(resources[name].amount) }}</strong>
        <small :class="{ losing: resources[name].per_hour < 0 }">
          {{ resources[name].per_hour < 0 ? '' : '+'
          }}{{ format(resources[name].per_hour) }}/h
        </small>
      </span>
    </li>
    <li
      v-if="
        resources.hunger ||
        (resources.food.amount === 0 && resources.food.per_hour < 0)
      "
      class="hunger"
      role="status"
    >
      <strong>{{ $t('hunger.title') }} −{{ resources.hunger }}%</strong>
      <small>{{ $t('hunger.effect') }}</small>
    </li>
  </ul>
</template>

<style scoped>
.resource-bar {
  position: absolute;
  z-index: 45;
  top: 12px;
  left: 50%;
  translate: -50% 0;
  display: flex;
  gap: 18px;
  margin: 0;
  padding: 6px 16px;
  border-radius: 10px;
  list-style: none;
  white-space: nowrap;
  user-select: none;
}

li {
  display: flex;
  align-items: center;
  gap: 6px;
}

img {
  width: 32px;
  height: 32px;
  object-fit: contain;
}

.values {
  display: flex;
  flex-direction: column;
  line-height: 1.1;
}

small {
  color: var(--color-muted);
  font-size: 0.75rem;
}

small.losing {
  color: #ff8a70;
}

.hunger {
  position: absolute;
  top: calc(100% + 4px);
  left: 50%;
  translate: -50% 0;
  flex-direction: column;
  gap: 0;
  padding: 3px 12px;
  border: 1px solid #ff8a70;
  border-radius: 8px;
  background: rgb(60 16 10 / 92%);
  color: #ffb4a2;
}

.hunger small {
  color: inherit;
}

/* On narrow screens the top is taken by the back button. */
@media (max-width: 960px) {
  .resource-bar {
    top: auto;
    bottom: max(8px, env(safe-area-inset-bottom));
    justify-content: space-between;
    gap: 6px;
    width: min(100% - 16px, 520px);
    padding: 6px 8px;
  }

  .hunger {
    top: auto;
    bottom: calc(100% + 4px);
  }

  li {
    gap: 3px;
    font-size: 0.85rem;
  }

  img {
    width: 24px;
    height: 24px;
  }
}
</style>
