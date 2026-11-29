/**
 * Streaming-контроллер: start/end stream, text/reasoning deltas.
 * Подключается до chat.js; API: WebChatStreaming.*
 */
(function () {
  'use strict';

  function startStreaming(app, { expectUserAck = true } = {}) {
    app._generationFollow = false;
    app._generationFollowScrollTop = null;
    app._generationSyncEpoch = (app._generationSyncEpoch || 0) + 1;
    app._awaitingGenerationAck = Boolean(expectUserAck);
    app.streaming = true;
    app._generationNotifyPending = true;
    void window.TaskNotifications?.unlockAudio?.();
    app._setUiActivityStage('llm_thinking');
    app.streamText = '';
    app.streamReasoningText = '';
    WebChatComposer.syncSendState(app);

    const el = document.createElement('div');
    el.className = 'chat-message assistant streaming waiting';
    el.innerHTML = `
      ${WebChatMessages.MESSAGE_STATUS_HTML}
      <div class="message-bubble"></div>
      <div class="message-images"></div>
    `;
    const content = document.createElement('div');
    content.className = 'message-content';
    content.appendChild(el);
    const row = document.createElement('div');
    row.className = 'message-row assistant';
    row.dataset.temp = 'true';
    row.appendChild(content);
    app.$.chatMessages.appendChild(row);
    app.streamRow = row;
    app.streamEl = el;
    app.streamImagesEl = el.querySelector('.message-images');
    app.showProgress(null, { stage: 'llm_thinking' });
    app.scrollToBottom(true);
  }

  function renderStreamTextToBubble(app, text, { finalize = false } = {}) {
    if (!app.streamEl) return;
    const body = text ?? app.streamText ?? '';
    app.streamText = body;
    if (app.streamEl.dataset) {
      app.streamEl.dataset.rawContent = body;
    }
    const bubble = app.streamEl.querySelector('.message-bubble');
    const displayText = WebChatMessages.assistantDisplayText(body);
    const useMarkdown = finalize || !app.streaming;
    if (displayText && bubble) {
      if (useMarkdown) {
        bubble.innerHTML = formatMarkdown(displayText);
        if (typeof enhanceCodeCopyButtons === 'function') enhanceCodeCopyButtons(bubble);
        bubble.querySelectorAll('img').forEach((img) => {
          const src = img.getAttribute('src');
          if (src) {
            img.dataset.url = mediaFullUrl(src);
            img.src = mediaPreviewUrl(src);
          }
        });
      } else {
        bubble.textContent = displayText;
      }
    } else if (bubble) {
      bubble.innerHTML = '';
    }
    app._syncAssistantLayoutClasses(app.streamEl);
  }

  function onTextDelta(app, chunk) {
    if (!app._ensureStreamTarget()) return;
    app._setUiActivityStage('llm_typing');
    app.showProgress(null, { stage: 'llm_typing' });
    app.streamEl.classList.remove('waiting');
    renderStreamTextToBubble(app, (app.streamText || '') + chunk);
    app._scheduleScrollToBottom();
  }

  function onReasoningDelta(app, chunk) {
    if (!chunk || !app._ensureStreamTarget()) return;
    const hasVisibleText = Boolean(WebChatMessages.assistantDisplayText(app.streamText || ''));
    if (!hasVisibleText) {
      app._setUiActivityStage('llm_thinking');
    }
    const el = app.streamEl;
    const prevHeight = el ? el.offsetHeight : 0;
    app.streamReasoningText = (app.streamReasoningText || '') + chunk;
    app._renderStreamReasoning(app.streamReasoningText);
    if (el && app.streamReasoningText.trim()) {
      el.classList.remove('waiting');
    }
    const nextHeight = el ? el.offsetHeight : 0;
    if (nextHeight !== prevHeight) {
      app._scheduleScrollToBottom();
    }
  }

  window.WebChatStreaming = {
    startStreaming,
    renderStreamTextToBubble,
    onTextDelta,
    onReasoningDelta,
  };
})();
