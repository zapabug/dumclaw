<script setup lang="ts">
import { computed } from "vue";
import { useSystemStore } from "../stores/system";

const systemStore = useSystemStore();

const relayList = computed(() => systemStore.relayList);
const hasRelays = computed(() => relayList.value.length > 0);
</script>

<template>
  <div class="relay-content">
    <template v-if="hasRelays">
      <div
        v-for="relay in relayList"
        :key="relay.url"
        class="relay-item"
      >
        <div class="relay-info">
          <div class="relay-url">{{ relay.url.replace(/^https?:\/\//, '') }}</div>
        </div>
        <div
          class="relay-indicator"
          :class="{ connected: relay.connected, error: relay.error }"
        ></div>
      </div>
    </template>
    <div v-else class="relay-empty">
      <span>No relays configured</span>
    </div>
  </div>
</template>
