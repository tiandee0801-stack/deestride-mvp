<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight } from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { loginUser, readApiError } from '@/api/users'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const username = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')

async function handleLogin() {
  if (loading.value) return
  const account = username.value.trim()
  if (!account || !password.value) {
    error.value = '请输入账号和密码'
    return
  }

  loading.value = true
  error.value = ''
  try {
    await loginUser(account, password.value, 'student')
    await authStore.restoreSession(true)
    if (!authStore.isAuthenticated) {
      error.value = '登录会话未建立，请确认浏览器允许 Cookie 后重试'
      return
    }
    await router.push(route.query.next === 'camps' ? { name: 'camps' } : '/')
  } catch (e: unknown) {
    error.value = readApiError(e, '登录失败，请检查账号和密码后重试')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-ambient auth-ambient-teal" aria-hidden="true" />
    <div class="auth-ambient auth-ambient-lime" aria-hidden="true" />

    <div class="auth-shell camp-enter">
      <aside class="auth-brand" aria-label="训练营介绍">
        <span class="auth-mega camp-mega-en" aria-hidden="true">REHAB</span>

        <div class="auth-brand-inner camp-rise camp-rise-d1">
          <h1 class="auth-title camp-display-cn">脚踝训练营</h1>
          <p class="auth-subtitle">科学康复，安全重返运动</p>
        </div>
      </aside>

      <main class="auth-form-side camp-rise camp-rise-d2">
        <header class="auth-form-head">
          <p class="camp-eyebrow-sport auth-form-eyebrow">TRAINING CAMP · 学员</p>
          <h2 class="auth-form-hero camp-display-en">SIGN IN</h2>
          <router-link :to="{ name: 'camp-preview' }" class="auth-preview-link">
            先看训练营
            <ArrowRight :size="16" aria-hidden="true" />
          </router-link>
        </header>

        <p v-if="route.query.password === 'updated'" role="status">密码已更新，请重新登录。</p>
        <form class="auth-form" @submit.prevent="handleLogin">
          <div v-if="error || route.query.session === 'unavailable'" class="auth-error" role="alert">
            {{ error || '暂时无法确认登录状态，请检查网络后重试' }}
          </div>

          <div class="brand-field">
            <label class="brand-field-label" for="login-username">
              用户名或手机号
              <span class="brand-field-label-en">Username</span>
            </label>
            <input
              id="login-username"
              v-model="username"
              type="text"
              class="brand-field-input"
              placeholder="请输入用户名或手机号"
              autocomplete="username"
            />
          </div>

          <div class="brand-field">
            <label class="brand-field-label" for="login-password">
              密码
              <span class="brand-field-label-en">Password</span>
            </label>
            <input
              id="login-password"
              v-model="password"
              type="password"
              class="brand-field-input"
              placeholder="请输入密码"
              autocomplete="current-password"
            />
          </div>

          <p class="auth-forgot-row">忘记密码请联系训练营管理员。</p>

          <button
            type="submit"
            class="camp-cta-strong auth-submit camp-arrow-host"
            :disabled="loading"
          >
            <span>{{ loading ? '登录中...' : '登录训练营' }}</span>
            <ArrowRight v-if="!loading" :size="18" class="camp-arrow" />
          </button>
        </form>

        <footer class="auth-footer">
          <span>还没有账号？</span>
          <router-link to="/register" class="auth-link">立即注册</router-link>
        </footer>
      </main>
    </div>

  </div>
</template>

<style scoped>
.auth-page {
  position: relative;
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: clamp(16px, 4vw, 40px);
  background: var(--camp-page-bg, var(--color-bg-page));
  overflow: hidden;
}

.auth-ambient {
  position: fixed;
  pointer-events: none;
  border-radius: 50%;
  filter: blur(24px);
}
.auth-ambient-teal {
  top: -18%;
  left: -12%;
  width: min(68vw, 720px);
  height: min(68vw, 720px);
  background: radial-gradient(closest-side, rgba(14, 165, 160, 0.08), transparent 70%);
}
.auth-ambient-lime {
  bottom: -14%;
  right: -10%;
  width: min(56vw, 640px);
  height: min(56vw, 640px);
  background: radial-gradient(closest-side, rgba(193, 242, 77, 0.07), transparent 70%);
}

.auth-shell {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 980px;
  display: grid;
  grid-template-columns: minmax(0, 0.4fr) minmax(0, 0.6fr);
  gap: 0;
  align-items: stretch;
  border-radius: var(--radius-cards);
  border: 1px solid rgba(20, 20, 20, 0.08);
  box-shadow: var(--shadow-xl);
  overflow: hidden;
  background: var(--camp-surface, #ffffff);
}

.auth-brand {
  position: relative;
  overflow: hidden;
  padding: clamp(24px, 3.5vw, 36px);
  min-height: 100%;
  display: flex;
  align-items: flex-end;
  background: var(--gradient-hud-slate, linear-gradient(165deg, #121212 0%, #0a0a0a 100%));
  color: var(--color-white-cloud);
  border-right: 1px solid rgba(255, 255, 255, 0.06);
}

.auth-mega {
  position: absolute;
  top: clamp(6px, 1.5vw, 16px);
  right: clamp(-4px, 1vw, 10px);
  font-size: clamp(56px, 10vw, 96px);
  line-height: 0.85;
  opacity: 0.07;
  color: var(--color-white-cloud);
  pointer-events: none;
  user-select: none;
}

.auth-brand-inner {
  position: relative;
  z-index: 1;
  width: 100%;
}

.auth-title {
  font-size: clamp(24px, 3.5vw, 34px);
  color: var(--color-white-cloud);
  margin-bottom: 10px;
}

.auth-subtitle {
  font-family: var(--font-cn-display);
  font-size: clamp(14px, 1.8vw, 16px);
  font-weight: 600;
  color: rgba(255, 255, 255, 0.82);
  line-height: 1.5;
}

.auth-form-side {
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: clamp(24px, 4vw, 40px);
  background: var(--camp-surface, #ffffff);
}

.auth-form-head {
  margin-bottom: clamp(20px, 2.8vw, 28px);
}

.auth-preview-link {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin-top: 12px;
  color: var(--color-ink-pure);
  font-weight: 700;
  text-decoration: underline;
  text-underline-offset: 4px;
}

.auth-form-eyebrow {
  margin-bottom: 10px;
  color: var(--color-text-muted);
}

.auth-form-hero {
  font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
  font-size: clamp(32px, 5vw, 44px);
  font-weight: 800;
  letter-spacing: -0.04em;
  line-height: 0.95;
  color: var(--color-ink-pure, var(--color-text-heading));
}

.auth-form :deep(.brand-field:last-of-type) {
  margin-bottom: clamp(18px, 2.5vw, 24px);
}

.auth-error {
  padding: 12px 14px;
  margin-bottom: 16px;
  background: var(--color-risk-high-bg);
  color: var(--color-risk-high);
  border-radius: 14px;
  font-size: var(--text-caption);
  line-height: 1.45;
  border: 1px solid rgba(220, 38, 38, 0.25);
}

.auth-submit {
  width: 100%;
  justify-content: center;
}

.auth-submit:disabled {
  opacity: 0.72;
  cursor: not-allowed;
  transform: none;
}

.auth-footer {
  margin-top: clamp(18px, 2.5vw, 24px);
  padding-top: 18px;
  border-top: 1px solid rgba(20, 20, 20, 0.08);
  text-align: center;
  font-size: 15px;
  color: var(--color-text-secondary);
}

.auth-link {
  margin-left: 6px;
  font-family: var(--font-cn-display);
  font-weight: 700;
  color: var(--color-ink-pure, var(--color-text-primary));
  text-decoration: none;
  border-bottom: 2px solid var(--color-sport-lime, #c1f24d);
  padding-bottom: 1px;
}

.auth-link:hover {
  opacity: 0.85;
}

.auth-forgot-row {
  display: flex;
  justify-content: flex-end;
  margin: -6px 0 clamp(14px, 2vw, 18px);
  color: var(--color-text-secondary);
  font-size: 14px;
}

@media (max-width: 768px) {
  .auth-page {
    align-items: flex-start;
    padding: 16px;
    padding-top: 20px;
    padding-bottom: 24px;
  }

  .auth-shell {
    grid-template-columns: 1fr;
    max-width: 440px;
  }

  .auth-brand {
    min-height: auto;
    padding: 22px 20px;
    border-right: none;
    border-bottom: 1px solid rgba(255, 255, 255, 0.06);
  }

  .auth-mega {
    font-size: 52px;
    top: 2px;
    right: 6px;
  }

  .auth-form-side {
    padding: 22px 20px 24px;
  }
}

@media (min-width: 1024px) {
  .auth-shell {
    min-height: 520px;
  }
}
</style>
