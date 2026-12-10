<script setup lang="ts">
import { ref, computed } from 'vue'
import { Upload, CheckCircle } from 'lucide-vue-next'

const props = defineProps<{
  accept?: string
  maxSize?: number
  variant?: 'video' | 'markdown'
}>()

const emit = defineEmits<{
  (e: 'upload', file: File): void
  (e: 'error', message: string): void
}>()

const isDragging = ref(false)
const uploadProgress = ref(0)
const uploadStatus = ref<'idle' | 'uploading' | 'success' | 'error'>('idle')
const uploadedFile = ref<{ name: string; size: string } | null>(null)
const errorMessage = ref('')

const acceptTypes = computed(() => {
  if (props.variant === 'video') return '.mp4,.mov,.avi,.webm'
  if (props.variant === 'markdown') return '.md'
  return props.accept || '*'
})

const maxSizeMB = computed(() => props.maxSize || (props.variant === 'video' ? 100 : 2))

const hintText = computed(() => {
  if (props.variant === 'video') {
    return '支持 mp4/mov/avi/webm，最大 100MB'
  }
  if (props.variant === 'markdown') {
    return '仅支持 .md 文件'
  }
  return ''
})

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

function validateFile(file: File): boolean {
  const maxBytes = maxSizeMB.value * 1024 * 1024

  if (file.size > maxBytes) {
    errorMessage.value = `文件大小超过 ${maxSizeMB.value}MB 限制`
    uploadStatus.value = 'error'
    emit('error', errorMessage.value)
    return false
  }

  const ext = '.' + file.name.split('.').pop()?.toLowerCase()
  const allowedExts = acceptTypes.value.split(',')

  if (!allowedExts.some(allowed => ext === allowed.trim())) {
    errorMessage.value = '文件格式不支持'
    uploadStatus.value = 'error'
    emit('error', errorMessage.value)
    return false
  }

  return true
}

function handleFile(file: File) {
  if (!validateFile(file)) return

  uploadStatus.value = 'uploading'
  uploadProgress.value = 0
  errorMessage.value = ''

  // Simulate upload progress
  const interval = setInterval(() => {
    uploadProgress.value += 10
    if (uploadProgress.value >= 100) {
      clearInterval(interval)
      uploadStatus.value = 'success'
      uploadedFile.value = {
        name: file.name,
        size: formatFileSize(file.size)
      }
      emit('upload', file)
    }
  }, 100)
}

function handleDrop(e: DragEvent) {
  isDragging.value = false
  const file = e.dataTransfer?.files[0]
  if (file) handleFile(file)
}

function handleInputChange(e: Event) {
  const target = e.target as HTMLInputElement
  const file = target.files?.[0]
  if (file) handleFile(file)
}

function reset() {
  uploadStatus.value = 'idle'
  uploadProgress.value = 0
  uploadedFile.value = null
  errorMessage.value = ''
}
</script>

<template>
  <div class="upload-container">
    <!-- Idle State -->
    <div
      v-if="uploadStatus === 'idle'"
      class="upload-dropzone"
      :class="{ dragging: isDragging }"
      @dragover.prevent="isDragging = true"
      @dragleave.prevent="isDragging = false"
      @drop.prevent="handleDrop"
    >
      <input
        type="file"
        :accept="acceptTypes"
        class="upload-input"
        @change="handleInputChange"
      />
      <Upload :size="48" class="upload-icon" />
      <div class="upload-text">点击或拖拽上传{{ variant === 'video' ? '视频' : '文件' }}</div>
      <div v-if="hintText" class="upload-hint">{{ hintText }}</div>
    </div>

    <!-- Uploading State -->
    <div v-else-if="uploadStatus === 'uploading'" class="upload-progress">
      <div class="progress-info">
        <span class="progress-text">上传中...</span>
        <span class="progress-percent">{{ uploadProgress }}%</span>
      </div>
      <div class="progress-bar">
        <div class="progress-fill" :style="{ width: uploadProgress + '%' }"></div>
      </div>
    </div>

    <!-- Success State -->
    <div v-else-if="uploadStatus === 'success'" class="upload-success">
      <CheckCircle :size="20" class="success-icon" />
      <span class="success-name">{{ uploadedFile?.name }}</span>
      <span class="success-size">({{ uploadedFile?.size }})</span>
      <button type="button" class="btn-reset" @click="reset">重新上传</button>
    </div>

    <!-- Error State -->
    <div v-else-if="uploadStatus === 'error'" class="upload-error">
      <div class="error-message">{{ errorMessage }}</div>
      <button type="button" class="btn btn-secondary" @click="reset">重试</button>
    </div>
  </div>
</template>

<style scoped>
.upload-container {
  width: 100%;
}

.upload-dropzone {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 24px;
  border: 2px dashed #E5E7EB;
  border-radius: 8px;
  cursor: pointer;
  transition: border-color 0.2s ease, background-color 0.2s ease;
}

.upload-dropzone:hover,
.upload-dropzone.dragging {
  border-color: var(--color-primary);
  background-color: var(--color-primary-light);
}

.upload-input {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
}

.upload-icon {
  color: var(--color-text-secondary);
  margin-bottom: 12px;
}

.upload-text {
  font-size: 14px;
  color: var(--color-text-primary);
  margin-bottom: 4px;
}

.upload-hint {
  font-size: 12px;
  color: var(--color-text-secondary);
}

.upload-progress {
  padding: 16px;
  background-color: var(--color-bg-card);
  border: 1px solid var(--color-border);
  border-radius: 8px;
}

.progress-info {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 14px;
}

.progress-bar {
  height: 8px;
  background-color: #E5E7EB;
  border-radius: 4px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background-color: var(--color-primary);
  transition: width 0.1s ease;
}

.upload-success {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  background-color: #DCFCE7;
  border-radius: 8px;
  font-size: 14px;
}

.success-icon {
  color: var(--color-success);
}

.success-name {
  font-weight: 500;
}

.success-size {
  color: var(--color-text-secondary);
}

.btn-reset {
  margin-left: auto;
  font-size: 12px;
  color: var(--color-primary);
}

.upload-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 16px;
  background-color: #FEE2E2;
  border-radius: 8px;
}

.error-message {
  font-size: 14px;
  color: var(--color-error);
}
</style>
