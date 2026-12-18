// Utility: show toast notification
function showNotification(msg, color = 'bg-green-600') {
  const notif = document.getElementById('notification');
  notif.textContent = msg;
  notif.className = `fixed bottom-4 right-4 text-white px-4 py-2 rounded shadow-lg ${color}`;
  notif.classList.remove('hidden');
  setTimeout(() => notif.classList.add('hidden'), 3000);
}

// Get userId from localStorage
const userId = localStorage.getItem('userId');
if (!userId) window.location.href = 'index.html';

const profileInfo = document.getElementById('profile-info');
const infectionStatus = document.getElementById('infection-status');
const riskLevelBadge = document.getElementById('risk-level');
const infectionToggleBtn = document.getElementById('infection-toggle-btn');
const infectionToggleContainer = document.getElementById('infection-toggle-container');
const toggleSlider = document.getElementById('toggle-slider');
const refreshBtn = document.getElementById('refresh-btn');
const addContactForm = document.getElementById('add-contact-form');
const contactIdsInput = document.getElementById('contact-ids');
const removeContactForm = document.getElementById('remove-contact-form');
const removeContactIdsInput = document.getElementById('remove-contact-ids');
const logoutBtn = document.getElementById('logout-btn');
const messagesContent = document.getElementById('messages-content');

let isInfected = false;

function updateToggleUI() {
  if (isInfected) {
    infectionToggleContainer.className = 'flex-1 bg-red-500 rounded-lg px-4 py-3 transition-colors duration-300';
    toggleSlider.style.transform = 'translateX(24px)';
    infectionToggleBtn.className = 'ml-3 bg-red-600 w-12 h-6 rounded-full relative transition-colors duration-300';
  } else {
    infectionToggleContainer.className = 'flex-1 bg-green-500 rounded-lg px-4 py-3 transition-colors duration-300';
    toggleSlider.style.transform = 'translateX(0)';
    infectionToggleBtn.className = 'ml-3 bg-gray-300 w-12 h-6 rounded-full relative transition-colors duration-300';
  }
}

function updateRiskBadge(riskSummary) {
  const level = (riskSummary && riskSummary.risk_level) || 'low';
  const badgeStyles = {
    high: 'bg-red-500 text-white',
    medium: 'bg-yellow-400 text-black',
    low: 'bg-green-500 text-white'
  };
  riskLevelBadge.textContent = level.toUpperCase();
  riskLevelBadge.className = `ml-2 px-2 py-1 rounded text-sm font-medium ${badgeStyles[level] || badgeStyles.low}`;
}

// Load messages for the user
async function loadMessages() {
  try {
    const data = await apiPost('/getMessages', { id: userId });
    if (data.status === 'ok') {
      const items = data.message_items || [];
      if (items.length > 0) {
        messagesContent.innerHTML = items.map(item => `
          <div class="mb-3 p-3 bg-white rounded border-l-4 border-red-500 shadow-sm">
            <p class="text-sm text-gray-800">${escapeHtml(item.message)}</p>
            ${item.created_at ? `<p class="text-xs text-gray-400 mt-1">${escapeHtml(new Date(item.created_at).toLocaleString())}</p>` : ''}
          </div>
        `).join('');
      } else if (data.messages && data.messages.length > 0) {
        messagesContent.innerHTML = data.messages.map(msg => `
          <div class="mb-3 p-3 bg-white rounded border-l-4 border-red-500 shadow-sm">
            <p class="text-sm text-gray-800">${escapeHtml(msg)}</p>
          </div>
        `).join('');
      } else {
        messagesContent.innerHTML = '<p class="text-gray-500 italic">No message received</p>';
      }
    } else {
      messagesContent.innerHTML = '<p class="text-red-500">Failed to load messages</p>';
    }
  } catch (err) {
    messagesContent.innerHTML = '<p class="text-red-500">Unable to reach server for messages</p>';
  }
}

// Fetch and display profile, status, risk, and graph
async function loadProfile() {
  try {
    const data = await apiPost('/getExposureGraph', { id: userId });
    if (data.status !== 'ok') {
      showNotification(data.msg || 'Failed to load profile', 'bg-red-600');
      return;
    }

    const me = data.graph[userId];
    profileInfo.innerHTML = `
      <div><b>ID:</b> ${escapeHtml(userId)}</div>
      <div><b>Name:</b> ${escapeHtml(me.name || '')}</div>
      <div><b>Age:</b> ${escapeHtml(me.age ?? '')}</div>
      <div><b>Location:</b> ${escapeHtml(me.location || 'N/A')}</div>
      <div><b>Contacts:</b> ${(me.contacts || []).map(escapeHtml).join(', ') || 'None'}</div>
    `;

    infectionStatus.textContent = me.status;
    infectionStatus.className = `ml-2 px-2 py-1 rounded text-sm font-medium ${
      me.status === 'infected'
        ? 'bg-red-500 text-white'
        : me.status === 'exposed'
          ? 'bg-yellow-400 text-black'
          : 'bg-green-500 text-white'
    }`;

    updateRiskBadge(data.risk_summary);

    isInfected = me.status === 'infected';
    updateToggleUI();

    await loadMessages();
    drawGraph(data.graph);
  } catch (err) {
    showNotification('Unable to reach server', 'bg-red-600');
  }
}

