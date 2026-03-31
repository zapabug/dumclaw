<script setup lang="ts">
import { onMounted, ref, computed } from "vue";
import { useSystemStore } from "../stores/system";
import { useConversationStore } from "../stores/conversation";
import { useWebSocket } from "../composables/useWebSocket";
import type { WebSocketMessage } from "../types/api";

const systemStore = useSystemStore();
const conversationStore = useConversationStore();
const { connected: _connected, connect, onMessage } = useWebSocket();

const chatInput = ref("");
const modelDropdownOpen = ref(false);
const sessionState = ref<"idle" | "active" | "warming" | "cooling">("idle");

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

onMounted(async () => {
  await systemStore.fetchStatus();
  await systemStore.fetchRelays();
  await systemStore.fetchStats();
  connect();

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
</script>

<template>
  <div class="container" :class="tierClass">
    <!-- Header -->
    <header class="header">
      <h1>DUMCLAW</h1>
      <div class="subtitle">LOCAL AI AGENT PLATFORM v2.0</div>
    </header>

    <!-- Status Bar -->
    <div class="status-bar">
      <div class="status-item">
        <span class="session-dot" :class="sessionDotClass"></span>
        <span :class="sessionTextClass">{{ sessionLabel }}</span>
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
          <canvas id="system-graph" width="380" height="80"></canvas>
        </div>
        <div class="monitor-legend">
          <span class="legend-item ram">
            RAM {{ systemStore.systemStats?.ram || '--' }}%
          </span>
          <span class="legend-item cpu">
            CPU {{ systemStore.systemStats?.cpu || '--' }}%
          </span>
          <span v-if="systemStore.systemStats?.has_gpu" class="legend-item vram">
            VRAM {{ systemStore.systemStats?.gpu || '--' }}%
          </span>
          <span class="legend-item time">
            {{ systemStore.systemStats?.time || '--:--:--' }}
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
          <div class="overview-stat model-selector" @click="toggleModelDropdown">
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
            <div class="value">{{ systemStore.systemStatus?.npub_view || systemStore.systemStatus?.dumclaw_npub?.slice(0, 8) || '--' }}</div>
            <div class="label">Npub</div>
          </div>
        </div>
      </div>

      <!-- Tier Slider -->
      <div class="panel tier-slider">
        <div
          class="tier-option"
          :class="{ active: systemStore.tier === 'dum' }"
          @click="setTier('dum')"
        >
          <span class="tier-label">DUM</span>
          <span class="tier-indicator">▲</span>
        </div>
        <div
          class="tier-option"
          :class="{ active: systemStore.tier === 'agent' }"
          @click="setTier('agent')"
        >
          <span class="tier-label">AGENT</span>
        </div>
        <div
          class="tier-option"
          :class="{ active: systemStore.tier === 'pro' }"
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
