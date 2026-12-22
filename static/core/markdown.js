(() => {
function element(tag, css, content) {
  const node = document.createElement(tag);
  if (css) node.className = css;
  if (content !== undefined) node.textContent = content;
  return node;
}

function parseHeading(line) {
  const match = line.trimEnd().match(/^( {0,3}(#{1,6})[^\S\r\n]+)(\S.*)$/);
  if (!match) return null;
  return { level: match[2].length, title: match[3].replace(/\s+#+$/, ''), prefixLength: match[1].length };
}

function markdownLines(markdown) {
  return markdown.replace(/^\uFEFF/, '').split(/\r\n?|\n|\u2028|\u2029/);
}

function appendInline(node, line) {
  const tokens = /(~~[^~\n]+~~|==[^=\n]+==(?:\{[a-z]+\})?|__[^_]+__|_[^_]+_|\*\*\*.+?\*\*\*|\*\*.+?\*\*|\*[^*]+\*|\x60[^\x60]+\x60|\[[^\]]+\]\(https?:\/\/[^\s)]+\)|https?:\/\/[^\s<>]+)/g;
  for (const part of line.split(tokens)) {
    if (part.startsWith('~~') && part.endsWith('~~') && part.length > 4) { const strike = element('s'); appendInline(strike, part.slice(2, -2)); node.append(strike); continue; }
    const highlight = part.match(/^==([^=\n]+)==(?:\{(yellow|red|green|blue|pink)\})?$/);
    if (highlight) {
      const mark = element('mark');
      mark.dataset.highlight = highlight[2] || 'yellow';
      appendInline(mark, highlight[1]);
      node.append(mark);
      continue;
    }
    const link = part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
    if (link || /^https?:\/\//.test(part)) {
      const anchor = element('a', '', link ? link[1] : part);
      anchor.href = link ? link[2] : part;
      anchor.target = '_blank';
      anchor.rel = 'noopener noreferrer';
      node.append(anchor);
    } else if (part.startsWith('***') && part.endsWith('***') && part.length > 6) {
      const strong = element('strong');
      const emphasis = element('em');
      appendInline(emphasis, part.slice(3, -3));
      strong.append(emphasis);
      node.append(strong);
    } else if (part.startsWith('__') && part.endsWith('__') && part.length > 4) {
      const strong = element('strong'); appendInline(strong, part.slice(2, -2)); node.append(strong);
    } else if (part.startsWith('_') && part.endsWith('_') && part.length > 2) {
      const emphasis = element('em'); appendInline(emphasis, part.slice(1, -1)); node.append(emphasis);
    } else if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      const strong = element('strong');
      appendInline(strong, part.slice(2, -2));
      node.append(strong);
    } else if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      const emphasis = element('em');
      appendInline(emphasis, part.slice(1, -1));
      node.append(emphasis);
    } else if (/^\x60[^\x60]+\x60$/.test(part)) {
      node.append(element('code', '', part.slice(1, -1)));
    } else {
      node.append(document.createTextNode(part));
    }
  }
}

function renderMarkdown(container, markdown, images) {
  container.replaceChildren();
  let list = null;
  let quote = null;
  let code = null;
  let fence = '';
  for (const line of markdownLines(markdown)) {
    const marker = line.match(/^ {0,3}(\x60{3,}|~{3,})/);
    if (code) {
      if (marker && marker[1][0] === fence[0] && marker[1].length >= fence.length) code = null;
      else code.textContent += line + '\n';
      continue;
    }
    const item = line.match(/^ {0,3}([-+*]|\d+\.)\s+(.+)$/);
    const quotation = line.match(/^ {0,3}>\s?(.*)$/);
    if (!item) list = null;
    if (!quotation) quote = null;
    if (marker) {
      fence = marker[1];
      code = element('pre');
      container.append(code);
      continue;
    }
    if (/^ {0,3}-{3,}\s*$/.test(line)) {
      list = quote = null;
      container.append(element('hr'));
      continue;
    }
    const image = line.match(/^!\[([^\]]*)\]\(attachment:([\w-]+)(?: "width=(\d{1,3})%")?\)$/);
    const source = image && images?.[image[2]];
    if (typeof source === 'string' && /^data:image\/(?:jpeg|png);base64,/.test(source)) {
      const picture = element('img');
      picture.src = source;
      picture.alt = image[1];
      picture.dataset.attachment = image[2];
      if (Number(image[3]) >= 10 && Number(image[3]) <= 100) {
        picture.dataset.width = image[3];
        picture.style.width = image[3] === '100' ? '100%' : `calc(${image[3]}% - .4rem)`;
      }
      container.append(picture);
      continue;
    }
    if (item) {
      const tag = item[1].endsWith('.') ? 'OL' : 'UL';
      if (list?.tagName !== tag) {
        list = element(tag.toLowerCase());
        if (tag === 'OL') list.start = Number.parseInt(item[1], 10);
        container.append(list);
      }
      const entry = element('li');
      appendInline(entry, item[2]);
      list.append(entry);
      continue;
    }
    const heading = parseHeading(line);
    if (quotation) {
      if (!quote) {
        quote = element('blockquote');
        container.append(quote);
      }
      const row = element('p');
      appendInline(row, quotation[1]);
      quote.append(row);
    } else if (heading || line.trim()) {
      const row = element(heading ? 'h' + heading.level : 'p');
      appendInline(row, heading ? heading.title : line);
      container.append(row);
    } else {
      const blank = element('div', 'markdown-space');
      blank.append(element('br'));
      container.append(blank);
    }
  }
}

function applyHighlights(root) {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (!node.parentElement.closest('pre,code,mark') && /==[^=\n]+==/.test(node.textContent)) nodes.push(node);
  }
  for (const node of nodes) {
    const fragment = document.createDocumentFragment();
    const source = node.textContent;
    const pattern = /==([^=\n]+)==(?:\{([a-z]+)\})?/g;
    let offset = 0;
    for (const match of source.matchAll(pattern)) {
      fragment.append(document.createTextNode(source.slice(offset, match.index)));
      if (match[2] && !['yellow', 'green', 'blue', 'pink'].includes(match[2])) fragment.append(document.createTextNode(match[0]));
      else {
        const mark = element('mark', '', match[1]);
        mark.dataset.highlight = match[2] || 'yellow';
        fragment.append(mark);
      }
      offset = match.index + match[0].length;
    }
    fragment.append(document.createTextNode(source.slice(offset)));
    node.replaceWith(fragment);
  }
}
window.BBMarkdown = { applyHighlights, parseHeading, markdownLines, appendInline, renderMarkdown };
})();
