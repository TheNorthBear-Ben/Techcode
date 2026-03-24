<template>
  <div class="process-page">
    <!-- Navbar -->
    <header class="topbar">
      <div class="topbar-brand" @click="router.push('/')">
        <span>🐝</span>
        <span class="brand-name">BEEMINT<span class="brand-dot">.AI</span></span>
      </div>

      <div class="view-switcher">
        <button :class="{ active: viewMode === 'graph' }" @click="viewMode = 'graph'">Graph</button>
        <button :class="{ active: viewMode === 'split' }" @click="viewMode = 'split'">Split</button>
        <button :class="{ active: viewMode === 'workbench' }" @click="viewMode = 'workbench'">Workbench</button>
      </div>

      <div class="topbar-status">
        <span class="step-indicator">Step 1/5: Graph Building</span>
        <span class="status-dot" :class="statusClass"></span>
      </div>
    </header>

    <!-- Main -->
    <div class="main-layout">
      <!-- Left: Graph -->
      <div class="panel panel-graph" :style="leftStyle">
        <GraphPanel :graph-data="graphData" :loading="graphLoading" />
      </div>

      <!-- Right: Workbench -->
      <div class="panel panel-workbench" :style="rightStyle">
        <Step1GraphBuild
          :phase="phase"
          :project="project"
          :task-progress="taskProgress"
          :graph-data="graphData"
          :logs="logs"
          @navigate-to-simulation="navigateToSimulation"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { graphApi } from '../api/index.js'
import GraphPanel from '../components/GraphPanel.vue'
import Step1GraphBuild from '../components/Step1GraphBuild.vue'

const props = defineProps({ projectId: String })
const router = useRouter()
const route = useRoute()

const viewMode = ref('split')
const phase = ref(0) // 0=ontology, 1=building, 2=complete
const project = ref(null)
const taskProgress = ref(0)
const graphData = ref(null)
const graphLoading = ref(false)
const logs = ref([])

let pollTimer = null
let currentTaskId = null

const statusClass = computed(() => {
  if (phase.value === 2) return 'status-done'
  if (phase.value >= 0) return 'status-processing'
  return ''
})

const leftStyle = computed(() => {
  if (viewMode.value === 'workbench') return { display: 'none' }
  if (viewMode.value === 'graph') return { flex: '1' }
  return { flex: '1' }
})
const rightStyle = computed(() => {
  if (viewMode.value === 'graph') return { display: 'none' }
  if (viewMode.value === 'workbench') return { flex: '1' }
  return { flex: '1' }
})

function addLog(msg) {
  const time = new Date().toLocaleTimeString()
  logs.value.push({ time, msg })
  if (logs.value.length > 200) logs.value.shift()
}

async function loadProject() {
  try {
    const res = await graphApi.getProject(props.projectId)
    project.value = res.data
    addLog(`Project loaded: ${res.data?.name || props.projectId}`)

    if (res.data?.graph_id) {
      phase.value = 2
      loadGraphData(res.data.graph_id)
    } else if (res.data?.build_task_id) {
      phase.value = 1
      currentTaskId = res.data.build_task_id
      pollTask()
    } else if (res.data?.ontology) {
      phase.value = 1
      startGraphBuild()
    } else {
      // ontology generation in progress
      phase.value = 0
      pollOntology()
    }
  } catch (e) {
    addLog(`Error: ${e.message}`)
  }
}

async function pollOntology() {
  // Poll until ontology is generated
  const interval = setInterval(async () => {
    try {
      const res = await graphApi.getProject(props.projectId)
      project.value = res.data
      if (res.data?.ontology) {
        clearInterval(interval)
        addLog('Ontology generated ✓')
        phase.value = 1
        startGraphBuild()
      }
    } catch {}
  }, 3000)
}

async function startGraphBuild() {
  try {
    addLog('Starting graph build...')
    const res = await graphApi.buildGraph({ project_id: props.projectId })
    currentTaskId = res.data?.task_id
    if (currentTaskId) pollTask()
  } catch (e) {
    addLog(`Build error: ${e.message}`)
  }
}

async function pollTask() {
  if (!currentTaskId) return
  pollTimer = setInterval(async () => {
    try {
      const res = await graphApi.getTaskStatus(currentTaskId)
      const task = res.data
      taskProgress.value = task?.progress || 0
      if (task?.message) addLog(task.message)

      if (task?.status === 'completed') {
        clearInterval(pollTimer)
        phase.value = 2
        addLog('Graph construction complete ✓')
        const proj = await graphApi.getProject(props.projectId)
        project.value = proj.data
        if (proj.data?.graph_id) loadGraphData(proj.data.graph_id)
      } else if (task?.status === 'failed') {
        clearInterval(pollTimer)
        addLog(`Build failed: ${task.error}`)
      }
    } catch {}
  }, 4000)
}

async function loadGraphData(graphId) {
  graphLoading.value = true
  try {
    const res = await graphApi.getGraphData(graphId)
    graphData.value = res.data
    addLog(`Graph loaded: ${res.data?.nodes?.length || 0} nodes, ${res.data?.edges?.length || 0} edges`)
  } catch (e) {
    addLog(`Graph load error: ${e.message}`)
  } finally {
    graphLoading.value = false
  }
}

function navigateToSimulation(simulationId) {
  router.push({ name: 'Simulation', params: { simulationId } })
}

onMounted(() => {
  addLog('Initializing Beemint hive...')
  loadProject()
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<style scoped>
.process-page {
  height: 100vh;
  display: flex;
  flex-direction: column;
  background: #0D0D0D;
  color: #F5F0E8;
  font-family: 'Space Grotesk', sans-serif;
}

.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 24px;
  background: #111;
  border-bottom: 1px solid #2A2A2A;
  flex-shrink: 0;
  z-index: 10;
}

.topbar-brand {
  display: flex;
  align-items: center;
  gap: 8px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 2px;
  color: #FFC107;
  cursor: pointer;
}
.brand-name { color: #FFC107; }
.brand-dot { color: #FF8F00; }

.view-switcher {
  display: flex;
  gap: 2px;
  background: #1A1A1A;
  border: 1px solid #2A2A2A;
  border-radius: 8px;
  padding: 3px;
}
.view-switcher button {
  background: none;
  border: none;
  color: #666;
  font-size: 12px;
  font-family: 'JetBrains Mono', monospace;
  padding: 5px 12px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.15s;
}
.view-switcher button.active {
  background: #FFC107;
  color: #0D0D0D;
  font-weight: 600;
}

.topbar-status {
  display: flex;
  align-items: center;
  gap: 8px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  color: #888;
}
.status-dot {
  width: 8px; height: 8px;
  border-radius: 50%;
  background: #333;
}
.status-dot.status-processing {
  background: #FFC107;
  animation: pulse 1.5s ease-in-out infinite;
}
.status-dot.status-done { background: #4ADE80; }

.main-layout {
  flex: 1;
  display: flex;
  overflow: hidden;
}

.panel {
  overflow: hidden;
  transition: flex 0.3s ease;
  border-right: 1px solid #1A1A1A;
}
.panel:last-child { border-right: none; }

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}
</style>
