<template>
  <div class="history-db">
    <div class="db-header">
      <span>🗃️ History</span>
      <button class="refresh-btn" @click="load">↻</button>
    </div>
    <div class="db-body">
      <div v-if="loading" class="db-loading">Loading...</div>
      <div v-else-if="items.length === 0" class="db-empty">No history found.</div>
      <div v-for="item in items" :key="item.simulation_id" class="db-item" @click="$emit('select', item)">
        <div class="item-name">{{ item.requirement?.slice(0, 60) || item.simulation_id }}</div>
        <div class="item-meta">
          <span class="item-status" :class="item.status">{{ item.status }}</span>
          <span class="item-date">{{ formatDate(item.created_at) }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { simulationApi } from '../api/index.js'

const emit = defineEmits(['select'])
const items = ref([])
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const res = await simulationApi.history()
    items.value = res.data || []
  } catch {} finally {
    loading.value = false
  }
}

function formatDate(ts) {
  if (!ts) return ''
  return new Date(ts * 1000).toLocaleDateString()
}

onMounted(load)
</script>

<style scoped>
.history-db { height: 100%; display: flex; flex-direction: column; background: #0D0D0D; font-family: 'Space Grotesk', sans-serif; }
.db-header { display: flex; align-items: center; justify-content: space-between; padding: 10px 14px; border-bottom: 1px solid #1A1A1A; font-family: 'JetBrains Mono', monospace; font-size: 12px; color: #FFC107; }
.refresh-btn { background: none; border: none; color: #555; cursor: pointer; font-size: 14px; transition: color 0.2s; }
.refresh-btn:hover { color: #FFC107; }
.db-body { flex: 1; overflow-y: auto; padding: 8px; display: flex; flex-direction: column; gap: 6px; }
.db-loading, .db-empty { font-size: 12px; color: #555; padding: 12px; text-align: center; font-family: 'JetBrains Mono', monospace; }
.db-item { padding: 10px 12px; background: #111; border: 1px solid #2A2A2A; border-radius: 8px; cursor: pointer; transition: all 0.15s; }
.db-item:hover { border-color: #FFC10740; }
.item-name { font-size: 12px; color: #F5F0E8; margin-bottom: 6px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.item-meta { display: flex; justify-content: space-between; align-items: center; }
.item-status { font-family: 'JetBrains Mono', monospace; font-size: 10px; padding: 2px 6px; border-radius: 4px; }
.item-status.completed { background: #4ADE8015; color: #4ADE80; }
.item-status.running { background: #FFC10715; color: #FFC107; }
.item-status.failed { background: #FF5F5715; color: #FF5F57; }
.item-date { font-size: 10px; color: #555; font-family: 'JetBrains Mono', monospace; }
</style>
