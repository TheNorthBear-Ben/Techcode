<template>
  <div class="workbench">
    <div class="wb-header">
      <h2>🐝 Deep Interaction</h2>
      <div class="wb-subtitle">Chat with simulated agents and explore the results</div>
    </div>

    <!-- Mode tabs -->
    <div class="mode-tabs">
      <button :class="{ active: mode === 'report' }" @click="mode = 'report'">📊 Report Chat</button>
      <button :class="{ active: mode === 'agents' }" @click="mode = 'agents'">🐝 Agent Interview</button>
    </div>

    <!-- Report Chat -->
    <div v-if="mode === 'report'" class="chat-area">
      <div class="chat-messages" ref="chatBox">
        <div class="chat-welcome">
          <div class="welcome-icon">🍯</div>
          <div class="welcome-text">Ask me anything about the simulation results!</div>
        </div>
        <div v-for="(msg, i) in messages" :key="i" class="chat-msg" :class="msg.role">
          <div class="msg-role">{{ msg.role === 'user' ? '👤 You' : '🤖 Beemint' }}</div>
          <div class="msg-content" v-html="renderMarkdown(msg.content)"></div>
        </div>
        <div v-if="thinking" class="chat-msg assistant thinking">
          <div class="msg-role">🤖 Beemint</div>
          <div class="msg-content">
            <span class="think-dots"><span>●</span><span>●</span><span>●</span></span>
          </div>
        </div>
      </div>
      <div class="chat-input-area">
        <textarea
          v-model="chatInput"
          class="chat-input"
          placeholder="Ask about the simulation results..."
          rows="2"
          @keydown.enter.exact.prevent="sendChat"
        ></textarea>
        <button class="send-btn" @click="sendChat" :disabled="thinking || !chatInput.trim()">
          Send 🐝
        </button>
      </div>
    </div>

    <!-- Agent Interview -->
    <div v-if="mode === 'agents'" class="interview-area">
      <div class="interview-input-row">
        <textarea
          v-model="interviewQuestion"
          class="chat-input"
          placeholder="Ask all agents a question..."
          rows="2"
        ></textarea>
        <button class="send-btn" @click="interviewAll" :disabled="interviewing || !interviewQuestion.trim()">
          Ask All 🐝
        </button>
      </div>

      <div v-if="interviewResults.length" class="interview-results">
        <div class="ir-header">
          <span>Responses from {{ interviewResults.length }} agents</span>
        </div>
        <div v-for="(r, i) in interviewResults" :key="i" class="ir-card">
          <div class="ir-agent">
            <span class="ir-avatar">🐝</span>
            <div>
              <div class="ir-name">{{ r.agent_name }}</div>
              <div class="ir-platform">{{ r.platform }}</div>
            </div>
          </div>
          <div class="ir-response">{{ r.response }}</div>
        </div>
      </div>

      <div v-if="interviewing" class="interviewing-state">
        <span class="bee-spin">🐝</span>
        <span>Interviewing agents...</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'
import { reportApi, simulationApi } from '../api/index.js'

const props = defineProps({
  reportId: String,
  report: Object
})

const mode = ref('report')
const chatInput = ref('')
const messages = ref([])
const thinking = ref(false)
const chatBox = ref(null)
const interviewQuestion = ref('')
const interviewing = ref(false)
const interviewResults = ref([])

function renderMarkdown(text) {
  if (!text) return ''
  return text
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/^## (.+)$/gm, '<h2>$1</h2>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/\n/g, '<br/>')
}

async function sendChat() {
  if (!chatInput.value.trim() || thinking.value) return
  const question = chatInput.value
  chatInput.value = ''
  messages.value.push({ role: 'user', content: question })
  thinking.value = true
  await nextTick()
  if (chatBox.value) chatBox.value.scrollTop = chatBox.value.scrollHeight

  try {
    const res = await reportApi.chat({ report_id: props.reportId, message: question, history: messages.value.slice(-10) })
    messages.value.push({ role: 'assistant', content: res.data?.response || res.data?.content || '' })
  } catch (e) {
    messages.value.push({ role: 'assistant', content: `Error: ${e.message}` })
  } finally {
    thinking.value = false
    await nextTick()
    if (chatBox.value) chatBox.value.scrollTop = chatBox.value.scrollHeight
  }
}

async function interviewAll() {
  if (!interviewQuestion.value.trim()) return
  interviewing.value = true
  interviewResults.value = []
  try {
    const res = await simulationApi.interviewAll({
      simulation_id: props.report?.simulation_id,
      question: interviewQuestion.value
    })
    interviewResults.value = res.data?.results || []
  } catch (e) {
    console.error(e)
  } finally {
    interviewing.value = false
  }
}
</script>

