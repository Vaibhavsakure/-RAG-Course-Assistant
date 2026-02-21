const chatArea = document.getElementById('chatArea');
const messages = document.getElementById('messages');
const welcome = document.getElementById('welcome');
const questionInput = document.getElementById('questionInput');
const sendBtn = document.getElementById('sendBtn');
const statusBadge = document.getElementById('statusBadge');

let isLoading = false;
let chatHistory = []; // Store Q&A pairs for context

// ===== Initialization =====
document.addEventListener('DOMContentLoaded', () => {
    checkStatus();
    loadTheme();
    loadVideos();
    questionInput.focus();

    questionInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendQuestion();
        }
    });

    // Upload drag & drop
    const dropZone = document.getElementById('dropZone');
    const fileInput = document.getElementById('fileInput');

    dropZone.addEventListener('click', () => fileInput.click());
    dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('drag-over'); });
    dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('drag-over');
        if (e.dataTransfer.files.length) handleFileUpload(e.dataTransfer.files[0]);
    });
    fileInput.addEventListener('change', () => {
        if (fileInput.files.length) handleFileUpload(fileInput.files[0]);
    });
});

// ===== Status Check =====
async function checkStatus() {
    try {
        const res = await fetch('/api/status');
        const data = await res.json();
        if (data.ollama) {
            statusBadge.className = 'status-badge online';
            statusBadge.querySelector('.status-text').textContent = `${data.chunks_loaded} chunks`;
        } else {
            statusBadge.className = 'status-badge offline';
            statusBadge.querySelector('.status-text').textContent = 'Ollama offline';
        }
    } catch {
        statusBadge.className = 'status-badge offline';
        statusBadge.querySelector('.status-text').textContent = 'Server offline';
    }
}

// ===== Theme Toggle =====
function toggleTheme() {
    const html = document.documentElement;
    const current = html.getAttribute('data-theme');
    const next = current === 'dark' ? 'light' : 'dark';
    html.setAttribute('data-theme', next);
    localStorage.setItem('theme', next);
    updateThemeIcon(next);
}

function loadTheme() {
    const saved = localStorage.getItem('theme') || 'dark';
    document.documentElement.setAttribute('data-theme', saved);
    updateThemeIcon(saved);
}

function updateThemeIcon(theme) {
    const icon = document.getElementById('themeIcon');
    if (theme === 'light') {
        icon.innerHTML = '<circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>';
    } else {
        icon.innerHTML = '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>';
    }
}

// ===== Sidebar =====
function toggleSidebar() {
    document.getElementById('sidebar').classList.toggle('open');
}

async function loadVideos() {
    try {
        const res = await fetch('/api/videos');
        const data = await res.json();
        const container = document.getElementById('videoList');

        if (data.videos.length === 0) {
            container.innerHTML = '<p class="sidebar-loading">No videos indexed yet</p>';
            return;
        }

        container.innerHTML = data.videos.map(v => `
            <div class="video-item">
                <div class="video-item-title">${escapeHtml(v.title)}</div>
                <div class="video-item-meta">
                    <span class="video-item-badge">Video #${escapeHtml(v.number)}</span>
                    <span>${v.chunks} chunks</span>
                </div>
            </div>
        `).join('');
    } catch {
        document.getElementById('videoList').innerHTML = '<p class="sidebar-loading">Could not load videos</p>';
    }
}

// ===== Suggestion Chips =====
function askSuggestion(chip) {
    questionInput.value = chip.textContent;
    sendQuestion();
}

// ===== Clear Chat =====
function clearChat() {
    messages.innerHTML = '';
    chatHistory = [];
    if (welcome) welcome.style.display = '';
}

