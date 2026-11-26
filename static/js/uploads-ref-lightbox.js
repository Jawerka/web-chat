/**
 * Лайтбокс галереи загрузок (layout meta-sd-to-markdown).
 */
/* global escapeHtml, copyTextToClipboard, WebChatToast */

class UploadsRefLightbox {
  constructor() {
    this.items = [];
    this.index = -1;
    this.els = {
      root: document.getElementById('uploads-ref-lightbox'),
      close: document.getElementById('uploads-ref-close'),
      prev: document.getElementById('uploads-ref-prev'),
      next: document.getElementById('uploads-ref-next'),
      image: document.getElementById('uploads-ref-image'),
      stage: document.getElementById('uploads-ref-stage'),
      counter: document.getElementById('uploads-ref-counter'),
      prompt: document.getElementById('uploads-ref-prompt'),
      negative: document.getElementById('uploads-ref-negative'),
      params: document.getElementById('uploads-ref-params'),
      strip: document.getElementById('uploads-ref-strip'),
      copyAll: document.getElementById('uploads-ref-copy-all'),
      extract: document.getElementById('uploads-ref-extract'),
      attach: document.getElementById('uploads-ref-attach'),
      openSd: document.getElementById('uploads-ref-open-sd'),
      zoom: document.getElementById('uploads-ref-zoom'),
      zoomImg: document.getElementById('uploads-ref-zoom-img'),
    };
    this._onKey = this._onKey.bind(this);
    this._onWheel = this._onWheel.bind(this);
    this.bind();
  }

