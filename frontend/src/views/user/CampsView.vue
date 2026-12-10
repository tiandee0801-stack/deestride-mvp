<script setup lang="ts">
import CampAccessPanel from '@/components/camps/CampAccessPanel.vue'
</script>

<template>
  <div class="learner-camps">
    <nav class="learner-camps-nav" aria-label="训练营操作">
      <router-link to="/profile">返回我的资料</router-link>
      <router-link :to="{ name: 'training-delivery' }">查看课程与训练任务</router-link>
    </nav>
    <CampAccessPanel />
  </div>
</template>

<style scoped>
.learner-camps {
  display: grid;
  gap: 12px;
  width: min(100%, 720px);
  margin: 0 auto;
  padding: 16px;
}
.learner-camps-nav {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}
</style>
