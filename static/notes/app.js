const app = document.querySelector('#app');
const status = document.querySelector('#status');
const bookDialog = document.querySelector('#book-dialog');
const categoryDialog = document.querySelector('#category-dialog');
const bookForm = document.querySelector('#book-form');
const categoryForm = document.querySelector('#category-form');
const categoryError = document.querySelector('#category-error');
const categoryDelete = document.querySelector('#category-delete');
const shelfRoot = { id: null, title: '我的书架' };
const covers = ['olive', 'plum', 'blue', 'rust', 'custom'];
const coverFonts = ['serif', 'sans', 'soft'];
const bookError = document.querySelector('#book-error');
const removeImageRow = document.querySelector('#remove-image-row');
const id = () => crypto.randomUUID();
const newPage = () => ({ id: id(), markdown: '' });

const storage = createNotesStorage(
  JSON.parse(document.querySelector('#notes-state').textContent),
  document.querySelector('#notes-storage'),
  notice
);
let data = storage.library;

let folderId = null;
let activeBook = null;
let editingBook = null;
let toastTimer;
let draggedBook = null;
let checkHeadingSelection = null;
let imageFrameObserver = null;

function notice(message, persistent = false) {
  clearTimeout(toastTimer);
  status.textContent = message;
  if (!persistent) toastTimer = setTimeout(() => { status.textContent = ''; }, 2300);
}

function save() {
  return storage.stage(data);
}

function element(tag, css, content) {
  const node = document.createElement(tag);
  if (css) node.className = css;
  if (content !== undefined) node.textContent = content;
  return node;
}

function button(label, action, css) {
  const node = element('button', css, label);
  node.type = 'button';
  node.onclick = action;
  return node;
}

function openBookDialog(book = null) {
  editingBook = book;
  bookForm.reset();
  document.querySelector('#book-heading').textContent = book ? '编辑笔记本' : '新建笔记本';
  const { title, category, cover } = bookForm.elements;
  category.replaceChildren(...[shelfRoot, ...data.categories].map(item => new Option(item.title, item.id ?? '')));
  title.value = book?.title || '';
  category.value = (book ? book.categoryId : folderId) ?? '';
  if (category.selectedIndex === -1) category.value = '';
  cover.value = book?.cover || 'olive';
  bookForm.elements.note.value = book?.note || '';
  bookForm.elements.coverColor.value = book?.coverColor || '#e9c7d3';
  bookForm.elements.coverFont.value = book?.coverFont || 'serif';
  bookForm.elements.titleColor.value = book?.titleColor || '#382f32';
  removeImageRow.hidden = !book?.coverImage;
  bookError.textContent = '';
  bookDialog.showModal();
}

function moveBook(book, destination) {
  const previousFolder = book.categoryId;
  book.categoryId = destination.id;
  if (!save()) {
    book.categoryId = previousFolder;
    return;
  }
  if (destination.id === null) showHome();
  else renderShelf();
  notice(`已移到「${destination.title}」`);
}

function reorderBook(book, target, after) {
  if (book === target) return;
  const from = data.books.indexOf(book);
  if (from < 0 || !data.books.includes(target)) return;
  data.books.splice(from, 1);
  const to = data.books.indexOf(target) + Number(after);
  data.books.splice(to, 0, book);
  if (to === from) return;
  save();
  renderShelf();
}

function allowBookDrop(target, destination) {
  target.ondragover = event => {
    if (!draggedBook) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = 'move';
    target.classList.add('drop-ready');
  };
  target.ondragleave = event => {
    if (!target.contains(event.relatedTarget)) target.classList.remove('drop-ready');
  };
  target.ondrop = event => {
    event.preventDefault();
    target.classList.remove('drop-ready');
    const book = draggedBook;
    draggedBook = null;
    if (book) moveBook(book, destination);
  };
}

function shelfContextMenu(target, anchor, actions) {
  const menu = element('div', 'book-context');
  menu.setAttribute('popover', 'auto');
  for (const [label, action, css] of actions) {
    menu.append(button(label, () => {
      menu.hidePopover();
      action();
    }, css));
  }
  target.oncontextmenu = event => {
    if (menu.contains(event.target)) return;
    event.preventDefault();
    const bounds = anchor.getBoundingClientRect();
    const x = event.clientX || bounds.left;
    const y = event.clientY || bounds.bottom;
    menu.showPopover();
    menu.style.left = `${Math.max(0, Math.min(x, document.documentElement.clientWidth - menu.offsetWidth))}px`;
    menu.style.top = `${Math.max(0, Math.min(y, document.documentElement.clientHeight - menu.offsetHeight))}px`;
    menu.firstElementChild.focus();
  };
  return menu;
}

async function deleteFolder(folder) {
  const books = data.books.filter(book => book.categoryId === folder.id);
  const detail = books.length ? `其中的 ${books.length} 本笔记会移到「我的书架」。` : '';
  if (!window.confirm(`删除文件夹「${folder.title}」？${detail}`)) return;
  if (categoryDialog.open) categoryDialog.close();
  if (folderId === folder.id) folderId = null;
  for (const book of books) book.categoryId = null;
  data.categories = data.categories.filter(item => item.id !== folder.id);
  save();
  renderShelf();
  if (await storage.flush()) notice('已删除文件夹');
}

async function deleteBook(book) {
  if (!window.confirm(`删除笔记本「${book.title}」及其中的所有页面？删除后无法撤销。`)) return;
  data.books = data.books.filter(item => item.id !== book.id);
  save();
  renderShelf();
  if (await storage.flush()) notice('已删除笔记本');
}

let editingFolder = null;

