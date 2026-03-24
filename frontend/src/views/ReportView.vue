<template>
  <div class="report-page">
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
        <span class="step-indicator">Step 4/5: Report Generation</span>
        <span class="status-dot" :class="statusClass"></span>
      </div>
    </header>
    <div class="main-layout">
      <div class="panel" :style="leftStyle">
        <GraphPanel :graph-data="graphData" />
      </div>
      <div class="panel" :style="rightStyle">
        <Step4Report
          :report-id="reportId"
          :report="report"
          :logs="logs"
          @navigate-to-interaction="navigateToInteraction"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { reportApi, simulationApi, graphApi } from '../api/index.js'
import GraphPanel from '../components/GraphPanel.vue'
import Step4Report from '../components/Step4Report.vue'

const props = defineProps({ reportId: String })
const router = useRouter()
const route = useRoute()
const reportId = props.reportId || route.params.reportId

const viewMode = ref('split')
const report = ref(null)
const graphData = ref(null)
const logs = ref([])

const statusClass = computed(() => {
  if (report.value?.status === 'completed') return 'status-done'
  if (report.value?.status === 'generating') return 'status-processing'
  return ''
})

const leftStyle = computed(() => viewMode.value === 'workbench' ? { display: 'none' } : { flex: '1' })
const rightStyle = computed(() => viewMode.value === 'graph' ? { display: 'none' } : { flex: '1' })

function addLog(msg) {
  const time = new Date().toLocaleTimeString()
  logs.value.push({ time, msg })
  if (logs.value.length > 200) logs.value.shift()
}

let pollTimer = null

async function init() {
  try {
    const res = await reportApi.get(reportId)
    report.value = res.data
    addLog('Report loaded')

    if (res.data?.simulation_id) {
      try {
        const simRes = await simulationApi.get(res.data.simulation_id)
        if (simRes.data?.graph_id) {
          const gRes = await graphApi.getGraphData(simRes.data.graph_id)
          graphData.value = gRes.data
        }
      } catch {}
    }

    if (res.data?.status !== 'completed') {
      pollTimer = setInterval(pollReport, 5000)
    }
  } catch (e) {
    addLog(`Error: ${e.message}`)
  }
}

async function pollReport() {
  try {
    const res = await reportApi.get(reportId)
    report.value = res.data
    if (res.data?.status === 'completed') {
      clearInterval(pollTimer)
      addLog('Report complete ✓')
    }
  } catch {}
}

function navigateToInteraction(id) {
  router.push({ name: 'Interaction', params: { reportId: id } })
}

onMounted(init)
onUnmounted(() => { if (pollTimer) clearInterval(pollTimer) })
</script>

<style scoped>
.report-page { height: 100vh; display: flex; flex-direction: column; background: #0D0D0D; color: #F5F0E8; font-family: 'Space Grotesk', sans-serif; }
.topbar { display: flex; align-items: center; justify-content: space-between; padding: 12px 24px; background: #111; border-bottom: 1px solid #2A2A2A; flex-shrink: 0; z-index: 10; }
.topbar-brand { display: flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 15px; font-weight: 700; letter-spacing: 2px; color: #FFC107; cursor: pointer; }
.brand-dot { color: #FF8F00; }
.view-switcher { display: flex; gap: 2px; background: #1A1A1A; border: 1px solid #2A2A2A; border-radius: 8px; padding: 3px; }
.view-switcher button { background: none; border: none; color: #666; font-size: 12px; font-family: 'JetBrains Mono', monospace; padding: 5px 12px; border-radius: 6px; cursor: pointer; transition: all 0.15s; }
.view-switcher button.active { background: #FFC107; color: #0D0D0D; font-weight: 600; }
.topbar-status { display: flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 11px; color: #888; }
.status-dot { width: 8px; height: 8px; border-radius: 50%; background: #333; }
.status-dot.status-processing { background: #FFC107; animation: pulse 1.5s ease-in-out infinite; }
.status-dot.status-done { background: #4ADE80; }
.main-layout { flex: 1; display: flex; overflow: hidden; }
.panel { overflow: hidden; flex: 1; border-right: 1px solid #1A1A1A; transition: flex 0.3s; }
.panel:last-child { border-right: none; }
@keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.4; } }
</style>
