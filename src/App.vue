<script setup lang="ts">
import FinanceSidebar from "@/components/layout/FinanceSidebar.vue";
</script>

<template>
  <FinanceSidebar />
  <div class="app-content">
    <router-view />
  </div>
</template>

<style>
.app-content { padding-left: 180px; min-height: 100vh; }
</style>
