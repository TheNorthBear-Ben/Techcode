<template>
  <div class="workbench">
    <div class="wb-header">
      <h2>Graph Building</h2>
      <div class="wb-subtitle">Extracting entities and relationships from your documents</div>
    </div>

    <div class="phase-cards">
      <!-- Phase 0: Ontology -->
      <div class="phase-card" :class="phaseClass(0)">
        <div class="phase-icon">🗺️</div>
        <div class="phase-info">
          <div class="phase-title">Ontology Generation</div>
          <div class="phase-desc">Identifying entity types and relationships from your documents</div>
        </div>
        <div class="phase-badge">{{ phaseStatus(0) }}</div>
      </div>

      <!-- Phase 1: Graph Build -->
      <div class="phase-card" :class="phaseClass(1)">
        <div class="phase-icon">🌐</div>
        <div class="phase-info">
          <div class="phase-title">Graph Construction</div>
          <div class="phase-desc">Building knowledge graph via Zep · {{ Math.round(taskProgress) }}%</div>
          <div v-if="phase === 1" class="progress-bar">
            <div class="progress-fill" :style="{ width: taskProgress + '%' }"></div>
          </div>
        </div>
        <div class="phase-badge">{{ phaseStatus(1) }}</div>
      </div>

      <!-- Phase 2: Complete -->
      <div class="phase-card" :class="phaseClass(2)">
        <div class="phase-icon">✅</div>
        <div class="phase-info">
          <div class="phase-title">Complete</div>
          <div class="phase-desc">Knowledge graph ready for simulation</div>
        </div>
        <div class="phase-badge">{{ phaseStatus(2) }}</div>
      </div>
    </div>

    <!-- Ontology detail -->
    <div v-if="project?.ontology" class="ontology-section">
      <div class="section-title">🧬 Ontology Schema</div>
      <div class="ontology-grid">
        <div class="ontology-group">
          <div class="og-label">Entity Types</div>
          <div class="og-items">
            <span v-for="et in project.ontology.entity_types" :key="et.type" class="ont-tag entity-tag">
              {{ et.type }}
            </span>
          </div>
        </div>
        <div class="ontology-group">
          <div class="og-label">Relation Types</div>
          <div class="og-items">
            <span v-for="rt in project.ontology.relation_types" :key="rt.type" class="ont-tag relation-tag">
              {{ rt.type }}
            </span>
          </div>
        </div>
      </div>
    </div>

    <!-- Stats -->
    <div v-if="graphData" class="stats-grid">
      <div class="stat-card">
        <div class="stat-num">{{ graphData.nodes?.length || 0 }}</div>
        <div class="stat-label">Nodes</div>
      </div>
      <div class="stat-card">
        <div class="stat-num">{{ graphData.edges?.length || 0 }}</div>
        <div class="stat-label">Edges</div>
      </div>
      <div class="stat-card">
        <div class="stat-num">{{ project?.ontology?.entity_types?.length || 0 }}</div>
        <div class="stat-label">Entity Types</div>
      </div>
    </div>

    <!-- Continue button -->
    <div v-if="phase === 2" class="action-area">
      <button class="action-btn" @click="createSimulation" :disabled="creating">
        <span v-if="!creating">🐝 Set up Swarm Environment →</span>
        <span v-else>Creating simulation...</span>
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
  phase: { type: Number, default: 0 },
  project: Object,
  taskProgress: { type: Number, default: 0 },
  graphData: Object,
  logs: Array
})

const emit = defineEmits(['navigate-to-simulation'])
const logBody = ref(null)
const creating = ref(false)

function phaseClass(p) {
  if (p < props.phase) return 'phase-done'
  if (p === props.phase) return 'phase-active'
  return 'phase-pending'
}

function phaseStatus(p) {
  if (p < props.phase) return '✓ Done'
  if (p === props.phase) return '⟳ Active'
  return '○ Waiting'
}

async function createSimulation() {
  if (!props.project?.id) return
  creating.value = true
  try {
    const res = await simulationApi.create({ project_id: props.project.id, graph_id: props.project.graph_id })
    const simId = res.data?.simulation_id
    if (simId) emit('navigate-to-simulation', simId)
  } catch (e) {
    console.error(e)
  } finally {
    creating.value = false
  }
}