function openFolderDialog(folder = null) {
  editingFolder = folder;
  categoryForm.reset();
  categoryError.textContent = '';
  document.querySelector('#category-heading').textContent = folder ? '编辑文件夹' : '新建文件夹';
  document.querySelector('#category-save').textContent = folder ? '保存' : '创建';
  categoryForm.elements.title.value = folder?.title ?? '';
  categoryDelete.hidden = !folder;
  categoryDialog.showModal();
}

function renderShelf() {
  checkHeadingSelection = null;
  const folder = data.categories.find(item => item.id === folderId);
  const shelf = element('section', 'shelf-room');
  const heading = element('div', 'heading');
  if (folder) {
    const back = button('← 我的书架', showHome, 'shelf-back');
    allowBookDrop(back, shelfRoot);
    shelf.append(back, element('small', 'shelf-drop-hint muted', '把笔记本拖到「我的书架」可移回首页'));
  }
  heading.append(element('h1', '', folder?.title ?? shelfRoot.title));
  heading.append(folder
    ? button('编辑文件夹', () => openFolderDialog(folder))
    : button('＋ 新建文件夹', () => openFolderDialog()));
  const books = data.books.filter(book => folder
    ? book.categoryId === folder.id
    : !data.categories.some(item => item.id === book.categoryId));
  const grid = element('div', 'shelf');
  const create = button('', () => openBookDialog(), 'new-book');
  const plus = element('span', 'new-book-plus', '+');
  plus.setAttribute('aria-hidden', 'true');
  create.append(plus, element('span', '', '新建笔记本'));
  const createRow = element('div', 'shelf-create-row');
  createRow.append(create);
  shelf.append(heading, createRow);
  if (!folder) {
    const folders = element('div', 'shelf shelf-section');
    folders.setAttribute('role', 'group');
    folders.setAttribute('aria-label', '文件夹');
    for (const item of data.categories) {
      const card = element('div', 'folder-item');
      const folderCard = button('', () => {
        folderId = item.id;
        renderShelf();
        window.scrollTo(0, 0);
      }, 'folder-card');
      const icon = element('span', 'folder-icon', '✦');
      icon.setAttribute('aria-hidden', 'true');
      const count = data.books.filter(book => book.categoryId === item.id).length;
      folderCard.append(icon, element('strong', '', item.title), element('small', 'muted', `${count} 本笔记本`));
      folderCard.setAttribute('aria-label', `打开文件夹 ${item.title}，${count} 本笔记本`);
      allowBookDrop(folderCard, item);
      const edit = button('编辑', () => openFolderDialog(item), 'book-edit');
      edit.setAttribute('aria-label', `编辑文件夹 ${item.title}`);
      card.append(folderCard, edit, shelfContextMenu(card, folderCard, [
        ['编辑文件夹', () => openFolderDialog(item)],
        ['删除文件夹', () => deleteFolder(item), 'context-danger']
      ]));
      folders.append(card);
    }
    if (!data.categories.length) folders.append(element('p', 'muted shelf-empty', '还没有文件夹'));
    shelf.append(folders);
  }
  for (const book of books) {
    const card = element('article', 'book-card');
    card.ondragover = event => {
      if (!draggedBook || draggedBook === book || !books.includes(draggedBook)) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = 'move';
      const after = event.clientX >= card.getBoundingClientRect().left + card.offsetWidth / 2;
      card.classList.toggle('reorder-before', !after);
      card.classList.toggle('reorder-after', after);
    };
    card.ondragleave = event => {
      if (!card.contains(event.relatedTarget)) card.classList.remove('reorder-before', 'reorder-after');
    };
    card.ondrop = event => {
      event.preventDefault();
      const after = card.classList.contains('reorder-after');
      card.classList.remove('reorder-before', 'reorder-after');
      if (draggedBook && books.includes(draggedBook)) reorderBook(draggedBook, book, after);
      draggedBook = null;
    };
    const cover = button('', () => {
      activeBook = book;
      renderBook();
      window.scrollTo(0, 0);
    }, `book ${covers.includes(book.cover) ? book.cover : 'olive'}`);
    const actions = [];
    if (folder) actions.push(['移出当前文件夹', () => moveBook(book, shelfRoot)]);
    actions.push(['删除笔记本', () => deleteBook(book), 'context-danger']);
    card.append(shelfContextMenu(card, cover, actions));
    cover.draggable = true;
    cover.ondragstart = event => {
      draggedBook = book;
      event.dataTransfer.setData('text/plain', book.title);
      event.dataTransfer.effectAllowed = 'move';
    };
    cover.ondragend = () => {
      draggedBook = null;
      shelf.querySelectorAll('.drop-ready, .reorder-before, .reorder-after').forEach(target =>
        target.classList.remove('drop-ready', 'reorder-before', 'reorder-after'));
    };
    if (book.cover === 'custom' && book.coverColor) cover.style.backgroundColor = book.coverColor;
    const imageUrl = book.coverImage;
    if (imageUrl?.startsWith('data:image/jpeg;base64,')) {
      const image = element('img', 'cover-image');
      image.src = imageUrl;
      image.alt = '';
      image.draggable = false;
      cover.append(image);
    }
    const title = element('strong', `cover-title font-${coverFonts.includes(book.coverFont) ? book.coverFont : 'serif'}`, book.title);
    if (book.titleColor) title.style.color = book.titleColor;
    cover.append(title);
    const meta = element('div', 'book-meta');
    const edit = button('编辑', () => openBookDialog(book), 'book-edit');
    edit.setAttribute('aria-label', `编辑 ${book.title}`);
    meta.append(element('small', 'muted', `${book.pages.length} 页`), edit);
    card.append(cover, meta);
    if (book.note) card.append(element('p', 'book-note', book.note));
    grid.append(card);
  }
  grid.classList.add('shelf-section');
  grid.setAttribute('role', 'group');
  grid.setAttribute('aria-label', '笔记本');
  if (!books.length) grid.append(element('p', 'muted shelf-empty', '还没有笔记本'));
  shelf.append(grid);
  app.replaceChildren(shelf);
}

