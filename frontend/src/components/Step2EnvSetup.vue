<template>
  <div class="workbench">
    <div class="wb-header">
      <h2>Environment Setup</h2>
      <div class="wb-subtitle">Generating agent profiles and simulation configuration</div>
    </div>

    <div v-if="simulation" class="sim-info">
      <div class="info-row">
        <span class="info-key">Simulation ID</span>
        <span class="info-val mono">{{ simulation.id }}</span>
      </div>
      <div class="info-row">
        <span class="info-key">Status</span>
        <span class="info-val status-badge" :class="simulation.status">{{ simulation.status }}</span>
      </div>
      <div class="info-row">
        <span class="info-key">Agents</span>
        <span class="info-val mono">{{ simulation.profile_count || 0 }}</span>
      </div>
    </div>

    <!-- Prepare steps -->
    <div class="steps-section">
      <div class="section-title">🐝 Preparation Pipeline</div>
      <div class="step-cards">
        <div class="step-card" :class="getStepClass('entities')">
          <div class="step-num">01</div>
          <div class="step-info">
            <div class="step-title">Entity Reading</div>
            <div class="step-desc">Loading entities from knowledge graph</div>
          </div>
        </div>
        <div class="step-card" :class="getStepClass('profiles')">
          <div class="step-num">02</div>
          <div class="step-info">
            <div class="step-title">Profile Generation</div>
            <div class="step-desc">Creating agent personas with LLM</div>
          </div>
        </div>
        <div class="step-card" :class="getStepClass('config')">
          <div class="step-num">03</div>
          <div class="step-info">
            <div class="step-title">Config Generation</div>
            <div class="step-desc">Generating simulation parameters</div>
          </div>
        </div>
      </div>
    </div>

    <!-- Prepare button -->
    <div v-if="simulation && simulation.status === 'created'" class="action-area">
      <button class="action-btn secondary" @click="prepare" :disabled="preparing">
        <span v-if="!preparing">⚙️ Prepare Swarm</span>
        <span v-else>🐝 Preparing... {{ prepareProgress }}%</span>
      </button>
    </div>

    <!-- Launch button -->
    <div v-if="simulation?.status === 'ready'" class="action-area">
      <button class="action-btn" @click="launchSim">
        🚀 Launch Swarm Simulation →
      </button>
    </div>

    <!-- Logs -->
    <div class="log-panel">
      <div class="log-header">
        <span>🔧 System Log</span>
        <span class="log-count">{{ logs.length }} entries</span>
      </div>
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
import { ref, watch, nextTick } from 'vue'
import { simulationApi } from '../api/index.js'

const props = defineProps({
  simulation: Object,
  logs: Array
})
const emit = defineEmits(['navigate-to-run'])
const logBody = ref(null)
const preparing = ref(false)
const prepareProgress = ref(0)
const currentStep = ref('')

function getStepClass(step) {
  const order = ['entities', 'profiles', 'config']
  const idx = order.indexOf(step)
  const cur = order.indexOf(currentStep.value)
  if (idx < cur) return 'step-done'
  if (idx === cur) return 'step-active'
  return 'step-pending'
}

async function prepare() {
  if (!props.simulation?.id) return
  preparing.value = true
  currentStep.value = 'entities'
  try {
    await simulationApi.prepare({ simulation_id: props.simulation.id })
    pollPrepare()
  } catch (e) {
    console.error(e)
    preparing.value = false
  }
}

let pollTimer = null
async function pollPrepare() {
  pollTimer = setInterval(async () => {
    try {
      const res = await simulationApi.getPrepareStatus({ simulation_id: props.simulation.id })
      const d = res.data
      prepareProgress.value = d?.progress || 0
      if (d?.step) currentStep.value = d.step
      if (d?.status === 'completed' || d?.status === 'ready') {
        clearInterval(pollTimer)
        preparing.value = false
      } else if (d?.status === 'failed') {
        clearInterval(pollTimer)
        preparing.value = false
      }
    } catch {}
  }, 3000)
}

