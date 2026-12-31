<script setup lang="ts">
import { RouterLink } from 'vue-router'
</script>

<template>
  <main class="page page-center">
    <section class="panel hero-panel">
      <h1>
        <img
          class="hero-logo"
          src="/images/ui/logo.webp"
          alt="Trampled Regalia"
        />
      </h1>
      <p>{{ $t('welcome.intro') }}</p>

      <div class="button-row">
        <RouterLink class="button" to="/login">{{
          $t('nav.login')
        }}</RouterLink>
        <RouterLink class="button ghost" to="/register">{{
          $t('nav.register')
        }}</RouterLink>
      </div>
    </section>
  </main>
</template>