// Toggle infection status
infectionToggleBtn.onclick = async () => {
  if (!isInfected) {
    const data = await apiPost('/markInfected', { id: userId });
    if (data.status === 'ok') {
      await apiPost('/sendInfectionAlert', { id: userId });
      isInfected = true;
      updateToggleUI();
      showNotification('Marked as infected! Automatic alerts sent to contacts.', 'bg-red-600');
      loadProfile();
    } else {
      showNotification(data.msg || 'Failed to mark infected', 'bg-red-600');
    }
  } else {
    const data = await apiPost('/unmarkInfected', { id: userId });
    if (data.status === 'ok') {
      isInfected = false;
      updateToggleUI();
      showNotification(`Unmarked as infected! Current status: ${data.user_status || 'healthy'}.`, 'bg-green-600');
      loadProfile();
    } else {
      showNotification(data.msg || 'Failed to unmark infected', 'bg-red-600');
    }
  }
};

// Refresh
refreshBtn.onclick = loadProfile;

// Add contacts
addContactForm.onsubmit = async (e) => {
  e.preventDefault();
  const ids = contactIdsInput.value.split(',').map(s => s.trim()).filter(Boolean);
  if (!ids.length) return;

  const data = await apiPost('/addContact', { id: userId, contacts: ids });
  if (data.status === 'ok') {
    const missingNote = data.missing && data.missing.length
      ? ` (Not found: ${data.missing.join(', ')})`
      : '';
    showNotification(`Contacts added!${missingNote}`);
    contactIdsInput.value = '';
    loadProfile();
  } else {
    showNotification(data.msg || 'Failed to add contacts', 'bg-red-600');
  }
};

// Remove contacts
removeContactForm.onsubmit = async (e) => {
  e.preventDefault();
  const ids = removeContactIdsInput.value.split(',').map(s => s.trim()).filter(Boolean);
  if (!ids.length) return;

  const data = await apiPost('/removeContact', { id: userId, contacts: ids });
  if (data.status === 'ok') {
    showNotification('Contacts removed!');
    removeContactIdsInput.value = '';
    loadProfile();
  } else {
    showNotification(data.msg || 'Failed to remove contacts', 'bg-red-600');
  }
};

// Logout
logoutBtn.onclick = () => {
  localStorage.removeItem('userId');
  window.location.href = 'index.html';
};

// Draw exposure graph with Cytoscape.js
function drawGraph(graph) {
  const cy = cytoscape({
    container: document.getElementById('cy'),
    elements: [],
    style: [
      {
        selector: 'node',
        style: {
          'label': 'data(label)',
          'background-color': 'data(color)',
          'text-valign': 'center',
          'color': '#1f2937',
          'font-size': '11px',
          'font-weight': 'bold',
          'border-width': 'data(borderWidth)',
          'border-color': 'data(borderColor)'
        }
      },
      {
        selector: 'edge',
        style: {
          'width': 2,
          'line-color': '#cbd5e1',
          'curve-style': 'bezier'
        }
      }
    ],
    layout: { name: 'cose', animate: true }
  });

  Object.entries(graph).forEach(([id, node]) => {
    const isSelf = id === userId;
    cy.add({
      group: 'nodes',
      data: {
        id,
        label: node.name ? `${id}: ${node.name}` : id,
        color: node.status === 'infected' ? '#f87171' : node.status === 'exposed' ? '#facc15' : '#4ade80',
        borderWidth: isSelf ? 4 : 2,
        borderColor: isSelf ? '#2563eb' : '#64748b'
      }
    });
  });

  const addedEdges = new Set();
  Object.entries(graph).forEach(([id, node]) => {
    (node.contacts || []).forEach(cid => {
      if (graph[cid]) {
        const edgeId = [id, cid].sort().join('--');
        if (!addedEdges.has(edgeId)) {
          cy.add({
            group: 'edges',
            data: { id: edgeId, source: id, target: cid }
          });
          addedEdges.add(edgeId);
        }
      }
    });
  });

  cy.layout({ name: 'cose', animate: true }).run();
}

// Initial load
loadProfile();
