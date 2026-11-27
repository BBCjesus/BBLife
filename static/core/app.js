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
    return output.join("") || '<p class="muted">没有可预览的内容。</p>';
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
  const formatMarkdownAtCaret = () => {
    const selection = window.getSelection();
    if (!selection?.isCollapsed || selection.anchorNode?.nodeType !== Node.TEXT_NODE || !editor.contains(selection.anchorNode)) return;
    const node = selection.anchorNode;
    const offset = selection.anchorOffset;
    const beforeCaret = node.textContent.slice(0, offset);
    const heading = beforeCaret.match(/^\s{0,3}(#{1,6})\s+(.+)$/);
    if (heading && offset === node.textContent.length) {
      node.textContent = heading[2];
      const headingRange = document.createRange();
      headingRange.selectNodeContents(node.parentElement);
      headingRange.collapse(false);
      selection.removeAllRanges();
      selection.addRange(headingRange);
      document.execCommand("formatBlock", false, `H${heading[1].length}`);
      return;
    }
    const match = beforeCaret.match(/(^|\s)(\*\*([^*\n]+)\*\*|__([^_\n]+)__|\*([^*\n]+)\*)$/);
    if (!match) return;
    const markdown = match[2];
    const content = match[3] || match[4] || match[5];
    const wrapper = document.createElement(match[5] ? "em" : "strong");
    wrapper.textContent = content;
    const start = offset - markdown.length;
    const range = document.createRange();
    range.setStart(node, start);
    range.setEnd(node, offset);
    range.deleteContents();
    range.insertNode(wrapper);
    range.setStartAfter(wrapper);
    range.collapse(true);
    selection.removeAllRanges();
    selection.addRange(range);
  };
  const markdownEnter = (event) => {
    if (event.key !== "Enter" || event.isComposing) return;
    const selection = window.getSelection();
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
    if (!event.isComposing) formatMarkdownAtCaret();
    syncEditor();
  });
  editor.addEventListener("keydown", markdownEnter);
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
    document.execCommand("insertText", false, event.clipboardData?.getData("text/plain") || "");
  });
}

