/**
 * Константы UI чата.
 * Подключается до chat.js; API: window.WebChatConstants
 */
(function () {
  'use strict';

  /** Порог для кнопки «вниз» и ручного «прилипания». */
  const SCROLL_STICKY_PX = 72;
  /** Автоскролл при стриминге только если пользователь почти у низа. */
  const SCROLL_FOLLOW_PX = 28;

  /** Задержка перед оверлеем при смене беседы (быстрые переключения без мигания). */
  const CONV_SWITCH_OVERLAY_DELAY_MS = 140;

  /** Состояния UI чата (доминирующее для индикаторов). */
  const CHAT_UI_STATE = {
    CONNECTING: 'connecting',
    READY: 'ready',
    STREAMING: 'streaming',
    TOOL_RUNNING: 'tool_running',
    RECONNECTING: 'reconnecting',
    OFFLINE: 'offline',
    ERROR: 'error',
  };

  const TOOL_ACTIVITY_STAGES = new Set([
    'sd_render',
    'sd_upscale',
    'doc_read',
    'gallery',
    'llm_tools',
    'save_media',
    'web_search',
    'web_fetch',
  ]);

  const MESSAGE_SKELETON_ROWS = 4;

  /** sessionStorage: selected | full | semantic (Ф1/Ф2) */
  const MACRO_CONTEXT_MODE_KEY = 'webchat_macro_context_mode';
  const MACRO_CONTEXT_FULL_LEGACY = 'webchat_macro_context_full';
  const DOCUMENT_RAG_KEY = 'webchat_document_rag_enabled';

  window.WebChatConstants = {
    SCROLL_STICKY_PX,
    SCROLL_FOLLOW_PX,
    CONV_SWITCH_OVERLAY_DELAY_MS,
    CHAT_UI_STATE,
    TOOL_ACTIVITY_STAGES,
    MESSAGE_SKELETON_ROWS,
    MACRO_CONTEXT_MODE_KEY,
    MACRO_CONTEXT_FULL_LEGACY,
    DOCUMENT_RAG_KEY,
  };
})();
