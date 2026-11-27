function createNotesStorage(initial, form, notice) {
  const draftKey = 'bb-life.notes-draft.' + initial.account;
  const discardButton = document.querySelector('#discard-draft');
  let draft = null;
  try {
    draft = JSON.parse(sessionStorage.getItem(draftKey));
  } catch {
    // Saving to BB Life still works when browser draft storage is unavailable.
  }

  let library = draft?.library ?? initial.library;
  let revision = initial.revision;
  let attemptedRevision = null;
  let dirty = Boolean(draft);
  let conflict = dirty && draft.base !== revision && draft.attempted !== revision;
  let timer;
  let pending = null;

  function writeDraft() {
    try {
      if (dirty || attemptedRevision) {
        sessionStorage.setItem(draftKey, JSON.stringify({ base: revision, attempted: attemptedRevision, library }));
      } else {
        sessionStorage.removeItem(draftKey);
      }
    } catch {
      // The in-memory version can still be exported and sent to BB Life.
    }
  }

  function showConflict(message) {
    conflict = true;
    discardButton.hidden = false;
    notice(message || '已保存的笔记有更新。请导出本页草稿，再重载已保存版本。', true);
  }

  async function send(changes, nextRevision) {
    const response = await fetch(form.action, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': form.elements.csrfmiddlewaretoken.value
      },
      body: JSON.stringify({ account: initial.account, revision, nextRevision, ...changes })
    });
    if (response.redirected) throw new Error('登录已失效，请先导出本页内容。');
    const result = await response.json().catch(() => ({}));
    if (response.status === 409 || response.status === 403) showConflict(result.error);
    if (!response.ok) throw new Error(result.error || '写入 BB Life 失败，请重试或导出备份。');
    return result;
  }

  async function savePending() {
    while (dirty && !conflict) {
      dirty = false;
      attemptedRevision = crypto.randomUUID();
      writeDraft();
      try {
        const result = await send({ library }, attemptedRevision);
        revision = result.revision;
        attemptedRevision = null;
        writeDraft();
      } catch (error) {
        dirty = true;
        writeDraft();
        if (!conflict) notice(error.message || '保存失败，请重试或导出备份。', true);
        return false;
      }
    }
    if (!conflict && document.querySelector('#status').textContent.startsWith('正在保存')) notice('');
    return !conflict;
  }

  function flush() {
    clearTimeout(timer);
    if (!pending) pending = savePending().finally(() => { pending = null; });
    return pending;
  }

  function stage(nextLibrary) {
    library = nextLibrary;
    dirty = true;
    writeDraft();
    if (!conflict) {
      notice('正在保存…', true);
      clearTimeout(timer);
      timer = setTimeout(flush, 2000);
    }
    return true;
  }

  async function importBackup(backup) {
    if (!await flush()) return null;
    const result = await send({ backup }, crypto.randomUUID());
    library = result.library;
    revision = result.revision;
    return result;
  }

  discardButton.onclick = () => {
    if (!window.confirm('重载已保存的版本？本页未同步的修改会丢失。')) return;
    dirty = false;
    attemptedRevision = null;
    writeDraft();
    window.location.reload();
  };
  window.addEventListener('beforeunload', event => {
    if (!dirty && !attemptedRevision) return;
    event.preventDefault();
    event.returnValue = '';
  });

  return {
    library,
    stage,
    flush,
    importBackup,
    resume() {
      if (conflict) showConflict();
      else if (dirty) stage(library);
    }
  };
}