function currentPage(book) {
  return book.pages.find(page => page.id === book.lastPageId) || book.pages[0];
}

function goTo(pageId, { headingIndex = null, turn = null } = {}) {
  const previousPaper = turn && !window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ? app.querySelector('.paper-stack > .paper')?.cloneNode(true)
    : null;
  activeBook.lastPageId = pageId;
  save();
  renderBook();
  if (headingIndex === null) window.scrollTo(0, 0);
  else focusHeading(app.querySelector('.markdown-editor'), headingIndex);
  if (previousPaper) playPageTurn(previousPaper, turn);
}

function playPageTurn(previousPaper, direction) {
  const stack = app.querySelector('.paper-stack');
  const turnClass = 'turn-' + direction;
  previousPaper.className = 'paper turn-copy';
  previousPaper.inert = true;
  previousPaper.setAttribute('aria-hidden', 'true');
  stack.append(previousPaper);
  stack.classList.add(turnClass);

  const sheet = direction === 'forward' ? previousPaper : stack.firstElementChild;
  function finish(event) {
    if (event.animationName !== 'turn-paper') return;
    sheet.removeEventListener('animationend', finish);
    sheet.removeEventListener('animationcancel', finish);
    stack.classList.remove(turnClass);
    previousPaper.remove();
  }
  sheet.addEventListener('animationend', finish);
  sheet.addEventListener('animationcancel', finish);
}

function pageMarkdown(page) {
  if (typeof page.markdown === 'string') return page.markdown;
  const parts = [];
  if (page.title?.trim()) parts.push('# ' + page.title.trim());
  for (const block of page.blocks ?? []) {
    if (block.type !== 'quote') {
      if (block.text) parts.push(block.text);
      continue;
    }
    const quote = block.source ? [block.text, '— ' + block.source].filter(Boolean).join('\n') : block.text;
    if (quote) parts.push(quote.split('\n').map(line => '> ' + line).join('\n'));
  }
  return parts.join('\n\n');
}

const { parseHeading, markdownLines, appendInline, renderMarkdown } = window.BBMarkdown;

function markdownHeadings(markdown) {
  const headings = [];
  let fence = '';
  for (const line of markdownLines(markdown)) {
    const marker = line.match(/^ {0,3}(\x60{3,}|~{3,})/);
    if (marker) {
      if (!fence) fence = marker[1];
      else if (marker[1][0] === fence[0] && marker[1].length >= fence.length) fence = '';
      continue;
    }
    const heading = !fence && parseHeading(line);
    if (heading) {
      const label = element('span');
      appendInline(label, heading.title);
      headings.push({ level: heading.level, title: label.textContent });
    }
  }
  return headings;
}

const headingSelector = 'h1,h2,h3,h4,h5,h6';
const foldedOutlines = new WeakMap();

function outlineTree(headings) {
  const roots = [];
  const parents = [];
  for (const [index, heading] of headings.entries()) {
    const branch = { ...heading, index, children: [] };
    while (parents.length && parents.at(-1).level >= branch.level) parents.pop();
    const siblings = parents.at(-1)?.children ?? roots;
    siblings.push(branch);
    parents.push(branch);
  }
  return roots;
}

function renderOutlineBranch(branch, jump, folded, key, current = false) {
  const item = element('li');
  const row = element('div', 'outline-row');
  const label = button(branch.title, () => jump(branch.index), 'outline-label');
  label.title = branch.title;
  if (current) label.setAttribute('aria-current', 'page');
  if (branch.children.length) {
    const children = element('ul', 'outline-children');
    for (const child of branch.children) {
      children.append(renderOutlineBranch(child, jump, folded, key));
    }
    const branchKey = key + ':' + branch.index;
    const toggle = button('', () => {
      const wasFolded = folded.delete(branchKey);
      if (!wasFolded) folded.add(branchKey);
      setFolded(!wasFolded);
    }, 'outline-toggle');
    function setFolded(isFolded) {
      children.hidden = isFolded;
      toggle.setAttribute('aria-expanded', String(!isFolded));
      toggle.setAttribute('aria-label', (isFolded ? '展开：' : '折叠：') + branch.title);
    }
    setFolded(folded.has(branchKey));
    row.append(toggle);
    item.append(row, children);
  } else {
    item.append(row);
  }
  row.append(label);
  return item;
}

function placeCaret(node, atEnd = false) {
  const range = document.createRange();
  range.selectNodeContents(node);
  range.collapse(!atEnd);
  const selection = window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
}

function focusHeading(editor, index) {
  const heading = editor.querySelectorAll(headingSelector)[index];
  if (!heading) return;
  editor.focus({ preventScroll: true });
  heading.scrollIntoView({ block: 'center' });
  placeCaret(heading);
}

