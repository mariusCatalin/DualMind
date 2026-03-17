import { defineStore } from 'pinia'

const FALLBACK_PROVIDER_OPTIONS = [
  { value: 'gemini', label: 'Gemini' },
  { value: 'openai', label: 'OpenAI' },
  { value: 'alibaba', label: 'Alibaba' },
]

const FALLBACK_MODELS_BY_PROVIDER = {
  gemini: ['gemini-3.1-pro-preview', 'gemini-3-flash-preview'],
  openai: ['gpt-5.4', 'gpt-5.3-codex'],
  alibaba: ['qwen3.5-plus', 'glm-5', 'kimi-k2.5'],
}

const normalizeProvider = (provider) => (provider === 'bailian' ? 'alibaba' : provider)

const getFirstModel = (provider, modelsByProvider = FALLBACK_MODELS_BY_PROVIDER) => {
  return modelsByProvider[normalizeProvider(provider)]?.[0] ?? ''
}

const defaultAgent = (provider, systemPrompt, modelsByProvider = FALLBACK_MODELS_BY_PROVIDER) => ({
  provider,
  model: getFirstModel(provider, modelsByProvider),
  temperature: 0.7,
  system_prompt: systemPrompt,
})

const normalizeAgent = (agent, fallbackProvider, modelsByProvider) => {
  const provider = normalizeProvider(agent?.provider || fallbackProvider)
  const availableModels = modelsByProvider[provider] ?? []
  const model = availableModels.includes(agent?.model)
    ? agent.model
    : availableModels[0] ?? ''

  return {
    temperature: 0.7,
    system_prompt: '',
    ...agent,
    provider,
    model,
  }
}

const deriveStatus = (conversation) => {
  const maxTurns = conversation?.config?.max_turns ?? 0
  const count = conversation?.messages?.length ?? 0

  if (maxTurns && count >= maxTurns) {
    return 'completed'
  }

  return 'idle'
}

