<template>
  <div class="home">
    <!-- Honeycomb background -->
    <div class="hex-pattern"></div>

    <!-- Navbar -->
    <nav class="navbar">
      <div class="nav-brand">
        <span class="bee-icon">🐝</span>
        <span class="brand-name">BEEMINT<span class="brand-dot">.AI</span></span>
      </div>
      <div class="nav-links">
        <a href="https://github.com/thenorthbear-ben/techcode" target="_blank" class="nav-link">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0024 12c0-6.63-5.37-12-12-12z"/>
          </svg>
          GitHub
        </a>
      </div>
    </nav>

    <!-- Hero -->
    <main class="hero">
      <div class="hero-left">
        <div class="hero-badge">
          <span class="badge-dot"></span>
          Multi-Agent Swarm Intelligence
        </div>
        <h1 class="hero-title">
          Upload any report<br/>
          <span class="hero-accent">immediately deduce<br/>the future.</span>
        </h1>
        <p class="hero-subtitle">
          Beemint.ai generates up to <strong>1,000,000 AI agents</strong> from your documents —
          each with unique personalities — and simulates how they interact, debate, and evolve
          on social platforms to predict real-world outcomes.
        </p>

        <!-- Steps -->
        <div class="steps">
          <div v-for="(step, i) in steps" :key="i" class="step">
            <div class="step-num">{{ String(i + 1).padStart(2, '0') }}</div>
            <div class="step-info">
              <div class="step-title">{{ step.title }}</div>
              <div class="step-desc">{{ step.desc }}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- Console Panel -->
      <div class="console-panel">
        <div class="console-header">
          <div class="console-dots">
            <span class="dot red"></span>
            <span class="dot yellow"></span>
            <span class="dot green"></span>
          </div>
          <span class="console-title">beemint.ai — launch pad</span>
        </div>

        <div class="console-body">
          <div class="console-label">
            <span class="console-prompt">$</span>
            <span class="console-text">Upload seed documents</span>
          </div>

          <!-- Drop Zone -->
          <div
            class="drop-zone"
            :class="{ 'drag-over': isDragging, 'has-files': files.length > 0 }"
            @dragover.prevent="isDragging = true"
            @dragleave="isDragging = false"
            @drop.prevent="handleDrop"
            @click="fileInput.click()"
          >
            <input ref="fileInput" type="file" multiple accept=".pdf,.md,.txt,.markdown" style="display:none" @change="handleFileSelect" />
            <div v-if="files.length === 0" class="drop-placeholder">
              <div class="drop-icon">🍯</div>
              <div class="drop-text">Drop PDF, MD, TXT files here</div>
              <div class="drop-hint">or click to select</div>
            </div>
            <div v-else class="file-list">
              <div v-for="(f, i) in files" :key="i" class="file-item">
                <span class="file-icon">📄</span>
                <span class="file-name">{{ f.name }}</span>
                <span class="file-size">{{ formatSize(f.size) }}</span>
                <button class="file-remove" @click.stop="removeFile(i)">×</button>
              </div>
            </div>
          </div>

          <!-- Prompt -->
          <div class="console-label">
            <span class="console-prompt">$</span>
            <span class="console-text">Simulation requirement</span>
          </div>
          <textarea
            v-model="prompt"
            class="prompt-input"
            placeholder="Describe what you want to predict...&#10;e.g. How will the public react to this policy announcement?"
            rows="4"
          ></textarea>

          <!-- Error -->
          <div v-if="error" class="error-msg">⚠ {{ error }}</div>

          <!-- Launch button -->
          <button class="launch-btn" :class="{ loading: loading }" @click="launch" :disabled="loading">
            <span v-if="!loading">🚀 Launch the Swarm</span>
            <span v-else class="launching">
              <span class="bee-fly">🐝</span> Initializing hive...
            </span>
          </button>
        </div>

        <!-- History -->
        <div class="console-footer">
          <button class="history-btn" @click="showHistory = !showHistory">
            📚 Recent simulations
          </button>
          <div v-if="showHistory" class="history-list">
            <div v-if="projects.length === 0" class="history-empty">No previous sessions found.</div>
            <div v-for="p in projects" :key="p.id" class="history-item" @click="loadProject(p.id)">
              <span class="history-name">{{ p.name }}</span>
              <span class="history-date">{{ formatDate(p.created_at) }}</span>
            </div>
          </div>
        </div>
      </div>
    </main>

    <!-- Footer -->
    <footer class="footer">
      <span>Beemint.ai © 2026 — Powered by Swarm Intelligence</span>
      <span class="footer-sep">·</span>
      <span>AGPL-3.0 Open Source</span>
    </footer>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { graphApi } from '../api/index.js'

const router = useRouter()

const files = ref([])
const prompt = ref('')
const isDragging = ref(false)
const loading = ref(false)
const error = ref('')
const showHistory = ref(false)
const projects = ref([])
const fileInput = ref(null)

