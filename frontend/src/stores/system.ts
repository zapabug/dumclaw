import { defineStore } from "pinia";
import { ref, computed } from "vue";
import { status, relays, models as modelsApi, tier as tierApi, logs, type LogEntry } from "../api/client";
import type { SystemStatus, SystemStats, RelayStatus, ModelsResponse } from "../types/api";

export const useSystemStore = defineStore("system", () => {
  const systemStatus = ref<SystemStatus | null>(null);
  const systemStats = ref<SystemStats | null>(null);
  const relayList = ref<RelayStatus[]>([]);
  const models = ref<ModelsResponse | null>(null);
  const systemLogs = ref<LogEntry[]>([]);
  const loading = ref(false);
  const error = ref<string | null>(null);

  const tier = computed(() => systemStatus.value?.tier ?? "dum");
  const tierColor = computed(() => systemStatus.value?.tier_color ?? "#2d5a27");
  const model = computed(() => systemStatus.value?.model ?? "unknown");
  const uptime = computed(() => systemStatus.value?.uptime ?? "00:00:00");
  const memoryEntries = computed(() => systemStatus.value?.memory_entries ?? 0);
  const connectedRelays = computed(() => relayList.value.filter((r) => r.connected).length);

  async function fetchStatus() {
    try {
      loading.value = true;
      error.value = null;
      const response = await status.get();
      systemStatus.value = response.data;
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to fetch status";
      console.error("[SystemStore] fetchStatus error:", e);
    } finally {
      loading.value = false;
    }
  }

  async function fetchStats() {
    try {
      const response = await status.getStats();
      systemStats.value = response.data;
    } catch (e) {
      console.error("[SystemStore] fetchStats error:", e);
    }
  }

  async function fetchRelays() {
    try {
      const response = await relays.list();
      relayList.value = response.data;
    } catch (e) {
      console.error("[SystemStore] fetchRelays error:", e);
    }
  }

  async function addRelay(url: string) {
    try {
      await relays.add(url);
      await fetchRelays();
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to add relay";
      throw e;
    }
  }

  async function removeRelay(url: string) {
    try {
      await relays.remove(url);
      await fetchRelays();
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to remove relay";
      throw e;
    }
  }

  async function fetchModels() {
    try {
      const response = await modelsApi.list();
      models.value = response.data;
    } catch (e) {
      console.error("[SystemStore] fetchModels error:", e);
    }
  }

  async function switchModel(modelName: string) {
    try {
      await modelsApi.switch(modelName);
      await fetchStatus();
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to switch model";
      throw e;
    }
  }

  async function setTier(newTier: string) {
    try {
      await tierApi.set(newTier);
      await fetchStatus();
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to set tier";
      throw e;
    }
  }

  async function fetchLogs() {
    try {
      const response = await logs.list();
      systemLogs.value = response.data.logs;
    } catch (e) {
      console.error("[SystemStore] fetchLogs error:", e);
    }
  }

  return {
    systemStatus,
    systemStats,
    relayList,
    models,
    systemLogs,
    loading,
    error,
    tier,
    tierColor,
    model,
    uptime,
    memoryEntries,
    connectedRelays,
    fetchStatus,
    fetchStats,
    fetchRelays,
    addRelay,
    removeRelay,
    fetchModels,
    switchModel,
    setTier,
    fetchLogs,
  };
});
