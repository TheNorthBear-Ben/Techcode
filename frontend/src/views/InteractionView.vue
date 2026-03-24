<template>
  <div class="interaction-page">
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
        <span class="step-indicator">Step 5/5: Deep Interaction</span>
        <span class="status-dot status-done"></span>
      </div>
    </header>
    <div class="main-layout">
      <div class="panel" :style="leftStyle">
        <GraphPanel :graph-data="graphData" />
      </div>
      <div class="panel" :style="rightStyle">
        <Step5Interaction
          :report-id="reportId"
          :report="report"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { reportApi, simulationApi, graphApi } from '../api/index.js'
import GraphPanel from '../components/GraphPanel.vue'
import Step5Interaction from '../components/Step5Interaction.vue'

const router = useRouter()
const route = useRoute()
const reportId = route.params.reportId

const viewMode = ref('split')
const report = ref(null)
const graphData = ref(null)

const leftStyle = computed(() => viewMode.value === 'workbench' ? { display: 'none' } : { flex: '1' })
const rightStyle = computed(() => viewMode.value === 'graph' ? { display: 'none' } : { flex: '1' })

async function init() {
  try {
    const res = await reportApi.get(reportId)
    report.value = res.data
    if (res.data?.simulation_id) {
      const simRes = await simulationApi.get(res.data.simulation_id)
      if (simRes.data?.graph_id) {
        const gRes = await graphApi.getGraphData(simRes.data.graph_id)
        graphData.value = gRes.data
      }
    }
  } catch {}
}

onMounted(init)
</script>

<style scoped>
.interaction-page { height: 100vh; display: flex; flex-direction: column; background: #0D0D0D; color: #F5F0E8; font-family: 'Space Grotesk', sans-serif; }
.topbar { display: flex; align-items: center; justify-content: space-between; padding: 12px 24px; background: #111; border-bottom: 1px solid #2A2A2A; flex-shrink: 0; z-index: 10; }
.topbar-brand { display: flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 15px; font-weight: 700; letter-spacing: 2px; color: #FFC107; cursor: pointer; }
.brand-dot { color: #FF8F00; }
.view-switcher { display: flex; gap: 2px; background: #1A1A1A; border: 1px solid #2A2A2A; border-radius: 8px; padding: 3px; }
.view-switcher button { background: none; border: none; color: #666; font-size: 12px; font-family: 'JetBrains Mono', monospace; padding: 5px 12px; border-radius: 6px; cursor: pointer; transition: all 0.15s; }
.view-switcher button.active { background: #FFC107; color: #0D0D0D; font-weight: 600; }
.topbar-status { display: flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 11px; color: #888; }
.status-dot { width: 8px; height: 8px; border-radius: 50%; background: #333; }
.status-dot.status-done { background: #4ADE80; }
.main-layout { flex: 1; display: flex; overflow: hidden; }
.panel { overflow: hidden; flex: 1; border-right: 1px solid #1A1A1A; transition: flex 0.3s; }
.panel:last-child { border-right: none; }
</style>
