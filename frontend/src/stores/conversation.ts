import { defineStore } from "pinia";
import { ref, computed } from "vue";
import { message } from "../api/client";
import type { ToolCall } from "../types/api";

export interface Message {
  id: string;
  role: "user" | "assistant" | "system" | "tool";
  content: string;
  timestamp: Date;
  toolCalls?: ToolCall[];
}

export const useConversationStore = defineStore("conversation", () => {
  const messages = ref<Message[]>([]);
  const loading = ref(false);
  const error = ref<string | null>(null);

  const lastMessage = computed(() => messages.value[messages.value.length - 1] ?? null);
  const messageCount = computed(() => messages.value.length);

  function addMessage(msg: Omit<Message, "id" | "timestamp">) {
    const newMessage: Message = {
      ...msg,
      id: crypto.randomUUID(),
      timestamp: new Date(),
    };
    messages.value.push(newMessage);
    return newMessage;
  }

  function addUserMessage(content: string) {
    return addMessage({ role: "user", content });
  }

  function addAssistantMessage(content: string, toolCalls?: ToolCall[]) {
    return addMessage({ role: "assistant", content, toolCalls });
  }

  function addToolMessage(content: string, toolCall?: ToolCall) {
    return addMessage({ role: "tool", content, toolCalls: toolCall ? [toolCall] : undefined });
  }

  function updateMessage(id: string, updates: Partial<Message>) {
    const index = messages.value.findIndex((m) => m.id === id);
    if (index !== -1) {
      messages.value[index] = { ...messages.value[index], ...updates };
    }
  }

  function clearMessages() {
    messages.value = [];
  }

  async function sendMessage(content: string) {
    addUserMessage(content);
    loading.value = true;
    error.value = null;

    try {
      const response = await message.send({ message: content });
      const data = response.data;

      addAssistantMessage(data.response, data.tool_calls);
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to send message";
      addAssistantMessage(`Error: ${error.value}`);
    } finally {
      loading.value = false;
    }
  }

  return {
    messages,
    loading,
    error,
    lastMessage,
    messageCount,
    addMessage,
    addUserMessage,
    addAssistantMessage,
    addToolMessage,
    updateMessage,
    clearMessages,
    sendMessage,
  };
});