function serializeEditor(editor) {
  function imageMarkup(node) {
    const width = Number(node.dataset.width);
    const size = width >= 10 && width <= 100 ? ` "width=${width}%"` : '';
    return `![${node.alt}](attachment:${node.dataset.attachment}${size})`;
  }
  function inline(node) {
    if (node.nodeType === Node.TEXT_NODE) return node.textContent.replace(/\u00a0/g, ' ');
    const content = Array.from(node.childNodes, inline).join('');
    switch (node.tagName) {
      case 'BR': return '\n';
      case 'MARK': return '==' + content + '==' + (node.dataset.highlight && node.dataset.highlight !== 'yellow' ? '{' + node.dataset.highlight + '}' : '');
      case 'B': case 'STRONG': return content ? '**' + content + '**' : '';
      case 'I': case 'EM': return content ? '*' + content + '*' : '';
      case 'CODE': return '\x60' + content + '\x60';
      case 'A': return content === node.getAttribute('href') ? content : '[' + content + '](' + node.getAttribute('href') + ')';
      case 'IMG': return node.dataset.attachment ? '\n' + imageMarkup(node) + '\n' : '';
      default: return content;
    }
  }
  function block(node) {
    const tag = node.tagName || '';
    if ((tag === 'DIV' || tag === 'P') && !node.textContent.trim() && node.querySelector('img[data-attachment]')) {
      return Array.from(node.querySelectorAll('img[data-attachment]'), imageMarkup).join('\n');
    }
    if (tag === 'PRE') return '~~~\n' + node.textContent.replace(/\n$/, '') + '\n~~~';
    if (tag === 'HR') return '---';
    if (tag === 'BLOCKQUOTE') return blocks(node).split('\n').map(line => '> ' + line).join('\n');
    if (tag === 'UL' || tag === 'OL') {
      return Array.from(node.children, (item, i) =>
        (tag === 'UL' ? '- ' : (node.start + i) + '. ') + inline(item).trimEnd()
      ).join('\n');
    }
    if (tag === 'DIV' && node.querySelector('div,p,' + headingSelector)) return blocks(node);
    const content = inline(node).replace(/\n$/, '');
    if (/^H[1-6]$/.test(tag) && !node.hasAttribute('data-heading-source') && content.trim()) {
      return '#'.repeat(Number(tag[1])) + ' ' + content.trim();
    }
    return content;
  }
  function blocks(node) {
    const lines = [];
    let pending = '';
    for (const child of node.childNodes) {
      if (child.tagName === 'IMG' && child.dataset.attachment) {
        if (pending) lines.push(pending.replace(/\n$/, ''));
        pending = '';
        lines.push(imageMarkup(child));
        continue;
      }
      if (!/^(DIV|P|H[1-6]|UL|OL|PRE|BLOCKQUOTE|HR)$/.test(child.tagName || '')) {
        pending += inline(child);
        continue;
      }
      if (pending) lines.push(pending.replace(/\n$/, ''));
      pending = '';
      lines.push(block(child));
    }
    if (pending) lines.push(pending.replace(/\n$/, ''));
    return lines.join('\n');
  }
  return blocks(editor);
}

function pastedHtmlMarkdown(html) {
  const source = new DOMParser().parseFromString(html, 'text/html');
  const safe = element('div');
  const allowed = new Set(['P', 'DIV', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6', 'UL', 'OL', 'LI', 'BLOCKQUOTE', 'PRE', 'HR', 'BR', 'STRONG', 'EM', 'CODE', 'A', 'MARK']);
  const excluded = new Set(['SCRIPT', 'STYLE', 'TEMPLATE', 'SVG', 'MATH', 'IFRAME', 'OBJECT', 'EMBED', 'IMG']);

  function clean(node) {
    if (node.nodeType === Node.TEXT_NODE) {
      return !node.textContent.trim() && /[\r\n]/.test(node.textContent)
        ? null : document.createTextNode(node.textContent);
    }
    if (node.nodeType !== Node.ELEMENT_NODE || excluded.has(node.tagName)) return null;
    let tag = { B: 'STRONG', I: 'EM' }[node.tagName] ?? node.tagName;
    if (tag === 'SPAN') {
      if (/^(bold|bolder|[6-9]00)$/.test(node.style.fontWeight)) tag = 'STRONG';
      else if (/^(italic|oblique)$/.test(node.style.fontStyle)) tag = 'EM';
    }
    const href = tag === 'A' && node.getAttribute('href')?.trim();
    const safeTag = tag === 'A' && !/^https?:\/\/[^\s)]+$/i.test(href ?? '') ? '' : tag;
    const result = allowed.has(safeTag) ? element(safeTag.toLowerCase()) : document.createDocumentFragment();
    if (tag === 'MARK') result.dataset.highlight = ['yellow', 'green', 'blue', 'pink'].includes(node.dataset.highlight) ? node.dataset.highlight : 'yellow';
    if (tag === 'A') {
      if (safeTag) result.href = href;
    }
    if (tag === 'OL' && Number.isInteger(Number(node.getAttribute('start')))) {
      result.start = Math.max(1, Number(node.getAttribute('start')));
    }
    if (tag === 'PRE') {
      result.textContent = node.textContent;
      return result;
    }
    for (const child of node.childNodes) {
      const cleaned = clean(child);
      if (cleaned) result.append(cleaned);
    }
    return result;
  }

  for (const child of source.body.childNodes) {
    const cleaned = clean(child);
    if (cleaned) safe.append(cleaned);
  }
  return serializeEditor(safe);
}

function editableParagraph(editor, selection) {
  if (!selection?.isCollapsed || !editor.contains(selection.anchorNode)) return null;
  const anchor = selection.anchorNode;
  const line = (anchor.nodeType === Node.ELEMENT_NODE ? anchor : anchor.parentElement).closest('div,p');
  if (!line || !editor.contains(line) || line.closest('blockquote,pre,li,' + headingSelector)) return null;
  if (line.querySelector('div,p,blockquote,pre,ul,ol,br:not(:last-child),' + headingSelector)) return null;
  return line;
}

function positionInText(node, offset) {
  const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const text = walker.currentNode;
    if (offset <= text.length) return [text, offset];
    offset -= text.length;
  }
  return [node, node.childNodes.length];
}

