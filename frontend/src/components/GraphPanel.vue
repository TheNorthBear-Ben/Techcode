<template>
  <div class="graph-panel">
    <div class="graph-header">
      <span class="graph-title">🍯 Knowledge Graph</span>
      <span class="graph-stats" v-if="graphData">
        {{ graphData.nodes?.length || 0 }} nodes · {{ graphData.edges?.length || 0 }} edges
      </span>
    </div>

    <div class="graph-body" ref="container">
      <div v-if="loading" class="graph-loading">
        <div class="bee-spinner">🐝</div>
        <div class="loading-text">Building the hive...</div>
      </div>
      <div v-else-if="!graphData" class="graph-empty">
        <div class="empty-icon">🔬</div>
        <div class="empty-text">Graph will appear here</div>
      </div>
      <svg v-show="graphData" ref="svg" class="graph-svg"></svg>
    </div>

    <!-- Node detail -->
    <div v-if="selectedNode" class="detail-panel">
      <div class="detail-header">
        <span>{{ selectedNode.name }}</span>
        <button @click="selectedNode = null">×</button>
      </div>
      <div class="detail-body">
        <div class="detail-row">
          <span class="detail-key">Type</span>
          <span class="detail-val">{{ selectedNode.labels?.join(', ') || '—' }}</span>
        </div>
        <div class="detail-row" v-if="selectedNode.summary">
          <span class="detail-key">Summary</span>
          <span class="detail-val">{{ selectedNode.summary }}</span>
        </div>
      </div>
    </div>

    <!-- Legend -->
    <div v-if="graphData && nodeTypes.length" class="legend">
      <div v-for="(type, i) in nodeTypes" :key="type" class="legend-item">
        <span class="legend-dot" :style="{ background: colors[i % colors.length] }"></span>
        <span class="legend-label">{{ type }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted, onUnmounted, computed } from 'vue'
import * as d3 from 'd3'

const props = defineProps({
  graphData: Object,
  loading: Boolean
})

const container = ref(null)
const svg = ref(null)
const selectedNode = ref(null)

const colors = ['#FFC107','#FF8F00','#FFD700','#FF6F00','#FFCA28','#FFA000','#4ADE80','#60A5FA','#F472B6','#A78BFA']

const nodeTypes = computed(() => {
  if (!props.graphData?.nodes) return []
  const types = new Set()
  props.graphData.nodes.forEach(n => {
    if (n.labels) n.labels.forEach(l => { if (l !== 'Entity' && l !== 'Node') types.add(l) })
  })
  return [...types]
})

function getColor(node) {
  const label = node.labels?.find(l => l !== 'Entity' && l !== 'Node') || 'Entity'
  const idx = nodeTypes.value.indexOf(label)
  return colors[idx >= 0 ? idx % colors.length : 0]
}

function renderGraph() {
  if (!svg.value || !props.graphData) return
  const { nodes, edges } = props.graphData
  if (!nodes?.length) return

  const el = svg.value
  d3.select(el).selectAll('*').remove()

  const W = container.value?.clientWidth || 600
  const H = container.value?.clientHeight || 400

  const svgSel = d3.select(el).attr('width', W).attr('height', H)
  const g = svgSel.append('g')

  svgSel.call(d3.zoom().scaleExtent([0.1, 5]).on('zoom', e => g.attr('transform', e.transform)))

  const simulation = d3.forceSimulation(nodes)
    .force('link', d3.forceLink(edges || []).id(d => d.uuid || d.id).distance(80))
    .force('charge', d3.forceManyBody().strength(-120))
    .force('center', d3.forceCenter(W / 2, H / 2))
    .force('collision', d3.forceCollide(20))

  const link = g.append('g')
    .selectAll('line')
    .data(edges || [])
    .join('line')
    .attr('stroke', '#333')
    .attr('stroke-width', 1.5)

  const node = g.append('g')
    .selectAll('circle')
    .data(nodes)
    .join('circle')
    .attr('r', 8)
    .attr('fill', d => getColor(d))
    .attr('stroke', '#0D0D0D')
    .attr('stroke-width', 2)
    .style('cursor', 'pointer')
    .on('click', (_, d) => { selectedNode.value = d })
    .call(d3.drag()
      .on('start', (e, d) => { if (!e.active) simulation.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y })
      .on('drag', (e, d) => { d.fx = e.x; d.fy = e.y })
      .on('end', (e, d) => { if (!e.active) simulation.alphaTarget(0); d.fx = null; d.fy = null })
    )

  const label = g.append('g')
    .selectAll('text')
    .data(nodes)
    .join('text')
    .text(d => d.name?.slice(0, 18) || '')
    .attr('font-size', 9)
    .attr('fill', '#888')
    .attr('text-anchor', 'middle')
    .attr('dy', 20)
    .style('pointer-events', 'none')

  simulation.on('tick', () => {
    link.attr('x1', d => d.source.x).attr('y1', d => d.source.y)
        .attr('x2', d => d.target.x).attr('y2', d => d.target.y)
    node.attr('cx', d => d.x).attr('cy', d => d.y)
    label.attr('x', d => d.x).attr('y', d => d.y)
  })
}

watch(() => props.graphData, () => { renderGraph() }, { deep: true })
onMounted(() => { renderGraph() })

let ro
onMounted(() => {
  ro = new ResizeObserver(() => renderGraph())
  if (container.value) ro.observe(container.value)
})
onUnmounted(() => { if (ro) ro.disconnect() })
</script>

<style scoped>
.graph-panel {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #0A0A0A;
  position: relative;
}

.graph-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  border-bottom: 1px solid #1A1A1A;
  flex-shrink: 0;
}
.graph-title {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  color: #FFC107;
  font-weight: 600;
}
.graph-stats {
  font-family: 'JetBrains Mono', monospace;
  font-size: 10px;
  color: #555;
}

.graph-body {
  flex: 1;
  position: relative;
  overflow: hidden;
}

.graph-loading, .graph-empty {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
}
.bee-spinner {
  font-size: 32px;
  animation: orbit 2s linear infinite;
}
.loading-text, .empty-text {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  color: #555;
}
.empty-icon { font-size: 32px; opacity: 0.4; }

.graph-svg { width: 100%; height: 100%; }

/* Detail panel */
.detail-panel {
  position: absolute;
  bottom: 40px;
  right: 12px;
  width: 220px;
  background: #111;
  border: 1px solid #2A2A2A;
  border-radius: 8px;
  overflow: hidden;
  z-index: 5;
}
.detail-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  background: #1A1A1A;
  font-size: 12px;
  font-weight: 600;
  color: #FFC107;
}
.detail-header button {
  background: none; border: none; color: #555; cursor: pointer; font-size: 16px;
}
.detail-body { padding: 10px 12px; display: flex; flex-direction: column; gap: 6px; }
.detail-row { display: flex; flex-direction: column; gap: 2px; }
.detail-key { font-size: 10px; color: #555; font-family: 'JetBrains Mono', monospace; }
.detail-val { font-size: 11px; color: #F5F0E8; line-height: 1.4; }

/* Legend */
.legend {
  position: absolute;
  bottom: 8px;
  left: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-width: 50%;
}
.legend-item { display: flex; align-items: center; gap: 4px; }
.legend-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.legend-label { font-size: 10px; color: #666; font-family: 'JetBrains Mono', monospace; }

@keyframes orbit {
  from { transform: rotate(0deg) translateX(6px) rotate(0deg); }
  to { transform: rotate(360deg) translateX(6px) rotate(-360deg); }
}
</style>
