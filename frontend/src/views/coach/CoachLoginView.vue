<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight } from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { loginUser, readApiError } from '@/api/users'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const form = ref({ username: '', password: '' })
const loading = ref(false)
const error = ref('')

async function handleSubmit() {
  if (loading.value) return
  const account = form.value.username.trim()
  if (!account || !form.value.password) {
    error.value = '请输入账号和密码'
    return
  }

  loading.value = true
  error.value = ''
  try {
    await loginUser(account, form.value.password, 'coach')
    await authStore.restoreSession(true)
    if (!authStore.isAuthenticated) {
      error.value = '登录会话未建立，请确认浏览器允许 Cookie 后重试'
      return
    }
    await router.push('/coach')
  } catch (e: unknown) {
    error.value = readApiError(e, '登录失败，请检查账号和密码后重试')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="clp-page">
    <div class="clp-ambient clp-ambient-teal" aria-hidden="true" />
    <div class="clp-ambient clp-ambient-indigo" aria-hidden="true" />

    <div class="clp-shell">
      <header class="clp-brand">
        <span class="clp-eyebrow">COACH PORTAL</span>
        <h1 class="clp-title">教练端</h1>
        <p class="clp-sub">训练进度管理、风险提醒与学员反馈</p>
        <p class="clp-camp">脚踝训练营 · 康复训练管理</p>
      </header>

      <div class="clp-card">
        <h2 class="clp-form-title">登录教练工作台</h2>

        <form class="clp-form" @submit.prevent="handleSubmit">
          <div v-if="error || route.query.session === 'unavailable'" class="clp-error" role="alert">
            {{ error || '暂时无法确认登录状态，请检查网络后重试' }}
          </div>

          <div class="clp-field">
            <label class="clp-label" for="coach-username">教练账号</label>
            <input
              id="coach-username"
              v-model="form.username"
              type="text"
              class="clp-input"
              placeholder="请输入教练账号或手机号"
              autocomplete="username"
            />
          </div>

          <div class="clp-field">
            <label class="clp-label" for="coach-password">密码</label>
            <input
              id="coach-password"
              v-model="form.password"
              type="password"
              class="clp-input"
              placeholder="请输入密码"
              autocomplete="current-password"
            />
          </div>

          <p class="clp-forgot-row">忘记密码请联系训练营管理员。</p>

          <button
            type="submit"
            class="clp-submit"
            :disabled="loading"
          >
            <span>{{ loading ? '登录中…' : '进入教练端' }}</span>
            <ArrowRight v-if="!loading" :size="18" stroke-width="2.4" aria-hidden="true" />
          </button>
        </form>

        <div class="clp-footer">
          <p class="clp-footer-text">教练账号由训练营管理员开通。</p>
          <router-link to="/login" class="clp-link">前往学员登录</router-link>
        </div>
      </div>
    </div>

  </div>
</template>

<style scoped>
.clp-page {
  --clp-font: Inter, 'PingFang SC', 'Microsoft YaHei', 'Noto Sans SC', system-ui,
    -apple-system, BlinkMacSystemFont, sans-serif;

  position: relative;
  min-height: 100vh;
  min-height: 100dvh;
  display: flex;
  align-items: center;
  justify-content: center;
  box-sizing: border-box;
  padding: clamp(20px, 4vw, 32px) clamp(16px, 3vw, 24px);
  font-family: var(--clp-font);
  color: #e2e8f0;
  overflow-x: hidden;
  background:
    radial-gradient(circle at 10% 10%, rgba(79, 70, 229, 0.32), transparent 32%),
    radial-gradient(circle at 88% 18%, rgba(14, 165, 233, 0.2), transparent 28%),
    radial-gradient(circle at 50% 90%, rgba(52, 211, 153, 0.1), transparent 36%),
    linear-gradient(135deg, #0f172a 0%, #111827 45%, #1e1b4b 100%);
}

.clp-ambient {
  position: fixed;
  pointer-events: none;
  border-radius: 50%;
  filter: blur(48px);
  z-index: 0;
}

.clp-ambient-teal {
  top: -8%;
  left: -6%;
  width: min(420px, 70vw);
  height: min(420px, 70vw);
  background: radial-gradient(circle, rgba(52, 211, 153, 0.18), transparent 70%);
}

.clp-ambient-indigo {
  bottom: -10%;
  right: -8%;
  width: min(380px, 65vw);
  height: min(380px, 65vw);
  background: radial-gradient(circle, rgba(99, 102, 241, 0.22), transparent 70%);
}

.clp-shell {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 440px;
  display: flex;
  flex-direction: column;
  gap: clamp(20px, 3.5vw, 28px);
}

.clp-brand {
  text-align: center;
}

.clp-eyebrow {
  display: inline-block;
  margin-bottom: 10px;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.2em;
  text-transform: uppercase;
  color: rgba(52, 211, 153, 0.75);
}

.clp-title {
  margin: 0 0 10px;
  font-size: clamp(36px, 8vw, 48px);
  font-weight: 800;
  letter-spacing: -0.03em;
  line-height: 1.05;
  color: #f8fafc;
  text-shadow: 0 0 40px rgba(52, 211, 153, 0.15);
}

.clp-sub {
  margin: 0 0 12px;
  font-size: clamp(14px, 2.8vw, 15px);
  font-weight: 500;
  line-height: 1.55;
  color: rgba(148, 163, 184, 0.92);
}

.clp-camp {
  margin: 0;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: rgba(100, 116, 139, 0.85);
}

.clp-card {
  background: rgba(15, 23, 42, 0.62);
  border: 1px solid rgba(148, 163, 184, 0.14);
  border-radius: 24px;
  padding: clamp(24px, 4vw, 32px);
  -webkit-backdrop-filter: blur(18px) saturate(140%);
  backdrop-filter: blur(18px) saturate(140%);
  box-shadow:
    0 12px 40px -12px rgba(0, 0, 0, 0.55),
    inset 0 1px 0 rgba(255, 255, 255, 0.06);
  box-sizing: border-box;
}

.clp-form-title {
  margin: 0 0 clamp(18px, 3vw, 22px);
  font-size: 17px;
  font-weight: 700;
  color: #f1f5f9;
  letter-spacing: -0.01em;
}

.clp-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.clp-error {
  padding: 10px 12px;
  border-radius: 12px;
  font-size: 13px;
  font-weight: 600;
  text-align: center;
  color: #fecaca;
  background: rgba(127, 29, 29, 0.35);
  border: 1px solid rgba(248, 113, 113, 0.35);
}

.clp-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.clp-label {
  font-size: 13px;
  font-weight: 600;
  color: rgba(203, 213, 225, 0.9);
}

.clp-input {
  width: 100%;
  box-sizing: border-box;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid rgba(148, 163, 184, 0.22);
  background: rgba(15, 23, 42, 0.75);
  color: #f8fafc;
  font-size: 15px;
  font-family: inherit;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.clp-input::placeholder {
  color: rgba(100, 116, 139, 0.75);
}

.clp-input:focus {
  outline: none;
  border-color: rgba(52, 211, 153, 0.45);
  box-shadow: 0 0 0 3px rgba(52, 211, 153, 0.15);
}

.clp-forgot-row {
  display: flex;
  justify-content: flex-end;
  margin-top: -4px;
}

.clp-submit {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  margin-top: 4px;
  padding: 13px 18px;
  border: 1px solid rgba(52, 211, 153, 0.35);
  border-radius: 14px;
  font-family: inherit;
  font-size: 15px;
  font-weight: 700;
  color: #ecfdf5;
  cursor: pointer;
  background: linear-gradient(180deg, #0f172a 0%, #020617 100%);
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.04) inset,
    0 8px 24px -8px rgba(0, 0, 0, 0.5),
    0 0 20px -6px rgba(52, 211, 153, 0.25);
  transition: border-color 0.2s ease, box-shadow 0.2s ease, opacity 0.2s ease;
}

.clp-submit:hover:not(:disabled) {
  border-color: rgba(52, 211, 153, 0.55);
}

.clp-submit:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.clp-footer {
  margin-top: clamp(18px, 3vw, 22px);
  padding-top: clamp(16px, 2.5vw, 20px);
  text-align: center;
  border-top: 1px solid rgba(148, 163, 184, 0.12);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.clp-footer-text {
  margin: 0;
  font-size: 14px;
  color: rgba(148, 163, 184, 0.9);
}

.clp-link {
  padding: 4px 8px;
  border: none;
  background: none;
  font-family: inherit;
  font-size: 14px;
  font-weight: 500;
  color: rgba(56, 189, 248, 0.9);
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 3px;
  transition: color 0.2s ease;
}

.clp-link:hover {
  color: #7dd3fc;
}

@media (max-width: 375px) {
  .clp-page {
    padding: 16px 14px;
  }

  .clp-card {
    padding: 20px 16px;
  }
}
</style>
