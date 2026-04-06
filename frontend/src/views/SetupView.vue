<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { setup } from '../api/client';

const router = useRouter();

// Wizard state
const currentStep = ref(0);
const totalSteps = 4;

// Step data
const state = ref({
  name: 'Dumclaw',
  persona: 'professional',
  identityMode: 'bunker' as 'bunker' | 'generate' | 'import',
  bunkerUri: '',
  nsec: '',
  npub: '',
  pubkeyHex: '',
  ollamaUrl: 'http://localhost:11434',
  selectedModel: '',
  relays: [
    'wss://relay.nip46.com',
    'wss://relay.primal.net',
    'wss://relay.snort.social',
  ],
  keySaved: false,
});

// UI state
const ollamaStatus = ref<'loading' | 'ok' | 'fail' | ''>('');
const ollamaModels = ref<string[]>([]);
const qrData = ref<{ uri: string; client_pubkey: string; relays: string[] } | null>(null);
const bunkerConnected = ref(false);
const deploying = ref(false);
const error = ref('');

const personaOptions = [
  { value: 'reluctant', label: 'Reluctant', desc: 'Sarcastic, never apologizes, does the task anyway' },
  { value: 'professional', label: 'Professional', desc: 'Proactive, confirms details, efficient' },
  { value: 'friendly', label: 'Friendly', desc: 'Warm, helpful, enthusiastic about tasks' },
];

const canProceed = computed(() => {
  switch (currentStep.value) {
    case 0: // Welcome
      return true;
    case 1: // Identity
      if (state.value.identityMode === 'bunker') {
        return bunkerConnected.value;
      } else if (state.value.identityMode === 'generate') {
        return state.value.nsec && state.value.keySaved;
      } else {
        return state.value.nsec && state.value.nsec.startsWith('nsec1');
      }
    case 2: // Name & AI
      return state.value.name.length > 0;
    case 3: // Review
      return true;
    default:
      return true;
  }
});

const qrImageUrl = computed(() => {
  return '/api/setup/qr.png';
});

onMounted(async () => {
  // Check if already initialized
  try {
    const status = await setup.getStatus();
    if (!status.data.needs_setup) {
      router.push('/');
      return;
    }
  } catch {
    // Continue with setup
  }

  // Load QR data for bunker flow
  try {
    const qr = await setup.getQR();
    qrData.value = qr.data;
  } catch {
    // QR might fail if bunker not available yet
  }
});

async function nextStep() {
  if (!canProceed.value) return;

  if (currentStep.value === 2) {
    // Before going to review, detect Ollama
    await detectOllama();
  }

  if (currentStep.value < totalSteps) {
    currentStep.value++;
  } else {
    await deploy();
  }
}

function prevStep() {
  if (currentStep.value > 0) {
    currentStep.value--;
  }
}

async function detectOllama() {
  ollamaStatus.value = 'loading';
  try {
    const resp = await fetch(`/api/setup/detect-ollama?url=${encodeURIComponent(state.value.ollamaUrl)}`);
    const data = await resp.json();
    if (data.available) {
      ollamaStatus.value = 'ok';
      ollamaModels.value = data.models;
      if (data.models.length > 0 && !state.value.selectedModel) {
        state.value.selectedModel = data.models[0];
      }
    } else {
      ollamaStatus.value = 'fail';
    }
  } catch {
    ollamaStatus.value = 'fail';
  }
}

async function generateKeys() {
  try {
    const resp = await fetch('/api/setup/generate-keys', { method: 'POST' });
    const data = await resp.json();
    if (data.error) {
      error.value = data.error;
      return;
    }
    state.value.nsec = data.nsec;
    state.value.npub = data.npub;
    state.value.pubkeyHex = data.pubkey_hex;
  } catch (e: any) {
    error.value = e.message;
  }
}

async function pollBunkerConnection() {
  // For bunker flow, we need to poll for connection
  // The QR code is already shown, user needs to scan with bunker app
  // Then we poll /api/setup/wait to check if connected
  try {
    const resp = await fetch('/api/setup/wait', { method: 'POST' });
    const data = await resp.json();
    if (data.success) {
      bunkerConnected.value = true;
    }
  } catch (e: any) {
    // Timeout or error - keep waiting
  }
}