const steps = [
  { title: 'Graph Building', desc: 'Extract entities & relationships via GraphRAG' },
  { title: 'Environment Setup', desc: 'Generate agent profiles and simulation config' },
  { title: 'Swarm Simulation', desc: 'Release agents into Twitter & Reddit platforms' },
  { title: 'Report Generation', desc: 'Analyze collective dynamics, produce prediction' },
  { title: 'Deep Interaction', desc: 'Chat with simulated agents, explore results' }
]

function handleFileSelect(e) {
  files.value = [...files.value, ...Array.from(e.target.files)]
}

function handleDrop(e) {
  isDragging.value = false
  const dropped = Array.from(e.dataTransfer.files).filter(f =>
    /\.(pdf|md|txt|markdown)$/i.test(f.name)
  )
  files.value = [...files.value, ...dropped]
}

function removeFile(i) {
  files.value.splice(i, 1)
}

function formatSize(bytes) {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

function formatDate(ts) {
  if (!ts) return ''
  return new Date(ts * 1000).toLocaleDateString()
}

async function loadProjects() {
  try {
    const res = await graphApi.listProjects()
    projects.value = res.data || []
  } catch {}
}

function loadProject(id) {
  router.push({ name: 'Process', params: { projectId: id } })
}

async function launch() {
  error.value = ''
  if (files.value.length === 0) { error.value = 'Please upload at least one document.'; return }
  if (!prompt.value.trim()) { error.value = 'Please describe your simulation requirement.'; return }

  loading.value = true
  try {
    const formData = new FormData()
    files.value.forEach(f => formData.append('files', f))
    formData.append('requirement', prompt.value)

    const res = await graphApi.generateOntology(formData)
    const projectId = res.data?.project_id
    if (projectId) {
      // Navigate immediately — Process.vue connects to SSE stream_url for live updates
      router.push({ name: 'Process', params: { projectId } })
    }
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

onMounted(loadProjects)
</script>

<style scoped>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

.home {
  min-height: 100vh;
  background: #0D0D0D;
  color: #F5F0E8;
  font-family: 'Space Grotesk', sans-serif;
  position: relative;
  overflow-x: hidden;
}

/* Honeycomb background */
.hex-pattern {
  position: fixed;
  inset: 0;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='60' height='104'%3E%3Cpath d='M30 4L2 20v32l28 16 28-16V20z' fill='none' stroke='%23FFC10708' stroke-width='1'/%3E%3Cpath d='M30 56L2 72v32l28 16 28-16V72z' fill='none' stroke='%23FFC10708' stroke-width='1'/%3E%3Cpath d='M60 4L32 20v32l28 16 28-16V20z' fill='none' stroke='%23FFC10708' stroke-width='1'/%3E%3C/svg%3E");
  pointer-events: none;
  z-index: 0;
}

/* Navbar */
.navbar {
  position: relative;
  z-index: 10;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 48px;
  border-bottom: 1px solid #2A2A2A;
}

.nav-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 2px;
  color: #FFC107;
}

.bee-icon { font-size: 22px; }
.brand-dot { color: #FF8F00; }

.nav-links { display: flex; gap: 16px; }
.nav-link {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #888;
  text-decoration: none;
  font-size: 13px;
  font-family: 'JetBrains Mono', monospace;
  transition: color 0.2s;
}
.nav-link:hover { color: #FFC107; }

/* Hero */
.hero {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: 1fr 480px;
  gap: 64px;
  align-items: center;
  min-height: calc(100vh - 80px - 48px);
  padding: 48px 48px 32px;
  max-width: 1280px;
  margin: 0 auto;
}

.hero-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: #1A1A1A;
  border: 1px solid #FFC10740;
  color: #FFC107;
  font-size: 12px;
  font-family: 'JetBrains Mono', monospace;
  padding: 6px 14px;
  border-radius: 20px;
  margin-bottom: 24px;
  letter-spacing: 0.5px;
}

.badge-dot {
  width: 7px; height: 7px;
  background: #FFC107;
  border-radius: 50%;
  animation: pulse 1.5s ease-in-out infinite;
}

.hero-title {
  font-size: 54px;
  font-weight: 700;
  line-height: 1.15;
  margin-bottom: 20px;
  color: #F5F0E8;
  letter-spacing: -1px;
}

.hero-accent { color: #FFC107; }

.hero-subtitle {
  font-size: 16px;
  line-height: 1.7;
  color: #888;
  max-width: 520px;
  margin-bottom: 40px;
}

.hero-subtitle strong { color: #FFC107; }

/* Steps */
.steps { display: flex; flex-direction: column; gap: 12px; }
.step {
  display: flex;
  align-items: flex-start;
  gap: 16px;
}
.step-num {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  color: #FFC107;
  background: #1A1A1A;
  border: 1px solid #2A2A2A;
  padding: 4px 8px;
  border-radius: 4px;
  min-width: 34px;
  text-align: center;
  margin-top: 2px;
}
.step-title { font-size: 14px; font-weight: 600; color: #F5F0E8; }
.step-desc { font-size: 12px; color: #666; margin-top: 2px; }

/* Console Panel */
.console-panel {
  background: #111;
  border: 1px solid #2A2A2A;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 0 60px #FFC10715;
}

.console-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: #1A1A1A;
  border-bottom: 1px solid #2A2A2A;
}

.console-dots { display: flex; gap: 6px; }
.dot { width: 11px; height: 11px; border-radius: 50%; }
.dot.red { background: #FF5F57; }
.dot.yellow { background: #FFBD2E; }
.dot.green { background: #28C840; }
.console-title {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  color: #555;
  margin-left: 4px;
}

.console-body { padding: 20px; display: flex; flex-direction: column; gap: 12px; }

.console-label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
}
.console-prompt { color: #FFC107; }
.console-text { color: #888; }

/* Drop Zone */
.drop-zone {
  border: 2px dashed #2A2A2A;
  border-radius: 8px;
  padding: 20px;
  cursor: pointer;
  transition: all 0.2s;
  min-height: 100px;
}
.drop-zone:hover, .drop-zone.drag-over {
  border-color: #FFC107;
  background: #FFC10708;
}
.drop-zone.has-files { border-style: solid; border-color: #FF8F00; }

.drop-placeholder { text-align: center; color: #555; }
.drop-icon { font-size: 28px; margin-bottom: 8px; }
.drop-text { font-size: 13px; color: #888; }
.drop-hint { font-size: 11px; color: #555; margin-top: 4px; }

.file-list { display: flex; flex-direction: column; gap: 6px; }
.file-item {
  display: flex;
  align-items: center;
  gap: 8px;
  background: #1A1A1A;
  border-radius: 6px;
  padding: 7px 10px;
  font-size: 12px;
}
.file-icon { font-size: 14px; }
.file-name { flex: 1; color: #F5F0E8; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.file-size { color: #666; font-family: 'JetBrains Mono', monospace; }
.file-remove {
  background: none; border: none; color: #555; cursor: pointer; font-size: 16px;
  line-height: 1; padding: 0 2px;
  transition: color 0.15s;
}
.file-remove:hover { color: #FF5F57; }

/* Prompt */
.prompt-input {
  width: 100%;
  background: #1A1A1A;
  border: 1px solid #2A2A2A;
  border-radius: 8px;
  padding: 12px;
  color: #F5F0E8;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  line-height: 1.6;
  resize: vertical;
  transition: border-color 0.2s;
}
.prompt-input:focus { outline: none; border-color: #FFC107; }
.prompt-input::placeholder { color: #444; }

/* Error */
.error-msg {
  color: #FF5F57;
  font-size: 12px;
  font-family: 'JetBrains Mono', monospace;
  background: #FF5F5710;
  border: 1px solid #FF5F5730;
  border-radius: 6px;
  padding: 8px 12px;
}

/* Launch button */
.launch-btn {
  width: 100%;
  background: #FFC107;
  color: #0D0D0D;
  border: none;
  border-radius: 8px;
  padding: 14px;
  font-size: 15px;
  font-weight: 700;
  font-family: 'Space Grotesk', sans-serif;
  cursor: pointer;
  transition: all 0.2s;
  letter-spacing: 0.3px;
}
.launch-btn:hover:not(:disabled) {
  background: #FFD700;
  transform: translateY(-1px);
  box-shadow: 0 4px 20px #FFC10740;
}
.launch-btn:disabled { opacity: 0.7; cursor: not-allowed; }

.launching {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}
.bee-fly { display: inline-block; animation: fly 0.5s ease-in-out infinite alternate; }

/* Console footer */
.console-footer {
  border-top: 1px solid #2A2A2A;
  padding: 12px 20px;
}
.history-btn {
  background: none;
  border: none;
  color: #666;
  font-size: 12px;
  font-family: 'JetBrains Mono', monospace;
  cursor: pointer;
  transition: color 0.2s;
}
.history-btn:hover { color: #FFC107; }

.history-list {
  margin-top: 10px;
  max-height: 180px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.history-empty { font-size: 12px; color: #555; padding: 8px 0; }
.history-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 10px;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.15s;
  font-size: 12px;
}
.history-item:hover { background: #1A1A1A; }
.history-name { color: #F5F0E8; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 260px; }
.history-date { color: #555; font-family: 'JetBrains Mono', monospace; flex-shrink: 0; }

/* Footer */
.footer {
  position: relative;
  z-index: 1;
  text-align: center;
  padding: 16px;
  font-size: 12px;
  color: #444;
  border-top: 1px solid #1A1A1A;
}
.footer-sep { margin: 0 8px; }

/* Animations */
@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.5; transform: scale(0.85); }
}
@keyframes fly {
  from { transform: translateX(-3px) rotate(-5deg); }
  to { transform: translateX(3px) rotate(5deg); }
}

@media (max-width: 1024px) {
  .hero {
    grid-template-columns: 1fr;
    gap: 40px;
  }
  .hero-title { font-size: 38px; }
}
</style>
