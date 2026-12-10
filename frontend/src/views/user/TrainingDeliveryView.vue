<script setup lang="ts">
import TrainingDeliveryPanel from '@/components/delivery/TrainingDeliveryPanel.vue'
</script>

<template>
  <div class="learner-delivery">
    <router-link :to="{ name: 'camps' }">返回我的训练营</router-link>
    <TrainingDeliveryPanel />
  </div>
</template>

<style scoped>
.learner-delivery {
  display: grid;
  gap: 12px;
  width: min(100%, 950px);
  margin: 0 auto;
  padding: 16px;
}
</style>
