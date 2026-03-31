<script setup lang="ts">
import { onMounted, ref, computed, watch } from "vue";
import { useSystemStore } from "../stores/system";
import { useConversationStore } from "../stores/conversation";
import { useWebSocket } from "../composables/useWebSocket";
import type { WebSocketMessage } from "../types/api";

const systemStore = useSystemStore();
const conversationStore = useConversationStore();
const { connect, onMessage } = useWebSocket();

const chatInput = ref("");
const modelDropdownOpen = ref(false);
const sessionState = ref<"idle" | "active" | "warming" | "cooling">("idle");
const graphCanvas = ref<HTMLCanvasElement | null>(null);

const sessionDotClass = computed(() => {
  const classes = {
    idle: "dot-idle",
    active: "dot-active",
    warming: "dot-warming",
    cooling: "dot-cooling",
  };
  return classes[sessionState.value];
});

const sessionTextClass = computed(() => {
  const classes = {
    idle: "morph-idle",
    active: "morph-active",
    warming: "morph-warming",
    cooling: "morph-cooling",
  };
  return classes[sessionState.value];
});

const sessionLabel = computed(() => {
  const labels = {
    idle: "SESSION IDLE",
    active: "SESSION ACTIVE",
    warming: "LOADING...",
    cooling: "UNLOADING...",
  };
  return labels[sessionState.value];
});

const tierClass = computed(() => `tier-${systemStore.tier}`);

// Graph data
const graphData = ref({ ram: [] as number[], cpu: [] as number[], vram: [] as number[] });
const maxDataPoints = 30;

