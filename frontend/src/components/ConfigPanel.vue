<script setup>
const props = defineProps({
  topic: { type: String, required: true },
  maxTurns: { type: Number, required: true },
  agentA: { type: Object, required: true },
  agentB: { type: Object, required: true },
  activeConversationId: { type: String, default: null },
  canStart: { type: Boolean, required: true },
  canPause: { type: Boolean, required: true },
  canResume: { type: Boolean, required: true },
  canStop: { type: Boolean, required: true },
  status: { type: String, required: true },
  providerOptions: { type: Array, required: true },
  modelsByProvider: { type: Object, required: true },
})

const emit = defineEmits([
  'update-topic',
  'update-max-turns',
  'update-agent-a',
  'update-agent-b',
  'start',
  'pause',
  'resume',
  'stop',
  'new',
])

const providerLabels = {
  gemini: 'Gemini',
  openai: 'OpenAI',
  alibaba: 'Alibaba',
}

function getModelOptions(provider) {
  return props.modelsByProvider[provider] ?? []
}

function updateAgent(agentKey, field, value) {
  const current = agentKey === 'A' ? props.agentA : props.agentB
  const next = { ...current }

  if (field === 'provider') {
    next.provider = value
    const availableModels = getModelOptions(value)
    if (!availableModels.includes(next.model)) {
      next.model = availableModels[0] ?? ''
    }
  } else if (field === 'temperature') {
    next.temperature = Number(value)
  } else {
    next[field] = value
  }

  emit(agentKey === 'A' ? 'update-agent-a' : 'update-agent-b', next)
}
</script>

