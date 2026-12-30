<script setup lang="ts">
import { RouterLink } from 'vue-router'
</script>

<template>
  <main class="page page-center">
    <section class="panel hero-panel">
      <h1>Trampled Regalia</h1>
      <p>Log in to your dashboard or create an account.</p>

      <div class="button-row">
        <RouterLink class="button" to="/login">Log in</RouterLink>
        <RouterLink class="button ghost" to="/register">Register</RouterLink>
      </div>
    </section>
  </main>
</template>