function drawGraph() {
  if (!graphCanvas.value) return;
  
  const canvas = graphCanvas.value;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const w = canvas.width;
  const h = canvas.height;

  // Clear
  ctx.fillStyle = "#0a0a0a";
  ctx.fillRect(0, 0, w, h);

  // Draw grid lines
  ctx.strokeStyle = "#1a1a1a";
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = (h / 4) * i;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
    ctx.stroke();
  }

  // Draw RAM line (green)
  if (graphData.value.ram.length > 1) {
    ctx.strokeStyle = "#4a8a42";
    ctx.lineWidth = 2;
    ctx.beginPath();
    for (let i = 0; i < graphData.value.ram.length; i++) {
      const x = (w / maxDataPoints) * i;
      const y = h - (graphData.value.ram[i] / 100) * h;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }

  // Draw CPU line (orange)
  if (graphData.value.cpu.length > 1) {
    ctx.strokeStyle = "#cc5500";
    ctx.lineWidth = 2;
    ctx.beginPath();
    for (let i = 0; i < graphData.value.cpu.length; i++) {
      const x = (w / maxDataPoints) * i;
      const y = h - (graphData.value.cpu[i] / 100) * h;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }

  // Draw VRAM line (purple)
  if (graphData.value.vram.length > 1) {
    ctx.strokeStyle = "#9966cc";
    ctx.lineWidth = 2;
    ctx.beginPath();
    for (let i = 0; i < graphData.value.vram.length; i++) {
      const x = (w / maxDataPoints) * i;
      const y = h - (graphData.value.vram[i] / 100) * h;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }
}

function updateGraphData() {
  const stats = systemStore.systemStats;
  if (!stats) return;

  graphData.value.ram.push(stats.ram);
  graphData.value.cpu.push(stats.cpu);
  if (stats.has_gpu) {
    graphData.value.vram.push(stats.gpu);
  }

  // Keep only last N points
  if (graphData.value.ram.length > maxDataPoints) {
    graphData.value.ram.shift();
  }
  if (graphData.value.cpu.length > maxDataPoints) {
    graphData.value.cpu.shift();
  }
  if (graphData.value.vram.length > maxDataPoints) {
    graphData.value.vram.shift();
  }

  drawGraph();
}

watch(() => systemStore.systemStats, () => {
  updateGraphData();
});

onMounted(async () => {
  // Apply tier class to body
  document.body.className = tierClass.value;

  await systemStore.fetchStatus();
  await systemStore.fetchRelays();
  await systemStore.fetchStats();
  connect();

  // Initial graph draw
  setTimeout(drawGraph, 100);

  onMessage((msg: WebSocketMessage) => {
    if (msg.type === "status") {
      systemStore.fetchStatus();
    } else if (msg.type === "stats") {
      systemStore.fetchStats();
    } else if (msg.type === "session_state") {
      sessionState.value = (msg.data as any)?.state || "idle";
    }
  });

  setInterval(() => {
    systemStore.fetchStatus();
    systemStore.fetchStats();
  }, 10000);
});

watch(tierClass, (newClass) => {
  document.body.className = newClass;
});

async function sendMessage() {
  if (!chatInput.value.trim()) return;
  await conversationStore.sendMessage(chatInput.value);
  chatInput.value = "";
}

async function setTier(tier: string) {
  await systemStore.setTier(tier);
}

function toggleModelDropdown() {
  modelDropdownOpen.value = !modelDropdownOpen.value;
  if (modelDropdownOpen.value) {
    systemStore.fetchModels();
  }
}

function switchModel(modelName: string) {
  systemStore.switchModel(modelName);
  modelDropdownOpen.value = false;
}
</script>

<template>
  <div class="container" :class="tierClass">
    <!-- Top ambient bar (viewport-fixed) -->
    <div class="ambient-bar top" :class="tierClass"></div>

    <!-- Header -->
    <header class="header">
      <h1>DUMCLAW</h1>
      <div class="subtitle">LOCAL AI AGENT PLATFORM v2.0</div>
    </header>

    <!-- Status Bar -->
    <div class="status-bar">
      <div class="status-item">
        <span class="session-dot" :class="sessionDotClass"></span>
        <span class="status-text" :class="sessionTextClass">{{ sessionLabel }}</span>
      </div>
      <div class="status-item">
        <span>TIER: {{ systemStore.tier.toUpperCase() }}</span>
      </div>
      <div class="status-item">
        <span>UP: {{ systemStore.uptime }}</span>
      </div>
    </div>

    <!-- Main Grid -->
    <div class="main-grid">
      <!-- System Monitor -->
      <div class="panel system-monitor">
        <div class="panel-header">
          <span>SYSTEM MONITOR</span>
          <span class="icon">[SYS]</span>
        </div>
        <div class="monitor-graph">
          <canvas ref="graphCanvas" width="380" height="80"></canvas>
        </div>
        <div class="monitor-legend">
          <span class="legend-item ram">
            RAM {{ systemStore.systemStats?.ram ?? '--' }}%
          </span>
          <span class="legend-item cpu">
            CPU {{ systemStore.systemStats?.cpu ?? '--' }}%
          </span>
          <span v-if="systemStore.systemStats?.has_gpu" class="legend-item vram">
            VRAM {{ systemStore.systemStats?.gpu ?? '--' }}%
          </span>
          <span class="legend-item time">
            {{ systemStore.systemStats?.time ?? '--:--:--' }}
          </span>
        </div>
      </div>

      <!-- Relay Status (simplified) -->
      <div class="panel relay-status">
        <div class="panel-header">
          <span>STATUS</span>
        </div>
        <div class="relay-summary">
          <div class="relay-count">
            <span class="connected">{{ systemStore.connectedRelays }}</span>
            <span class="total">/{{ systemStore.relayList.length }}</span>
          </div>
          <div class="relay-label">CONNECTED</div>
        </div>
      </div>

      <!-- System Overview -->
      <div class="panel system-overview">
        <div class="panel-header">
          <span>SYSTEM OVERVIEW</span>
          <span class="icon">[INFO]</span>
        </div>
        <div class="overview-content">
          <div class="overview-stat model-selector" @click.stop="toggleModelDropdown">
            <div class="model-dropdown">
              <span class="model-current">{{ systemStore.model }}</span>
              <span class="model-arrow">▼</span>
            </div>
            <div class="label">Model</div>
            <div class="model-list" :class="{ open: modelDropdownOpen }">
              <div
                v-for="model in systemStore.models?.models"
                :key="model.name"
                class="model-item"
                :class="{ active: model.name === systemStore.models?.current }"
                @click.stop="switchModel(model.name)"
              >
                {{ model.name }}
              </div>
            </div>
          </div>
          <div class="overview-stat">
            <div class="value">{{ systemStore.memoryEntries }}</div>
            <div class="label">Memory</div>
          </div>
          <div class="overview-stat">
            <div class="value">{{ systemStore.systemStatus?.skills_active || 0 }}</div>
            <div class="label">Skills</div>
          </div>
          <div class="overview-stat npub-toggle">
            <div class="npub-label">{{ systemStore.systemStatus?.npub_label || 'Dumclaw' }}</div>
            <div class="value">{{ (systemStore.systemStatus?.npub_view === 'owner' ? systemStore.systemStatus?.owner_npub : systemStore.systemStatus?.dumclaw_npub)?.slice(0, 8) || '--' }}</div>
            <div class="label">Npub</div>
          </div>
        </div>
      </div>

      <!-- Tier Slider -->
      <div class="panel tier-slider">
        <div
          class="tier-option"
          :class="{ active: systemStore.tier === 'dum' }"
          data-tier="dum"
          @click="setTier('dum')"
        >
          <span class="tier-label">DUM</span>
          <span class="tier-indicator">▲</span>
        </div>
        <div
          class="tier-option"
          :class="{ active: systemStore.tier === 'agent' }"
          data-tier="agent"
          @click="setTier('agent')"
        >
          <span class="tier-label">AGENT</span>
        </div>
        <div
          class="tier-option"
          :class="{ active: systemStore.tier === 'pro' }"
          data-tier="pro"
          @click="setTier('pro')"
        >
          <span class="tier-label">PRO</span>
          <span class="tier-indicator">▼</span>
        </div>
      </div>

      <!-- Conversation -->
      <div class="panel conversation">
        <div class="panel-header">
          <span>CONVERSATION</span>
          <div class="memory-search-inline">
            <input
              type="text"
              class="memory-search-input"
              placeholder="Search memories..."
            />
            <button class="memory-search-btn">🔍</button>
          </div>
        </div>
        <div class="messages">
          <div
            v-for="msg in conversationStore.messages"
            :key="msg.id"
            class="message"
            :class="msg.role"
          >
            <div class="role">{{ msg.role === 'user' ? 'You' : 'Dumclaw' }}</div>
            <div class="content">{{ msg.content }}</div>
            <div v-if="msg.toolCalls" class="tool-calls">
              <div v-for="tc in msg.toolCalls" :key="tc.name" class="tool-call">
                <span class="tool-name">{{ tc.name }}</span>
                <span class="tool-result">{{ tc.result }}</span>
              </div>
            </div>
          </div>
        </div>
        <div class="input-area">
          <input
            v-model="chatInput"
            type="text"
            class="message-input"
            placeholder="Send a message..."
            @keyup.enter="sendMessage"
          />
          <button class="send-btn" @click="sendMessage" :disabled="conversationStore.loading">
            {{ conversationStore.loading ? '...' : 'SEND' }}
          </button>
        </div>
      </div>

      <!-- Cron Jobs -->
      <div class="panel cron-jobs">
        <div class="panel-header">
          <span>CRON JOBS</span>
          <span class="icon">[SCH]</span>
        </div>
        <div class="cron-tabs">
          <button class="cron-tab active">ALL</button>
          <button class="cron-tab">ENABLED</button>
          <button class="cron-tab">DISABLED</button>
        </div>
        <div class="cron-list">
          <div class="cron-item">
            <div class="cron-item-info">
              <div class="cron-item-name">Daily Check-in</div>
              <div class="cron-item-schedule">0 9 * * *</div>
            </div>
            <div class="cron-item-status">
              <span class="cron-badge idle">IDLE</span>
              <div class="cron-toggle"></div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- Settings Button -->
  <button class="settings-btn">⚙</button>
</template>

<style scoped>
.tool-calls {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--border);
}

.tool-call {
  font-size: 0.75rem;
  margin-bottom: 4px;
}

.tool-name {
  color: var(--gold);
  font-weight: 500;
}

.tool-result {
  display: block;
  color: var(--green);
  margin-top: 2px;
}
</style>
