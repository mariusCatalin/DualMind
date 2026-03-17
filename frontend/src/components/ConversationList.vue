<script setup>
defineProps({
  conversations: { type: Array, required: true },
  activeConversationId: { type: String, default: null },
  loading: { type: Boolean, required: true },
})

const emit = defineEmits(['select', 'resume'])
</script>

<template>
  <aside class="glass-panel rounded-[28px] p-5 shadow-panel">
    <div class="mb-5">
      <p class="font-mono text-xs uppercase tracking-[0.35em] text-sand/70">Archive</p>
      <h2 class="mt-2 text-2xl font-bold text-fog">Saved Conversations</h2>
    </div>

    <div
      v-if="loading"
      class="rounded-[20px] border border-white/10 bg-white/5 px-4 py-6 text-sm text-fog/60"
    >
      Loading history...
    </div>

    <div v-else-if="!conversations.length" class="rounded-[20px] border border-dashed border-white/10 px-4 py-6 text-sm text-fog/60">
      No saved conversations yet.
    </div>

    <div v-else class="space-y-3">
      <article
        v-for="conversation in conversations"
        :key="conversation.id"
        class="rounded-[22px] border p-4 transition"
        :class="
          conversation.id === activeConversationId
            ? 'border-cyan/35 bg-cyan/10'
            : 'border-white/10 bg-white/[0.03] hover:border-white/20'
        "
      >
        <button class="block w-full text-left" type="button" @click="emit('select', conversation.id)">
          <div class="flex items-start justify-between gap-4">
            <div>
              <h3 class="line-clamp-2 text-base font-semibold text-fog">{{ conversation.topic }}</h3>
              <p class="mt-2 font-mono text-xs uppercase tracking-[0.2em] text-fog/45">
                {{ conversation.message_count }} turns
              </p>
            </div>
            <span class="font-mono text-xs text-fog/45">
              {{ new Date(conversation.updated_at).toLocaleDateString() }}
            </span>
          </div>
          <p class="mt-3 line-clamp-3 text-sm leading-6 text-fog/60">
            {{ conversation.last_message || 'Conversation created. No turns yet.' }}
          </p>
        </button>
        <button
          class="mt-4 rounded-full border border-white/10 px-4 py-2 text-sm text-fog/75 transition hover:border-cyan hover:text-cyan"
          type="button"
          @click="emit('resume', conversation.id)"
        >
          Resume
        </button>
      </article>
    </div>
  </aside>
</template>