function textOffset(node, container, offset) {
  const range = document.createRange();
  range.selectNodeContents(node);
  range.setEnd(container, offset);
  return range.toString().length;
}

function renderHeadingLine(editor, line, heading) {
  const prefixLength = heading?.prefixLength ?? 0;
  if (prefixLength) {
    const range = document.createRange();
    range.selectNodeContents(line);
    range.setEnd(...positionInText(line, prefixLength));
    range.deleteContents();
  }
  const formatted = element(heading ? 'h' + heading.level : 'p');
  formatted.append(...line.childNodes);
  if (!formatted.hasChildNodes()) formatted.append(element('br'));
  if (line === editor) editor.replaceChildren(formatted);
  else line.replaceWith(formatted);
  return formatted;
}

function formatEditedHeading(editor) {
  const selection = window.getSelection();
  const line = editableParagraph(editor, selection);
  const heading = line && parseHeading(line.textContent);
  if (!heading) return;

  const caretOffset = Math.max(0, textOffset(line, selection.anchorNode, selection.anchorOffset) - heading.prefixLength);
  const formatted = renderHeadingLine(editor, line, heading);
  selection.collapse(...positionInText(formatted, caretOffset));
}

function formatHorizontalRule(editor, minimum = 4) {
  const selection = window.getSelection();
  const line = editableParagraph(editor, selection);
  if (!line || !(minimum === 3 ? /^ {0,3}-{3,}\s*$/ : /^ {0,3}-{4,}\s*$/).test(line.textContent)) return false;
  const rule = element('hr');
  const next = element('div');
  next.append(element('br'));
  if (line === editor) editor.replaceChildren(rule, next);
  else line.replaceWith(rule, next);
  placeCaret(next);
  return true;
}