// ===== Send Question (Streaming) =====
async function sendQuestion() {
    const question = questionInput.value.trim();
    if (!question || isLoading) return;

    if (welcome) welcome.style.display = 'none';
    addMessage(question, 'user');
    questionInput.value = '';

    isLoading = true;
    sendBtn.disabled = true;
    const typingEl = showTypingIndicator();

    try {
        const res = await fetch('/api/ask-stream', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question, history: chatHistory })
        });

        removeTypingIndicator(typingEl);

        if (!res.ok) {
            const err = await res.json();
            addMessage(err.error || 'Something went wrong', 'assistant', null, true);
            return;
        }

        // Process SSE stream
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let sources = null;
        let fullAnswer = '';
        let bubbleEl = null;

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            const text = decoder.decode(value, { stream: true });
            const lines = text.split('\n');

            for (const line of lines) {
                if (!line.startsWith('data: ')) continue;
                const jsonStr = line.slice(6);
                let event;
                try { event = JSON.parse(jsonStr); } catch { continue; }

                if (event.type === 'sources') {
                    sources = event.sources;
                }

                if (event.type === 'token') {
                    if (!bubbleEl) {
                        bubbleEl = addStreamingMessage();
                    }
                    fullAnswer += event.token;
                    bubbleEl.innerHTML = formatText(fullAnswer) + '<span class="streaming-cursor"></span>';
                    scrollToBottom();
                }

                if (event.type === 'done') {
                    if (bubbleEl) {
                        bubbleEl.innerHTML = formatText(fullAnswer);
                    }
                    if (sources) {
                        addSourcesToLastMessage(sources);
                    }
                    chatHistory.push({ question, answer: fullAnswer.substring(0, 200) });
                    if (chatHistory.length > 5) chatHistory.shift();
                }

                if (event.type === 'error') {
                    if (bubbleEl) {
                        bubbleEl.innerHTML = formatText(fullAnswer || event.error);
                        bubbleEl.classList.add('error-bubble');
                    } else {
                        addMessage(event.error, 'assistant', null, true);
                    }
                }
            }
        }

        if (!bubbleEl && !fullAnswer) {
            addMessage('No response received. Please try again.', 'assistant', null, true);
        }

    } catch (err) {
        removeTypingIndicator(typingEl);
        addMessage('Could not reach the server. Make sure the backend is running.', 'assistant', null, true);
    } finally {
        isLoading = false;
        sendBtn.disabled = false;
        questionInput.focus();
    }
}

// ===== Add Message =====
function addMessage(text, role, sources = null, isError = false) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${role}`;

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    if (role === 'user') {
        avatar.textContent = 'You';
    } else {
        avatar.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>`;
    }

    const content = document.createElement('div');
    content.className = 'message-content';

    const bubble = document.createElement('div');
    bubble.className = `message-bubble${isError ? ' error-bubble' : ''}`;
    if (role === 'assistant') {
        bubble.innerHTML = formatText(text);
    } else {
        bubble.textContent = text;
    }

    content.appendChild(bubble);

    if (sources && sources.length > 0 && role === 'assistant') {
        content.appendChild(buildSourceCards(sources));
    }

    messageDiv.appendChild(avatar);
    messageDiv.appendChild(content);
    messages.appendChild(messageDiv);
    scrollToBottom();
}

