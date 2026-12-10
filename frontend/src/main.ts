import { createApp } from 'vue'
import { createPinia } from 'pinia'
import type { InternalAxiosRequestConfig } from 'axios'
import type { User } from './api/types'
import App from './App.vue'
import router from './router'
import api from './api'
import { useAuthStore } from './stores/auth'
import './styles/main.css'

const app = createApp(App)

app.use(createPinia())
const authStore = useAuthStore()
try {
  localStorage.removeItem('token')
  localStorage.removeItem('user')
} catch {
  // Cookie sessions still work when local storage is unavailable.
}

const requestUsers = new WeakMap<InternalAxiosRequestConfig, User>()
api.interceptors.request.use((request) => {
  if (authStore.user) requestUsers.set(request, authStore.user)
  return request
})

api.interceptors.response.use(undefined, (error) => {
  const request = error.config
  const url = request?.url
  if (
    error.response?.status === 401 &&
    authStore.user !== null &&
    requestUsers.get(request) === authStore.user &&
    !['/users/me', '/users/login', '/users/register', '/users/logout', '/users/reset-password'].includes(url)
  ) {
    const login = authStore.isCoach ? '/coach/login' : '/login'
    authStore.clearSession()
    void router.replace(login)
  }
  return Promise.reject(error)
})

app.use(router)

app.mount('#app')
