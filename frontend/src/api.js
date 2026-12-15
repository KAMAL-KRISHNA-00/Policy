const localBase = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const base = (import.meta.env.DEV ? localBase : '/api').replace(/\/$/, '');

async function request(path, options = {}) {
  const response = await fetch(`${base}${path}`, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
  return data;
}

export const api = {
  health: () => request('/health'),
  documents: () => request('/documents'),
  upload: (file, doc_type) => { const form = new FormData(); form.append('file', file); form.append('doc_type', doc_type); return request('/upload', { method: 'POST', body: form }); },
  remove: source => request(`/documents/${encodeURIComponent(source)}`, { method: 'DELETE' }),
  analyze: () => request('/analyze', { method: 'POST' }),
  job: id => request(`/jobs/${encodeURIComponent(id)}`),
  conflicts: (severity, type) => { const q = new URLSearchParams(); if (severity) q.set('severity', severity); if (type) q.set('type', type); return request(`/conflicts?${q}`); },
  conflict: id => request(`/conflicts/${encodeURIComponent(id)}`),
  ask: (question, doc_types) => request('/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question, doc_types: doc_types.length ? doc_types : null }) }),
  agent: question => request('/agent', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question }) }),
  pendingActions: () => request('/actions/pending'),
  approveAction: id => request(`/actions/${encodeURIComponent(id)}/approve`, { method: 'POST' }),
  rejectAction: id => request(`/actions/${encodeURIComponent(id)}/reject`, { method: 'POST' }),
};
