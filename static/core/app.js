document.addEventListener("keydown", (event) => {
  const field = event.target;
  if (event.key !== "Enter" || event.shiftKey || !field.matches?.("textarea[data-task-name]")) return;
  if (event.isComposing || event.keyCode === 229) return;
  event.preventDefault();
  if (!event.repeat) field.form.requestSubmit();
});

function initRichTextEditor(editor, toolbar, initialHtml, initialText, syncEditor) {
  const escapeHtml = (value) => value.replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
  const renderInline = (value) => {
    const container = document.createElement("span");
    window.BBMarkdown.appendInline(container, value);
    return container.innerHTML;
  };
  const renderMarkdown = (source) => {
    const lines = source.replace(/\r/g, "").split("\n");
    const output = [];
    let paragraph = [];
    let listType = "";
    let listItems = [];
    let codeLines = null;
    const flushParagraph = () => {
      if (paragraph.length) output.push(`<p>${paragraph.map(renderInline).join("<br>")}</p>`);
      paragraph = [];
    };
    const flushList = () => {
      if (listItems.length) output.push(`<${listType}>${listItems.map((item) => `<li>${renderInline(item)}</li>`).join("")}</${listType}>`);
      listItems = [];
      listType = "";
    };
    lines.forEach((line) => {
      if (codeLines) {
        if (/^\s*```/.test(line)) {
          output.push(`<pre><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
          codeLines = null;
        } else codeLines.push(line);
        return;
      }
      if (/^\s*```/.test(line)) {
        flushParagraph(); flushList(); codeLines = [];
        return;
      }
      const heading = line.match(/^\s*(#{1,6})\s+(.+)$/);
      const unordered = line.match(/^\s*[-*+]\s+(.+)$/);
      const ordered = line.match(/^\s*\d+\.\s+(.+)$/);
      if (!line.trim()) { flushParagraph(); flushList(); return; }
      if (heading) {
        flushParagraph(); flushList();
        const level = heading[1].length;
        output.push(`<h${level}>${renderInline(heading[2])}</h${level}>`);
      } else if (unordered || ordered) {
        flushParagraph();
        const nextType = unordered ? "ul" : "ol";
        if (listType && listType !== nextType) flushList();
        listType = nextType;
        listItems.push((unordered || ordered)[1]);
      } else if (/^\s*>\s?/.test(line)) {
        flushParagraph(); flushList();
        output.push(`<blockquote>${renderInline(line.replace(/^\s*>\s?/, ""))}</blockquote>`);
      } else if (/^\s*(---+|___+|\*\*\*+)\s*$/.test(line)) {
        flushParagraph(); flushList(); output.push("<hr>");
      } else {
        flushList(); paragraph.push(line);
      }
    });
    flushParagraph(); flushList();
    if (codeLines) output.push(`<pre><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
    return output.join("");
  };
  editor.innerHTML = initialHtml || (initialText.trim() ? renderMarkdown(initialText) : "");
  Array.from(editor.children).forEach((block) => {
    const plain = block.textContent.trim();
    const heading = plain.match(/^(#{1,6})\s+(.+)$/);
    if (heading && !block.querySelector("strong,em,code,a")) {
      const replacement = document.createElement(`h${heading[1].length}`);
      replacement.textContent = heading[2];
      block.replaceWith(replacement);
    } else if (/^(?:-{3,}|\*{3,}|_{3,})$/.test(plain)) {
      block.replaceWith(document.createElement("hr"));
    }
  });
  Array.from(editor.children).forEach((block) => {
    const separator = block.textContent.trim().match(/^\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?$/);
    const headerBlock = block.previousElementSibling;
    if (!separator || !headerBlock || !headerBlock.textContent.includes("|")) return;
    const headers = headerBlock.textContent.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((cell) => cell.trim());
    const table = document.createElement("table");
    const headerRow = table.createTHead().insertRow();
    headers.forEach((value) => { const cell = document.createElement("th"); cell.textContent = value; headerRow.append(cell); });
    const bodyRow = table.createTBody().insertRow();
    headers.forEach(() => { const cell = bodyRow.insertCell(); cell.append(document.createElement("br")); });
    headerBlock.replaceWith(table);
    block.remove();
  });
  const textPosition = (root, offset) => {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      if (offset <= walker.currentNode.length) return [walker.currentNode, offset];
      offset -= walker.currentNode.length;
    }
    return [root, root.childNodes.length];
  };
  const caretBlock = () => {
    const selection = window.getSelection();
    if (!selection?.rangeCount || !editor.contains(selection.anchorNode)) return null;
    const element = selection.anchorNode.nodeType === Node.TEXT_NODE ? selection.anchorNode.parentElement : selection.anchorNode;
    const block = element.closest('p,div,h1,h2,h3,h4,h5,h6,li,blockquote,pre');
    return block && editor.contains(block) ? block : editor;
  };
  const putCaret = (node) => {
    const range = document.createRange();
    range.selectNodeContents(node);
    range.collapse(false);
    const selection = window.getSelection();
    selection.removeAllRanges(); selection.addRange(range);
  };
  const insertRawText = (value) => {
    const selection = window.getSelection();
    const range = selection.getRangeAt(0);
    const text = document.createTextNode(value);
    range.deleteContents(); range.insertNode(text);
    selection.collapse(text, text.length);
  };
  const formatMarkdownAtCaret = () => {
    const selection = window.getSelection();
    const block = caretBlock();
    if (!block || !selection.isCollapsed) return;
    const anchor = selection.anchorNode.nodeType === Node.TEXT_NODE ? selection.anchorNode.parentElement : selection.anchorNode;
    if (anchor.closest('pre,code')) return;
    const before = selection.getRangeAt(0).cloneRange();
    before.selectNodeContents(block);
    before.setEnd(selection.anchorNode, selection.anchorOffset);
    const value = before.toString();
    const prefix = value.match(/^(#{1,6})\s+(.+)$|^([-+*]|\d+\.)\s+(.+)$|^(>)\s+(.+)$/);
    if (prefix && !block.matches('h1,h2,h3,h4,h5,h6') && !(block === editor && block.querySelector('p,div,h1,h2,h3,h4,h5,h6,ul,ol,pre,blockquote'))) {
      const content = prefix[2] || prefix[4] || prefix[6];
      const prefixLength = value.length - content.length;
      const removal = document.createRange();
      removal.selectNodeContents(block);
      removal.setEnd(...textPosition(block, prefixLength));
      removal.deleteContents();
      let replacement;
      if (prefix[1]) replacement = document.createElement(`h${prefix[1].length}`);
      else if (prefix[5]) replacement = document.createElement('blockquote');
      else if (block.matches('li')) { putCaret(block); return; }
      else {
        replacement = document.createElement(/\d/.test(prefix[3]) ? 'ol' : 'ul');
        const item = document.createElement('li');
        item.append(...block.childNodes);
        replacement.append(item);
      }
      if (!replacement.matches('ul,ol')) replacement.append(...block.childNodes);
      if (block === editor) editor.replaceChildren(replacement);
      else block.replaceWith(replacement);
      putCaret(replacement.lastElementChild || replacement);
      return;
    }
    const match = value.match(/(\*\*[^*\n]+\*\*|__[^_\n]+__|~~[^~\n]+~~|`[^`\n]+`|\*[^*\n]+\*|_[^_\n]+_)$/);
    if (!match) return;
    const token = match[1];
    const previous = value[value.length - token.length - 1];
    if (previous === token[0]) return;
    const double = token.startsWith('**') || token.startsWith('__') || token.startsWith('~~');
    const tag = token.startsWith('**') || token.startsWith('__') ? 'strong' : token.startsWith('~~') ? 's' : token.startsWith('`') ? 'code' : 'em';
    const wrapper = document.createElement(tag);
    wrapper.textContent = token.slice(double ? 2 : 1, double ? -2 : -1);
    const range = selection.getRangeAt(0).cloneRange();
    range.setStart(...textPosition(block, value.length - token.length));
    range.deleteContents(); range.insertNode(wrapper);
    const next = document.createTextNode('');
    wrapper.after(next);
    selection.collapse(next, 0);
  };
  const markdownEnter = (event) => {
    if (event.key !== "Enter" || event.isComposing) return;
    const selection = window.getSelection();
    const current = caretBlock();
    if (!current) return;
    const element = selection.anchorNode.nodeType === Node.TEXT_NODE ? selection.anchorNode.parentElement : selection.anchorNode;
    const pre = element.closest('pre');
    const before = selection.getRangeAt(0).cloneRange();
    before.selectNodeContents(pre || current);
    before.setEnd(selection.anchorNode, selection.anchorOffset);
    const prefix = before.toString();
    const appendParagraph = (after) => {
      const next = document.createElement('p'); next.append(document.createElement('br'));
      if (after === editor) editor.append(next);
      else after.after(next);
      putCaret(next);
    };
    if (pre) {
      event.preventDefault();
      if (prefix.split('\n').at(-1).trim() === '```') {
        const start = prefix.lastIndexOf('\n') + 1;
        const removal = selection.getRangeAt(0).cloneRange();
        removal.setStart(...textPosition(pre, start)); removal.deleteContents();
        if (pre.lastChild?.nodeName === 'BR') pre.lastChild.remove();
        appendParagraph(pre);
      } else insertRawText('\n');
      editor.dispatchEvent(new Event('input', {bubbles:true})); return;
    }
    if (/^\s*```[\w-]*\s*$/.test(current.textContent)) {
      event.preventDefault();
      const codeBlock = document.createElement('pre');
      // A trailing break keeps an empty final preformatted line editable.
      codeBlock.append(document.createElement('br'));
      if (current === editor) editor.replaceChildren(codeBlock);
      else current.replaceWith(codeBlock);
      selection.collapse(codeBlock, 0); editor.dispatchEvent(new Event('input', {bubbles:true})); return;
    }
    if (current.matches('li') && prefix.length === current.textContent.length && selection.isCollapsed) {
      event.preventDefault();
      if (!current.textContent.trim()) { const list = current.parentElement; current.remove(); appendParagraph(list); }
      else { const next = document.createElement('li'); next.append(document.createElement('br')); current.after(next); putCaret(next); }
      editor.dispatchEvent(new Event('input', {bubbles:true})); return;
    }
    if (current.matches('p,div,h1,h2,h3,h4,h5,h6,blockquote') && prefix.length === current.textContent.length && selection.isCollapsed &&
        !/^(?:-{3,}|\*{3,}|_{3,}|\|.*\|)$/.test(current.textContent.trim())) {
      event.preventDefault(); appendParagraph(current);
      editor.dispatchEvent(new Event('input', {bubbles:true})); return;
    }
    const node = selection?.anchorNode;
    const block = node && (node.nodeType === Node.TEXT_NODE ? node.parentElement : node).closest?.("p,div,li");
    if (!block || !editor.contains(block)) return;
    const firstLine = block === editor && editor.childNodes.length === 1 && node.nodeType === Node.TEXT_NODE;
    if (block === editor && !firstLine) return;
    const line = block.textContent.trim();
    if (/^(?:-{3,}|\*{3,}|_{3,})$/.test(line)) {
      event.preventDefault();
      const rule = document.createElement("hr");
      const next = document.createElement("p");
      next.append(document.createElement("br"));
      if (firstLine) editor.replaceChildren(rule, next);
      else block.replaceWith(rule, next);
      const range = document.createRange();
      range.selectNodeContents(next);
      range.collapse(true);
      selection.removeAllRanges();
      selection.addRange(range);
      editor.dispatchEvent(new Event("input", { bubbles: true }));
      return;
    }
    const separator = line.match(/^\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?$/);
    const headerBlock = block.previousElementSibling;
    if (!separator || !headerBlock || !headerBlock.textContent.includes("|")) return;
    const cells = (value) => value.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((cell) => cell.trim());
    const headers = cells(headerBlock.textContent);
    if (!headers.length) return;
    event.preventDefault();
    const table = document.createElement("table");
    const thead = table.createTHead().insertRow();
    headers.forEach((value) => { const cell = document.createElement("th"); cell.textContent = value; thead.append(cell); });
    const bodyRow = table.createTBody().insertRow();
    headers.forEach(() => { const cell = bodyRow.insertCell(); cell.append(document.createElement("br")); });
    const next = document.createElement("p");
    next.append(document.createElement("br"));
    headerBlock.replaceWith(table);
    block.remove();
    table.after(next);
    const range = document.createRange();
    range.selectNodeContents(bodyRow.cells[0]);
    range.collapse(true);
    selection.removeAllRanges();
    selection.addRange(range);
    editor.dispatchEvent(new Event("input", { bubbles: true }));
  };
  editor.addEventListener("input", (event) => {
    const pre = caretBlock()?.closest('pre');
    if (pre && pre.lastChild?.nodeName !== 'BR') pre.append(document.createElement('br'));
    if (!editor.textContent.trim() && !editor.querySelector('hr,table') && event.inputType?.startsWith('delete')) {
      editor.replaceChildren();
      window.getSelection()?.collapse(editor, 0);
    }
    if (!event.isComposing) formatMarkdownAtCaret();
    syncEditor();
  });
  editor.addEventListener("keydown", markdownEnter);
  editor.addEventListener("compositionend", () => { formatMarkdownAtCaret(); syncEditor(); });
  editor.addEventListener("keydown", (event) => {
    if (!(event.ctrlKey || event.metaKey) || event.altKey || event.key.toLowerCase() !== "b" || event.isComposing) return;
    const selection = window.getSelection();
    if (!selection?.rangeCount || !editor.contains(selection.anchorNode) || !editor.contains(selection.focusNode)) return;
    event.preventDefault();
    if (caretBlock()?.closest('pre')) return;
    document.execCommand("bold", false, null);
    editor.dispatchEvent(new Event("input", {bubbles: true}));
  });
  window.BBMarkdown.applyHighlights(editor);
  editor.addEventListener("blur", () => { window.BBMarkdown.applyHighlights(editor); syncEditor(); });
  (toolbar?.querySelectorAll("[data-editor-command]") || []).forEach((button) => {
    button.addEventListener("mousedown", (event) => event.preventDefault());
    button.addEventListener("click", () => {
      editor.focus();
      const command = button.dataset.editorCommand;
      const value = button.dataset.editorValue || null;
      document.execCommand(command, false, value);
      syncEditor();
    });
  });
  editor.addEventListener("paste", (event) => {
    event.preventDefault();
    const source = event.clipboardData?.getData("text/plain") || "";
    const block = caretBlock();
    if (block?.closest('pre') || block?.matches('pre')) { insertRawText(source); editor.dispatchEvent(new Event('input', {bubbles:true})); }
    else document.execCommand('insertHTML', false, renderMarkdown(source));
  });
}

function highlightReviewSearch() {
  const section = document.querySelector("[data-review-search-term]");
  const term = section?.dataset.reviewSearchTerm?.trim();
  if (!term || !window.CSS?.highlights || !window.Highlight) return;
  const matches = [];
  let firstEditor = null;
  for (const editor of section.querySelectorAll("[data-review-editor], [data-review-search-content]")) {
    const nodes = [];
    const walker = document.createTreeWalker(editor, NodeFilter.SHOW_TEXT);
    let text = "";
    while (walker.nextNode()) {
      nodes.push({ node: walker.currentNode, start: text.length, end: text.length + walker.currentNode.length });
      text += walker.currentNode.textContent;
    }
    const source = text.toLocaleLowerCase();
    const needle = term.toLocaleLowerCase();
    let position = 0;
    while ((position = source.indexOf(needle, position)) !== -1 && matches.length < 200) {
      const start = nodes.find(item => item.end > position);
      const end = nodes.find(item => item.end >= position + term.length);
      if (!start || !end) break;
      const range = document.createRange();
      range.setStart(start.node, position - start.start);
      range.setEnd(end.node, position + term.length - end.start);
      matches.push(range);
      if (!firstEditor) firstEditor = editor;
      position += term.length;
    }
  }
  if (!matches.length) return;
  CSS.highlights.set("review-search-match", new Highlight(...matches));
  requestAnimationFrame(() => {
    const range = matches[0];
    const rect = range.getBoundingClientRect();
    const editorRect = firstEditor.getBoundingClientRect();
    firstEditor.scrollTop += rect.top - editorRect.top - firstEditor.clientHeight / 3;
    window.scrollBy({ top: range.getBoundingClientRect().top - Math.min(window.innerHeight / 3, 220), behavior: "instant" });
  });
}

document.addEventListener("DOMContentLoaded", () => {
  const blackboard = document.querySelector("[data-blackboard-editor]");
  if (blackboard) {
    const form = blackboard.closest("form");
    const content = form.querySelector("[data-blackboard-content]");
    const board = window.initBlackboardMarkdown(blackboard, content.value);
    const sync = () => { content.value = board.serialize(); };
    const saveButton = form.querySelector('[name="action"][value="save"]');
    const deleteButton = form.querySelector('[name="action"][value="delete"]');
    const status = form.querySelector("[data-blackboard-status]");
    const draftKey = `bblife:blackboard-draft:${form.dataset.blackboardUser}`;
    let savedContent = board.serialize();
    let saveTimer;
    let inFlight = null;
    let deleting = false;
    try {
      const draft = JSON.parse(localStorage.getItem(draftKey) || "null");
      if (draft?.content && draft.content !== savedContent) {
        board.load(draft.content);
        sync();
        status.textContent = "已恢复未保存草稿";
      } else localStorage.removeItem(draftKey);
    } catch (_) {}
    const rememberDraft = () => {
      try {
        if (board.serialize() === savedContent) localStorage.removeItem(draftKey);
        else localStorage.setItem(draftKey, JSON.stringify({ content: board.serialize() }));
      } catch (_) {}
    };
    const save = async () => {
      clearTimeout(saveTimer);
      if (deleting || inFlight || board.serialize() === savedContent) return inFlight;
      sync();
      const submittedContent = board.serialize();
      status.textContent = "保存中…";
      saveButton.disabled = true;
      inFlight = (async () => {
        try {
          const data = new FormData(form);
          data.set("action", "save");
          const response = await fetch(form.getAttribute("action"), {
            method: "POST", body: data,
            headers: { "X-Requested-With": "XMLHttpRequest" }, credentials: "same-origin",
          });
          if (!response.ok || !(await response.json()).ok) throw new Error("保存失败");
          savedContent = submittedContent;
          deleteButton.disabled = !submittedContent;
          rememberDraft();
          status.textContent = board.serialize() === savedContent ? "已自动保存" : "有新修改，保存中…";
        } catch (_) {
          status.textContent = "保存失败，草稿已保留";
        } finally {
          saveButton.disabled = false;
          inFlight = null;
          if (!deleting && board.serialize() !== savedContent && status.textContent !== "保存失败，草稿已保留") {
            saveTimer = setTimeout(save, 500);
          }
        }
      })();
      return inFlight;
    };
    const changed = () => {
      if (deleting) return;
      sync();
      rememberDraft();
      status.textContent = "未保存";
      clearTimeout(saveTimer);
      saveTimer = setTimeout(save, 2000);
    };
    blackboard.addEventListener("input", (event) => { if (!event.isComposing) changed(); });
    blackboard.addEventListener("compositionend", changed);
    window.addEventListener("pagehide", () => {
      if (deleting || inFlight || board.serialize() === savedContent) return;
      sync();
      const data = new FormData(form);
      data.set("action", "save");
      fetch(form.getAttribute("action"), { method: "POST", body: data, credentials: "same-origin", keepalive: true }).catch(() => {});
    });
    form.addEventListener("submit", async (event) => {
      if (!window.fetch) return;
      event.preventDefault();
      if (event.submitter === deleteButton) {
        deleting = true;
        clearTimeout(saveTimer);
        if (inFlight) await inFlight;
        try { localStorage.removeItem(draftKey); } catch (_) {}
        const action = document.createElement("input");
        action.type = "hidden";
        action.name = "action";
        action.value = "delete";
        form.append(action);
        form.submit();
        return;
      }
      if (inFlight) await inFlight;
      await save();
      if (board.serialize() === savedContent) status.textContent = "已保存";
    });
    if (board.serialize() !== savedContent) saveTimer = setTimeout(save, 2000);
    initBlackboardResize(blackboard);
  }

  document.querySelectorAll("[data-review-field]").forEach((field) => {
    const editor = field.querySelector("[data-review-editor]");
    const textarea = field.querySelector("textarea");
    const label = field.closest(".field").querySelector("label");
    const prefix = editor.dataset.richPrefix;
    const initialHtml = editor.dataset.reviewHtml;
    const sync = () => syncReviewEditor(editor, textarea);
    initRichTextEditor(editor, null, initialHtml, textarea.value, sync);
    if (initialHtml) textarea.value = prefix + initialHtml;
    if (label) {
      label.id = `${textarea.id}_label`;
      editor.setAttribute("aria-labelledby", label.id);
      label.addEventListener("click", (event) => {
        event.preventDefault();
        editor.focus();
      });
    }
    textarea.hidden = true;
    editor.hidden = false;
    initReviewResize(editor, textarea.dataset.reviewSize);
  });
  highlightReviewSearch();
});

function initBlackboardResize(editor) {
  const sizes = window.bblifeEditorSizes.values;
  editor.style.width = '100%';
  let manualHeight = sizes['blackboard-height'] || 0;
  let manualResize = false;
  let resizeFrame;
  const fit = () => {
    cancelAnimationFrame(resizeFrame);
    resizeFrame = requestAnimationFrame(() => {
      if (pointerStart) return;
      if (manualResize) {
        editor.style.height = `${manualHeight}px`;
        editor.style.overflowY = 'auto';
        return;
      }
      editor.style.overflowY = 'hidden';
      editor.style.height = 'auto';
      const style = getComputedStyle(editor);
      const borders = parseFloat(style.borderTopWidth) + parseFloat(style.borderBottomWidth);
      editor.style.height = `${Math.max(manualHeight, editor.scrollHeight + borders)}px`;
      editor.scrollTop = 0;
    });
  };

  let pointerStart = null;
  editor.addEventListener("pointerdown", event => {
    const box = editor.getBoundingClientRect();
    if (event.clientX < box.right - 20 || event.clientY < box.bottom - 20) return;
    pointerStart = { width: editor.offsetWidth, height: editor.offsetHeight };
  });
  document.addEventListener("pointerup", () => {
    if (!pointerStart) return;
    const changed = Math.abs(editor.offsetWidth - pointerStart.width) > 1 || Math.abs(editor.offsetHeight - pointerStart.height) > 1;
    pointerStart = null;
    if (!changed) return;
    manualHeight = editor.offsetHeight;
    manualResize = true;
    window.bblifeEditorSizes.save({'blackboard-height': manualHeight}, editor);
    fit();
  });
  new MutationObserver(fit).observe(editor, {subtree: true, childList: true, characterData: true});
  let width = editor.clientWidth;
  new ResizeObserver(() => {
    if (width !== editor.clientWidth) { width = editor.clientWidth; fit(); }
  }).observe(editor);
  fit();
}

document.addEventListener("submit", async (event) => {
  const deleteForm = event.target.closest(".dashboard-task-delete");
  if (!deleteForm || !window.fetch) return;
  event.preventDefault();
  const taskId = deleteForm.dataset.taskId;
  const button = deleteForm.querySelector("button");
  if (button) button.disabled = true;
  try {
    const response = await fetch(deleteForm.action, {
      method: "POST",
      body: new FormData(deleteForm),
      headers: { "X-Requested-With": "XMLHttpRequest" },
      credentials: "same-origin",
    });
    const result = await response.json();
    if (!response.ok || !result.ok) throw new Error("删除失败");
    document.querySelectorAll(`.dashboard-task-delete[data-task-id="${taskId}"]`).forEach((form) => {
      const row = form.closest(".task-row, .priority-item");
      if (row) row.remove();
    });
    document.querySelectorAll("[data-task-done-count]").forEach((node) => { node.textContent = result.done_count; });
    document.querySelectorAll("[data-task-count]").forEach((node) => { node.textContent = result.task_count; });
  } catch (error) {
    console.error("删除任务失败", error);
    if (button) { button.disabled = false; button.title = "删除失败，请重试"; }
  }
});

document.addEventListener("submit", (event) => {
  const form = event.target.closest(".record-query-form");
  if (!form || form.method.toLowerCase() !== "get") return;
  try {
    sessionStorage.setItem(`lifeos:query-scroll:${location.pathname}`, String(window.scrollY));
  } catch (_) {}
});

window.addEventListener("DOMContentLoaded", () => {
  const key = `lifeos:query-scroll:${location.pathname}`;
  let savedPosition;
  try {
    savedPosition = sessionStorage.getItem(key);
    sessionStorage.removeItem(key);
  } catch (_) {}
  if (savedPosition === null || savedPosition === undefined) return;
  const scrollY = Number(savedPosition);
  if (!Number.isFinite(scrollY)) return;
  window.requestAnimationFrame(() => window.scrollTo({ top: scrollY, left: 0, behavior: "instant" }));
});

document.addEventListener("submit", async (event) => {
  const form = event.target.closest(".habit-note-editor form");
  if (!form || !window.fetch) return;
  event.preventDefault();
  const card = form.closest("[data-habit-note]");
  const editor = form.closest("details");
  const textarea = form.querySelector("textarea[name=notes]");
  const button = form.querySelector("button[type=submit], button:not([type])");
  const note = card.querySelector("[data-note-text]");
  const originalText = button.textContent;
  button.disabled = true;
  button.textContent = "保存中…";
  try {
    const response = await fetch(form.getAttribute("action"), {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "XMLHttpRequest" },
      credentials: "same-origin",
    });
    const result = await response.json();
    if (!response.ok || !result.ok) throw new Error("保存失败");
    note.textContent = result.notes;
    note.hidden = !result.notes;
    button.textContent = "已保存";
    window.setTimeout(() => { button.textContent = originalText; }, 1200);
    editor.open = false;
  } catch (_) {
    button.textContent = "保存失败，请重试";
    window.setTimeout(() => { button.textContent = originalText; }, 1800);
  } finally {
    button.disabled = false;
  }
});

document.addEventListener("click", (event) => {
  const fillTimeButton = event.target.closest("[data-fill-time]");
  if (fillTimeButton) {
    const input = document.getElementById(fillTimeButton.dataset.fillTime);
    if (input) {
      const now = new Date();
      input.value = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }
    return;
  }

  const button = event.target.closest("[data-fill-template]");
  if (!button) return;
  const template = document.getElementById(button.dataset.fillTemplate);
  const container = button.closest(".field");
  const field = container?.querySelector("textarea");
  const editor = container?.querySelector("[data-review-editor]:not([hidden])");
  if (!template || !field) return;
  const normalizedLines = (text) => text.split(/\r\n?|\n/).map((line) => line.trim()).filter(Boolean);
  const existing = `\n${normalizedLines(editor ? editor.innerText : field.value).join("\n")}\n`;
  const entries = Array.from(template.content.children, (entry) => normalizedLines(entry.textContent));
  const additions = entries.filter((lines) => lines.length && !existing.includes(`\n${lines.join("\n")}\n`)).flat();
  if (!additions.length) return;
  if (editor) {
    const paragraph = document.createElement("p");
    additions.forEach((line, index) => {
      if (index) paragraph.append(document.createElement("br"));
      paragraph.append(line);
    });
    if (!editor.textContent.trim() && !editor.querySelector("hr, table")) editor.replaceChildren();
    editor.append(paragraph);
    editor.focus();
    const selection = window.getSelection();
    const range = document.createRange();
    range.selectNodeContents(paragraph);
    range.collapse(false);
    selection.removeAllRanges();
    selection.addRange(range);
    syncReviewEditor(editor, field);
    return;
  }
  field.value = [field.value.trimEnd(), ...additions].filter(Boolean).join("\n");
  field.dispatchEvent(new Event("input", { bubbles: true }));
  field.focus();
});



document.addEventListener("submit", async (event) => {
  const form = event.target.closest(".dashboard-toggle-form");
  if (!form || !window.fetch) return;
  event.preventDefault();
  const button = form.querySelector(".check");
  button.disabled = true;
  try {
    const response = await fetch(form.getAttribute("action"), {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "XMLHttpRequest" },
      credentials: "same-origin",
    });
    const result = await response.json();
    if (!response.ok || !result.ok) throw new Error("更新失败");
    if (form.classList.contains("dashboard-task-toggle")) {
      document.querySelectorAll(`.dashboard-task-toggle[data-task-id="${result.id}"]`).forEach((taskForm) => {
        const taskButton = taskForm.querySelector(".check");
        taskButton.classList.toggle("checked", result.completed);
        taskButton.textContent = result.completed ? "✓" : "";
        taskButton.setAttribute("aria-label", result.completed ? "标记为未完成" : "标记为已完成");
        const row = taskForm.closest(".task-row, .priority-item");
        const name = row?.querySelector(".task-name, strong");
        if (name) name.classList.toggle("strike", result.completed);
      });
      document.querySelectorAll("[data-task-done-count]").forEach((node) => { node.textContent = result.done_count; });
      document.querySelectorAll("[data-task-count]").forEach((node) => { node.textContent = result.task_count; });
    } else {
      button.classList.toggle("checked", result.completed);
      button.textContent = "";
      button.setAttribute("aria-pressed", String(result.completed));
      const done = document.querySelector("[data-habit-done-count]");
      if (done) done.textContent = result.done_count;
    }
  } catch (error) {
    console.error("今日状态更新失败", error);
    button.title = "更新失败，请重试";
  } finally {
    button.disabled = false;
  }
});

document.addEventListener("submit", async (event) => {
  const form = event.target.closest(".week-focus-toggle");
  if (!form || !window.fetch) return;
  event.preventDefault();
  const button = form.querySelector(".check");
  button.disabled = true;
  try {
    const response = await fetch(form.getAttribute("action"), {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "XMLHttpRequest" },
      credentials: "same-origin",
    });
    const responseText = await response.text();
    let result;
    try { result = JSON.parse(responseText); }
    catch (_) { throw new Error(`HTTP ${response.status}: ${responseText.slice(0, 120)}`); }
    if (!response.ok || !result.ok) throw new Error(`HTTP ${response.status}: ${responseText.slice(0, 120)}`);
    const row = form.closest("[data-week-focus-row]");
    const name = row.querySelector(".week-home-name");
    const state = row.querySelector(".week-home-state");
    button.classList.toggle("checked", result.completed);
    button.textContent = result.completed ? "✓" : "";
    button.setAttribute("aria-label", result.completed ? "标记为未完成" : "标记为已完成");
    name.classList.toggle("strike", result.completed);
    state.textContent = result.completed ? "✓ 已完成" : "待完成";
    document.querySelector("[data-week-count]").textContent = `${result.done_count} / ${result.task_count}`;
    const percent = result.task_count ? (result.done_count / result.task_count) * 100 : 0;
    document.querySelector("[data-week-progress]").style.width = `${percent}%`;
  } catch (error) {
    console.error("本周重点更新失败", error);
    button.title = "更新失败，请重试";
  } finally {
    button.disabled = false;
  }
});

document.addEventListener("submit", async (event) => {
  const form = event.target.closest(".dashboard-reminder-toggle");
  if (!form || !window.fetch) return;
  event.preventDefault();
  const button = form.querySelector(".check");
  button.disabled = true;
  try {
    const response = await fetch(form.getAttribute("action"), {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "XMLHttpRequest" },
      credentials: "same-origin",
    });
    const result = await response.json();
    if (!response.ok || !result.ok) throw new Error("更新失败");
    const row = form.closest("[data-reminder-row]");
    button.classList.toggle("checked", result.completed);
    button.setAttribute("aria-label", result.completed ? "标记为未完成" : "标记为已完成");
    row.querySelector(".reminder-title")?.classList.toggle("strike", result.completed);
    const state = row.querySelector(".reminder-state");
    if (state) state.textContent = result.completed ? "已完成" : state.dataset.dueLabel;
  } catch (error) {
    console.error("日历提醒更新失败", error);
    button.title = "更新失败，请重试";
  } finally {
    button.disabled = false;
  }
});
(() => {
  const dashboard = document.querySelector("[data-dashboard-layout]");
  if (dashboard) {
    const items = new Map(Array.from(dashboard.children).map((item) => [item.dataset.dashboardItem, item]));
    const visible = new Set(dashboard.dataset.dashboardVisible.split(",").filter(Boolean));
    let widths = {};
    try { widths = JSON.parse(dashboard.dataset.dashboardWidths || "{}"); } catch (_) {}
    items.forEach((item) => { item.hidden = !visible.has(item.dataset.dashboardItem); });
    items.forEach((item, key) => {
      item.classList.toggle("dashboard-size-half", widths[key] === "half");
      item.classList.toggle("dashboard-size-full", widths[key] === "full");
    });
    dashboard.dataset.dashboardOrder.split(",").forEach((key) => {
      const item = items.get(key);
      if (item) dashboard.appendChild(item);
    });
  }

  document.querySelectorAll("[data-sortable-list]").forEach((list) => {
    const field = document.getElementById(list.dataset.sortableList.replace("_order", "-order"));
    const sync = () => {
      if (field) field.value = Array.from(list.children).map((item) => item.dataset.sortableItem).join(",");
    };
    list.addEventListener("dragstart", (event) => {
      const row = event.target.closest("[data-sortable-item]");
      if (!row) return;
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", row.dataset.sortableItem);
      row.classList.add("is-dragging");
    });
    list.addEventListener("dragend", (event) => {
      const row = event.target.closest("[data-sortable-item]");
      if (row) row.classList.remove("is-dragging");
      sync();
    });
    list.addEventListener("dragover", (event) => {
      event.preventDefault();
      const dragged = list.querySelector(".is-dragging");
      const target = event.target.closest("[data-sortable-item]");
      if (!dragged || !target || dragged === target) return;
      const box = target.getBoundingClientRect();
      list.insertBefore(dragged, event.clientY < box.top + box.height / 2 ? target : target.nextElementSibling);
      sync();
    });
    sync();
  });
})();

document.addEventListener("submit", async (event) => {
  const form = event.target.closest("[data-time-block-quick-edit]");
  if (!form || !window.fetch) return;
  event.preventDefault();
  const input = form.querySelector("[data-time-block-title]");
  const buttons = form.querySelectorAll("button[type=submit], button:not([type])");
  const status = form.querySelector(".time-block-save-status");
  buttons.forEach((button) => { button.disabled = true; });
  status.textContent = "保存中…";
  try {
    const response = await fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "XMLHttpRequest" },
      credentials: "same-origin",
    });
    const result = await response.json();
    if (!response.ok || !result.ok) throw new Error(result.error || "保存失败");
    input.value = result.title;
    const row = form.closest(".time-row");
    if (row) {
      row.querySelector("[data-time-block-display-title]").textContent = result.title;
      const note = row.querySelector("[data-time-block-display-notes]");
      note.textContent = result.notes;
      note.hidden = !result.notes;
      form.querySelector("[data-time-block-notes]").value = result.notes;
      form.closest("details").open = false;
    }
    status.textContent = "已保存";
    window.setTimeout(() => { status.textContent = ""; }, 1400);
  } catch (error) {
    status.textContent = error.message || "保存失败，请重试";
  } finally {
    buttons.forEach((button) => { button.disabled = false; });
  }
});

function syncReviewEditor(editor, textarea) {
  textarea.value = editor.dataset.richPrefix + editor.innerHTML;
}

function initReviewResize(editor, sizeKey) {
  const savedHeight = window.bblifeEditorSizes.values[sizeKey];
  if (savedHeight) editor.style.height = `${savedHeight}px`;

  const wrapper = document.createElement("div");
  wrapper.className = "review-resize-wrap";
  const target = editor;
  target.parentNode.insertBefore(wrapper, target);
  wrapper.appendChild(target);

  const handle = document.createElement("button");
  handle.type = "button";
  handle.className = "review-resize-handle";
  handle.title = "拖动调整文本框高度";
  handle.setAttribute("aria-label", handle.title);
  wrapper.appendChild(handle);

  let startY = 0;
  let startHeight = 0;
  let resizing = false;
  handle.addEventListener("pointerdown", (event) => {
    event.preventDefault();
    startY = event.clientY;
    startHeight = editor.offsetHeight;
    resizing = true;
    handle.setPointerCapture(event.pointerId);
  });
  handle.addEventListener("pointermove", (event) => {
    if (!resizing) return;
    const nextHeight = Math.max(150, startHeight + event.clientY - startY);
    editor.style.height = `${nextHeight}px`;
  });
  const finishResize = () => {
    if (!resizing) return;
    resizing = false;
    const height = editor.offsetHeight;
    window.bblifeEditorSizes.save({[sizeKey]: height}, editor);
  };
  handle.addEventListener("pointerup", finishResize);
  handle.addEventListener("pointercancel", finishResize);
}
