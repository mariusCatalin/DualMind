<script setup>
import { onMounted } from 'vue'
import { storeToRefs } from 'pinia'

import ChatView from './components/ChatView.vue'
import ConfigPanel from './components/ConfigPanel.vue'
import ConversationList from './components/ConversationList.vue'
import { useConversationStore } from './stores/conversation'

const store = useConversationStore()

const {
  activeConversationId,
  agentA,
  agentB,
  canPause,
  canResume,
  canStart,
  canStop,
  connectionState,
  conversations,
  error,
  finalSynthesis,
  historyLoading,
  maxTurns,
  messages,
  modelsByProvider,
  providerOptions,
  status,
  topic,
} = storeToRefs(store)

onMounted(() => {
  void store.initialize()
})
</script>

<template>
  <div class="grid-noise relative min-h-screen px-4 py-4 text-fog md:px-6 lg:px-8">
    <div class="mx-auto flex max-w-[1600px] flex-col gap-6">
      <header class="glass-panel rounded-[32px] px-6 py-5 shadow-panel">
        <div class="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p class="font-mono text-xs uppercase tracking-[0.45em] text-sand/70">DualMind</p>
            <h1 class="mt-3 max-w-3xl text-4xl font-bold tracking-tight text-fog lg:text-5xl">
              Two configurable LLM agents debating in real time.
            </h1>
          </div>
          <div class="flex flex-wrap items-center gap-3">
            <span class="rounded-full border border-white/10 px-4 py-2 font-mono text-xs uppercase tracking-[0.24em] text-fog/60">
              WS {{ connectionState }}
            </span>
            <span class="rounded-full border border-white/10 px-4 py-2 font-mono text-xs uppercase tracking-[0.24em] text-fog/60">
              SQLite autosave
            </span>
          </div>
        </div>
      </header>

      <div class="grid gap-6 xl:grid-cols-[360px_minmax(0,1fr)]">
        <ConversationList
          :active-conversation-id="activeConversationId"
          :conversations="conversations"
          :loading="historyLoading"
          @resume="store.resumeConversation"
          @select="store.loadConversation"
        />

        <div class="space-y-6">
          <ConfigPanel
            :active-conversation-id="activeConversationId"
            :agent-a="agentA"
            :agent-b="agentB"
            :can-pause="canPause"
            :can-resume="canResume"
            :can-start="canStart"
            :can-stop="canStop"
            :max-turns="maxTurns"
            :models-by-provider="modelsByProvider"
            :provider-options="providerOptions"
            :status="status"
            :topic="topic"
            @new="store.resetConversation"
            @pause="store.pauseConversation"
            @resume="store.resumeConversation()"
            @start="store.startConversation"
            @stop="store.stopConversation"
            @update-agent-a="store.setAgent('A', $event)"
            @update-agent-b="store.setAgent('B', $event)"
            @update-max-turns="store.setMaxTurns"
            @update-topic="store.setTopic"
          />

          <div
            v-if="error"
            class="rounded-[24px] border border-red-400/25 bg-red-400/10 px-5 py-4 text-sm text-red-100"
          >
            {{ error }}
          </div>

          <ChatView :final-synthesis="finalSynthesis" :messages="messages" :status="status" :topic="topic" />
        </div>
      </div>
    </div>
  </div>
</template>
