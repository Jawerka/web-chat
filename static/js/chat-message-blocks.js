/**
 * DOM-блоки assistant-сообщений (reasoning, RAG sources).
 * Подключается до chat.js; без npm.
 */
(function () {
  'use strict';

  function buildMessageReasoning(reasoning) {
    const raw = (reasoning || '').trim();
    if (!raw) return null;
    const details = document.createElement('details');
    details.className = 'message-reasoning';
    const summary = document.createElement('summary');
    summary.className = 'message-reasoning-summary';
    summary.textContent = 'Размышления модели';
    details.appendChild(summary);
    const body = document.createElement('pre');
    body.className = 'message-reasoning-body';
    body.textContent = raw;
    details.appendChild(body);
    return details;
  }

  function buildMessageRagSources(hits) {
    if (!hits?.length) return null;
    const details = document.createElement('details');
    details.className = 'message-rag-sources';
    const summary = document.createElement('summary');
    summary.className = 'message-rag-sources-summary';
    summary.textContent = `Ответ основан на документах (${hits.length})`;
    details.appendChild(summary);
    const list = document.createElement('div');
    list.className = 'message-rag-sources-list';
    for (const hit of hits) {
      const item = document.createElement('div');
      item.className = 'message-rag-sources-item';
      const file = document.createElement('div');
      file.className = 'message-rag-sources-file';
      const score = typeof hit.score === 'number' ? ` · ${(hit.score * 100).toFixed(0)}%` : '';
      file.textContent = `${hit.file_name || 'Документ'} #${hit.chunk_index ?? 0}${score}`;
      const snippet = document.createElement('div');
      snippet.className = 'message-rag-sources-snippet';
      snippet.textContent = hit.snippet || '';
      item.append(file, snippet);
      list.appendChild(item);
    }
    details.appendChild(list);
    return details;
  }

  function buildMessageWebSources(sources) {
    if (!sources?.length) return null;
    const details = document.createElement('details');
    details.className = 'message-web-sources';
    const summary = document.createElement('summary');
    summary.className = 'message-web-sources-summary';
    summary.textContent = `Источники из сети (${sources.length})`;
    details.appendChild(summary);
    const list = document.createElement('div');
    list.className = 'message-web-sources-list';
    for (const src of sources) {
      const item = document.createElement('div');
      item.className = 'message-web-sources-item';
      const link = document.createElement('a');
      link.className = 'message-web-sources-link';
      link.href = src.url || '#';
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      const idPrefix = typeof src.id === 'number' ? `[${src.id}] ` : '';
      link.textContent = `${idPrefix}${src.title || src.url || 'Источник'}`.trim();
      item.appendChild(link);
      if (src.source) {
        const meta = document.createElement('div');
        meta.className = 'message-web-sources-meta';
        meta.textContent = src.source;
        item.appendChild(meta);
      }
      list.appendChild(item);
    }
    details.appendChild(list);
    return details;
  }

  window.WebChatMessageBlocks = {
    buildMessageReasoning,
    buildMessageRagSources,
    buildMessageWebSources,
  };
})();
