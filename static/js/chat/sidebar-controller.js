/** Боковая панель: открытие, закрытие и мобильные жесты. */
(function () {
  'use strict';

  function _isMobileLayout(app) {
    return window.matchMedia('(max-width: 768px)').matches;
  }

  function _sidebarSwipeBlocked(app) {
    if (!app._isMobileLayout()) return true;
    if (!app.$.settingsPanel?.classList.contains('hidden')) return true;
    if (!app.$.logsPanel?.classList.contains('hidden')) return true;
    if (!app.$.lightbox?.classList.contains('hidden')) return true;
    return false;
  }

  function _sidebarIsOpen(app) {
    return app.$.convSidebar?.classList.contains('open') ?? false;
  }

  function _getSidebarSheetWidth(app) {
    const sheet = app.$.convSidebarSheet;
    if (!sheet) return 280;
    return sheet.getBoundingClientRect().width || 280;
  }

  function _resetSidebarDragStyles(app) {
    const sheet = app.$.convSidebarSheet;
    if (sheet) {
      sheet.style.removeProperty('transform');
      sheet.style.removeProperty('transition');
    }
    app.$.backdrop?.style.removeProperty('opacity');
    app.$.backdrop?.style.removeProperty('transition');
    app.$.backdrop?.classList.remove('is-dragging');
    app.$.convSidebar?.classList.remove('is-dragging');
    app._sidebarSwipe = null;
  }

  function _setSidebarDragOffset(app, px) {
    const sheet = app.$.convSidebarSheet;
    if (!sheet) return;
    const width = app._getSidebarSheetWidth();
    const clamped = Math.max(-width, Math.min(0, px));
    sheet.style.transform = `translateX(${clamped}px)`;
    const progress = (width + clamped) / width;
    if (app.$.backdrop) {
      app.$.backdrop.classList.remove('hidden');
      app.$.backdrop.style.opacity = String(progress * 0.45);
    }
  }

  function _snapSidebarDrag(app, open) {
    const sheet = app.$.convSidebarSheet;
    if (!sheet) return;
    sheet.style.transition = 'transform 0.28s cubic-bezier(0.4, 0, 0.2, 1)';
    sheet.style.transform = open ? 'translateX(0)' : `translateX(-${app._getSidebarSheetWidth()}px)`;
    if (app.$.backdrop) {
      app.$.backdrop.style.transition = 'opacity 0.28s cubic-bezier(0.4, 0, 0.2, 1)';
      app.$.backdrop.style.opacity = open ? '0.45' : '0';
    }
    const onEnd = () => {
      sheet.removeEventListener('transitionend', onEnd);
      app._resetSidebarDragStyles();
      if (open) app.openSidebar();
      else app.closeSidebar();
    };
    sheet.addEventListener('transitionend', onEnd);
    setTimeout(onEnd, 320);
  }

  function _bindSidebarSwipeGestures(app) {
    const OPEN_ZONE_RATIO = 0.42;
    const MIN_DRAG_PX = 12;
    const COMMIT_RATIO = 0.32;

    const onTouchStart = (e) => {
      if (app._sidebarSwipeBlocked() || e.touches.length !== 1) return;
      const t = e.touches[0];
      const target = e.target;
      if (target.closest('.conv-sidebar-sheet') && app._sidebarIsOpen()) {
        if (target.closest('input, textarea, select, button, a, .conv-item-delete')) return;
      }
      const open = app._sidebarIsOpen();
      let mode = null;
      if (!open && t.clientX <= window.innerWidth * OPEN_ZONE_RATIO) {
        mode = 'open';
      } else if (open) {
        mode = 'close';
      }
      if (!mode) return;
      app._sidebarSwipe = {
        mode,
        startX: t.clientX,
        startY: t.clientY,
        dragging: false,
        width: app._getSidebarSheetWidth(),
      };
    };

    const onTouchMove = (e) => {
      const s = app._sidebarSwipe;
      if (!s || e.touches.length !== 1) return;
      const dx = e.touches[0].clientX - s.startX;
      const dy = e.touches[0].clientY - s.startY;
      if (!s.dragging) {
        if (Math.abs(dx) < MIN_DRAG_PX || Math.abs(dx) < Math.abs(dy) * 1.15) return;
        if (s.mode === 'open' && dx <= 0) return;
        if (s.mode === 'close' && dx >= 0) return;
        s.dragging = true;
        app.$.convSidebar?.classList.add('is-dragging');
        app.$.backdrop?.classList.add('is-dragging');
        if (s.mode === 'open' && !app._sidebarIsOpen()) {
          app.$.backdrop?.classList.remove('hidden');
        }
      }
      e.preventDefault();
      const offset = s.mode === 'open'
        ? -s.width + dx
        : dx;
      app._setSidebarDragOffset(offset);
    };

    const onTouchEnd = (e) => {
      const s = app._sidebarSwipe;
      if (!s) return;
      if (!s.dragging) {
        app._sidebarSwipe = null;
        return;
      }
      const dx = e.changedTouches[0].clientX - s.startX;
      const progress = s.mode === 'open'
        ? Math.max(0, Math.min(1, dx / s.width))
        : Math.max(0, Math.min(1, (s.width + dx) / s.width));
      const shouldOpen = progress >= COMMIT_RATIO;
      app._snapSidebarDrag(shouldOpen);
    };

    const onTouchCancel = () => {
      if (!app._sidebarSwipe?.dragging) {
        app._sidebarSwipe = null;
        return;
      }
      app._snapSidebarDrag(app._sidebarIsOpen());
    };

    document.addEventListener('touchstart', onTouchStart, { passive: true });
    document.addEventListener('touchmove', onTouchMove, { passive: false });
    document.addEventListener('touchend', onTouchEnd, { passive: true });
    document.addEventListener('touchcancel', onTouchCancel, { passive: true });
  }

  function openSidebar(app) {
    app._resetSidebarDragStyles();
    app.$.convSidebar.classList.add('open');
    app.$.backdrop.classList.remove('hidden');
    requestAnimationFrame(() => {
      app.$.backdrop.classList.add('visible');
      app._updateConvTitleTooltips();
    });
    document.body.style.overflow = 'hidden';
    app._syncFloatingSettingsVisibility();
  }

  function closeSidebar(app) {
    app._resetSidebarDragStyles();
    app.$.convSidebar.classList.remove('open');
    app.$.backdrop.classList.remove('visible');
    setTimeout(() => app.$.backdrop.classList.add('hidden'), 300);
    document.body.style.overflow = '';
    app._syncFloatingSettingsVisibility();
  }

  window.WebChatSidebar = { _isMobileLayout, _sidebarSwipeBlocked, _sidebarIsOpen, _getSidebarSheetWidth, _resetSidebarDragStyles, _setSidebarDragOffset, _snapSidebarDrag, _bindSidebarSwipeGestures, openSidebar, closeSidebar };
})();
