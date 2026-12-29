import http from '@/shared/api/http'

export function fetchAiPromptConfig(scope = 'generate') {
  return http.get('/online/ai-prompt-config/', {
    params: { scope },
    timeout: 20000,
  })
}

export function saveAiPromptConfig(payload, scope = 'generate') {
  return http.post('/online/ai-prompt-config/', payload, {
    params: { scope },
    timeout: 30000,
  })
}

export function previewAiPromptConfig(payload, scope = 'generate') {
  return http.post('/online/ai-prompt-config/preview/', payload, {
    params: { scope },
    timeout: 30000,
  })
}

