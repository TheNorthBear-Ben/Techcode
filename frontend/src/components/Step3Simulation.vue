<template>
  <div class="workbench">
    <div class="wb-header">
      <h2>🐝 Swarm Simulation</h2>
      <div class="wb-subtitle">Releasing agents into Twitter & Reddit environments</div>
    </div>

    <!-- Status overview -->
    <div class="status-overview">
      <div class="stat-card">
        <div class="stat-num">{{ runStatus?.round || 0 }}</div>
        <div class="stat-label">Round</div>
      </div>
      <div class="stat-card">
        <div class="stat-num">{{ runStatus?.active_agents || 0 }}</div>
        <div class="stat-label">Active Bees</div>
      </div>
      <div class="stat-card">
        <div class="stat-num">{{ runStatus?.total_actions || 0 }}</div>
        <div class="stat-label">Actions</div>
      </div>
      <div class="stat-card">
        <div class="stat-num">{{ runStatus?.posts || 0 }}</div>
        <div class="stat-label">Posts</div>
      </div>
    </div>

    <!-- Start/stop -->
    <div class="control-area" v-if="!isRunning && !isComplete">
      <button class="action-btn" @click="startSim" :disabled="starting">
        <span v-if="!starting">🚀 Start Simulation</span>
        <span v-else>Launching...</span>
      </button>
    </div>

    <div class="control-area" v-if="isRunning">
      <div class="running-indicator">
        <span class="bee-row">🐝🐝🐝</span>
        <span class="running-text">Swarm is active — Round {{ runStatus?.round || 1 }} running...</span>
      </div>
      <button class="stop-btn" @click="stopSim">⏹ Stop Simulation</button>
    </div>

    <!-- Complete -->
    <div v-if="isComplete" class="complete-card">
      <div class="complete-icon">🍯</div>
      <div class="complete-text">Simulation complete!</div>
      <div class="complete-sub">{{ runStatus?.total_actions || 0 }} actions across {{ runStatus?.round || 0 }} rounds</div>
      <button class="action-btn" @click="generateReport" :disabled="generatingReport">
        <span v-if="!generatingReport">📊 Generate Report →</span>
        <span v-else>Generating...</span>
      </button>
    </div>

    <!-- Action feed -->
    <div class="action-feed">
      <div class="feed-header">
        <span>📡 Live Action Feed</span>
        <div class="platform-tabs">
          <button :class="{ active: platform === 'all' }" @click="platform = 'all'">All</button>
          <button :class="{ active: platform === 'twitter' }" @click="platform = 'twitter'">Twitter</button>
          <button :class="{ active: platform === 'reddit' }" @click="platform = 'reddit'">Reddit</button>
        </div>
      </div>
      <div class="feed-body">
        <div v-if="filteredActions.length === 0" class="feed-empty">No actions yet...</div>
        <div v-for="action in filteredActions" :key="action.id" class="action-item">
          <span class="action-platform" :class="action.platform">{{ action.platform === 'twitter' ? '🐦' : '📋' }}</span>
          <div class="action-content">
            <span class="action-agent">{{ action.agent_name }}</span>
            <span class="action-type">{{ formatAction(action.action_type) }}</span>
            <div v-if="action.content" class="action-text">{{ action.content?.slice(0, 120) }}</div>
          </div>
          <span class="action-time">{{ action.time }}</span>
        </div>
      </div>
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
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import { simulationApi, reportApi } from '../api/index.js'

const props = defineProps({
  simulationId: String,
  runStatus: Object,
  logs: Array
})
const emit = defineEmits(['navigate-to-report'])

const starting = ref(false)
const generatingReport = ref(false)
const platform = ref('all')
const actions = ref([])
const logBody = ref(null)

const isRunning = computed(() => props.runStatus?.status === 'running')
const isComplete = computed(() => props.runStatus?.status === 'completed')

const filteredActions = computed(() => {
  if (platform.value === 'all') return actions.value
  return actions.value.filter(a => a.platform === platform.value)
})

function formatAction(type) {
  const map = { post: 'posted', like: 'liked', comment: 'commented', repost: 'reposted', follow: 'followed' }
  return map[type] || type
}

async function startSim() {
  starting.value = true
  try {
    await simulationApi.start({ simulation_id: props.simulationId })
    pollActions()
  } catch (e) {
    console.error(e)
  } finally {
    starting.value = false
  }
}

async function stopSim() {
  try { await simulationApi.stop({ simulation_id: props.simulationId }) } catch {}
}

let actionPoll = null
async function pollActions() {
  actionPoll = setInterval(async () => {
    try {
      const res = await simulationApi.getActions(props.simulationId, { limit: 50, offset: 0 })
      actions.value = res.data?.actions || []
    } catch {}
  }, 3000)
}

async function generateReport() {
  generatingReport.value = true
  try {
    const res = await reportApi.generate({ simulation_id: props.simulationId })
    const reportId = res.data?.report_id
    if (reportId) emit('navigate-to-report', reportId)
  } catch (e) {
    console.error(e)
  } finally {
    generatingReport.value = false
  }
}

