<script setup lang="ts">
// Two knights sparring: the same picture twice, facing each other. They take
// turns to lunge, and the blades flash when they meet.
const image = `${import.meta.env.BASE_URL}images/units/swordsman.webp`
</script>

<template>
  <div class="training" aria-hidden="true">
    <div class="fighter">
      <img :src="image" alt="" draggable="false" />
    </div>
    <div class="fighter right">
      <img :src="image" alt="" draggable="false" />
    </div>
    <span class="spark"></span>
    <span class="spark second"></span>
  </div>
</template>

<style scoped>
.training {
  --turn: 1.8s;
  position: absolute;
  display: flex;
  translate: -50% -50%;
  pointer-events: none;
}

.fighter {
  width: 50%;
  transform-origin: 50% 100%;
  animation: lunge var(--turn) ease-in-out infinite;
}

.fighter.right {
  --towards: -1;
  animation-delay: calc(var(--turn) / -2);
}

.right img {
  scale: -1 1;
}

img {
  display: block;
  width: 100%;
  filter: drop-shadow(0 2px 2px rgb(0 0 0 / 55%));
}

@keyframes lunge {
  0%,
  45%,
  100% {
    transform: none;
  }

  15% {
    /* Drawing back. */
    transform: translateX(calc(var(--towards, 1) * -8%))
      rotate(calc(var(--towards, 1) * -6deg));
  }

  28% {
    transform: translateX(calc(var(--towards, 1) * 22%))
      rotate(calc(var(--towards, 1) * 11deg));
  }
}

.spark {
  position: absolute;
  top: 52%;
  left: 52%;
  width: 26%;
  aspect-ratio: 1;
  translate: -50% -50%;
  background: radial-gradient(#fff 0 12%, #ffd45c 30%, transparent 70%);
  clip-path: polygon(
    50% 0,
    60% 38%,
    100% 50%,
    60% 62%,
    50% 100%,
    40% 62%,
    0 50%,
    40% 38%
  );
  opacity: 0;
  animation: clash var(--turn) linear infinite;
}

.spark.second {
  left: 48%;
  animation-delay: calc(var(--turn) / -2);
}

@keyframes clash {
  0%,
  25%,
  40%,
  100% {
    opacity: 0;
    scale: 0.4;
  }

  29% {
    opacity: 1;
    scale: 1.2;
  }
}

@media (prefers-reduced-motion: reduce) {
  .fighter,
  .spark {
    animation: none;
  }
}
</style>