<template>
  <section class="glass-panel rounded-[28px] p-5 shadow-panel">
    <div class="mb-5 flex items-center justify-between gap-4">
      <div>
        <p class="font-mono text-xs uppercase tracking-[0.35em] text-sand/70">Setup</p>
        <h2 class="mt-2 text-2xl font-bold text-fog">Conversation Controls</h2>
      </div>
      <button
        class="rounded-full border border-white/10 px-4 py-2 text-sm text-fog/80 transition hover:border-cyan hover:text-cyan"
        type="button"
        @click="emit('new')"
      >
        New
      </button>
    </div>

    <div class="space-y-4">
      <label class="block">
        <span class="mb-2 block text-sm text-fog/70">Topic</span>
        <textarea
          :value="topic"
          class="min-h-28 w-full rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-fog outline-none transition focus:border-coral"
          placeholder="Example: Should small teams rely on specialist models or a single frontier model?"
          @input="emit('update-topic', $event.target.value)"
        />
      </label>

      <div class="grid gap-4 md:grid-cols-[1fr_auto]">
        <label class="block">
          <span class="mb-2 block text-sm text-fog/70">Current conversation</span>
          <div class="rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-sm text-fog/80">
            {{ activeConversationId || 'New unsaved draft' }}
          </div>
        </label>

        <label class="block">
          <span class="mb-2 block text-sm text-fog/70">Max turns</span>
          <input
            :value="maxTurns"
            class="w-full rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-fog outline-none transition focus:border-coral"
            max="50"
            min="1"
            type="number"
            @input="emit('update-max-turns', Number($event.target.value))"
          />
        </label>
      </div>

      <div class="grid gap-4 xl:grid-cols-2">
        <article class="rounded-[24px] border border-coral/25 bg-coral/10 p-4">
          <div class="mb-3 flex items-center justify-between">
            <h3 class="text-lg font-semibold text-coral">Agent A</h3>
            <span class="font-mono text-xs uppercase tracking-[0.24em] text-coral/70">Opener</span>
          </div>
          <div class="space-y-3">
            <label class="block">
              <span class="mb-1 block text-sm text-fog/70">Provider</span>
              <select
                :value="agentA.provider"
                class="w-full rounded-2xl border border-white/10 bg-ink/50 px-4 py-3 text-fog outline-none"
                @change="updateAgent('A', 'provider', $event.target.value)"
              >
                <option v-for="option in providerOptions" :key="option.value" :value="option.value">
                  {{ option.label || providerLabels[option.value] || option.value }}
                </option>
              </select>
            </label>
            <label class="block">
              <span class="mb-1 block text-sm text-fog/70">Model</span>
              <select
                :value="agentA.model"
                class="w-full rounded-2xl border border-white/10 bg-ink/50 px-4 py-3 text-fog outline-none"
                @change="updateAgent('A', 'model', $event.target.value)"
              >
                <option v-if="!getModelOptions(agentA.provider).length" value="">
                  No models configured
                </option>
                <option v-for="model in getModelOptions(agentA.provider)" :key="model" :value="model">
                  {{ model }}
                </option>
              </select>
            </label>
            <label class="block">
              <span class="mb-1 block text-sm text-fog/70">Temperature</span>
              <input
                :value="agentA.temperature"
                class="w-full"
                max="2"
                min="0"
                step="0.1"
                type="range"
                @input="updateAgent('A', 'temperature', $event.target.value)"
              />
              <span class="font-mono text-xs text-fog/60">{{ agentA.temperature.toFixed(1) }}</span>
            </label>
            <label class="block">
              <span class="mb-1 block text-sm text-fog/70">System prompt</span>
              <textarea
                :value="agentA.system_prompt"
                class="min-h-28 w-full rounded-2xl border border-white/10 bg-ink/50 px-4 py-3 text-fog outline-none"
                @input="updateAgent('A', 'system_prompt', $event.target.value)"
              />
            </label>
          </div>
        </article>

        <article class="rounded-[24px] border border-cyan/25 bg-cyan/10 p-4">
          <div class="mb-3 flex items-center justify-between">
            <h3 class="text-lg font-semibold text-cyan">Agent B</h3>
            <span class="font-mono text-xs uppercase tracking-[0.24em] text-cyan/70">Responder</span>
          </div>
          <div class="space-y-3">
            <label class="block">
              <span class="mb-1 block text-sm text-fog/70">Provider</span>
              <select
                :value="agentB.provider"
                class="w-full rounded-2xl border border-white/10 bg-ink/50 px-4 py-3 text-fog outline-none"
                @change="updateAgent('B', 'provider', $event.target.value)"
              >
                <option v-for="option in providerOptions" :key="option.value" :value="option.value">
                  {{ option.label || providerLabels[option.value] || option.value }}
                </option>
              </select>
            </label>
            <label class="block">
              <span class="mb-1 block text-sm text-fog/70">Model</span>
              <select
                :value="agentB.model"
                class="w-full rounded-2xl border border-white/10 bg-ink/50 px-4 py-3 text-fog outline-none"
                @change="updateAgent('B', 'model', $event.target.value)"
              >
                <option v-if="!getModelOptions(agentB.provider).length" value="">
                  No models configured
                </option>
                <option v-for="model in getModelOptions(agentB.provider)" :key="model" :value="model">
                  {{ model }}
                </option>
              </select>
            </label>
            <label class="block">
              <span class="mb-1 block text-sm text-fog/70">Temperature</span>
              <input
                :value="agentB.temperature"
                class="w-full"
                max="2"
                min="0"
                step="0.1"
                type="range"
                @input="updateAgent('B', 'temperature', $event.target.value)"
              />
              <span class="font-mono text-xs text-fog/60">{{ agentB.temperature.toFixed(1) }}</span>
            </label>
            <label class="block">
              <span class="mb-1 block text-sm text-fog/70">System prompt</span>
              <textarea
                :value="agentB.system_prompt"
                class="min-h-28 w-full rounded-2xl border border-white/10 bg-ink/50 px-4 py-3 text-fog outline-none"
                @input="updateAgent('B', 'system_prompt', $event.target.value)"
              />
            </label>
          </div>
        </article>
      </div>

      <div class="flex flex-wrap items-center gap-3 pt-2">
        <button
          :disabled="!canStart"
          class="rounded-full bg-coral px-5 py-3 font-medium text-ink transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40"
          type="button"
          @click="emit('start')"
        >
          Start
        </button>
        <button
          :disabled="!canPause"
          class="rounded-full border border-white/10 px-5 py-3 text-fog transition hover:border-fog disabled:cursor-not-allowed disabled:opacity-40"
          type="button"
          @click="emit('pause')"
        >
          Pause
        </button>
        <button
          :disabled="!canResume"
          class="rounded-full border border-cyan/40 px-5 py-3 text-cyan transition hover:bg-cyan/10 disabled:cursor-not-allowed disabled:opacity-40"
          type="button"
          @click="emit('resume')"
        >
          Resume
        </button>
        <button
          :disabled="!canStop"
          class="rounded-full border border-red-400/35 px-5 py-3 text-red-300 transition hover:bg-red-400/10 disabled:cursor-not-allowed disabled:opacity-40"
          type="button"
          @click="emit('stop')"
        >
          Stop
        </button>
        <span class="rounded-full border border-white/10 px-4 py-2 font-mono text-xs uppercase tracking-[0.26em] text-fog/60">
          {{ status }}
        </span>
      </div>
    </div>
  </section>
</template>