export const useConversationStore = defineStore('conversation', {
  state: () => ({
    socket: null,
    socketReady: false,
    connectionState: 'disconnected',
    status: 'idle',
    topic: '',
    maxTurns: 8,
    providerOptions: FALLBACK_PROVIDER_OPTIONS,
    modelsByProvider: FALLBACK_MODELS_BY_PROVIDER,
    agentA: defaultAgent(
      'gemini',
      'You are Agent A. Be incisive, concrete, and intellectually honest.',
    ),
    agentB: defaultAgent(
      'alibaba',
      'You are Agent B. Challenge assumptions and add alternative angles.',
    ),
    messages: [],
    finalSynthesis: null,
    conversations: [],
    activeConversationId: null,
    error: '',
    historyLoading: false,
  }),

  getters: {
    canStart(state) {
      return Boolean(state.topic.trim()) && state.status !== 'running'
    },
    canPause(state) {
      return state.status === 'running'
    },
    canResume(state) {
      return (
        Boolean(state.activeConversationId) &&
        state.status !== 'running' &&
        state.messages.length < state.maxTurns
      )
    },
    canStop(state) {
      return state.status === 'running' || state.status === 'paused'
    },
  },

  actions: {
    async initialize() {
      await Promise.all([this.fetchProviderConfig(), this.fetchConversations(), this.ensureSocket()])
    },

    apiUrl(path) {
      return path
    },

    wsUrl() {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      return `${protocol}//${window.location.host}/ws/conversation`
    },

    async fetchProviderConfig() {
      try {
        const response = await fetch(this.apiUrl('/api/providers'))
        if (!response.ok) {
          throw new Error('Provider config request failed')
        }

        const data = await response.json()
        this.providerOptions = data.providers?.length ? data.providers : FALLBACK_PROVIDER_OPTIONS
        this.modelsByProvider = {
          ...FALLBACK_MODELS_BY_PROVIDER,
          ...(data.models_by_provider ?? {}),
        }
      } catch {
        this.providerOptions = FALLBACK_PROVIDER_OPTIONS
        this.modelsByProvider = FALLBACK_MODELS_BY_PROVIDER
      }

      this.agentA = normalizeAgent(this.agentA, 'gemini', this.modelsByProvider)
      this.agentB = normalizeAgent(this.agentB, 'alibaba', this.modelsByProvider)
    },

    async ensureSocket() {
      if (this.socket && this.socket.readyState === WebSocket.OPEN) {
        return
      }

      if (this.socket && this.socket.readyState === WebSocket.CONNECTING) {
        await new Promise((resolve) => {
          const onOpen = () => {
            this.socket.removeEventListener('open', onOpen)
            resolve()
          }
          this.socket.addEventListener('open', onOpen)
        })
        return
      }

      this.connectionState = 'connecting'

      await new Promise((resolve, reject) => {
        const socket = new WebSocket(this.wsUrl())
        this.socket = socket

        socket.addEventListener('open', () => {
          this.socketReady = true
          this.connectionState = 'connected'
          resolve()
        })

        socket.addEventListener('message', (event) => {
          const payload = JSON.parse(event.data)
          this.handleSocketEvent(payload)
        })

        socket.addEventListener('close', () => {
          this.socketReady = false
          this.connectionState = 'disconnected'
        })

        socket.addEventListener('error', () => {
          this.socketReady = false
          this.connectionState = 'error'
          reject(new Error('WebSocket connection failed'))
        })
      })
    },

    handleSocketEvent(event) {
      if (event.type === 'connected') {
        this.status = event.status ?? this.status
        return
      }

      if (event.type === 'conversation.started' || event.type === 'conversation.loaded') {
        this.applyConversation(event.conversation, event.conversation.status || 'idle')
        void this.fetchConversations()
        return
      }

      if (event.type === 'conversation.message') {
        if (event.conversation_id) {
          this.activeConversationId = event.conversation_id
        }
        this.status = 'running'
        if (!this.messages.find((message) => message.id === event.message.id)) {
          this.messages.push(event.message)
        }
        void this.fetchConversations()
        return
      }

      if (event.type === 'conversation.status') {
        this.status = event.status
        void this.fetchConversations()
        return
      }

      if (event.type === 'conversation.synthesis') {
        this.finalSynthesis = event.synthesis ?? null
        return
      }

      if (event.type === 'conversation.completed') {
        this.applyConversation(event.conversation, 'completed')
        void this.fetchConversations()
        return
      }

      if (event.type === 'conversation.error') {
        this.error = event.error
        this.status = 'error'
      }
    },

    applyConversation(conversation, status = deriveStatus(conversation)) {
      this.activeConversationId = conversation.id
      this.topic = conversation.topic
      this.maxTurns = conversation.config?.max_turns ?? 8
      this.agentA = normalizeAgent(
        {
          ...defaultAgent('gemini', '', this.modelsByProvider),
          ...conversation.config?.agent_a,
        },
        'gemini',
        this.modelsByProvider,
      )
      this.agentB = normalizeAgent(
        {
          ...defaultAgent('alibaba', '', this.modelsByProvider),
          ...conversation.config?.agent_b,
        },
        'alibaba',
        this.modelsByProvider,
      )
      this.messages = [...(conversation.messages ?? [])]
      this.finalSynthesis = conversation.config?.final_synthesis ?? null
      this.status = status
    },

    setTopic(value) {
      this.topic = value
    },

    setMaxTurns(value) {
      this.maxTurns = Number(value)
    },

    setAgent(agentLabel, payload) {
      const fallbackProvider = agentLabel === 'A' ? 'gemini' : 'alibaba'
      const next = normalizeAgent(payload, fallbackProvider, this.modelsByProvider)
      if (agentLabel === 'A') {
        this.agentA = next
        return
      }
      this.agentB = next
    },

    resetConversation() {
      this.activeConversationId = null
      this.topic = ''
      this.messages = []
      this.finalSynthesis = null
      this.status = 'idle'
      this.error = ''
    },

    async fetchConversations() {
      this.historyLoading = true
      try {
        const response = await fetch(this.apiUrl('/api/conversations'))
        const data = await response.json()
        this.conversations = data.conversations ?? []
      } finally {
        this.historyLoading = false
      }
    },

    async loadConversation(conversationId) {
      const response = await fetch(this.apiUrl(`/api/conversations/${conversationId}`))
      const data = await response.json()
      this.applyConversation(data.conversation)
      this.status = deriveStatus(data.conversation)
    },

    async startConversation() {
      this.error = ''
      this.finalSynthesis = null
      await this.ensureSocket()
      this.socket.send(
        JSON.stringify({
          action: 'start',
          payload: {
            topic: this.topic,
            max_turns: this.maxTurns,
            agent_a: this.agentA,
            agent_b: this.agentB,
            conversation_id: this.activeConversationId && this.messages.length ? this.activeConversationId : null,
          },
        }),
      )
    },

    async pauseConversation() {
      await this.ensureSocket()
      this.socket.send(JSON.stringify({ action: 'pause', payload: {} }))
    },

    async resumeConversation(conversationId = this.activeConversationId) {
      await this.ensureSocket()
      if (conversationId && conversationId !== this.activeConversationId) {
        await this.loadConversation(conversationId)
      }
      this.socket.send(
        JSON.stringify({
          action: 'resume',
          payload: {
            conversation_id: conversationId,
          },
        }),
      )
    },

    async stopConversation() {
      await this.ensureSocket()
      this.socket.send(JSON.stringify({ action: 'stop', payload: {} }))
    },
  },
})