  bind() {
    this.els.close?.addEventListener('click', () => this.close());
    this.els.prev?.addEventListener('click', (e) => {
      e.stopPropagation();
      this.step(-1);
    });
    this.els.next?.addEventListener('click', (e) => {
      e.stopPropagation();
      this.step(1);
    });
    this.els.root?.addEventListener('click', (e) => {
      if (e.target === this.els.root) this.close();
    });
    this.els.stage?.addEventListener('click', (e) => {
      if (e.target === this.els.stage) this.close();
    });
    this.els.image?.addEventListener('click', (e) => {
      e.stopPropagation();
      this.openZoom();
    });
    this.els.zoom?.addEventListener('click', () => this.closeZoom());
    this.els.copyAll?.addEventListener('click', (e) => {
      e.stopPropagation();
      void this.copyAll(this.els.copyAll);
    });
    this.els.extract?.addEventListener('click', () => {
      const item = this.current();
      if (item && typeof this.onExtract === 'function') this.onExtract(item);
    });
    this.els.attach?.addEventListener('click', (e) => {
      e.stopPropagation();
      const item = this.current();
      if (item && typeof this.onAttach === 'function') {
        this.onAttach(item, this.els.attach);
      }
    });
    this.els.openSd?.addEventListener('click', (e) => {
      e.stopPropagation();
      const item = this.current();
      if (item && typeof this.onOpenSd === 'function') {
        this.onOpenSd(item, this.els.openSd);
      }
    });
    this.els.root?.querySelectorAll('.uploads-ref-copy').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const field = btn.getAttribute('data-copy');
        void this.copyField(field, btn);
      });
    });
    document.addEventListener('wheel', this._onWheel, { passive: false });
  }

  setItems(items) {
    this.items = items || [];
  }

  open(index) {
    if (!this.items.length || !this.els.root) return;
    this.index = Math.max(0, Math.min(index, this.items.length - 1));
    this.els.root.classList.remove('hidden');
    document.body.classList.add('uploads-ref-lightbox-open');
    document.addEventListener('keydown', this._onKey);
    this.render();
    this.updateHash();
  }

  close() {
    this.closeZoom();
    this.els.root?.classList.add('hidden');
    document.body.classList.remove('uploads-ref-lightbox-open');
    document.removeEventListener('keydown', this._onKey);
    if (history.replaceState) {
      history.replaceState(null, '', window.location.pathname);
    }
  }

  current() {
    return this.items[this.index] || null;
  }

  step(delta) {
    if (!this.items.length) return;
    this.index = (this.index + delta + this.items.length) % this.items.length;
    this.render();
    this.updateHash();
  }

  render() {
    const item = this.current();
    if (!item) return;
    const url = item.url || `/media/asset/${item.id}`;
    const thumb = item.thumb_url || url;
    if (this.els.image) {
      this.els.image.src = url;
      this.els.image.alt = item.filename || '';
    }
    if (this.els.counter) {
      const n = this.items.length;
      if (n > 1) {
        this.els.counter.textContent = `${this.index + 1} / ${n}`;
        this.els.counter.classList.remove('hidden');
      } else {
        this.els.counter.classList.add('hidden');
      }
    }
    if (this.els.prev) this.els.prev.disabled = this.index <= 0;
    if (this.els.next) this.els.next.disabled = this.index >= this.items.length - 1;
    const p = item.sd_prompt || '';
    const n = item.sd_negative || '';
    const par = item.sd_params || '';
    if (this.els.prompt) this.els.prompt.value = p || '—';
    if (this.els.negative) this.els.negative.value = n || '—';
    if (this.els.params) this.els.params.value = par || '—';
    const hasMeta = item.has_metadata || p || n || par;
    this.els.extract?.classList.toggle('hidden', !!hasMeta);
    if (typeof GallerySdBridge !== 'undefined') {
      GallerySdBridge.syncSdOpenButton(this.els.openSd, item);
    }

    if (this.els.strip) {
      this.els.strip.innerHTML = '';
      this.items.forEach((it, i) => {
        const img = document.createElement('img');
        img.src = it.thumb_url || it.url || '';
        img.alt = it.filename || '';
        if (i === this.index) img.classList.add('is-active');
        img.addEventListener('click', () => {
          this.index = i;
          this.render();
          this.updateHash();
        });
        this.els.strip.appendChild(img);
        if (i === this.index) {
          img.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' });
        }
      });
    }
  }

  updateHash() {
    const item = this.current();
    if (!item?.id) return;
    const hash = `#upload-${item.id}`;
    if (window.location.hash !== hash) {
      history.replaceState(null, '', hash);
    }
  }

  openZoom() {
    const item = this.current();
    if (!item || !this.els.zoom || !this.els.zoomImg) return;
    this.els.zoomImg.src = item.url || '';
    this.els.zoom.classList.remove('hidden');
    this.els.zoom.setAttribute('aria-hidden', 'false');
  }

  closeZoom() {
    this.els.zoom?.classList.add('hidden');
    this.els.zoom?.setAttribute('aria-hidden', 'true');
  }

  _fieldText(field) {
    const item = this.current();
    if (!item) return '';
    const map = {
      prompt: item.sd_prompt,
      negative: item.sd_negative,
      params: item.sd_params,
    };
    return String(map[field] || '').trim();
  }

  _flashCopySuccess(btn) {
    if (!btn) return;
    clearTimeout(btn._copyFlashTimer);
    const prev = {
      html: btn.innerHTML,
      title: btn.title,
      label: btn.getAttribute('aria-label'),
    };
    const check =
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><polyline points="20 6 9 17 4 12"></polyline></svg>';
    btn.classList.add('is-copied');
    btn.innerHTML = check;
    btn.title = 'Скопировано';
    btn.setAttribute('aria-label', 'Скопировано');
    btn._copyFlashTimer = setTimeout(() => {
      btn.classList.remove('is-copied');
      btn.innerHTML = prev.html;
      btn.title = prev.title;
      if (prev.label) btn.setAttribute('aria-label', prev.label);
      else btn.removeAttribute('aria-label');
      btn._copyFlashTimer = null;
    }, 1600);
  }

  _copyViaTextarea(el, value) {
    if (!(el instanceof HTMLTextAreaElement) && !(el instanceof HTMLInputElement)) return false;
    const prev = el.value;
    const hadReadonly = el.hasAttribute('readonly');
    try {
      if (hadReadonly) el.removeAttribute('readonly');
      el.value = value;
      el.focus();
      el.select();
      el.setSelectionRange(0, value.length);
      return !!document.execCommand('copy');
    } catch {
      return false;
    } finally {
      el.value = prev;
      if (hadReadonly) el.setAttribute('readonly', '');
      el.blur();
    }
  }

  async _copyText(text, btn, emptyMsg, fieldEl) {
    const value = String(text || '').trim();
    if (!value) {
      if (window.WebChatToast) window.WebChatToast.show(emptyMsg || 'Нечего копировать', 'error');
      return false;
    }
    let ok = typeof window.copyTextToClipboard === 'function'
      ? await window.copyTextToClipboard(value)
      : false;
    if (!ok) ok = this._copyViaTextarea(fieldEl, value);
    if (ok) {
      this._flashCopySuccess(btn);
      return true;
    }
    if (window.WebChatToast) window.WebChatToast.show('Не удалось скопировать', 'error');
    return false;
  }

  async copyField(field, btn) {
    const map = {
      prompt: this.els.prompt,
      negative: this.els.negative,
      params: this.els.params,
    };
    return this._copyText(this._fieldText(field), btn, 'Нечего копировать', map[field]);
  }

  async copyAll(btn) {
    const item = this.current();
    if (!item) {
      if (window.WebChatToast) window.WebChatToast.show('Нечего копировать', 'error');
      return false;
    }
    const p = (item.sd_prompt || '').trim();
    const n = (item.sd_negative || '').trim();
    const par = (item.sd_params || '').trim();
    let out = p;
    if (n) out += '\nNegative prompt: ' + n;
    if (par) out += '\n' + par;
    return this._copyText(out, btn || this.els.copyAll, 'Нечего копировать', this.els.prompt);
  }

  _onKey(e) {
    if (this.els.root?.classList.contains('hidden')) return;
    if (e.key === 'Escape') {
      if (!this.els.zoom?.classList.contains('hidden')) {
        this.closeZoom();
      } else {
        this.close();
      }
    } else if (e.key === 'ArrowLeft') {
      this.step(-1);
    } else if (e.key === 'ArrowRight') {
      this.step(+1);
    }
  }

  _onWheel(e) {
    if (this.els.root?.classList.contains('hidden')) return;
    const t = e.target;
    if (t instanceof HTMLTextAreaElement || t instanceof HTMLInputElement) {
      e.preventDefault();
      t.scrollTop += e.deltaY;
      return;
    }
    if (this.els.strip?.contains(t)) {
      e.preventDefault();
      this.els.strip.scrollLeft += e.deltaY;
      return;
    }
    if (this.els.root.contains(t)) {
      e.preventDefault();
      this.step(e.deltaY > 0 ? 1 : -1);
    }
  }
}

window.UploadsRefLightbox = UploadsRefLightbox;