watch(() => props.logs?.length, async () => {
  await nextTick()
  if (logBody.value) logBody.value.scrollTop = logBody.value.scrollHeight
})

onUnmounted(() => { if (actionPoll) clearInterval(actionPoll) })
</script>

<style scoped>
.workbench { height: 100%; display: flex; flex-direction: column; background: #0D0D0D; overflow-y: auto; padding: 20px; gap: 16px; font-family: 'Space Grotesk', sans-serif; }
.wb-header h2 { font-size: 18px; font-weight: 700; color: #F5F0E8; margin-bottom: 4px; }
.wb-subtitle { font-size: 13px; color: #666; }

.status-overview { display: flex; gap: 8px; }
.stat-card { flex: 1; background: #111; border: 1px solid #2A2A2A; border-radius: 8px; padding: 12px; text-align: center; }
.stat-num { font-size: 22px; font-weight: 700; color: #FFC107; font-family: 'JetBrains Mono', monospace; }
.stat-label { font-size: 10px; color: #666; margin-top: 2px; }

.control-area { display: flex; flex-direction: column; gap: 10px; }
.running-indicator { display: flex; align-items: center; gap: 12px; background: #FFC10710; border: 1px solid #FFC10730; border-radius: 8px; padding: 12px 16px; }
.bee-row { font-size: 18px; animation: buzz 0.3s ease-in-out infinite alternate; }
.running-text { font-size: 13px; color: #FFC107; }

.action-btn { width: 100%; background: #FFC107; color: #0D0D0D; border: none; border-radius: 8px; padding: 13px; font-size: 14px; font-weight: 700; font-family: 'Space Grotesk', sans-serif; cursor: pointer; transition: all 0.2s; }
.action-btn:hover:not(:disabled) { background: #FFD700; transform: translateY(-1px); }
.action-btn:disabled { opacity: 0.6; cursor: not-allowed; }
.stop-btn { background: #1A1A1A; color: #FF5F57; border: 1px solid #FF5F5730; border-radius: 8px; padding: 10px; font-size: 13px; font-family: 'Space Grotesk', sans-serif; cursor: pointer; transition: all 0.2s; width: 100%; }
.stop-btn:hover { background: #FF5F5710; }

.complete-card { background: #4ADE8010; border: 1px solid #4ADE8030; border-radius: 10px; padding: 20px; display: flex; flex-direction: column; align-items: center; gap: 8px; text-align: center; }
.complete-icon { font-size: 32px; }
.complete-text { font-size: 16px; font-weight: 700; color: #4ADE80; }
.complete-sub { font-size: 12px; color: #666; margin-bottom: 8px; }

.action-feed { background: #111; border: 1px solid #2A2A2A; border-radius: 10px; overflow: hidden; flex: 1; min-height: 0; display: flex; flex-direction: column; }
.feed-header { display: flex; align-items: center; justify-content: space-between; padding: 10px 14px; border-bottom: 1px solid #1A1A1A; font-size: 12px; font-family: 'JetBrains Mono', monospace; color: #FFC107; }
.platform-tabs { display: flex; gap: 4px; }
.platform-tabs button { background: none; border: 1px solid #2A2A2A; color: #555; font-size: 10px; font-family: 'JetBrains Mono', monospace; padding: 3px 8px; border-radius: 4px; cursor: pointer; }
.platform-tabs button.active { background: #FFC107; color: #0D0D0D; border-color: #FFC107; }
.feed-body { overflow-y: auto; max-height: 200px; padding: 8px; display: flex; flex-direction: column; gap: 4px; }
.feed-empty { font-size: 12px; color: #444; padding: 12px; text-align: center; font-family: 'JetBrains Mono', monospace; }
.action-item { display: flex; gap: 8px; align-items: flex-start; padding: 7px 10px; border-radius: 6px; background: #0D0D0D; }
.action-platform { font-size: 14px; flex-shrink: 0; }
.action-content { flex: 1; }
.action-agent { font-size: 11px; font-weight: 600; color: #FFC107; margin-right: 6px; }
.action-type { font-size: 10px; color: #666; font-family: 'JetBrains Mono', monospace; }
.action-text { font-size: 11px; color: #888; margin-top: 3px; line-height: 1.4; }
.action-time { font-size: 10px; color: #444; font-family: 'JetBrains Mono', monospace; flex-shrink: 0; }

.log-panel { flex-shrink: 0; background: #080808; border: 1px solid #1A1A1A; border-radius: 8px; overflow: hidden; }
.log-header { padding: 8px 12px; background: #111; border-bottom: 1px solid #1A1A1A; font-family: 'JetBrains Mono', monospace; font-size: 11px; color: #FFC107; }
.log-body { max-height: 120px; overflow-y: auto; padding: 8px 12px; display: flex; flex-direction: column; gap: 3px; }
.log-entry { display: flex; gap: 10px; font-size: 11px; font-family: 'JetBrains Mono', monospace; }
.log-time { color: #444; flex-shrink: 0; }
.log-msg { color: #888; }

@keyframes buzz { from { transform: translateX(-1px); } to { transform: translateX(1px); } }
</style>