// ===== Streaming Message =====
function addStreamingMessage() {
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message assistant';
    messageDiv.id = 'streamingMessage';

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>`;

    const content = document.createElement('div');
    content.className = 'message-content';

    const bubble = document.createElement('div');
    bubble.className = 'message-bubble';

    content.appendChild(bubble);
    messageDiv.appendChild(avatar);
    messageDiv.appendChild(content);
    messages.appendChild(messageDiv);
    scrollToBottom();

    return bubble;
}

function addSourcesToLastMessage(sources) {
    const streamMsg = document.getElementById('streamingMessage');
    if (streamMsg) {
        const content = streamMsg.querySelector('.message-content');
        content.appendChild(buildSourceCards(sources));
        streamMsg.removeAttribute('id');
        scrollToBottom();
    }
}

function buildSourceCards(sources) {
    const container = document.createElement('div');
    container.className = 'sources-container';

    const label = document.createElement('div');
    label.className = 'sources-label';
    label.textContent = '📚 Referenced Videos';
    container.appendChild(label);

    const grid = document.createElement('div');
    grid.className = 'sources-grid';

    const seen = new Set();
    sources.forEach(src => {
        const key = `${src.video_number}-${src.start}`;
        if (seen.has(key)) return;
        seen.add(key);

        const card = document.createElement('div');
        card.className = 'source-card';
        card.innerHTML = `
            <div class="source-card-header">
                <span class="source-card-title">${escapeHtml(src.title)}</span>
                <span class="source-card-badge">Video #${escapeHtml(src.video_number)}</span>
            </div>
            <div class="source-card-meta">
                <span>⏱ ${src.start} — ${src.end}</span>
                <span>📊 ${(src.similarity * 100).toFixed(0)}% match</span>
            </div>
        `;
        grid.appendChild(card);
    });

    container.appendChild(grid);
    return container;
}

// ===== Typing Indicator =====
function showTypingIndicator() {
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message assistant';
    messageDiv.id = 'typingMessage';

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>`;

    const content = document.createElement('div');
    content.className = 'message-content';
    const typing = document.createElement('div');
    typing.className = 'typing-indicator';
    typing.innerHTML = '<div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div>';

    content.appendChild(typing);
    messageDiv.appendChild(avatar);
    messageDiv.appendChild(content);
    messages.appendChild(messageDiv);
    scrollToBottom();
    return messageDiv;
}

function removeTypingIndicator(el) {
    if (el && el.parentNode) el.parentNode.removeChild(el);
}

// ===== Upload Modal =====
function openUploadModal() {
    document.getElementById('uploadModal').classList.add('active');
    toggleSidebar(); // close sidebar
}

function closeUploadModal() {
    document.getElementById('uploadModal').classList.remove('active');
    document.getElementById('uploadProgress').style.display = 'none';
}

async function handleFileUpload(file) {
    if (!file.type.startsWith('video/')) {
        alert('Please upload a video file');
        return;
    }

    const progressEl = document.getElementById('uploadProgress');
    const filenameEl = document.getElementById('uploadFilename');
    const barEl = document.getElementById('uploadProgressBar');
    const statusEl = document.getElementById('uploadStatus');

    progressEl.style.display = 'block';
    filenameEl.textContent = file.name;
    barEl.style.width = '10%';
    statusEl.textContent = 'Uploading...';

    const formData = new FormData();
    formData.append('video', file);

    try {
        const res = await fetch('/api/upload', { method: 'POST', body: formData });
        const data = await res.json();

        if (data.error) {
            statusEl.textContent = `Error: ${data.error}`;
            return;
        }

        barEl.style.width = '30%';
        statusEl.textContent = 'Processing...';

        // Poll pipeline status
        const pollInterval = setInterval(async () => {
            try {
                const sRes = await fetch('/api/pipeline-status');
                const sData = await sRes.json();

                barEl.style.width = sData.progress + '%';
                statusEl.textContent = sData.stage + (sData.message ? ` — ${sData.message}` : '');

                if (!sData.running) {
                    clearInterval(pollInterval);
                    if (sData.stage === 'Complete') {
                        statusEl.textContent = sData.message;
                        checkStatus();
                        loadVideos();
                        setTimeout(closeUploadModal, 2000);
                    }
                }
            } catch { /* ignore poll errors */ }
        }, 3000);

    } catch (err) {
        statusEl.textContent = 'Upload failed: ' + err.message;
    }
}

// ===== Utilities =====
function scrollToBottom() {
    chatArea.scrollTop = chatArea.scrollHeight;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function formatText(text) {
    let formatted = escapeHtml(text);
    formatted = formatted.replace(/\*\*(.*?)\*\*/g, '$1');
    formatted = formatted.replace(/__(.*?)__/g, '$1');
    formatted = formatted.replace(/\*(.*?)\*/g, '$1');
    formatted = formatted.replace(/^#{1,6}\s+/gm, '');
    formatted = formatted.replace(/^\s*[-*]\s+/gm, '• ');
    formatted = formatted.replace(/\n/g, '<br>');
    return formatted;
}
