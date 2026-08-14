/**
 * Send-контроллер: отправка сообщения и подготовка payload.
 * Подключается до chat.js; API: WebChatSend.*
 */
(function () {
  'use strict';

  async function sendMessage(app) {
    if (app._sendInFlight) return;

    const rawText = app.$.userInput?.value?.trim() ?? '';
    const blocked = WebChatComposer.sendBlockedReason(app, rawText);
    if (blocked) {
      if (blocked !== null) app.showError(blocked, 3500);
      return;
    }

    app._sendInFlight = true;
    WebChatComposer.syncSendState(app);

    try {
      if (!(await WebChatPreloadModels.ensureBeforeSend(app))) {
        return;
      }

      if (!(await app._ensureSocketReady(25000))) {
        app.showError('Не удалось подключиться к серверу. Проверьте сеть или нажмите «Повторить».', 5000, { showRetry: true });
        return;
      }

      app._generationHadImages = false;
      if (app.editingMessageId) {
        await app._submitEdit(rawText);
        return;
      }

      const payloadText = typeof WebChatImg2imgPreset !== 'undefined'
        ? WebChatImg2imgPreset.getPayloadText(app, rawText)
        : rawText;
      if (typeof WebChatImg2imgPreset !== 'undefined') {
        WebChatImg2imgPreset.logDiagnostics?.(app, 'send_message', {
          rawLen: rawText.length,
          payloadLen: payloadText.length,
          willSendDisplayText: rawText !== payloadText,
        });
        if (
          WebChatImg2imgPreset.isQueueEnabled?.(app)
          && payloadText === rawText
          && WebChatImg2imgPreset.collectDiagnostics?.(app)?.hintFromFieldsOnly
        ) {
          app.log?.warn(
            'img2img-preset',
            'поля заполнены, но префикс не добавлен — см. диагностику выше',
          );
        }
      }
      const ids = app.pendingAttachments.map((a) => a.id);
      const pendingImages = app.pendingAttachments
        .map((a) => mediaFullUrl(a.preview_url))
        .filter(Boolean);
      app._pendingSendAttempt = {
        text: rawText,
        attachments: app.pendingAttachments.map((a) => ({ ...a })),
      };
      app.addUserBubble(rawText, null, pendingImages);
      WebChatComposer.resetUi(app);
      WebChatComposer.clearDraft(app, app.currentConvId);
      app.startStreaming();

      try {
        app.socket.sendUserMessage(payloadText, ids, app.getWsIntegrationPayload(), rawText);
      } catch (err) {
        app._pendingSendAttempt = null;
        app.showError(err.message);
        app.endStreaming();
      }
    } finally {
      app._sendInFlight = false;
      WebChatComposer.syncSendState(app);
    }
  }

  window.WebChatSend = {
    sendMessage,
  };
})();
