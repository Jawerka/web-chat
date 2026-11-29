/**
 * Lightbox чата: навигация, download, attach, focus trap (P5.4 / P5.9).
 * Подключается после lightbox-viewer.js; API: WebChatLightbox.*
 */
(function () {
  'use strict';

  function viewerCtx(app) {
    return {
      root: app.$.lightbox,
      img: app.$.lightboxImg,
      loader: app.$.lightboxLoader,
      prev: app.$.lightboxPrev,
      next: app.$.lightboxNext,
      counter: app.$.lightboxCounter,
      get index() {
        return app._lightboxIndex;
      },
      set index(v) {
        app._lightboxIndex = v;
      },
      getCount: () => app._lightboxUrls.length,
      getUrl: (i) => app._lightboxUrls[i],
      onBeforeShow: () => {
        if (app.$.lightbox.classList.contains('hidden')) {
          app._lightboxReturnFocus = document.activeElement;
          app.$.app?.setAttribute('aria-hidden', 'true');
        }
      },
      onShow: () => {
        app.$.lightboxImg.alt = `Изображение ${app._lightboxIndex + 1} из ${app._lightboxUrls.length}`;
        updateActions(app);
        document.getElementById('lightbox-close')?.focus({ preventScroll: true });
      },
    };
  }

  function isOpen(app) {
    return LightboxViewer.isOpen(viewerCtx(app));
  }

  function currentUrl(app) {
    return app._lightboxUrls[app._lightboxIndex] || app.$.lightboxImg?.src || '';
  }

  const parametersCache = new Map();

  async function fetchParameters(url) {
    const target = parseMediaGalleryTarget(url);
    if (target?.source !== 'db') return null;
    if (!parametersCache.has(target.id)) {
      parametersCache.set(target.id, fetch(`/media/asset/${encodeURIComponent(target.id)}/parameters`)
        .then(async (res) => {
          const body = await res.json().catch(() => ({}));
          if (!res.ok) throw new Error(body.detail || 'Не удалось загрузить параметры');
          return body;
        })
        .catch((err) => {
          parametersCache.delete(target.id);
          throw err;
        }));
    }
    return parametersCache.get(target.id);
  }

  function safeDownloadName(name, fallback) {
    const base = String(name || '').split(/[\\/]/).pop().replace(/[<>:"|?*\u0000-\u001f]/g, '_').trim();
    return base || fallback;
  }

  async function toggleParameters(app) {
    const panel = app.$.lightboxParametersPanel;
    const button = app.$.lightboxParameters;
    if (!panel || !button) return;
    const opening = panel.classList.contains('hidden');
    panel.classList.toggle('hidden', !opening);
    button.setAttribute('aria-expanded', String(opening));
    if (!opening) return;
    const content = app.$.lightboxParametersContent;
    content.textContent = 'Загрузка…';
    app.$.lightboxCopySeed.disabled = true;
    try {
      const data = await fetchParameters(currentUrl(app));
      if (!data) {
        content.textContent = 'Параметры для этого файла недоступны';
        return;
      }
      const rows = [
        ['Seed', data.seed], ['Шаги', data.steps], ['CFG', data.cfg_scale],
        ['Sampler', data.sampler], ['Модель', data.model],
        ['Prompt', data.prompt], ['Negative prompt', data.negative_prompt],
        ['Параметры', data.parameters],
      ].filter(([, value]) => value !== null && value !== undefined && value !== '');
      content.replaceChildren(...(rows.length ? rows.map(([label, value]) => {
        const item = document.createElement('p');
        const title = document.createElement('strong');
        title.textContent = label;
        const text = document.createElement('span');
        text.textContent = String(value);
        item.append(title, text);
        return item;
      }) : [document.createTextNode('Для изображения нет параметров генерации')]));
      app.$.lightboxCopySeed.disabled = !data.seed;
      app.$.lightboxCopySeed.dataset.seed = data.seed || '';
    } catch (err) {
      content.textContent = err.message || 'Не удалось загрузить параметры';
    }
  }

  function filenameFromUrl(url) {
    try {
      const u = new URL(url, window.location.origin);
      const base = u.pathname.split('/').pop() || '';
      if (base && /\.[a-z0-9]+$/i.test(base)) return base;
      const assetMatch = u.pathname.match(/\/media\/asset\/([0-9a-f-]{36})/i);
      if (assetMatch) return `asset-${assetMatch[1].slice(0, 8)}.png`;
    } catch {
      /* ignore */
    }
    return `image-${Date.now()}.png`;
  }

  function collectGalleryUrls(app, current) {
    const urls = [];
    const seen = new Set();
    const add = (raw) => {
      const resolved = mediaFullUrl(raw);
      if (!resolved || seen.has(resolved)) return;
      seen.add(resolved);
      urls.push(resolved);
    };
    const clicked = [...app.$.chatMessages.querySelectorAll('.message-image-frame img, .message-bubble img, .md-inline-img')]
      .find((img) => mediaFullUrl(img.dataset.url || img.getAttribute('src')) === current);
    const row = clicked?.closest('.message-row');
    row?.querySelectorAll('.message-images img, .message-bubble img, .md-inline-img')
      .forEach((img) => add(img.dataset.url || img.getAttribute('src')));
    return urls;
  }

  function updateActions(app) {
    const hasAsset = parseMediaGalleryTarget(currentUrl(app))?.source === 'db';
    if (app.$.lightboxParameters) app.$.lightboxParameters.disabled = !hasAsset;
    if (app.$.lightboxParametersPanel) app.$.lightboxParametersPanel.classList.add('hidden');
    app.$.lightboxParameters?.setAttribute('aria-expanded', 'false');
    if (app.$.lightboxAttachCurrent) {
      app.$.lightboxAttachCurrent.disabled = !app.currentConvId;
    }
    if (app.$.lightboxFavorite) {
      const url = currentUrl(app);
      if (url) void app._syncFavoriteVisualByUrl(url, app.$.lightboxFavorite);
    }
    if (typeof GallerySdBridge !== 'undefined' && app.$.lightboxOpenSd) {
      const item = GallerySdBridge.itemFromMediaUrl(currentUrl(app));
      GallerySdBridge.syncSdOpenButton(app.$.lightboxOpenSd, item);
    }
  }

  async function openInSdWebui(app) {
    const url = currentUrl(app);
    if (!url || typeof GallerySdBridge === 'undefined') return;
    const btn = app.$.lightboxOpenSd;
    const item = GallerySdBridge.itemFromMediaUrl(url);
    const prevDisabled = btn?.disabled;
    if (btn) btn.disabled = true;
    try {
      await GallerySdBridge.openGalleryItemInSd(item);
    } catch (err) {
      if (typeof app.showError === 'function') {
        app.showError(err.message || 'Не удалось открыть SD WebUI');
      }
    } finally {
      if (btn && !prevDisabled) {
        GallerySdBridge.syncSdOpenButton(btn, item);
      } else if (btn) {
        btn.disabled = prevDisabled ?? false;
      }
    }
  }

  function showAt(app, index) {
    if (!app._lightboxUrls.length) return;
    LightboxViewer.showAt(viewerCtx(app), index);
  }

  function step(app, delta) {
    LightboxViewer.step(viewerCtx(app), delta);
  }

  function open(app, url) {
    const resolved = mediaFullUrl(url);
    app._lightboxUrls = collectGalleryUrls(app, resolved);
    if (!app._lightboxUrls.length) {
      app._lightboxUrls = [resolved];
    }
    let index = app._lightboxUrls.indexOf(resolved);
    if (index < 0) {
      app._lightboxUrls.push(resolved);
      index = app._lightboxUrls.length - 1;
    }
    showAt(app, index);
    document.body.style.overflow = 'hidden';
  }

  function close(app) {
    LightboxViewer.close(viewerCtx(app));
    app.$.app?.removeAttribute('aria-hidden');
    app._lightboxUrls = [];
    app._lightboxIndex = 0;
    app.$.lightboxParametersPanel?.classList.add('hidden');
    app.$.lightboxParameters?.setAttribute('aria-expanded', 'false');
    if (app.$.lightboxAttachCurrent) app.$.lightboxAttachCurrent.disabled = false;
    if (!app.$.convSidebar.classList.contains('open')) {
      document.body.style.overflow = '';
    }
    const restore = app._lightboxReturnFocus;
    app._lightboxReturnFocus = null;
    if (restore && typeof restore.focus === 'function') {
      try {
        restore.focus({ preventScroll: true });
      } catch {
        /* элемент мог быть удалён из DOM */
      }
    }
  }

  async function download(app) {
    const url = mediaFullUrl(currentUrl(app));
    if (!url) return;
    const btn = app.$.lightboxSave;
    if (btn) btn.disabled = true;
    try {
      const params = await fetchParameters(url).catch(() => null);
      await downloadMediaFile(url, safeDownloadName(params?.original_name, filenameFromUrl(url)));
    } catch (err) {
      app.showError(err.message || 'Не удалось скачать изображение');
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function attachToComposer(app) {
    const url = currentUrl(app);
    if (!url) return;
    await app.attachImageUrlToComposer(url, app.$.lightboxAttachCurrent, { closeLightbox: true });
  }

  function bindEvents(app) {
    const ctx = viewerCtx(app);
    document.getElementById('lightbox-close')?.addEventListener('click', () => close(app));
    app.$.lightboxSave?.addEventListener('click', (e) => {
      e.stopPropagation();
      void download(app);
    });
    app.$.lightboxFavorite?.addEventListener('click', (e) => {
      e.stopPropagation();
      const url = currentUrl(app);
      if (url) void app._toggleFavoriteByUrl(url, app.$.lightboxFavorite);
    });
    app.$.lightboxPromote?.addEventListener('click', (e) => {
      e.stopPropagation();
      const url = currentUrl(app);
      if (url) void app._promoteToUploadsByUrl(url, app.$.lightboxPromote);
    });
    app.$.lightboxParameters?.addEventListener('click', (e) => {
      e.stopPropagation();
      void toggleParameters(app);
    });
    app.$.lightboxCopySeed?.addEventListener('click', async (e) => {
      e.stopPropagation();
      const seed = app.$.lightboxCopySeed.dataset.seed;
      if (!seed) return;
      try {
        await navigator.clipboard.writeText(seed);
        app.showSuccess('Seed скопирован');
      } catch {
        app.showError('Не удалось скопировать seed');
      }
    });
    app.$.lightboxOpenSd?.addEventListener('click', (e) => {
      e.stopPropagation();
      void openInSdWebui(app);
    });
    app.$.lightboxAttachCurrent?.addEventListener('click', (e) => {
      e.stopPropagation();
      void attachToComposer(app);
    });
    app.$.lightboxPrev?.addEventListener('click', (e) => {
      e.stopPropagation();
      step(app, -1);
    });
    app.$.lightboxNext?.addEventListener('click', (e) => {
      e.stopPropagation();
      step(app, 1);
    });
    app.$.lightbox?.addEventListener('click', (e) => {
      if (e.target === app.$.lightbox) close(app);
    });
    app.$.lightboxStage?.addEventListener('click', (e) => {
      if (e.target === app.$.lightboxStage) close(app);
    });
    LightboxViewer.bindTouch(ctx, app.$.lightbox);
  }

  function onDocumentKeydown(app, e) {
    if (LightboxViewer.onKeydown(viewerCtx(app), e)) return true;
    if (!isOpen(app)) return false;
    if (e.key === 'Escape') {
      e.preventDefault();
      close(app);
      return true;
    }
    return false;
  }

  window.WebChatLightbox = {
    isOpen,
    currentUrl,
    filenameFromUrl,
    open,
    close,
    step,
    download,
    attachToComposer,
    bindEvents,
    onDocumentKeydown,
  };
})();