<style scoped>
.workbench { height: 100%; display: flex; flex-direction: column; background: #0D0D0D; overflow: hidden; padding: 20px; gap: 14px; font-family: 'Space Grotesk', sans-serif; }
.wb-header h2 { font-size: 18px; font-weight: 700; color: #F5F0E8; margin-bottom: 4px; }
.wb-subtitle { font-size: 13px; color: #666; }

.mode-tabs { display: flex; gap: 4px; background: #111; border: 1px solid #2A2A2A; border-radius: 8px; padding: 4px; }
.mode-tabs button { flex: 1; background: none; border: none; color: #666; font-size: 12px; font-family: 'Space Grotesk', sans-serif; padding: 7px 12px; border-radius: 6px; cursor: pointer; transition: all 0.15s; }
.mode-tabs button.active { background: #FFC107; color: #0D0D0D; font-weight: 600; }

.chat-area { flex: 1; display: flex; flex-direction: column; gap: 10px; min-height: 0; }
.chat-messages { flex: 1; overflow-y: auto; background: #111; border: 1px solid #2A2A2A; border-radius: 10px; padding: 14px; display: flex; flex-direction: column; gap: 12px; }
.chat-welcome { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 20px; color: #555; }
.welcome-icon { font-size: 28px; }
.welcome-text { font-size: 13px; }
.chat-msg { display: flex; flex-direction: column; gap: 4px; }
.chat-msg.user .msg-content { background: #FFC10715; border: 1px solid #FFC10730; }
.chat-msg.assistant .msg-content { background: #1A1A1A; border: 1px solid #2A2A2A; }
.msg-role { font-size: 10px; color: #666; font-family: 'JetBrains Mono', monospace; margin-bottom: 2px; }
.msg-content { font-size: 13px; color: #C8C0B0; line-height: 1.6; padding: 10px 12px; border-radius: 8px; }
.msg-content :deep(strong) { color: #F5F0E8; }
.msg-content :deep(h2), .msg-content :deep(h3) { color: #FFC107; margin: 6px 0 3px; }
.thinking .msg-content { background: #1A1A1A; }
.think-dots { display: flex; gap: 4px; align-items: center; height: 16px; }
.think-dots span { width: 6px; height: 6px; background: #FFC107; border-radius: 50%; animation: blink 1s ease-in-out infinite; }
.think-dots span:nth-child(2) { animation-delay: 0.2s; }
.think-dots span:nth-child(3) { animation-delay: 0.4s; }

.chat-input-area { display: flex; gap: 8px; align-items: flex-end; }
.chat-input { flex: 1; background: #111; border: 1px solid #2A2A2A; border-radius: 8px; padding: 10px 12px; color: #F5F0E8; font-family: 'JetBrains Mono', monospace; font-size: 12px; resize: none; transition: border-color 0.2s; }
.chat-input:focus { outline: none; border-color: #FFC107; }
.chat-input::placeholder { color: #444; }
.send-btn { background: #FFC107; color: #0D0D0D; border: none; border-radius: 8px; padding: 10px 16px; font-size: 12px; font-weight: 700; font-family: 'Space Grotesk', sans-serif; cursor: pointer; transition: all 0.2s; white-space: nowrap; }
.send-btn:hover:not(:disabled) { background: #FFD700; }
.send-btn:disabled { opacity: 0.5; cursor: not-allowed; }

.interview-area { flex: 1; display: flex; flex-direction: column; gap: 12px; overflow: hidden; }
.interview-input-row { display: flex; gap: 8px; align-items: flex-end; }
.interview-results { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; }
.ir-header { font-size: 12px; color: #666; font-family: 'JetBrains Mono', monospace; padding: 4px 0; }
.ir-card { background: #111; border: 1px solid #2A2A2A; border-radius: 8px; padding: 12px; }
.ir-agent { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.ir-avatar { font-size: 18px; }
.ir-name { font-size: 12px; font-weight: 600; color: #FFC107; }
.ir-platform { font-size: 10px; color: #555; font-family: 'JetBrains Mono', monospace; }
.ir-response { font-size: 12px; color: #C8C0B0; line-height: 1.6; }
.interviewing-state { display: flex; align-items: center; gap: 10px; color: #666; font-size: 13px; padding: 16px; }
.bee-spin { font-size: 20px; animation: spin 1s linear infinite; }

@keyframes blink { 0%, 100% { opacity: 1; } 50% { opacity: 0.2; } }
@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
</style>