function formatBlackboardHeadings(editor) {
  if (editor.childNodes.length === 1 && editor.firstChild.nodeType === Node.TEXT_NODE && /^(#{1,6})[ \t]+/.test(editor.textContent)) {
    const line = document.createElement("p");
    line.append(editor.firstChild);
    editor.append(line);
  }
  const selection = window.getSelection();
  const position = (root, offset) => {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      if (offset <= walker.currentNode.length) return [walker.currentNode, offset];
      offset -= walker.currentNode.length;
    }
    return [root, root.childNodes.length];
  };
  for (const line of Array.from(editor.children)) {
    if (!line.matches("p,div") || line.querySelector("p,div,h1,h2,h3,h4,h5,h6,ul,ol,pre,blockquote")) continue;
    const match = line.textContent.match(/^(#{1,6})[ \t]+(.+)$/);
    if (!match) continue;
    const prefixLength = match[0].length - match[2].length;
    const selected = selection?.isCollapsed && line.contains(selection.anchorNode);
    let caretOffset = 0;
    if (selected) {
      const beforeCaret = document.createRange();
      beforeCaret.selectNodeContents(line);
      beforeCaret.setEnd(selection.anchorNode, selection.anchorOffset);
      caretOffset = Math.max(0, beforeCaret.toString().length - prefixLength);
    }
    const prefix = document.createRange();
    prefix.selectNodeContents(line);
    prefix.setEnd(...position(line, prefixLength));
    prefix.deleteContents();
    const heading = document.createElement(`h${match[1].length}`);
    heading.append(...line.childNodes);
    line.replaceWith(heading);
    if (selected) selection.collapse(...position(heading, caretOffset));
  }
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
    const initial = content.value.trim();
    const isHtml = /<(?:p|div|br|strong|b|em|i|u|s|ul|ol|li|h[1-6]|blockquote|pre|code|hr|a|table|thead|tbody|tr|th|td)(?:\s|>)/i.test(initial);
    const sync = () => { content.value = blackboard.innerHTML; };
    initRichTextEditor(blackboard, null, isHtml ? initial : "", initial, sync);
    formatBlackboardHeadings(blackboard);
    const saveButton = form.querySelector('[name="action"][value="save"]');
    const deleteButton = form.querySelector('[name="action"][value="delete"]');
    const status = form.querySelector("[data-blackboard-status]");
    const draftKey = `bblife:blackboard-draft:${form.dataset.blackboardUser}`;
    let savedContent = blackboard.innerHTML;
    let saveTimer;
    let inFlight = null;
    let deleting = false;
    try {
      const draft = JSON.parse(localStorage.getItem(draftKey) || "null");
      if (draft?.content && draft.content !== savedContent) {
        blackboard.innerHTML = draft.content;
        formatBlackboardHeadings(blackboard);
        sync();
        status.textContent = "已恢复未保存草稿";
      } else localStorage.removeItem(draftKey);
    } catch (_) {}
    const rememberDraft = () => {
      try {
        if (blackboard.innerHTML === savedContent) localStorage.removeItem(draftKey);
        else localStorage.setItem(draftKey, JSON.stringify({ content: blackboard.innerHTML }));
      } catch (_) {}
    };
    const save = async () => {
      clearTimeout(saveTimer);
      if (deleting || inFlight || blackboard.innerHTML === savedContent) return inFlight;
      sync();
      const submittedContent = blackboard.innerHTML;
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
          status.textContent = blackboard.innerHTML === savedContent ? "已自动保存" : "有新修改，保存中…";
        } catch (_) {
          status.textContent = "保存失败，草稿已保留";
        } finally {
          saveButton.disabled = false;
          inFlight = null;
          if (!deleting && blackboard.innerHTML !== savedContent && status.textContent !== "保存失败，草稿已保留") {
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
    blackboard.addEventListener("keydown", (event) => {
      if (event.key !== " " || event.isComposing) return;
      const selection = window.getSelection();
      if (!selection?.isCollapsed || !blackboard.contains(selection.anchorNode)) return;
      const node = selection.anchorNode.nodeType === Node.TEXT_NODE ? selection.anchorNode.parentElement : selection.anchorNode;
      const line = node.closest("p,div");
      if (!line || (line === blackboard && blackboard.childNodes.length !== 1)) return;
      const match = line.textContent.match(/^(#{1,6})$/);
      if (!match) return;
      const tail = document.createRange();
      tail.selectNodeContents(line);
      tail.setStart(selection.anchorNode, selection.anchorOffset);
      if (tail.toString()) return;
      event.preventDefault();
      const heading = document.createElement(`h${match[1].length}`);
      heading.append(document.createElement("br"));
      if (line === blackboard) blackboard.replaceChildren(heading);
      else line.replaceWith(heading);
      const caret = document.createRange();
      caret.selectNodeContents(heading);
      caret.collapse(true);
      selection.removeAllRanges();
      selection.addRange(caret);
      blackboard.dispatchEvent(new Event("input", { bubbles: true }));
    });
    blackboard.addEventListener("input", (event) => { if (!event.isComposing) formatBlackboardHeadings(blackboard); });
    blackboard.addEventListener("input", (event) => { if (!event.isComposing) changed(); });
    blackboard.addEventListener("compositionend", () => { formatBlackboardHeadings(blackboard); changed(); });
    window.addEventListener("pagehide", () => {
      if (deleting || inFlight || blackboard.innerHTML === savedContent) return;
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
      if (blackboard.innerHTML === savedContent) status.textContent = "已保存";
    });
    if (blackboard.innerHTML !== savedContent) saveTimer = setTimeout(save, 2000);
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
    if (!editor.closest(".fat-loss-diet-columns")) initReviewResize(editor, textarea.dataset.reviewSize);
  });
  const dietColumns = document.querySelector(".fat-loss-diet-columns");
  if (dietColumns) initReviewResize(dietColumns.querySelector("[data-review-editor]"), "fat-loss-diet-columns", dietColumns);
  highlightReviewSearch();
});

function initBlackboardResize(editor) {
  const storageKey = "bblife:blackboard-size:v2";
  const legacyStorageKey = "bblife:blackboard-size:v1";

  try {
    const saved = JSON.parse(localStorage.getItem(storageKey) || localStorage.getItem(legacyStorageKey) || "null");
    if (saved && Number.isFinite(saved.width) && Number.isFinite(saved.height)) {
      if (localStorage.getItem(storageKey)) editor.style.width = `${saved.width}px`;
      editor.style.height = `${saved.height}px`;
    }
  } catch (_) {}

  let pointerStart = null;
  editor.addEventListener("pointerdown", () => {
    pointerStart = { width: editor.offsetWidth, height: editor.offsetHeight };
  });
  document.addEventListener("pointerup", () => {
    if (!pointerStart) return;
    const changed = Math.abs(editor.offsetWidth - pointerStart.width) > 1 || Math.abs(editor.offsetHeight - pointerStart.height) > 1;
    pointerStart = null;
    if (!changed) return;
    try {
      localStorage.setItem(storageKey, JSON.stringify({ width: editor.offsetWidth, height: editor.offsetHeight }));
    } catch (_) {}
  });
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
    list.addEventListener("click", (event) => {
      const button = event.target.closest("[data-move]");
      if (!button) return;
      const row = button.closest("[data-sortable-item]");
      if (button.dataset.move === "up" && row.previousElementSibling) list.insertBefore(row, row.previousElementSibling);
      if (button.dataset.move === "down" && row.nextElementSibling) list.insertBefore(row.nextElementSibling, row);
      sync();
    });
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

const syncExerciseCategories = (scope = document) => {
  const kindFields = scope.matches?.('[data-exercise-kind]')
    ? [scope]
    : [...scope.querySelectorAll('[data-exercise-kind]')];
  for (const kindField of kindFields) {
  const form = kindField.closest('form');
  const category = form?.querySelector('[data-exercise-category]');
  if (!category) continue;
  const kind = kindField.value;
  const [selectedKind, customTypeId] = kind.startsWith('custom:') ? ['custom', kind.split(':')[1]] : [kind, ''];
  const current = category.value;
  let keptCurrent = false;
  for (const option of category.options) {
    const visible = !option.dataset.kind || (
      selectedKind === 'custom'
        ? option.dataset.kind === 'custom' && option.dataset.customType === customTypeId
        : option.dataset.kind === selectedKind
    );
    option.hidden = !visible;
    option.disabled = !visible;
    if (option.value === current && visible) keptCurrent = true;
  }
  if (!keptCurrent) category.value = '';
  }
};
document.addEventListener('change', (event) => {
  if (!event.target.matches('[data-exercise-kind]')) return;
  if (event.target.value === 'create_custom') {
    const manager = document.getElementById('exercise-categories');
    const nameInput = manager?.querySelector('.custom-type-create input[name="name"]');
    if (manager) {
      manager.open = true;
      manager.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    window.setTimeout(() => nameInput?.focus(), 250);
    event.target.value = 'aerobic';
  }
  syncExerciseCategories(event.target);
});
syncExerciseCategories();

document.addEventListener("submit", async (event) => {
  const form = event.target.closest("[data-time-block-quick-edit]");
  if (!form || !window.fetch) return;
  event.preventDefault();
  const input = form.querySelector("[data-time-block-title]");
  const button = form.querySelector("button[type=submit], button:not([type])");
  const status = form.querySelector(".time-block-save-status");
  button.disabled = true;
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
    button.disabled = false;
  }
});

const healthCategoryScrollKey = 'bblife-health-category-scroll';
const healthUrl = new URL(window.location.href);
if (healthUrl.searchParams.has('manage_categories')) {
  healthUrl.searchParams.delete('manage_categories');
  window.history.replaceState({}, '', healthUrl);
}
document.addEventListener('submit', (event) => {
  if (!event.target.closest('.exercise-category-manager form')) return;
  window.sessionStorage.setItem(healthCategoryScrollKey, String(window.scrollY));
});
const savedHealthCategoryScroll = window.sessionStorage.getItem(healthCategoryScrollKey);
if (savedHealthCategoryScroll !== null) {
  window.history.scrollRestoration = 'manual';
  window.sessionStorage.removeItem(healthCategoryScrollKey);
  window.requestAnimationFrame(() => window.scrollTo(0, Number(savedHealthCategoryScroll) || 0));
}

function syncReviewEditor(editor, textarea) {
  textarea.value = editor.dataset.richPrefix + editor.innerHTML;
}

function initReviewResize(editor, sizeKey, group = null) {
  const editors = group ? Array.from(group.querySelectorAll("[data-review-editor]")) : [editor];
  const key = `bblife:review-height:${sizeKey}`;
  try {
    const savedHeight = Number(window.localStorage.getItem(key));
    if (Number.isFinite(savedHeight) && savedHeight >= 150) {
      editors.forEach((item) => { item.style.height = `${savedHeight}px`; });
    }
  } catch (_) {}

  const wrapper = document.createElement("div");
  wrapper.className = "review-resize-wrap";
  const target = group || editor;
  target.parentNode.insertBefore(wrapper, target);
  wrapper.appendChild(target);

  const handle = document.createElement("button");
  handle.type = "button";
  handle.className = "review-resize-handle";
  handle.title = group ? "拖动同时调整四栏高度" : "拖动调整文本框高度";
  handle.setAttribute("aria-label", handle.title);
  wrapper.appendChild(handle);

  let startY = 0;
  let startHeight = 0;
  let resizing = false;
  handle.addEventListener("pointerdown", (event) => {
    event.preventDefault();
    startY = event.clientY;
    startHeight = (group ? editor : wrapper).getBoundingClientRect().height;
    resizing = true;
    handle.setPointerCapture(event.pointerId);
  });
  handle.addEventListener("pointermove", (event) => {
    if (!resizing) return;
    const nextHeight = Math.max(150, startHeight + event.clientY - startY);
    editors.forEach((item) => { item.style.height = `${nextHeight}px`; });
  });
  const finishResize = () => {
    if (!resizing) return;
    resizing = false;
    const height = Math.round((group ? editor : wrapper).getBoundingClientRect().height);
    try { window.localStorage.setItem(key, String(height)); } catch (_) {}
  };
  handle.addEventListener("pointerup", finishResize);
  handle.addEventListener("pointercancel", finishResize);
}


// Save after two idle seconds; keep edits made during a pending request queued.
{
  const form = document.getElementById("fat-loss-week-form");
  const button = document.querySelector('button[form="fat-loss-week-form"]');
  if (form && button) {
    let timer, saving = false, revision = 0, changedAt = 0;
    const schedule = () => {
      clearTimeout(timer);
      timer = setTimeout(() => save(false), Math.max(0, 2000 - (Date.now() - changedAt)));
    };
    const save = async (manual) => {
      clearTimeout(timer);
      if (saving) return;
      if (!form.checkValidity()) {
        button.textContent = "请检查输入";
        if (manual) form.reportValidity();
        return;
      }
      saving = true;
      const sentRevision = revision;
      button.style.minWidth = `${button.getBoundingClientRect().width}px`;
      button.disabled = true;
      button.textContent = "保存中…";
      try {
        const response = await fetch(form.getAttribute("action"), {
          method: "POST", body: new FormData(form),
          headers: { "X-Requested-With": "XMLHttpRequest" },
        });
        if (response.redirected && new URL(response.url).pathname.includes("/accounts/login/")) {
          throw new Error("登录已失效，请在新标签页重新登录后重试；当前填写内容仍保留。");
        }
        if (!response.headers.get("content-type")?.includes("application/json")) {
          throw new Error(response.status === 403 ? "页面验证已失效，请先复制未保存内容，刷新页面后重试。" : `保存失败（${response.status}），请重试。`);
        }
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error(Object.values(data.errors || {}).flat().join("\n") || "保存失败，请重试。");
        document.querySelectorAll("[data-fat-loss-target]").forEach((item) => { item.textContent = data[item.dataset.fatLossTarget]; });
        button.textContent = sentRevision === revision ? "已保存 ✓" : "等待保存…";
        button.title = "";
      } catch (error) {
        button.textContent = "保存失败，重试";
        button.title = error.message || "保存失败，请重试。";
        if (manual) alert(button.title);
      } finally {
        saving = false;
        button.disabled = false;
        if (revision !== sentRevision) schedule();
      }
    };
    form.addEventListener("input", () => {
      revision++;
      changedAt = Date.now();
      if (!saving) button.textContent = "等待保存…";
      schedule();
    });
    form.addEventListener("submit", (event) => { event.preventDefault(); save(true); });
  }
}

{
  const form = document.getElementById("fat-loss-week-form");
  const dietField = form?.querySelector(".fat-loss-plan-diet_plan");
  dietField?.addEventListener("focusout", (event) => {
    if (event.target.matches("[data-review-editor]")) form.dispatchEvent(new Event("input", { bubbles: true }));
  });
}
