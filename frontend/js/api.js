/**
 * Shared API client and HTML escaping helpers for the Contact Tracing frontend.
 */

function resolveApiBaseUrl() {
  if (window.API_BASE_URL) {
    return window.API_BASE_URL.replace(/\/+$/, '');
  }

  const override = localStorage.getItem('apiBaseUrl');
  if (override) {
    return override.replace(/\/+$/, '');
  }

  // If served directly by the Flask backend (same origin on port 5001), use relative paths.
  const { protocol, hostname, port } = window.location;
  if (protocol.startsWith('http') && port === '5001') {
    return window.location.origin;
  }

  // Local dev fallback (e.g., VS Code Live Server on port 5501 or file://).
  if (!hostname || hostname === 'localhost' || hostname === '127.0.0.1') {
    return 'http://127.0.0.1:5001';
  }

  return window.location.origin;
}

const API_BASE_URL = resolveApiBaseUrl();

async function apiPost(endpoint, payload) {
  const res = await fetch(`${API_BASE_URL}${endpoint}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload || {})
  });
  return res.json();
}

function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