watch(() => props.logs?.length, async () => {
  await nextTick()
  if (logBody.value) logBody.value.scrollTop = logBody.value.scrollHeight
})
</script>

<style scoped>
.workbench {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #0D0D0D;
  overflow-y: auto;
  padding: 20px;
  gap: 16px;
  font-family: 'Space Grotesk', sans-serif;
}

.wb-header h2 { font-size: 18px; font-weight: 700; color: #F5F0E8; margin-bottom: 4px; }
.wb-subtitle { font-size: 13px; color: #666; }

.phase-cards { display: flex; flex-direction: column; gap: 8px; }
.phase-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 10px;
  border: 1px solid #2A2A2A;
  background: #111;
  transition: all 0.2s;
}
.phase-card.phase-active { border-color: #FFC107; background: #FFC10708; }
.phase-card.phase-done { border-color: #4ADE8030; }
.phase-card.phase-pending { opacity: 0.5; }

.phase-icon { font-size: 20px; flex-shrink: 0; }
.phase-info { flex: 1; }
.phase-title { font-size: 13px; font-weight: 600; color: #F5F0E8; margin-bottom: 3px; }
.phase-desc { font-size: 11px; color: #666; }
.phase-badge {
  font-family: 'JetBrains Mono', monospace;
  font-size: 10px;
  color: #555;
  white-space: nowrap;
}
.phase-active .phase-badge { color: #FFC107; }
.phase-done .phase-badge { color: #4ADE80; }

.progress-bar {
  height: 3px;
  background: #1A1A1A;
  border-radius: 2px;
  margin-top: 6px;
  overflow: hidden;
}
.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #FFC107, #FFD700);
  border-radius: 2px;
  transition: width 0.5s;
}

/* Ontology */
.ontology-section { background: #111; border: 1px solid #2A2A2A; border-radius: 10px; padding: 14px; }
.section-title { font-size: 12px; font-weight: 600; color: #FFC107; margin-bottom: 10px; font-family: 'JetBrains Mono', monospace; }
.ontology-grid { display: flex; flex-direction: column; gap: 10px; }
.og-label { font-size: 11px; color: #666; margin-bottom: 6px; }
.og-items { display: flex; flex-wrap: wrap; gap: 6px; }
.ont-tag {
  font-size: 11px;
  padding: 3px 8px;
  border-radius: 4px;
  font-family: 'JetBrains Mono', monospace;
}
.entity-tag { background: #FFC10715; border: 1px solid #FFC10730; color: #FFC107; }
.relation-tag { background: #60A5FA15; border: 1px solid #60A5FA30; color: #60A5FA; }

/* Stats */
.stats-grid { display: flex; gap: 8px; }
.stat-card {
  flex: 1;
  background: #111;
  border: 1px solid #2A2A2A;
  border-radius: 8px;
  padding: 12px;
  text-align: center;
}
.stat-num { font-size: 24px; font-weight: 700; color: #FFC107; font-family: 'JetBrains Mono', monospace; }
.stat-label { font-size: 11px; color: #666; margin-top: 2px; }

/* Action */
.action-area { padding: 4px 0; }
.action-btn {
  width: 100%;
  background: #FFC107;
  color: #0D0D0D;
  border: none;
  border-radius: 8px;
  padding: 13px;
  font-size: 14px;
  font-weight: 700;
  font-family: 'Space Grotesk', sans-serif;
  cursor: pointer;
  transition: all 0.2s;
}
.action-btn:hover:not(:disabled) { background: #FFD700; transform: translateY(-1px); }
.action-btn:disabled { opacity: 0.6; cursor: not-allowed; }

/* Logs */
.log-panel {
  flex-shrink: 0;
  background: #080808;
  border: 1px solid #1A1A1A;
  border-radius: 8px;
  overflow: hidden;
}
.log-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: #111;
  border-bottom: 1px solid #1A1A1A;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  color: #FFC107;
}
.log-count { color: #555; }
.log-body {
  max-height: 160px;
  overflow-y: auto;
  padding: 8px 12px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.log-entry { display: flex; gap: 10px; font-size: 11px; font-family: 'JetBrains Mono', monospace; }
.log-time { color: #444; flex-shrink: 0; }
.log-msg { color: #888; }
</style>