function launchSim() {
  emit('navigate-to-run', props.simulation.id)
}

watch(() => props.logs?.length, async () => {
  await nextTick()
  if (logBody.value) logBody.value.scrollTop = logBody.value.scrollHeight
})
</script>

<style scoped>
.workbench { height: 100%; display: flex; flex-direction: column; background: #0D0D0D; overflow-y: auto; padding: 20px; gap: 16px; font-family: 'Space Grotesk', sans-serif; }
.wb-header h2 { font-size: 18px; font-weight: 700; color: #F5F0E8; margin-bottom: 4px; }
.wb-subtitle { font-size: 13px; color: #666; }

.sim-info { background: #111; border: 1px solid #2A2A2A; border-radius: 10px; padding: 14px; display: flex; flex-direction: column; gap: 8px; }
.info-row { display: flex; align-items: center; gap: 10px; }
.info-key { font-size: 11px; color: #666; font-family: 'JetBrains Mono', monospace; min-width: 100px; }
.info-val { font-size: 12px; color: #F5F0E8; }
.mono { font-family: 'JetBrains Mono', monospace; }
.status-badge { padding: 2px 8px; border-radius: 4px; font-family: 'JetBrains Mono', monospace; font-size: 11px; }
.status-badge.created { background: #60A5FA15; border: 1px solid #60A5FA30; color: #60A5FA; }
.status-badge.preparing { background: #FFC10715; border: 1px solid #FFC10730; color: #FFC107; }
.status-badge.ready { background: #4ADE8015; border: 1px solid #4ADE8030; color: #4ADE80; }
.status-badge.failed { background: #FF5F5715; border: 1px solid #FF5F5730; color: #FF5F57; }

.section-title { font-size: 12px; font-weight: 600; color: #FFC107; margin-bottom: 10px; font-family: 'JetBrains Mono', monospace; }
.step-cards { display: flex; flex-direction: column; gap: 6px; }
.step-card { display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 8px; border: 1px solid #2A2A2A; background: #111; transition: all 0.2s; }
.step-card.step-active { border-color: #FFC107; background: #FFC10708; }
.step-card.step-done { border-color: #4ADE8030; }
.step-card.step-pending { opacity: 0.5; }
.step-num { font-family: 'JetBrains Mono', monospace; font-size: 11px; color: #FFC107; background: #1A1A1A; padding: 3px 6px; border-radius: 4px; }
.step-title { font-size: 13px; font-weight: 600; color: #F5F0E8; }
.step-desc { font-size: 11px; color: #666; margin-top: 2px; }

.action-area { padding: 4px 0; }
.action-btn { width: 100%; background: #FFC107; color: #0D0D0D; border: none; border-radius: 8px; padding: 13px; font-size: 14px; font-weight: 700; font-family: 'Space Grotesk', sans-serif; cursor: pointer; transition: all 0.2s; }
.action-btn:hover:not(:disabled) { background: #FFD700; transform: translateY(-1px); }
.action-btn:disabled { opacity: 0.6; cursor: not-allowed; }
.action-btn.secondary { background: #1A1A1A; color: #FFC107; border: 1px solid #FFC10740; }
.action-btn.secondary:hover:not(:disabled) { background: #252525; }

.log-panel { flex-shrink: 0; background: #080808; border: 1px solid #1A1A1A; border-radius: 8px; overflow: hidden; }
.log-header { display: flex; justify-content: space-between; align-items: center; padding: 8px 12px; background: #111; border-bottom: 1px solid #1A1A1A; font-family: 'JetBrains Mono', monospace; font-size: 11px; color: #FFC107; }
.log-count { color: #555; }
.log-body { max-height: 160px; overflow-y: auto; padding: 8px 12px; display: flex; flex-direction: column; gap: 3px; }
.log-entry { display: flex; gap: 10px; font-size: 11px; font-family: 'JetBrains Mono', monospace; }
.log-time { color: #444; flex-shrink: 0; }
.log-msg { color: #888; }
</style>
