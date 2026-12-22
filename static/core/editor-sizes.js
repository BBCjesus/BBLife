/* Account preferences are persisted in SQLite; drafts remain browser-local. */
(() => {
  const endpoint = document.currentScript.dataset.endpoint;
  const values = JSON.parse(document.getElementById('editor-sizes').textContent);
  let pending = Promise.resolve();
  window.bblifeEditorSizes = {values, save(changes, editor) {
    Object.assign(values, changes);
    const quiet = editor.matches('[data-blackboard-editor]');
    const showStatus = message => {
      let status = editor.parentNode.querySelector('[data-size-status]');
      if (!message) { status?.remove(); return; }
      if (!status) {
        status = document.createElement('small');
        status.dataset.sizeStatus = '';
        status.setAttribute('role', 'status');
        editor.parentNode.appendChild(status);
      }
      status.textContent = message;
    };
    showStatus(quiet ? '' : '正在保存编辑框尺寸…');
    pending = pending.then(async () => {
      try {
        const csrf = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
        const response = await fetch(endpoint, {method: 'POST', credentials: 'same-origin',
          headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf || ''},
          body: JSON.stringify(changes)});
        if (!response.ok || !(await response.json()).ok) throw new Error('save failed');
        showStatus(quiet ? '' : '编辑框尺寸已保存');
      } catch (_) {
        showStatus('尺寸保存失败，请确认登录后重新调整。');
      }
    });
  }};
})();
