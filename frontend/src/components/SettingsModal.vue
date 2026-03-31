<script setup lang="ts">
import { ref } from "vue";
import { useSystemStore } from "../stores/system";

const emit = defineEmits<{
  (e: "close"): void;
}>();

const systemStore = useSystemStore();

const tabs = [
  "Relays",
  "Filters",
  "Bunker",
  "Cloud",
  "Privacy",
  "Skills",
  "Logs",
];

const activeTab = ref("Relays");

function closeModal() {
  emit("close");
}
</script>

<template>
  <div class="modal-overlay active" @click.self="closeModal">
    <div class="modal">
      <div class="modal-header">
        <span class="modal-title">SETTINGS</span>
        <button class="modal-close" @click="closeModal">&times;</button>
      </div>
      <div class="modal-tabs">
        <button
          v-for="tab in tabs"
          :key="tab"
          class="modal-tab"
          :class="{ active: activeTab === tab }"
          @click="activeTab = tab"
        >
          {{ tab.toUpperCase() }}
        </button>
      </div>
      <div class="modal-content">
        <!-- Relays Tab -->
        <template v-if="activeTab === 'Relays'">
          <div class="settings-group">
            <div class="settings-group-title">Configured Relays</div>
            <div v-if="systemStore.relayList.length === 0" class="relay-empty">
              No relays configured
            </div>
            <div v-else class="relay-list">
              <div
                v-for="relay in systemStore.relayList"
                :key="relay.url"
                class="relay-item"
              >
                <div class="relay-info">
                  <div class="relay-url">{{ relay.url }}</div>
                </div>
                <div
                  class="relay-indicator"
                  :class="{
                    connected: relay.connected,
                    error: relay.error,
                  }"
                ></div>
              </div>
            </div>
          </div>
        </template>

        <!-- Filters Tab -->
        <template v-else-if="activeTab === 'Filters'">
          <div class="settings-group">
            <div class="settings-group-title">Event Filters</div>
            <div class="settings-item">
              <span class="settings-label">Kind 1 (Notes)</span>
              <input type="checkbox" checked />
            </div>
            <div class="settings-item">
              <span class="settings-label">Kind 4 (DMs)</span>
              <input type="checkbox" checked />
            </div>
            <div class="settings-item">
              <span class="settings-label">Kind 1059 (Gift Wraps)</span>
              <input type="checkbox" checked />
            </div>
          </div>
        </template>

        <!-- Bunker Tab -->
        <template v-else-if="activeTab === 'Bunker'">
          <div class="settings-group">
            <div class="settings-group-title">NIP-46 Connection</div>
            <div class="settings-item">
              <span class="settings-label">Signing Mode</span>
              <span class="settings-value">{{
                systemStore.systemStatus?.signing_mode || "bot_keys"
              }}</span>
            </div>
            <div class="settings-item">
              <span class="settings-label">Bunker Connected</span>
              <span class="settings-value">Check status...</span>
            </div>
          </div>
        </template>

        <!-- Cloud Tab -->
        <template v-else-if="activeTab === 'Cloud'">
          <div class="settings-group">
            <div class="settings-group-title">Cloud Provider</div>
            <div class="settings-item">
              <span class="settings-label">Provider</span>
              <span class="settings-value">routstr</span>
            </div>
            <div class="settings-item">
              <span class="settings-label">Endpoint</span>
              <span class="settings-value">https://api.routstr.io</span>
            </div>
            <div class="settings-item">
              <span class="settings-label">Enabled</span>
              <input type="checkbox" />
            </div>
          </div>
        </template>

        <!-- Privacy Tab -->
        <template v-else-if="activeTab === 'Privacy'">
          <div class="settings-group">
            <div class="settings-group-title">Privacy Settings</div>
            <div class="settings-item">
              <span class="settings-label">Shield Enabled</span>
              <input type="checkbox" checked />
            </div>
            <div class="settings-item">
              <span class="settings-label">Cloud Escalation</span>
              <input type="checkbox" />
            </div>
          </div>
        </template>

        <!-- Skills Tab -->
        <template v-else-if="activeTab === 'Skills'">
          <div class="settings-group">
            <div class="settings-group-title">Active Skills</div>
            <div class="settings-item">
              <span class="settings-label">Skills Available</span>
              <span class="settings-value">{{
                systemStore.systemStatus?.skills_active || 0
              }}</span>
            </div>
          </div>
        </template>

        <!-- Logs Tab -->
        <template v-else-if="activeTab === 'Logs'">
          <div class="settings-group">
            <div class="settings-group-title">System Logs</div>
            <div class="log-viewer">
              <pre>Log viewer content...</pre>
            </div>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.relay-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.log-viewer {
  background: var(--bg-dark);
  border: 1px solid var(--border);
  padding: 10px;
  max-height: 300px;
  overflow-y: auto;
  font-family: "JetBrains Mono", monospace;
  font-size: 0.7rem;
}

.log-viewer pre {
  margin: 0;
  white-space: pre-wrap;
}
</style>