async function deploy() {
  deploying.value = true;
  error.value = '';

  try {
    const resp = await fetch('/api/setup/complete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: state.value.name,
        persona: state.value.persona,
        bunker_uri: state.value.identityMode === 'bunker' ? state.value.bunkerUri : null,
        relays: state.value.relays,
        ollama_url: state.value.ollamaUrl,
        primary_model: state.value.selectedModel,
        nsec: state.value.identityMode !== 'bunker' ? state.value.nsec : null,
      }),
    });

    const data = await resp.json();
    if (data.success) {
      router.push('/');
    } else {
      error.value = data.error || 'Setup failed';
    }
  } catch (e: any) {
    error.value = e.message;
  } finally {
    deploying.value = false;
  }
}

function copyToClipboard(text: string) {
  navigator.clipboard.writeText(text);
}
</script>

<template>
  <div class="setup-container">
    <!-- Progress bar -->
    <div class="progress-bar">
      <div
        v-for="i in totalSteps"
        :key="i"
        class="progress-dot"
        :class="{ done: i - 1 < currentStep, current: i - 1 === currentStep }"
      />
    </div>

    <!-- Step 0: Welcome -->
    <div v-if="currentStep === 0" class="step">
      <div class="logo">
        <h1>DUMCLAW</h1>
        <p class="tagline">LOCAL AI AGENT PLATFORM</p>
      </div>

      <div class="welcome-card">
        <h2>Welcome</h2>
        <p class="desc">
          Your keys. Your data. Your AI.
        </p>
        <ul class="features">
          <li>All data stays on your device</li>
          <li>Keys are generated locally</li>
          <li>No cloud dependencies</li>
          <li>Memories encrypted with your keys</li>
        </ul>
      </div>
    </div>

    <!-- Step 1: Identity -->
    <div v-if="currentStep === 1" class="step">
      <h2>Nostr Identity</h2>
      <p class="desc">Choose how to connect to Nostr.</p>

      <!-- Identity mode selection -->
      <div class="identity-options">
        <div
          class="identity-card"
          :class="{ selected: state.identityMode === 'bunker' }"
          @click="state.identityMode = 'bunker'"
        >
          <div class="card-icon">🔐</div>
          <h3>Bunker (Recommended)</h3>
          <p>Use Amber or another signer app for key management</p>
        </div>

        <div
          class="identity-card"
          :class="{ selected: state.identityMode === 'generate' }"
          @click="state.identityMode = 'generate'"
        >
          <div class="card-icon">🔑</div>
          <h3>Generate Keys</h3>
          <p>Create a new keypair stored locally</p>
        </div>

        <div
          class="identity-card"
          :class="{ selected: state.identityMode === 'import' }"
          @click="state.identityMode = 'import'"
        >
          <div class="card-icon">📥</div>
          <h3>Import nsec</h3>
          <p>Use your existing private key</p>
        </div>
      </div>

      <!-- Bunker mode: QR code -->
      <div v-if="state.identityMode === 'bunker'" class="bunker-section">
        <div v-if="qrData && !bunkerConnected" class="qr-container">
          <h3>Scan with your Bunker app</h3>
          <img :src="qrImageUrl" alt="QR Code" class="qr-image" />
          <p class="uri-display">{{ qrData.uri.slice(0, 60) }}...</p>
          <button class="btn secondary" @click="pollBunkerConnection">Check Connection</button>
        </div>
        <div v-else-if="bunkerConnected" class="connected-status">
          <span class="status-badge ok">Connected</span>
          <p>Bunker connected successfully</p>
        </div>
      </div>

      <!-- Generate mode -->
      <div v-if="state.identityMode === 'generate'" class="generate-section">
        <button class="btn secondary" @click="generateKeys">
          {{ state.nsec ? 'Regenerate' : 'Generate Keypair' }}
        </button>

        <div v-if="state.npub" class="key-display">
          <div class="key-field">
            <label>npub</label>
            <div class="key-value pubkey" @click="copyToClipboard(state.npub)">
              {{ state.npub }}
            </div>
          </div>
          <div class="key-field">
            <label>nsec (SAVE THIS!)</label>
            <div class="key-value nsec" @click="copyToClipboard(state.nsec)">
              {{ state.nsec }}
            </div>
          </div>
          <label class="checkbox-label">
            <input type="checkbox" v-model="state.keySaved" />
            I have saved my private key securely
          </label>
        </div>
      </div>

      <!-- Import mode -->
      <div v-if="state.identityMode === 'import'" class="import-section">
        <label>Paste your nsec</label>
        <input
          type="text"
          v-model="state.nsec"
          placeholder="nsec1..."
          class="nsec-input"
        />
      </div>
    </div>

    <!-- Step 2: Name & AI -->
    <div v-if="currentStep === 2" class="step">
      <h2>Configure</h2>

      <!-- Assistant name -->
      <div class="field">
        <label>Assistant Name</label>
        <input type="text" v-model="state.name" placeholder="Dumclaw" />
      </div>

      <!-- Persona -->
      <div class="field">
        <label>Personality</label>
        <div class="persona-options">
          <div
            v-for="opt in personaOptions"
            :key="opt.value"
            class="persona-card"
            :class="{ selected: state.persona === opt.value }"
            @click="state.persona = opt.value"
          >
            <strong>{{ opt.label }}</strong>
            <span>{{ opt.desc }}</span>
          </div>
        </div>
      </div>

      <!-- Ollama -->
      <div class="field">
        <label>Ollama URL</label>
        <input type="text" v-model="state.ollamaUrl" placeholder="http://localhost:11434" />
        <button class="btn small" @click="detectOllama">Detect</button>
        <span v-if="ollamaStatus === 'loading'" class="status-text">Checking...</span>
        <span v-else-if="ollamaStatus === 'ok'" class="status-text ok">
          {{ ollamaModels.length }} models found
        </span>
        <span v-else-if="ollamaStatus === 'fail'" class="status-text fail">Not available</span>
      </div>

      <!-- Model selection -->
      <div v-if="ollamaModels.length > 0" class="field">
        <label>Model</label>
        <div class="model-chips">
          <div
            v-for="model in ollamaModels"
            :key="model"
            class="model-chip"
            :class="{ selected: state.selectedModel === model }"
            @click="state.selectedModel = model"
          >
            {{ model }}
          </div>
        </div>
      </div>
    </div>

    <!-- Step 3: Review -->
    <div v-if="currentStep === 3" class="step">
      <h2>Review & Deploy</h2>

      <div class="review-card">
        <div class="review-item">
          <label>Name</label>
          <span>{{ state.name }}</span>
        </div>
        <div class="review-item">
          <label>Personality</label>
          <span>{{ state.persona }}</span>
        </div>
        <div class="review-item">
          <label>Identity</label>
          <span>{{ state.identityMode === 'bunker' ? 'Bunker' : 'Local Keys' }}</span>
        </div>
        <div class="review-item">
          <label>AI Model</label>
          <span>{{ state.selectedModel || 'Not detected' }}</span>
        </div>
        <div class="review-item">
          <label>Relays</label>
          <span>{{ state.relays.length }}</span>
        </div>
      </div>

      <div v-if="error" class="error-message">{{ error }}</div>
    </div>

    <!-- Navigation -->
    <div class="nav-buttons">
      <button
        v-if="currentStep > 0"
        class="btn secondary"
        @click="prevStep"
      >
        Back
      </button>
      <button
        class="btn primary"
        :disabled="!canProceed || deploying"
        @click="nextStep"
      >
        {{ deploying ? 'Deploying...' : currentStep === totalSteps ? 'Deploy' : 'Continue' }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.setup-container {
  max-width: 640px;
  margin: 0 auto;
  padding: 40px 20px;
}

.progress-bar {
  display: flex;
  gap: 8px;
  margin-bottom: 40px;
}

.progress-dot {
  flex: 1;
  height: 4px;
  background: var(--border);
  border-radius: 2px;
  transition: background 0.3s;
}

.progress-dot.done {
  background: var(--green);
}

.progress-dot.current {
  background: var(--text-dim);
}

.logo {
  text-align: center;
  margin-bottom: 32px;
}

.logo h1 {
  font-size: 32px;
  letter-spacing: 4px;
  color: var(--green);
}

.tagline {
  color: var(--text-dim);
  margin-top: 8px;
  font-size: 14px;
}

.step h2 {
  font-size: 24px;
  margin-bottom: 8px;
}

.desc {
  color: var(--text-dim);
  margin-bottom: 24px;
}

.welcome-card {
  background: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 24px;
}

.features {
  list-style: none;
  margin-top: 16px;
}

.features li {
  padding: 8px 0;
  color: var(--text-dim);
}

.features li::before {
  content: '✓ ';
  color: var(--green);
}

.identity-options {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.identity-card {
  background: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 16px;
  cursor: pointer;
  transition: border-color 0.2s;
}

.identity-card:hover {
  border-color: var(--text-dim);
}

.identity-card.selected {
  border-color: var(--green);
  background: rgba(90, 122, 58, 0.1);
}

.card-icon {
  font-size: 24px;
  margin-bottom: 8px;
}

.identity-card h3 {
  margin: 0 0 4px 0;
  font-size: 16px;
}

.identity-card p {
  margin: 0;
  color: var(--text-dim);
  font-size: 13px;
}

.qr-container {
  text-align: center;
  margin-top: 24px;
}

.qr-image {
  background: white;
  padding: 16px;
  border-radius: 8px;
  margin: 16px auto;
  max-width: 200px;
}

.uri-display {
  font-family: var(--mono);
  font-size: 11px;
  color: var(--text-dim);
  word-break: break-all;
}

.connected-status {
  text-align: center;
  margin-top: 24px;
}

.status-badge {
  display: inline-block;
  padding: 8px 16px;
  border-radius: 16px;
  font-size: 14px;
  font-weight: 600;
}

.status-badge.ok {
  background: rgba(29, 163, 77, 0.2);
  color: var(--green);
}

.key-display {
  margin-top: 16px;
}

.key-field {
  margin-bottom: 16px;
}

.key-field label {
  display: block;
  font-size: 12px;
  color: var(--text-dim);
  margin-bottom: 4px;
  text-transform: uppercase;
}

.key-value {
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 8px 12px;
  font-family: var(--mono);
  font-size: 12px;
  word-break: break-all;
  cursor: pointer;
}

.key-value.nsec {
  color: var(--btc);
}

.key-value.pubkey {
  color: var(--nostr);
}

.checkbox-label {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 16px;
  cursor: pointer;
}

.nsec-input {
  width: 100%;
  padding: 12px;
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: 6px;
  color: var(--text);
  font-family: var(--mono);
  font-size: 14px;
}

.field {
  margin-bottom: 24px;
}

.field label {
  display: block;
  font-size: 13px;
  color: var(--text-dim);
  margin-bottom: 8px;
  text-transform: uppercase;
}

.field input[type="text"] {
  width: 100%;
  padding: 12px;
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: 6px;
  color: var(--text);
  font-size: 14px;
}

.persona-options {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.persona-card {
  background: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 12px 16px;
  cursor: pointer;
  transition: border-color 0.2s;
}

.persona-card:hover {
  border-color: var(--text-dim);
}

.persona-card.selected {
  border-color: var(--green);
  background: rgba(90, 122, 58, 0.1);
}

.persona-card strong {
  display: block;
  margin-bottom: 2px;
}

.persona-card span {
  font-size: 12px;
  color: var(--text-dim);
}

.btn {
  padding: 10px 24px;
  border: none;
  border-radius: 6px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s;
}

.btn.primary {
  background: var(--green);
  color: white;
}

.btn.primary:hover {
  background: var(--green-dark);
}

.btn.primary:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.btn.secondary {
  background: var(--bg-input);
  color: var(--text);
  border: 1px solid var(--border);
}

.btn.small {
  padding: 6px 12px;
  font-size: 12px;
}

.status-text {
  display: inline-block;
  margin-left: 12px;
  font-size: 13px;
  color: var(--text-dim);
}

.status-text.ok {
  color: var(--green);
}

.status-text.fail {
  color: var(--danger);
}

.model-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.model-chip {
  padding: 6px 14px;
  background: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: 16px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
}

.model-chip:hover {
  border-color: var(--green);
}

.model-chip.selected {
  background: var(--green);
  border-color: var(--green);
  color: white;
}

.review-card {
  background: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 16px;
}

.review-item {
  display: flex;
  justify-content: space-between;
  padding: 12px 0;
  border-bottom: 1px solid var(--border);
}

.review-item:last-child {
  border-bottom: none;
}

.review-item label {
  color: var(--text-dim);
  font-size: 13px;
}

.review-item span {
  font-weight: 500;
}

.error-message {
  background: rgba(212, 57, 57, 0.1);
  border: 1px solid var(--danger);
  border-radius: 6px;
  padding: 12px;
  color: var(--danger);
  margin-top: 16px;
}

.nav-buttons {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-top: 32px;
}

.nav-buttons .btn {
  flex: 1;
}
</style>