function convertHeadingShortcut(editor, event) {
  if (event.isComposing || (event.key !== ' ' && event.key !== 'Enter')) return;
  const selection = window.getSelection();
  const line = editableParagraph(editor, selection);
  if (!line) return;
  const anchor = selection.anchorNode;
  const prefix = line.textContent.match(/^(#{1,6})$/);
  const heading = event.key === 'Enter' && parseHeading(line.textContent);
  if (!prefix && !heading) return;
  const tail = document.createRange();
  tail.selectNodeContents(line);
  tail.setStart(anchor, selection.anchorOffset);
  if (tail.toString()) return;
  const formatted = element('h' + (heading ? heading.level : prefix[1].length), '', heading ? heading.title : '');
  if (!formatted.textContent) formatted.append(element('br'));
  if (line === editor) editor.replaceChildren(formatted);
  else line.replaceWith(formatted);
  if (event.key === 'Enter') {
    event.preventDefault();
    const paragraph = element('div');
    paragraph.append(element('br'));
    formatted.after(paragraph);
    placeCaret(paragraph);
  } else {
    event.preventDefault();
    placeCaret(formatted);
  }
  editor.dispatchEvent(new Event('input', { bubbles: true }));
}

function renderBook() {
  checkHeadingSelection = null;
  imageFrameObserver?.disconnect();
  const book = activeBook;
  const page = currentPage(book);
  const index = book.pages.indexOf(page);
  const layout = element('div', 'layout');
  const directory = element('nav', 'outline');
  directory.setAttribute('aria-label', '页目录');
  const editor = element('section', 'editor');
  const toolbar = element('div', 'toolbar');
  toolbar.append(button(folderId ? '← 返回文件夹' : '← 返回书架', closeBook), element('strong', '', book.title), button('编辑本子', () => openBookDialog(book)));
  const stack = element('div', 'paper-stack');
  const paper = element('article', 'paper');
  stack.append(paper);
  const writing = element('div', 'markdown-editor');
  writing.contentEditable = 'true';
  writing.setAttribute('role', 'textbox');
  writing.setAttribute('aria-multiline', 'true');
  writing.setAttribute('aria-label', '笔记正文');
  renderMarkdown(writing, pageMarkdown(page), page.images);
  const imageFrame = element('div', 'image-resize-frame');
  imageFrame.hidden = true;
  let selectedImage = null;
  const positionImageFrame = () => {
    if (!selectedImage?.isConnected || !paper.isConnected) {
      imageFrame.hidden = true;
      return;
    }
    const imageRect = selectedImage.getBoundingClientRect();
    const paperRect = paper.getBoundingClientRect();
    imageFrame.style.left = `${imageRect.left - paperRect.left - paper.clientLeft}px`;
    imageFrame.style.top = `${imageRect.top - paperRect.top - paper.clientTop}px`;
    imageFrame.style.width = `${imageRect.width}px`;
    imageFrame.style.height = `${imageRect.height}px`;
    imageFrame.hidden = false;
  };
  imageFrameObserver = new ResizeObserver(positionImageFrame);
  imageFrameObserver.observe(writing);
  const selectImage = image => {
    if (selectedImage) imageFrameObserver.unobserve(selectedImage);
    selectedImage = image && writing.contains(image) ? image : null;
    if (selectedImage) imageFrameObserver.observe(selectedImage);
    positionImageFrame();
  };
  for (const corner of ['nw', 'ne', 'sw', 'se']) {
    const handle = element('button', `image-resize-handle image-resize-${corner}`);
    handle.type = 'button';
    handle.setAttribute('aria-label', '拖动调整图片大小');
    handle.addEventListener('pointerdown', event => {
      if (!selectedImage?.isConnected) return;
      event.preventDefault();
      event.stopPropagation();
      const picture = selectedImage;
      const bounds = picture.getBoundingClientRect();
      const startX = event.clientX;
      const startY = event.clientY;
      const aspect = bounds.width / bounds.height;
      const horizontal = corner.endsWith('w') ? -1 : 1;
      const vertical = corner.startsWith('n') ? -1 : 1;
      let changed = false;
      handle.setPointerCapture(event.pointerId);
      const move = update => {
        const dx = (update.clientX - startX) * horizontal;
        const dy = (update.clientY - startY) * vertical * aspect;
        const delta = Math.abs(dx) >= Math.abs(dy) ? dx : dy;
        const pixels = Math.max(80, Math.min(writing.clientWidth, bounds.width + delta));
        const width = Math.max(10, Math.min(100, Math.round(pixels / writing.clientWidth * 100)));
        if (picture.dataset.width === String(width)) return;
        picture.dataset.width = String(width);
        picture.style.width = width === 100 ? '100%' : `calc(${width}% - .4rem)`;
        changed = true;
        positionImageFrame();
      };
      const finish = () => {
        handle.removeEventListener('pointermove', move);
        handle.removeEventListener('pointerup', finish);
        handle.removeEventListener('pointercancel', finish);
        if (changed) persist();
      };
      handle.addEventListener('pointermove', move);
      handle.addEventListener('pointerup', finish);
      handle.addEventListener('pointercancel', finish);
    });
    imageFrame.append(handle);
  }
  writing.addEventListener('pointerdown', event => {
    if (event.target.closest('img[data-attachment]')) event.preventDefault();
  });
  writing.addEventListener('click', event => {
    const image = event.target.closest('img[data-attachment]');
    selectImage(image);
  });

  let folded = foldedOutlines.get(book);
  if (!folded) {
    folded = new Set();
    foldedOutlines.set(book, folded);
  }
  let draggedPage = null;
  function movePage(source, target, after) {
    const from = book.pages.indexOf(source);
    if (from < 0 || source === target) return;
    page.markdown = serializeEditor(writing);
    const previous = book.pages.slice();
    book.pages.splice(from, 1);
    const to = book.pages.indexOf(target) + Number(after);
    book.pages.splice(to, 0, source);
    if (to === from) return;
    if (!save()) book.pages = previous;
    renderBook();
  }
  let outlineKey;
  function updateOutline() {
    const outline = book.pages.map(item => markdownHeadings(pageMarkdown(item)));
    const nextKey = JSON.stringify(outline);
    if (outlineKey === nextKey) return;
    outlineKey = nextKey;
    const scrollTop = directory.scrollTop;
    const contents = element('div', 'outline-pages');
    book.pages.forEach((item, pageIndex) => {
      const roots = outlineTree(outline[pageIndex]);
      if (!roots.length) roots.push({ title: '第 ' + (pageIndex + 1) + ' 页', index: null, children: [] });
      const group = element('ul', 'outline-page');
      const jump = headingIndex => {
        if (item === page && headingIndex !== null) focusHeading(writing, headingIndex);
        else goTo(item.id, { headingIndex });
      };
      for (const [rootIndex, branch] of roots.entries()) {
        group.append(renderOutlineBranch(branch, jump, folded, item.id, item === page && rootIndex === 0));
      }
      const handle = element('button', 'outline-page-grip', '⋮⋮');
      handle.type = 'button';
      handle.draggable = true;
      handle.title = '拖动调整页面顺序';
      handle.setAttribute('aria-label', `拖动调整第 ${pageIndex + 1} 页顺序`);
      handle.ondragstart = event => {
        draggedPage = item;
        event.dataTransfer.setData('text/plain', item.id);
        event.dataTransfer.effectAllowed = 'move';
      };
      handle.ondragend = () => {
        draggedPage = null;
        directory.querySelectorAll('.reorder-before, .reorder-after').forEach(node =>
          node.classList.remove('reorder-before', 'reorder-after'));
      };
      group.firstElementChild.querySelector('.outline-row').append(handle);
      group.ondragover = event => {
        if (!draggedPage || draggedPage === item) return;
        event.preventDefault();
        event.dataTransfer.dropEffect = 'move';
        const after = event.clientY >= group.getBoundingClientRect().top + group.offsetHeight / 2;
        group.classList.toggle('reorder-before', !after);
        group.classList.toggle('reorder-after', after);
      };
      group.ondragleave = event => {
        if (!group.contains(event.relatedTarget)) group.classList.remove('reorder-before', 'reorder-after');
      };
      group.ondrop = event => {
        if (!draggedPage || draggedPage === item) return;
        event.preventDefault();
        const after = group.classList.contains('reorder-after');
        const source = draggedPage;
        draggedPage = null;
        group.classList.remove('reorder-before', 'reorder-after');
        movePage(source, item, after);
      };
      contents.append(group);
    });
    directory.replaceChildren(element('h2', '', '页目录'), contents);
    directory.scrollTop = scrollTop;
  }
  updateOutline();

  const persist = () => {
    page.markdown = serializeEditor(writing);
    updateOutline();
    return save();
  };

  let headingSource = null;
  function closeHeadingSource(keepSelection = false) {
    if (!headingSource) return;
    const line = headingSource;
    headingSource = null;
    checkHeadingSelection = null;
    if (!writing.contains(line)) return;

    const heading = parseHeading(line.textContent);
    const prefixLength = heading?.prefixLength ?? 0;
    const selection = window.getSelection();
    const keep = keepSelection && line.contains(selection.anchorNode) && line.contains(selection.focusNode);
    const anchor = keep ? Math.max(0, textOffset(line, selection.anchorNode, selection.anchorOffset) - prefixLength) : 0;
    const focus = keep ? Math.max(0, textOffset(line, selection.focusNode, selection.focusOffset) - prefixLength) : 0;
    const formatted = renderHeadingLine(writing, line, heading);
    if (keep) selection.setBaseAndExtent(...positionInText(formatted, anchor), ...positionInText(formatted, focus));
    persist();
  }

  writing.onclick = event => {
    const line = event.target.closest(headingSelector);
    const selection = window.getSelection();
    if (!line || line === headingSource || !writing.contains(line)
        || !selection?.isCollapsed || !line.contains(selection.anchorNode)) return;
    closeHeadingSource();
    const offset = textOffset(line, selection.anchorNode, selection.anchorOffset);
    const marker = '#'.repeat(Number(line.tagName[1])) + ' ';
    headingSource = line;
    line.setAttribute('data-heading-source', '');
    line.prepend(document.createTextNode(marker));
    selection.collapse(...positionInText(line, offset + marker.length));
    checkHeadingSelection = () => {
      const current = window.getSelection();
      if (!headingSource.contains(current.anchorNode) && !headingSource.contains(current.focusNode)) closeHeadingSource();
    };
  };
  writing.onblur = () => {
    closeHeadingSource();
    renderMarkdown(writing, page.markdown, page.images);
  };
  const editorRange = () => {
    const selection = window.getSelection();
    return selection?.rangeCount && writing.contains(selection.anchorNode)
      ? selection.getRangeAt(0).cloneRange() : null;
  };
  const insertImages = async (files, range) => {
    if (!range) {
      range = document.createRange();
      range.selectNodeContents(writing);
      range.collapse(false);
    }
    const additions = {};
    try {
      for (const file of files) additions[id()] = await readImage(file, 1400);
    } catch (error) {
      notice(error.message);
      return;
    }
    if (!writing.isConnected || !writing.contains(range.commonAncestorContainer)) return;
    const fragment = element('div');
    const references = Object.keys(additions).map(key => '![图片](attachment:' + key + ')').join('\n');
    renderMarkdown(fragment, references, additions);
    const selection = window.getSelection();
    const nextImages = { ...page.images, ...additions };
    writing.focus({ preventScroll: true });
    selection.removeAllRanges();
    selection.addRange(range);
    page.images = nextImages;
    document.execCommand('insertHTML', false, fragment.innerHTML);
    persist();
  };
  const pageActions = element('div', 'page-actions');
  const imageInput = element('input');
  imageInput.type = 'file';
  imageInput.accept = 'image/jpeg,image/png,image/webp,image/gif';
  imageInput.multiple = true;
  imageInput.hidden = true;
  let imageRange = null;
  const imageButton = button('插入图片', () => {
    closeHeadingSource(true);
    imageRange ??= editorRange();
    imageInput.click();
  });
  imageButton.addEventListener('pointerdown', () => {
    closeHeadingSource(true);
    imageRange = editorRange();
  });
  imageInput.onchange = () => {
    const files = Array.from(imageInput.files ?? []);
    imageInput.value = '';
    const range = imageRange;
    imageRange = null;
    if (files.length) insertImages(files, range);
  };
  pageActions.append(imageButton, imageInput);
  pageActions.append(button('删除此页', async () => {
    const onlyPage = book.pages.length === 1;
    const warning = onlyPage
      ? '删除此页的内容？笔记本会保留一张空白页。删除后无法撤销。'
      : `删除第 ${index + 1} 页？删除后无法撤销。`;
    if (!window.confirm(warning)) return;
    if (onlyPage) book.pages = [newPage()];
    else book.pages.splice(index, 1);
    book.lastPageId = book.pages[Math.min(index, book.pages.length - 1)].id;
    save();
    renderBook();
    if (await storage.flush()) notice('已删除页面');
  }, 'page-delete'), button('保存', async () => {
    persist();
    if (await storage.flush()) notice('已保存到 BB Life');
  }, 'primary'));
  toolbar.append(pageActions);
  const finishInput = () => {
    formatHorizontalRule(writing);
    formatEditedHeading(writing);
    persist();
    positionImageFrame();
  };
  writing.oninput = event => {
    if (!event.isComposing) finishInput();
  };
  writing.addEventListener('compositionend', finishInput);
  writing.addEventListener('blur', () => { window.BBMarkdown.applyHighlights(writing); persist(); });
  writing.onkeydown = event => {
    if (event.key === 'Enter' && !event.isComposing && formatHorizontalRule(writing, 3)) {
      event.preventDefault();
      persist();
      return;
    }
    if (event.key === 'Tab' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      document.execCommand('insertText', false, '\t');
      persist();
      return;
    }
    if ((event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === 'b') {
      const selection = window.getSelection();
      if (selection && !selection.isCollapsed && writing.contains(selection.anchorNode) && writing.contains(selection.focusNode)) {
        event.preventDefault();
        document.execCommand('bold');
        persist();
      }
      return;
    }
    if (event.key === 'Enter' && !event.isComposing) closeHeadingSource(true);
    convertHeadingShortcut(writing, event);
  };
  writing.onpaste = async event => {
    event.preventDefault();
    closeHeadingSource(true);
    const clipboard = event.clipboardData;
    const files = Array.from(clipboard?.files ?? []).filter(file => file.type.startsWith('image/'));
    if (!files.length) {
      const html = clipboard?.getData('text/html');
      const plain = (html && pastedHtmlMarkdown(html)) || clipboard?.getData('text/plain');
      if (!plain) return;
      const fragment = element('div');
      renderMarkdown(fragment, plain);
      const selection = window.getSelection();
      if (selection?.isCollapsed && writing.contains(selection.anchorNode)) {
        const anchor = selection.anchorNode;
        const heading = (anchor.nodeType === Node.ELEMENT_NODE ? anchor : anchor.parentElement).closest(headingSelector);
        if (heading && heading.tagName === fragment.firstElementChild?.tagName) {
          const tail = document.createRange();
          tail.selectNodeContents(heading);
          tail.setStart(anchor, selection.anchorOffset);
          // Chromium merges headings of the same level when pasting at the end of one.
          if (!tail.toString()) document.execCommand('insertParagraph');
        }
      }
      document.execCommand('insertHTML', false, fragment.innerHTML);
      persist();
      return;
    }
    await insertImages(files, editorRange());
  };
  paper.append(writing, imageFrame);
  const pager = element('div', 'pager');
  const prev = button('‹ 上一页', () => goTo(book.pages[index - 1].id, { turn: 'backward' }));
  const next = button('下一页 ›', () => goTo(book.pages[index + 1].id, { turn: 'forward' }));
  prev.disabled = index === 0;
  next.disabled = index === book.pages.length - 1;
  pager.append(prev, element('span', 'muted', `${index + 1} / ${book.pages.length} 页`), next, button('＋ 新页', () => {
    const added = newPage();
    book.pages.push(added);
    goTo(added.id, { turn: 'forward' });
  }, 'primary'));
  editor.append(toolbar, stack, pager);
  layout.append(directory, editor);
  app.replaceChildren(layout);
}

function showHome() {
  folderId = null;
  closeBook();
}

function closeBook() {
  imageFrameObserver?.disconnect();
  activeBook = null;
  renderShelf();
  window.scrollTo(0, 0);
}

async function readImage(file, maxSize) {
  if (file.size > 15 * 1024 * 1024) throw new Error('请选择 15 MB 以内的图片。');
  const url = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    const scale = Math.min(1, maxSize / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
    canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
    const context = canvas.getContext('2d');
    context.fillStyle = '#fff';
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', .78);
  } catch {
    throw new Error('无法读取图片，请选择 JPG、PNG、WebP 或 GIF。');
  } finally {
    URL.revokeObjectURL(url);
  }
}

bookForm.onsubmit = async (event) => {
  event.preventDefault();
  const fields = new FormData(bookForm);
  const title = fields.get('title').trim();
  if (!title) {
    bookForm.elements.title.value = '';
    bookForm.elements.title.reportValidity();
    return;
  }
  const categoryId = fields.get('category') || null;
  const cover = covers.includes(fields.get('cover')) ? fields.get('cover') : 'olive';
  let coverImage = fields.has('removeImage') ? '' : editingBook?.coverImage || '';
  const file = fields.get('image');
  bookError.textContent = '';
  if (file?.size) {
    const submit = bookForm.querySelector('.primary');
    const cancel = bookForm.querySelector('[data-close]');
    submit.disabled = cancel.disabled = true;
    bookDialog.oncancel = event => event.preventDefault();
    try {
      coverImage = await readImage(file, 600);
    } catch (error) {
      bookError.textContent = error.message;
      return;
    } finally {
      submit.disabled = cancel.disabled = false;
      bookDialog.oncancel = null;
    }
  }
  const details = {
    title, categoryId, cover, coverImage,
    note: fields.get('note').trim(),
    coverColor: fields.get('coverColor'),
    coverFont: fields.get('coverFont'),
    titleColor: fields.get('titleColor')
  };
  if (editingBook) {
    Object.assign(editingBook, details);
  } else {
    const page = newPage();
    data.books.push({ ...details, id: id(), lastPageId: page.id, pages: [page] });
  }
  folderId = categoryId;
  save();
  bookDialog.close();
  if (activeBook) renderBook();
  else renderShelf();
};

categoryForm.onsubmit = (event) => {
  event.preventDefault();
  const title = categoryForm.elements.title.value.trim();
  if (!title) {
    categoryError.textContent = '请输入文件夹名称。';
    return;
  }
  if (data.categories.some(item => item !== editingFolder && item.title === title)) {
    categoryError.textContent = '这个文件夹已存在。';
    return;
  }
  if (editingFolder) editingFolder.title = title;
  else data.categories.push({ id: id(), title });
  save();
  categoryDialog.close();
  renderShelf();
};

categoryDelete.onclick = async () => {
  if (!editingFolder) return;
  await deleteFolder(editingFolder);
};

document.querySelectorAll('[data-close]').forEach(node => {
  node.onclick = () => document.getElementById(node.dataset.close).close();
});
document.querySelector('#home').onclick = showHome;
const backupFile = document.querySelector('#backup-file');
const importButton = document.querySelector('#import');
importButton.onclick = () => backupFile.click();
backupFile.onchange = async () => {
  const file = backupFile.files[0];
  backupFile.value = '';
  if (!file) return;
  app.inert = true;
  importButton.disabled = true;
  try {
    if (file.size > 16 * 1024 * 1024) throw new Error('备份文件太大，无法导入。');
    let backup;
    try {
      backup = JSON.parse(await file.text());
    } catch {
      throw new Error('请选择 BB NOTES 导出的 JSON 备份。');
    }
    const result = await storage.importBackup(backup);
    if (!result) return;
    data = result.library;
    showHome();
    notice(result.imported ? '已导入 ' + result.imported + ' 本笔记本' : '没有新增笔记本');
  } catch (error) {
    notice(error.message, true);
  } finally {
    app.inert = false;
    importButton.disabled = false;
  }
};
bookForm.elements.coverColor.oninput = () => {
  bookForm.elements.cover.value = 'custom';
};
document.querySelector('#export').onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
  const download = element('a');
  download.href = url;
  download.download = `notebook-${new Date().toISOString().slice(0, 10)}.json`;
  download.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

document.addEventListener('selectionchange', () => checkHeadingSelection?.());
renderShelf();
storage.resume();
