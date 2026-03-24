<template>
  <div class="workbench">
    <div class="wb-header">
      <h2>📊 Report Generation</h2>
      <div class="wb-subtitle">Analyzing swarm dynamics and generating predictions</div>
    </div>

    <!-- Progress -->
    <div v-if="report && report.status !== 'completed'" class="progress-section">
      <div class="prog-header">
        <span>Generating report...</span>
        <span class="prog-pct">{{ Math.round(progress) }}%</span>
      </div>
      <div class="prog-bar">
        <div class="prog-fill" :style="{ width: progress + '%' }"></div>
      </div>
      <div v-if="currentSection" class="prog-section">Writing: {{ currentSection }}</div>
    </div>

    <!-- Sections -->
    <div v-if="sections.length" class="sections-list">
      <div class="section-title">📝 Report Sections</div>
      <div v-for="(sec, i) in sections" :key="i" class="section-card" @click="loadSection(i)">
        <div class="sec-num">{{ String(i + 1).padStart(2, '0') }}</div>
        <div class="sec-info">
          <div class="sec-title">{{ sec.title }}</div>
          <div class="sec-badge" :class="sec.status">{{ sec.status }}</div>
        </div>
        <div class="sec-arrow">›</div>
      </div>
    </div>

    <!-- Selected section content -->
    <div v-if="sectionContent" class="section-content">
      <div class="content-header">
        <span>{{ sectionContent.title }}</span>
        <button @click="sectionContent = null">×</button>
      </div>
      <div class="content-body" v-html="renderMarkdown(sectionContent.content)"></div>
    </div>

    <!-- Download -->
    <div v-if="report?.status === 'completed'" class="action-area">
      <button class="action-btn secondary" @click="downloadReport">
        ⬇️ Download Report (Markdown)
      </button>
      <button class="action-btn" @click="goToInteraction">
        🐝 Chat with Agents →
      </button>
    </div>

    <!-- Logs -->
    <div class="log-panel">
      <div class="log-header"><span>🔧 System Log</span></div>
      <div class="log-body" ref="logBody">
        <div v-for="(log, i) in logs" :key="i" class="log-entry">
          <span class="log-time">{{ log.time }}</span>
          <span class="log-msg">{{ log.msg }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { reportApi } from '../api/index.js'

const props = defineProps({
  reportId: String,
  report: Object,
  logs: Array
})
const emit = defineEmits(['navigate-to-interaction'])

const sections = ref([])
const sectionContent = ref(null)
const progress = ref(0)
const currentSection = ref('')
const logBody = ref(null)

let pollTimer = null

async function loadSections() {
  if (!props.reportId) return
  try {
    const res = await reportApi.getSections(props.reportId)
    sections.value = res.data?.sections || []
  } catch {}
}

async function pollProgress() {
  pollTimer = setInterval(async () => {
    try {
      const res = await reportApi.getProgress(props.reportId)
      progress.value = res.data?.progress || 0
      currentSection.value = res.data?.current_section || ''
      loadSections()
      if (res.data?.progress >= 100) clearInterval(pollTimer)
    } catch {}
  }, 4000)
}

async function loadSection(idx) {
  try {
    const res = await reportApi.getSection(props.reportId, idx)
    sectionContent.value = res.data
  } catch {}
}

function renderMarkdown(text) {
  if (!text) return ''
  // Basic markdown rendering
  return text
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/^## (.+)$/gm, '<h2>$1</h2>')
    .replace(/^# (.+)$/gm, '<h1>$1</h1>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/\n\n/g, '</p><p>')
    .replace(/^- (.+)$/gm, '<li>$1</li>')
    .replace(/(<li>.*<\/li>)/s, '<ul>$1</ul>')
    .replace(/^/, '<p>')
    .replace(/$/, '</p>')
}

async function downloadReport() {
  try {
    const res = await reportApi.download(props.reportId)
    const blob = new Blob([res.data || res], { type: 'text/markdown' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `beemint-report-${props.reportId}.md`
    a.click()
    URL.revokeObjectURL(url)
  } catch {}
}

function goToInteraction() {
  emit('navigate-to-interaction', props.reportId)
}

watch(() => props.reportId, (id) => {
  if (id) { loadSections(); pollProgress() }
}, { immediate: true })

watch(() => props.logs?.length, async () => {
  await nextTick()
  if (logBody.value) logBody.value.scrollTop = logBody.value.scrollHeight
})

onUnmounted(() => { if (pollTimer) clearInterval(pollTimer) })
</script>

<style scoped>
.workbench { height: 100%; display: flex; flex-direction: column; background: #0D0D0D; overflow-y: auto; padding: 20px; gap: 16px; font-family: 'Space Grotesk', sans-serif; }
.wb-header h2 { font-size: 18px; font-weight: 700; color: #F5F0E8; margin-bottom: 4px; }
.wb-subtitle { font-size: 13px; color: #666; }

.progress-section { background: #111; border: 1px solid #FFC10730; border-radius: 10px; padding: 14px; }
.prog-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; font-size: 13px; color: #F5F0E8; }
.prog-pct { font-family: 'JetBrains Mono', monospace; color: #FFC107; }
.prog-bar { height: 4px; background: #1A1A1A; border-radius: 2px; overflow: hidden; }
.prog-fill { height: 100%; background: linear-gradient(90deg, #FFC107, #FFD700); border-radius: 2px; transition: width 0.5s; }
.prog-section { font-size: 11px; color: #666; margin-top: 8px; font-family: 'JetBrains Mono', monospace; }

.section-title { font-size: 12px; font-weight: 600; color: #FFC107; margin-bottom: 8px; font-family: 'JetBrains Mono', monospace; }
.sections-list { display: flex; flex-direction: column; gap: 6px; }
.section-card { display: flex; align-items: center; gap: 10px; padding: 10px 14px; background: #111; border: 1px solid #2A2A2A; border-radius: 8px; cursor: pointer; transition: all 0.15s; }
.section-card:hover { border-color: #FFC10740; background: #FFC10705; }
.sec-num { font-family: 'JetBrains Mono', monospace; font-size: 11px; color: #FFC107; background: #1A1A1A; padding: 3px 6px; border-radius: 4px; min-width: 28px; text-align: center; }
.sec-info { flex: 1; }
.sec-title { font-size: 13px; color: #F5F0E8; }
.sec-badge { font-size: 10px; font-family: 'JetBrains Mono', monospace; margin-top: 2px; }
.sec-badge.completed { color: #4ADE80; }
.sec-badge.generating { color: #FFC107; }
.sec-arrow { color: #444; font-size: 18px; }

.section-content { background: #111; border: 1px solid #2A2A2A; border-radius: 10px; overflow: hidden; }
.content-header { display: flex; justify-content: space-between; align-items: center; padding: 10px 14px; background: #1A1A1A; border-bottom: 1px solid #2A2A2A; font-size: 13px; font-weight: 600; color: #FFC107; }
.content-header button { background: none; border: none; color: #555; cursor: pointer; font-size: 16px; }
.content-body { padding: 14px; font-size: 13px; color: #C8C0B0; line-height: 1.7; max-height: 300px; overflow-y: auto; }
.content-body :deep(h1), .content-body :deep(h2), .content-body :deep(h3) { color: #FFC107; margin: 10px 0 6px; }
.content-body :deep(strong) { color: #F5F0E8; }
.content-body :deep(li) { margin-left: 16px; }

.action-area { display: flex; flex-direction: column; gap: 8px; }
.action-btn { width: 100%; background: #FFC107; color: #0D0D0D; border: none; border-radius: 8px; padding: 12px; font-size: 14px; font-weight: 700; font-family: 'Space Grotesk', sans-serif; cursor: pointer; transition: all 0.2s; }
.action-btn:hover { background: #FFD700; transform: translateY(-1px); }
.action-btn.secondary { background: #1A1A1A; color: #FFC107; border: 1px solid #FFC10740; }
.action-btn.secondary:hover { background: #252525; }

.log-panel { flex-shrink: 0; background: #080808; border: 1px solid #1A1A1A; border-radius: 8px; overflow: hidden; }
.log-header { padding: 8px 12px; background: #111; border-bottom: 1px solid #1A1A1A; font-family: 'JetBrains Mono', monospace; font-size: 11px; color: #FFC107; }
.log-body { max-height: 120px; overflow-y: auto; padding: 8px 12px; display: flex; flex-direction: column; gap: 3px; }
.log-entry { display: flex; gap: 10px; font-size: 11px; font-family: 'JetBrains Mono', monospace; }
.log-time { color: #444; flex-shrink: 0; }
.log-msg { color: #888; }
</style>
