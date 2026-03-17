<script setup>
import { nextTick, watch } from 'vue'

const props = defineProps({
  messages: { type: Array, required: true },
  finalSynthesis: { type: Object, default: null },
  status: { type: String, required: true },
  topic: { type: String, required: true },
})

watch(
  () => [props.messages.length, props.finalSynthesis?.created_at],
  async () => {
    await nextTick()
    const container = document.getElementById('chat-scroll')
    if (container) {
      container.scrollTop = container.scrollHeight
    }
  },
)
</script>

<template>
  <section class="glass-panel flex min-h-[560px] flex-col rounded-[32px] p-5 shadow-panel">
    <div class="mb-5 flex items-center justify-between gap-4">
      <div>
        <p class="font-mono text-xs uppercase tracking-[0.35em] text-sand/70">Live Debate</p>
        <h2 class="mt-2 text-2xl font-bold text-fog">{{ topic || 'Waiting for a topic' }}</h2>
      </div>
      <div class="flex items-center gap-3 rounded-full border border-white/10 bg-white/5 px-4 py-2">
        <span
          class="pulse-dot h-2.5 w-2.5 rounded-full"
          :class="status === 'running' ? 'bg-cyan' : 'bg-sand/50'"
        />
        <span class="font-mono text-xs uppercase tracking-[0.26em] text-fog/70">{{ status }}</span>
      </div>
    </div>

    <div
      id="chat-scroll"
      class="flex-1 space-y-4 overflow-y-auto rounded-[24px] border border-white/8 bg-black/10 p-4"
    >
      <div
        v-if="!messages.length"
        class="flex h-full min-h-72 flex-col items-center justify-center rounded-[20px] border border-dashed border-white/10 bg-white/[0.02] px-8 text-center"
      >
        <p class="font-mono text-xs uppercase tracking-[0.28em] text-sand/60">Dual Channel</p>
        <h3 class="mt-4 text-3xl font-bold text-fog">Two agents, one topic.</h3>
        <p class="mt-3 max-w-xl text-sm leading-7 text-fog/65">
          Start a run and the backend will alternate messages between Agent A and Agent B,
          persisting each complete turn in SQLite.
        </p>
      </div>

      <article
        v-for="message in messages"
        :key="message.id"
        class="rounded-[24px] border p-4 transition"
        :class="
          message.agent === 'A'
            ? 'ml-0 mr-10 border-coral/25 bg-coral/10'
            : 'ml-10 mr-0 border-cyan/25 bg-cyan/10'
        "
      >
        <div class="mb-3 flex items-center justify-between gap-4">
          <div class="flex items-center gap-3">
            <span
              class="flex h-10 w-10 items-center justify-center rounded-full font-bold"
              :class="message.agent === 'A' ? 'bg-coral text-ink' : 'bg-cyan text-ink'"
            >
              {{ message.agent }}
            </span>
            <div>
              <h3 class="font-semibold text-fog">Agent {{ message.agent }}</h3>
              <p class="font-mono text-xs uppercase tracking-[0.18em] text-fog/55">
                {{ message.provider }} / {{ message.model }}
              </p>
            </div>
          </div>
          <span class="font-mono text-xs text-fog/45">
            {{ new Date(message.created_at).toLocaleString() }}
          </span>
        </div>

        <p class="whitespace-pre-wrap text-[15px] leading-7 text-fog/90">{{ message.content }}</p>
      </article>

      <article
        v-if="finalSynthesis"
        class="rounded-[24px] border border-emerald-300/25 bg-emerald-300/10 p-5 shadow-inner"
      >
        <div class="mb-3 flex items-center justify-between gap-4">
          <div class="flex items-center gap-3">
            <span class="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-300 font-bold text-ink">
              Σ
            </span>
            <div>
              <h3 class="font-semibold text-fog">Final synthesis</h3>
              <p class="font-mono text-xs uppercase tracking-[0.18em] text-fog/55">
                agent {{ finalSynthesis.agent }} / {{ finalSynthesis.provider }} / {{ finalSynthesis.model }}
              </p>
            </div>
          </div>
          <span class="font-mono text-xs text-fog/45">
            {{ new Date(finalSynthesis.created_at).toLocaleString() }}
          </span>
        </div>

        <p class="whitespace-pre-wrap text-[15px] leading-7 text-fog/95">
          {{ finalSynthesis.content }}
        </p>
      </article>
    </div>
  </section>
</template>
