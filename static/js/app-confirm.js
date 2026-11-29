/* Доступное подтверждение опасных действий без browser-native confirm(). */
(function () {
  'use strict';

  let dialog;
  let titleEl;
  let messageEl;
  let cancelBtn;
  let confirmBtn;

  function ensureDialog() {
    if (dialog?.isConnected) return;
    dialog = document.createElement('dialog');
    dialog.className = 'app-confirm-dialog';
    dialog.setAttribute('aria-labelledby', 'app-confirm-title');
    dialog.setAttribute('aria-describedby', 'app-confirm-message');

    const section = document.createElement('section');
    section.className = 'app-confirm-card';
    titleEl = document.createElement('h2');
    titleEl.id = 'app-confirm-title';
    messageEl = document.createElement('p');
    messageEl.id = 'app-confirm-message';
    cancelBtn = document.createElement('button');
    cancelBtn.type = 'button';
    cancelBtn.className = 'btn btn-secondary';
    cancelBtn.textContent = 'Отмена';
    confirmBtn = document.createElement('button');
    confirmBtn.type = 'button';
    confirmBtn.className = 'btn btn-danger';
    confirmBtn.textContent = 'Продолжить';

    const actions = document.createElement('div');
    actions.className = 'app-confirm-actions';
    actions.append(cancelBtn, confirmBtn);
    section.append(titleEl, messageEl, actions);
    dialog.appendChild(section);
    document.body.appendChild(dialog);
  }

  function ask(message, { title = 'Подтверждение', confirmText = 'Продолжить' } = {}) {
    ensureDialog();
    titleEl.textContent = title;
    messageEl.textContent = String(message || '');
    confirmBtn.textContent = confirmText;

    return new Promise((resolve) => {
      const finish = (confirmed) => {
        dialog.removeEventListener('close', onClose);
        cancelBtn.removeEventListener('click', onCancel);
        confirmBtn.removeEventListener('click', onConfirm);
        resolve(confirmed);
      };
      const onClose = () => finish(dialog.returnValue === 'confirm');
      const onCancel = () => dialog.close('cancel');
      const onConfirm = () => dialog.close('confirm');
      dialog.addEventListener('close', onClose, { once: true });
      cancelBtn.addEventListener('click', onCancel, { once: true });
      confirmBtn.addEventListener('click', onConfirm, { once: true });
      dialog.showModal();
      cancelBtn.focus();
    });
  }

  window.WebChatConfirm = { ask };
})();
