/* ===== MedicBot — script.js =====
   Talks to the Flask backend:
     POST /get   (form field "msg")  ->  JSON {answer, sources}  or a plain-text error
     GET  /health                    ->  "ok"
   "sources" may be a list of strings, or a list of {title, url} objects. */

(() => {
  const thread   = document.getElementById('thread');
  const chat     = document.getElementById('chat');
  const hero     = document.getElementById('hero');
  const form     = document.getElementById('composer');
  const input    = document.getElementById('msg-input');
  const sendBtn  = document.getElementById('send-btn');
  const pulse    = document.getElementById('pulse');
  const newChat  = document.getElementById('new-chat');
  const status   = document.getElementById('status');
  const statusTx = document.getElementById('status-text');

  let busy = false;

  /* ---------- small helpers ---------- */

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  const BOT_ICON =
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/></svg>';

  function botRow() {
    const row = el('div', 'msg bot');
    const avatar = el('div', 'avatar');
    avatar.innerHTML = BOT_ICON;           // fixed icon written by us, not user or model text
    row.appendChild(avatar);
    return row;
  }

  // Markdown -> safe HTML. Falls back to plain text if the CDN scripts did not load.
  function renderMarkdown(text) {
    if (window.marked && window.DOMPurify) {
      return DOMPurify.sanitize(marked.parse(text));
    }
    const p = document.createElement('p');
    p.style.whiteSpace = 'pre-wrap';
    p.textContent = text;
    return p.outerHTML;
  }

  // Open links from answers in a new tab, safely.
  if (window.DOMPurify) {
    DOMPurify.addHook('afterSanitizeAttributes', (node) => {
      if (node.tagName === 'A') {
        node.setAttribute('target', '_blank');
        node.setAttribute('rel', 'noopener noreferrer');
      }
    });
  }

  function setBusy(state) {
    busy = state;
    sendBtn.disabled = state;
    pulse.classList.toggle('busy', state);
    chat.setAttribute('aria-busy', String(state));
  }

  function scrollToEnd() {
    chat.scrollTop = chat.scrollHeight;
  }

  /* ---------- message builders ---------- */

  function addUser(text) {
    const row = el('div', 'msg user', text);   // textContent, so HTML in questions is never rendered
    thread.appendChild(row);
    scrollToEnd();
  }

  function addThinking() {
    const row = botRow();
    const card = el('div', 'card');
    const inner = el('div', 'thinking');
    inner.appendChild(el('span', null, 'Searching MedlinePlus'));
    const dots = el('span', 'dots');
    dots.append(el('span'), el('span'), el('span'));
    inner.appendChild(dots);
    card.appendChild(inner);
    row.appendChild(card);
    thread.appendChild(row);
    scrollToEnd();
    return row;
  }

  function normalizeSources(sources) {
    if (!Array.isArray(sources)) return [];
    return sources
      .map((s) => (typeof s === 'string' ? { title: s } : s))
      .filter((s) => s && s.title);
  }

  function copyText(text, button) {
    const done = () => {
      const original = button.textContent;
      button.textContent = 'Copied';
      setTimeout(() => { button.textContent = original; }, 1600);
    };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done).catch(() => {});
    } else {
      const ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); done(); } catch (_e) { /* ignore */ }
      ta.remove();
    }
  }

  function addBot(answer, sources) {
    const row = botRow();
    const card = el('div', 'card');

    const body = el('div', 'answer-body');
    body.innerHTML = renderMarkdown(answer);   // sanitized above
    card.appendChild(body);

    const list = normalizeSources(sources);
    if (list.length) {
      const refs = el('div', 'refs');
      refs.appendChild(el('span', 'refs-label', 'From MedlinePlus:'));
      list.forEach((s) => {
        let chip;
        if (s.url && /^https?:\/\//i.test(s.url)) {
          chip = el('a', 'chip', s.title);
          chip.href = s.url;
          chip.target = '_blank';
          chip.rel = 'noopener noreferrer';
        } else {
          chip = el('span', 'chip', s.title);
        }
        refs.appendChild(chip);
      });
      card.appendChild(refs);
    }

    const tools = el('div', 'tools');
    const copyBtn = el('button', 'tool', 'Copy answer');
    copyBtn.type = 'button';
    copyBtn.addEventListener('click', () => copyText(answer, copyBtn));
    tools.appendChild(copyBtn);
    card.appendChild(tools);

    row.appendChild(card);
    thread.appendChild(row);
    // Long answers: start reading from the top of the answer, not the bottom.
    row.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function addError(message, question) {
    const row = botRow();
    const card = el('div', 'card error');
    card.appendChild(el('p', 'error-text', message));
    const retry = el('button', 'retry', 'Try again');
    retry.type = 'button';
    retry.addEventListener('click', () => {
      row.remove();
      ask(question, { echo: false });
    });
    card.appendChild(retry);
    row.appendChild(card);
    thread.appendChild(row);
    scrollToEnd();
  }

  /* ---------- asking ---------- */

  async function ask(text, { echo = true } = {}) {
    text = (text || '').trim();
    if (!text || busy) return;

    hero.hidden = true;
    if (echo) addUser(text);
    setBusy(true);
    const thinking = addThinking();

    try {
      const res = await fetch('/get', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({ msg: text }),
      });
      const raw = await res.text();
      thinking.remove();

      if (!res.ok) {
        addError(raw || 'Something went wrong on the server.', text);
        return;
      }

      let answer = raw;
      let sources = [];
      try {
        const data = JSON.parse(raw);
        if (data && typeof data === 'object') {
          answer = data.answer ?? raw;
          sources = data.sources ?? [];
        }
      } catch (_e) { /* plain text reply: use as is */ }

      addBot(answer, sources);
    } catch (err) {
      console.error(err);
      thinking.remove();
      addError("Can't reach the server. Check your connection, then try again.", text);
    } finally {
      setBusy(false);
      input.focus();
    }
  }

  /* ---------- input handling ---------- */

  function autoGrow() {
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 140) + 'px';
  }

  function submit() {
    const text = input.value;
    if (!text.trim() || busy) return;
    input.value = '';
    autoGrow();
    ask(text);
  }

  form.addEventListener('submit', (e) => { e.preventDefault(); submit(); });

  input.addEventListener('input', autoGrow);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      submit();
    }
  });

  document.querySelectorAll('.prompt').forEach((btn) => {
    btn.addEventListener('click', () => ask(btn.textContent));
  });

  newChat.addEventListener('click', () => {
    if (busy) return;
    thread.querySelectorAll('.msg').forEach((n) => n.remove());
    hero.hidden = false;
    chat.scrollTop = 0;
    input.value = '';
    autoGrow();
    input.focus();
  });

  /* ---------- server status ---------- */

  function setStatus(ok) {
    status.classList.toggle('online', ok);
    status.classList.toggle('offline', !ok);
    statusTx.textContent = ok ? 'Online' : 'Offline';
  }

  async function checkHealth() {
    try {
      const res = await fetch('/health', { cache: 'no-store' });
      setStatus(res.ok);
    } catch (_e) {
      setStatus(false);
    }
  }

  checkHealth();
  setInterval(checkHealth, 60000);
  input.focus();
})();