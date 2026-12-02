import http from '@/shared/api/http'

export function fetchAiPromptConfig() {
  return http.get('/online/ai-prompt-config/', { timeout: 20000 })
}

export function saveAiPromptConfig(payload) {
  return http.post('/online/ai-prompt-config/', payload, {
    timeout: 30000,
  })
}

export function previewAiPromptConfig(payload) {
  return http.post('/online/ai-prompt-config/preview/', payload, {
    timeout: 30000,
  })
}

