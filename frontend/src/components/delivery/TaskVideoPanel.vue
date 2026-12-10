<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import api from '@/api'
import { readApiError } from '@/api/users'

type VideoStatus = 'manual' | 'running' | 'interrupted' | 'failed' | 'manual_review' | 'observed'
interface TrainingVideo {
  id: string
  status: VideoStatus
  side: 'left' | 'right' | null
  has_overlay: boolean
  result: { quality: string; repCount: number | null; analyzedFrames: number; validFrames: number } | null
}

const props = defineProps<{
  taskId: number
  learnerId?: number
  canSubmit?: boolean
  allowObservation?: boolean
}>()
const statusLabels: Record<VideoStatus, string> = {
  manual: '已保存 · 可由教练观察',
  running: '正在分析',
  interrupted: '分析已中断，可以重试',
  failed: '分析未完成，可以重试或转人工',
  manual_review: '证据不足 · 待人工观察',
  observed: '观察结果 · 待教练复核'
}
const endpoint = `/training-videos/tasks/${props.taskId}`
const query = props.learnerId === undefined ? {} : { learner_id: props.learnerId }
const videos = ref<TrainingVideo[]>([])
const poseAvailable = ref(false)
const error = ref('')
const loading = ref(true)
const pending = ref(false)
const file = ref<File>()
const consent = ref(false)
const side = ref('')
const uploadInput = ref<HTMLInputElement>()
const activePlayer = ref<{ id: string; variant: 'original' | 'overlay' }>()
const withdrawId = ref('')
let disposed = false
let timer: ReturnType<typeof setTimeout> | undefined

async function refresh() {
  clearTimeout(timer)
  try {
    const data = await api.get<never, { videos: TrainingVideo[]; pose_available: boolean }>(endpoint, { params: query })
    videos.value = data.videos
    poseAvailable.value = data.pose_available
    error.value = ''
    if (!disposed && data.videos.some(video => video.status === 'running')) {
      timer = setTimeout(refresh, 2500)
    }
  } catch (exc) {
    error.value = readApiError(exc, '暂时无法读取视频，请重试')
  } finally {
    loading.value = false
  }
}

async function update(action: () => Promise<unknown>) {
  if (pending.value) return
  pending.value = true
  error.value = ''
  try {
    await action()
    await refresh()
  } catch (exc) {
    error.value = readApiError(exc, '视频操作未完成，请重试')
  } finally {
    pending.value = false
  }
}

function handleFile(event: Event) {
  file.value = (event.target as HTMLInputElement).files?.[0]
}

function upload() {
  if (!file.value || !consent.value) return
  const body = new FormData()
  body.set('file', file.value)
  body.set('coach_consent', 'true')
  if (poseAvailable.value && side.value) body.set('side', side.value)
  void update(async () => {
    await api.post(endpoint, body)
    file.value = undefined
    consent.value = false
    side.value = ''
    if (uploadInput.value) uploadInput.value.value = ''
  })
}

function runAnalysis(video: TrainingVideo) {
  void update(() => api.post(`${endpoint}/${video.id}/analyze`))
}

function withdraw(video: TrainingVideo) {
  void update(async () => {
    await api.delete(`${endpoint}/${video.id}`)
    activePlayer.value = undefined
    withdrawId.value = ''
  })
}

function mediaUrl(video: TrainingVideo, variant: 'original' | 'overlay') {
  const apiBase = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')
  const suffix = props.learnerId === undefined ? '' : `?learner_id=${props.learnerId}`
  return `${apiBase}${endpoint}/${video.id}/media/${variant}${suffix}`
}

onMounted(refresh)
onBeforeUnmount(() => {
  disposed = true
  clearTimeout(timer)
})
</script>

<template>
  <section class="task-video" aria-label="私密视频作业">
    <h4>私密视频作业</h4>
    <p v-if="loading" role="status">正在读取视频…</p>
    <p v-if="error" class="task-video-error" role="alert">{{ error }} <button type="button" @click="refresh">刷新</button></p>
    <template v-if="!loading">
      <p v-if="!videos.length">还没有视频。可以先保存训练反馈。</p>
      <article v-for="video in videos" :key="video.id" class="task-video-item">
        <p role="status">{{ statusLabels[video.status] }}</p>
        <p v-if="video.result">有效观察帧 {{ video.result.validFrames }} / {{ video.result.analyzedFrames }}</p>
        <p v-if="video.result?.repCount != null">待复核候选次数 {{ video.result.repCount }}</p>
        <div class="task-video-actions">
          <button type="button" @click="activePlayer = { id: video.id, variant: 'original' }">播放原视频</button>
          <button v-if="video.has_overlay" type="button" @click="activePlayer = { id: video.id, variant: 'overlay' }">骨骼回放</button>
          <button v-if="canSubmit && poseAvailable && video.side && ['manual', 'interrupted', 'failed'].includes(video.status)"
            type="button" :disabled="pending" @click="runAnalysis(video)">进行提踵观察</button>
          <button v-if="learnerId === undefined" type="button" @click="withdrawId = video.id">撤回视频</button>
        </div>
        <video v-if="activePlayer?.id === video.id" :key="activePlayer.variant"
          :src="mediaUrl(video, activePlayer.variant)" controls playsinline preload="metadata" />
        <div v-if="withdrawId === video.id" class="task-video-actions">
          <span>撤回后，本人与教练将无法回看这份视频。</span>
          <button type="button" :disabled="pending" @click="withdraw(video)">确认撤回</button>
          <button type="button" @click="withdrawId = ''">取消</button>
        </div>
      </article>
      <form v-if="!videos.length && canSubmit" class="task-video-form" @submit.prevent="upload">
        <label>
          选择 MP4 或 MOV（30 秒、32MB 内）
          <input ref="uploadInput" type="file" accept="video/mp4,video/quicktime,.mp4,.mov" @change="handleFile" />
        </label>
        <label v-if="allowObservation && poseAvailable">
          视频用途
          <select v-model="side">
            <option value="">教练人工观察</option>
            <option value="left">本次任务侧面提踵 · 左脚</option>
            <option value="right">本次任务侧面提踵 · 右脚</option>
          </select>
        </label>
        <label class="task-video-consent">
          <input v-model="consent" type="checkbox" />允许当前负责本次任务的教练查看这段视频
        </label>
        <button type="submit" :disabled="!file || !consent || pending">保存私密视频</button>
      </form>
    </template>
  </section>
</template>

<style scoped>
.task-video {
  border-block-start: 1px solid currentColor;
  padding-block: 1rem;
  display: grid;
  gap: .65rem;
}
.task-video p, .task-video h4 { margin: 0; }
.task-video-item, .task-video-form, .task-video-form label { display: grid; gap: .5rem; }
.task-video-form .task-video-consent { grid-template-columns: auto 1fr; align-items: start; }
.task-video-actions { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; }
.task-video button {
  padding: .45rem .75rem;
  border: 1px solid currentColor;
  border-radius: .5rem;
  color: inherit;
  background: transparent;
  cursor: pointer;
  justify-self: start;
}
.task-video button:disabled { opacity: .6; cursor: default; }
.task-video input, .task-video select, .task-video video { max-width: 100%; }
.task-video video { width: min(100%, 32rem); }
.task-video-error { font-weight: 600; }
</style>
