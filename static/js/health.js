/**
 * Дашборд /health — статус сервисов, графики, журнал.
 */

const STATUS_LABELS = {
  ok: 'OK',
  loading: 'Загрузка',
  degraded: 'Сбой',
  unavailable: 'Недоступен',
};

const HISTORY_WINDOW_SEC = 3600;
const HISTORY_INTERVAL_SEC = 30;

/** Опрос журнала (независимо от WS). */
const LOGS_POLL_MS = 5000;
/** Метрики сервисов (график обновляется на сервере каждые 30 с). */
const HEALTH_POLL_MS = 30000;

function formatUptime(sec) {
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = Math.floor(sec % 60);
  if (h > 0) return `${h} ч ${m} мин`;
  if (m > 0) return `${m} мин ${s} с`;
  return `${s} с`;
}

function formatTime(ts) {
  return new Date(ts * 1000).toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

function formatClock(ts) {
  return new Date(ts * 1000).toLocaleTimeString('ru-RU', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

/** Цветовая индикация: зелёный / жёлтый / красный. */
function statusDotClass(status) {
  if (status === 'ok') return 'green';
  if (status === 'loading' || status === 'degraded') return 'yellow';
  return 'red';
}

function normalizeHistory(history) {
  if (!Array.isArray(history) || !history.length) return [];
  const now = Date.now() / 1000;
  const windowStart = now - HISTORY_WINDOW_SEC;
  return history
    .filter((pt) => (pt.ts ?? 0) >= windowStart - HISTORY_INTERVAL_SEC)
    .sort((a, b) => (a.ts || 0) - (b.ts || 0));
}

function drawChart(canvas, history) {
  if (!canvas) return;
  const palette = getComputedStyle(document.body);
  const color = name => palette.getPropertyValue(name).trim();
  const ctx = canvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth;
  const h = canvas.clientHeight;
  canvas.width = w * dpr;
  canvas.height = h * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const pad = { l: 36, r: 8, t: 8, b: 22 };
  const plotW = w - pad.l - pad.r;
  const plotH = h - pad.t - pad.b;
  const now = Date.now() / 1000;
  const windowStart = now - HISTORY_WINDOW_SEC;

  const series = [
    { key: 'overall', color: color('--text') },
    { key: 'llm', color: color('--load') },
    { key: 'sd', color: color('--ok') },
    { key: 'database', color: '#a78bfa' },
  ];

  ctx.strokeStyle = color('--border');
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = pad.t + (plotH * i) / 4;
    ctx.beginPath();
    ctx.moveTo(pad.l, y);
    ctx.lineTo(pad.l + plotW, y);
    ctx.stroke();
  }

  const ticks = [];
  for (let t = 0; t <= HISTORY_WINDOW_SEC; t += HISTORY_INTERVAL_SEC) {
    ticks.push(windowStart + t);
  }

  ctx.fillStyle = color('--muted');
  ctx.font = '10px system-ui, sans-serif';
  ctx.textAlign = 'center';
  const tickStride = Math.max(1, Math.ceil((ticks.length - 1) / Math.max(1, Math.floor(plotW / 75))));
  ticks.forEach((ts, i) => {
    const x = pad.l + (plotW * (ts - windowStart)) / HISTORY_WINDOW_SEC;
    if (i % tickStride === 0) {
      ctx.strokeStyle = color('--border');
      ctx.beginPath();
      ctx.moveTo(x, pad.t);
      ctx.lineTo(x, pad.t + plotH);
      ctx.stroke();
      ctx.fillText(formatClock(ts), x, h - 4);
    }
  });

  const points = normalizeHistory(history);
  if (!points.length) {
    ctx.fillStyle = color('--muted');
    ctx.textAlign = 'center';
    ctx.fillText('Сбор данных… (шаг 30 с)', pad.l + plotW / 2, pad.t + plotH / 2);
    return;
  }

  series.forEach(({ key, color }) => {
    ctx.strokeStyle = color;
    ctx.lineWidth = key === 'overall' ? 2.2 : 1.5;
    ctx.beginPath();
    let started = false;
    points.forEach((pt) => {
      const ts = pt.ts || now;
      const x = pad.l + (plotW * Math.min(1, Math.max(0, (ts - windowStart) / HISTORY_WINDOW_SEC)));
      const y = pad.t + plotH * (1 - (pt[key] ?? 0) / 100);
      if (!started) {
        ctx.moveTo(x, y);
        started = true;
      } else {
        ctx.lineTo(x, y);
      }
    });
    ctx.stroke();
  });
}

function renderServices(grid, services) {
  grid.innerHTML = '';
  for (const s of services) {
    const card = document.createElement('article');
    card.className = `service-card status-${s.status}`;
    const dotClass = statusDotClass(s.status);
    const latLabel =
      s.latency_ms != null && s.latency_ms > 0
        ? `${s.latency_ms} ms`
        : s.status === 'ok'
          ? 'онлайн'
          : '—';
    card.innerHTML = `
      <div class="service-head">
        <div class="service-title-row">
          <span class="status-dot ${dotClass}" title="${STATUS_LABELS[s.status] || s.status}" aria-hidden="true"></span>
          <h3>${escapeHtml(s.name)}</h3>
        </div>
        <span class="service-status ${s.status}">${STATUS_LABELS[s.status] || s.status}</span>
      </div>
      <p class="service-detail">${escapeHtml(s.detail || '')}</p>
      <div class="service-meta">
        <span class="service-latency">${escapeHtml(latLabel)}</span>
      </div>
      ${s.url ? `<div class="service-url">${escapeHtml(s.url)}</div>` : ''}
    `;
    grid.appendChild(card);
  }
}

/* global escapeHtml */

class HealthDashboard {
  constructor() {
    this.$ = {
      updated: document.getElementById('health-updated'),
      summaryBadge: document.getElementById('summary-badge'),
      summaryUptime: document.getElementById('summary-uptime'),
      summaryGens: document.getElementById('summary-gens'),
      summaryTimeouts: document.getElementById('summary-timeouts'),
      servicesGrid: document.getElementById('services-grid'),
      chart: document.getElementById('chart-overall'),
      logsView: document.getElementById('logs-view'),
      logsCount: document.getElementById('logs-count'),
      autoRefresh: document.getElementById('health-auto-refresh'),
      btnRefresh: document.getElementById('health-refresh'),
      btnLogsSave: document.getElementById('logs-save'),
      btnLogsRefresh: document.getElementById('logs-refresh'),
      btnLogsCopyAll: document.getElementById('logs-copy-all'),
      btnLogsCopy12h: document.getElementById('logs-copy-12h'),
    };
    this._logText = '';
    this._logLineCount = 0;
    this._healthTimer = null;
    this._logsTimer = null;
    this._logsFetchInFlight = false;
    this._eventsSocket = null;
    this._eventsLive = false;
    this._stickLogScroll = true;

    this.$.btnRefresh?.addEventListener('click', () => this.refreshHealth());
    this.$.btnLogsRefresh?.addEventListener('click', () => this.fetchLogs({ force: true }));
    this.$.btnLogsSave?.addEventListener('click', () => this.saveLogs());
    this.$.btnLogsCopyAll?.addEventListener('click', () => this.copyLogs());
    this.$.btnLogsCopy12h?.addEventListener('click', () => this.copyLogs({ sinceHours: 12 }));
    this.$.autoRefresh?.addEventListener('change', () => this._schedulePolls());
    this.$.logsView?.addEventListener('scroll', () => this._onLogsScroll());

    window.addEventListener('resize', () => {
      if (this._lastHistory) drawChart(this.$.chart, this._lastHistory);
    });
    this._themeObserver = new MutationObserver(() => {
      if (this._lastHistory) drawChart(this.$.chart, this._lastHistory);
    });
    this._themeObserver.observe(document.body, { attributes: true, attributeFilter: ['class'] });

    this.refreshHealth();
    this.fetchLogs({ force: true });
    this._schedulePolls();
    this._connectSystemEvents();
  }

  _onLogsScroll() {
    const el = this.$.logsView;
    if (!el) return;
    const dist = el.scrollHeight - el.scrollTop - el.clientHeight;
    this._stickLogScroll = dist < 48;
  }

  _schedulePolls() {
    if (this._healthTimer) clearInterval(this._healthTimer);
    if (this._logsTimer) clearInterval(this._logsTimer);
    if (!this.$.autoRefresh?.checked) return;
    this._healthTimer = setInterval(() => this.refreshHealth(), HEALTH_POLL_MS);
    this._logsTimer = setInterval(() => this.fetchLogs(), LOGS_POLL_MS);
  }

  _connectSystemEvents() {
    if (typeof SystemEventsSocket !== 'function') return;
    this._eventsSocket = new SystemEventsSocket({
      onOpen: () => {
        this._eventsLive = true;
        this._updateLogsCountLabel();
        this.fetchLogs({ force: true }).catch(() => {});
      },
      onClose: () => {
        this._eventsLive = false;
        this._updateLogsCountLabel();
      },
      onError: () => {
        this._eventsLive = false;
        this._updateLogsCountLabel();
      },
      onLogsAppend: (lines) => this._appendLogLines(lines),
    });
    this._eventsSocket.connect();
  }

  _updateLogsCountLabel() {
    if (!this.$.logsCount) return;
    const n = this._logLineCount;
    const live = this._eventsLive ? ' · live' : '';
    this.$.logsCount.textContent = `${n} строк${live}`;
  }

  _renderLogView() {
    const count = this._logLineCount;
    if (count === 0) {
      this.$.logsView.textContent =
        '(журнал пуст — выполните действие в чате или перезапустите сервер)';
    } else {
      this.$.logsView.textContent = this._logText;
    }
    this._updateLogsCountLabel();
    if (this._stickLogScroll) {
      this.$.logsView.scrollTop = this.$.logsView.scrollHeight;
    }
  }

  _appendLogLines(lines) {
    if (!lines?.length) return;
    const chunk = lines.join('\n');
    this._logText = this._logText ? `${this._logText}\n${chunk}` : chunk;
    this._logLineCount = (this._logText.match(/\n/g) || []).length + 1;
    this._renderLogView();
  }

  async refreshHealth() {
    try {
      const res = await fetch('/api/health');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      this.renderHealth(data);
    } catch (err) {
      this.$.updated.textContent = `Ошибка: ${err.message}`;
      this.$.summaryBadge.textContent = 'Ошибка';
      this.$.summaryBadge.className = 'summary-badge degraded';
    }
  }

  renderHealth(data) {
    this._lastHistory = data.history || [];
    this.$.updated.textContent = `Обновлено: ${formatTime(data.generated_at)}`;
    this.$.summaryBadge.textContent = data.status === 'ok' ? 'Всё в порядке' : 'Есть проблемы';
    this.$.summaryBadge.className = `summary-badge ${data.status}`;
    this.$.summaryUptime.textContent = `Аптайм: ${formatUptime(data.uptime_sec || 0)}`;
    const activeGens = data.active_generations ?? 0;
    const genFiles = data.generated_count ?? 0;
    const diskMb = data.disk_free_mb ?? 0;
    this.$.summaryGens.textContent =
      `Активных ходов: ${activeGens} · generated/: ${genFiles} · диск: ${diskMb} MB`;
    this.$.summaryTimeouts.textContent = data.timeouts_ok
      ? 'Таймауты: OK'
      : 'Таймауты: проверьте MCP/request';
    if (data.llm_model_configured) {
      this.$.summaryGens.textContent += ` · LLM: ${data.llm_model_configured}`;
    }
    const queue = data.job_queue;
    if (queue && typeof queue.live_workers === 'number') {
      this.$.summaryGens.textContent +=
        ` · Очередь: обработчиков ${queue.live_workers}/${queue.configured_workers}` +
        ` · занято ${queue.busy_workers} · ожидают ${queue.pending}` +
        ` · старейшая в очереди: ${Number(queue.oldest_wait_sec || 0).toFixed(1)} с`;
    }
    renderServices(this.$.servicesGrid, data.services || []);
    drawChart(this.$.chart, this._lastHistory);
  }

  async fetchLogs({ force = false, sinceHours = null, updateView = true } = {}) {
    if (updateView && this._logsFetchInFlight) return this._logText;
    if (updateView) this._logsFetchInFlight = true;
    try {
      const qs = new URLSearchParams({ limit: '8000', _: String(Date.now()) });
      if (sinceHours != null) qs.set('since_hours', String(sinceHours));
      const res = await fetch(`/api/health/logs?${qs}`, {
        credentials: 'same-origin',
        cache: 'no-store',
      });
      if (!res.ok) {
        let detail = res.statusText;
        try {
          const body = await res.json();
          detail = body.detail || detail;
          if (typeof detail !== 'string') detail = JSON.stringify(detail);
        } catch { /* ignore */ }
        throw new Error(`HTTP ${res.status}: ${detail}`);
      }
      const data = await res.json();
      const lines = data.lines || [];
      const count = data.line_count ?? lines.length;
      const newText = lines.join('\n');
      if (updateView) {
        const changed = force || count !== this._logLineCount || newText !== this._logText;
        if (changed) {
          this._logText = newText;
          this._logLineCount = count;
          this._renderLogView();
        }
      }
      return newText;
    } catch (err) {
      const msg = err?.message || String(err);
      this.$.logsView.textContent = `Ошибка загрузки лога: ${msg}`;
      this.$.logsCount.textContent = 'ошибка';
      window.appLog?.error?.('health', 'fetchLogs failed', msg);
      return '';
    } finally {
      if (updateView) this._logsFetchInFlight = false;
    }
  }

  async copyLogs({ sinceHours = null } = {}) {
    let text = this._logText;
    if (sinceHours != null) {
      text = await this.fetchLogs({ sinceHours, updateView: false });
    }
    if (!text?.trim()) {
      window.appLog?.warn?.('health', 'Нечего копировать');
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
      window.appLog?.info?.('health', sinceHours ? 'Журнал за 12 ч скопирован' : 'Журнал скопирован');
    } catch {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.left = '-9999px';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    }
  }

  saveLogs() {
    const text = this._logText || this.$.logsView.textContent || '';
    const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `web-chat-health-${stamp}.log`;
    a.click();
    URL.revokeObjectURL(a.href);
  }
}

document.addEventListener('DOMContentLoaded', () => new HealthDashboard());
