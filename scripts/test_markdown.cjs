const fs = require('fs');
const vm = require('vm');
const assert = require('assert');
class Element {
  constructor(tag, text = '') { this.tagName=tag.toUpperCase(); this.nodeType=tag==='#text'?3:1; this.children=[]; this._text=text; this.dataset={}; this.style={}; }
  get childNodes() { return this.children; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren() { this.children=[]; this._text=''; }
  set textContent(value) { this._text=value; this.children=[]; }
  get textContent() { return this._text+this.children.map(node=>node.textContent).join(''); }
  querySelector() { return null; }
  hasAttribute() { return false; }
}
const context={window:{},Node:{TEXT_NODE:3},document:{createElement:tag=>new Element(tag),createTextNode:text=>new Element('#text',text)}};
vm.runInNewContext(fs.readFileSync('static/core/markdown.js','utf8'),context);
const md=context.window.BBMarkdown;
const root=new Element('div');
md.renderMarkdown(root,'## 标题\n==默认== ==**加粗**=={green} ==蓝=={blue} ==粉=={pink}\n__旧加粗__ _斜体_ `==代码==`\n<script>alert(1)</script>');
assert.equal(root.children[0].tagName,'H2');
const marks=root.children[1].children.filter(n=>n.tagName==='MARK');
assert.deepEqual(marks.map(n=>n.dataset.highlight),['yellow','green','blue','pink']);
assert(marks[1].children.some(n=>n.tagName==='STRONG'));
assert(root.children[2].children.some(n=>n.tagName==='STRONG'));
assert(root.children[2].children.some(n=>n.tagName==='CODE'&&n.textContent==='==代码=='));
assert(root.textContent.includes('<script>'));
const notes=fs.readFileSync('static/notes/app.js','utf8');
vm.runInNewContext(notes.slice(notes.indexOf('function serializeEditor('),notes.indexOf('function pastedHtmlMarkdown(')),context);
const editor=new Element('article'),paragraph=new Element('p'),mark=new Element('mark');
mark.dataset.highlight='green';mark.append(new Element('#text','重点'));paragraph.append(mark);editor.append(paragraph);
assert.equal(context.serializeEditor(editor),'==重点=={green}');
console.log('Markdown colors, bold, code and note round-trip: passed');
