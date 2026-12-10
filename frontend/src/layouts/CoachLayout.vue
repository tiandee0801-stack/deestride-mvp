<template>
  <div class="coach-layout">
    <CoachSidebar />
    <div class="coach-main">
      <CoachTopBar />
      <main class="coach-content coach-scroll">
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import CoachSidebar from '@/components/layout/CoachSidebar.vue'
import CoachTopBar from '@/components/layout/CoachTopBar.vue'
</script>

<style scoped>
.coach-layout {
  --coach-sidebar-width: 300px;
  --coach-topbar-height: 88px;
  --coach-font: Inter, 'PingFang SC', 'Microsoft YaHei', 'Noto Sans SC', system-ui,
    -apple-system, BlinkMacSystemFont, sans-serif;

  display: flex;
  min-height: 100vh;
  font-family: var(--coach-font);
  color: #e2e8f0;
  background:
    radial-gradient(circle at 10% 10%, rgba(79, 70, 229, 0.32), transparent 32%),
    radial-gradient(circle at 88% 18%, rgba(14, 165, 233, 0.2), transparent 28%),
    radial-gradient(circle at 50% 90%, rgba(99, 102, 241, 0.14), transparent 36%),
    linear-gradient(135deg, #0f172a 0%, #111827 45%, #1e1b4b 100%);
}

.coach-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  width: calc(100vw - var(--coach-sidebar-width));
  max-width: calc(100vw - var(--coach-sidebar-width));
  margin-left: var(--coach-sidebar-width);
  box-sizing: border-box;
}

.coach-content {
  flex: 1;
  width: 100%;
  max-width: 100%;
  padding: calc(var(--coach-topbar-height) + 28px) 0 48px;
  overflow-x: hidden;
  overflow-y: auto;
  min-height: calc(100vh - var(--coach-topbar-height));
  max-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  box-sizing: border-box;
}

@media (max-width: 1024px) {
  .coach-layout {
    --coach-sidebar-width: 72px;
  }
}

@media (max-width: 640px) {
  .coach-layout {
    --coach-sidebar-width: 0px;
  }

  .coach-main {
    width: 100vw;
    margin-left: 0;
  }
}
</style>

<style>
/* 覆盖全局 h1 衬线字体，后台统一无衬线 */
.coach-layout h1,
.coach-layout h2,
.coach-layout h3,
.coach-layout button,
.coach-layout input,
.coach-layout select,
.coach-layout textarea {
  font-family: Inter, 'PingFang SC', 'Microsoft YaHei', 'Noto Sans SC', system-ui,
    -apple-system, BlinkMacSystemFont, sans-serif;
}

/* 滚动条：作用于真实滚动容器 + 兜底 html/body */
html:has(.coach-layout)::-webkit-scrollbar,
body:has(.coach-layout)::-webkit-scrollbar,
.coach-layout::-webkit-scrollbar,
.coach-main::-webkit-scrollbar,
.coach-content::-webkit-scrollbar,
.coach-scroll::-webkit-scrollbar {
  width: 10px;
  height: 10px;
}

html:has(.coach-layout)::-webkit-scrollbar-track,
body:has(.coach-layout)::-webkit-scrollbar-track,
.coach-layout::-webkit-scrollbar-track,
.coach-main::-webkit-scrollbar-track,
.coach-content::-webkit-scrollbar-track,
.coach-scroll::-webkit-scrollbar-track {
  background: #0f172a;
}

html:has(.coach-layout)::-webkit-scrollbar-thumb,
body:has(.coach-layout)::-webkit-scrollbar-thumb,
.coach-layout::-webkit-scrollbar-thumb,
.coach-main::-webkit-scrollbar-thumb,
.coach-content::-webkit-scrollbar-thumb,
.coach-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: linear-gradient(180deg, #38bdf8, #818cf8);
  border: 2px solid #0f172a;
}

html:has(.coach-layout)::-webkit-scrollbar-thumb:hover,
body:has(.coach-layout)::-webkit-scrollbar-thumb:hover,
.coach-content::-webkit-scrollbar-thumb:hover,
.coach-scroll::-webkit-scrollbar-thumb:hover {
  background: linear-gradient(180deg, #67e8f9, #a5b4fc);
}

html:has(.coach-layout),
body:has(.coach-layout) {
  height: 100%;
  overflow: hidden;
  scrollbar-width: thin;
  scrollbar-color: #818cf8 #0f172a;
}

.coach-content,
.coach-scroll {
  scrollbar-width: thin;
  scrollbar-color: #818cf8 #0f172a;
}
</style>
