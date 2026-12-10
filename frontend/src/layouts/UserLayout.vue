<template>
  <div class="user-layout">
    <UserTopNav />
    <main class="user-main">
      <div class="user-content">
        <router-view />
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import UserTopNav from '@/components/layout/UserTopNav.vue'
</script>

<style scoped>
.user-layout {
  position: relative;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background-color: var(--camp-page-bg, var(--color-bg-page));
}

/* 极轻的训练营环境光晕：左上冷光 + 右下暖绿微点，桌面才显示 */
.user-layout::before,
.user-layout::after {
  content: '';
  position: fixed;
  inset: auto;
  pointer-events: none;
  z-index: 0;
}
.user-layout::before {
  top: -20%;
  left: -10%;
  width: 60vw;
  height: 60vw;
  max-width: 720px;
  max-height: 720px;
  background: radial-gradient(
    closest-side,
    rgba(14, 165, 160, 0.06),
    transparent 70%
  );
  filter: blur(20px);
}
.user-layout::after {
  bottom: -10%;
  right: -10%;
  width: 50vw;
  height: 50vw;
  max-width: 640px;
  max-height: 640px;
  background: radial-gradient(
    closest-side,
    rgba(193, 242, 77, 0.05),
    transparent 70%
  );
  filter: blur(24px);
}

.user-main {
  position: relative;
  z-index: 1;
  flex: 1;
  display: flex;
  flex-direction: column;
}

.user-content {
  flex: 1;
  width: 100%;
  max-width: 1200px;
  margin: 0 auto;
  /* 顶部不留 layout 级 padding，避免深色页在 header 下出现浅色空白带 */
  padding: 0 var(--spacing-24) var(--spacing-32);
}

@media (max-width: 768px) {
  .user-content {
    padding: 0 var(--spacing-16) var(--spacing-24);
  }
  .user-layout::before,
  .user-layout::after { display: none; }
}
</style>
