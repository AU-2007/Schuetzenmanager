/* Handbuch-Editor: schreiben wie in Word, gespeichert wird einfaches Markdown.
   Der Server zeigt die Seiten aus dem Markdown an (sicher escaped), dieses Skript übersetzt nur hin und her. */
(function () {
  'use strict';
  var form = document.getElementById('doc-form');
  var ed = document.getElementById('ed');
  if (!form || !ed) return;
  var src = document.getElementById('doc-body');
  var statusEl = document.getElementById('ed-status');
  var bar = document.getElementById('ed-toolbar');
  var blockSel = document.getElementById('ed-block');
  var tableTools = document.getElementById('ed-table-tools');
  var fileInput = document.getElementById('ed-file');
  var csrf = (document.querySelector('meta[name=csrf]') || {}).content || '';
  var uploadUrl = form.dataset.upload || '';
  var previewUrl = form.dataset.preview || '';
  var draftKey = 'handbuch-entwurf:' + (form.dataset.key || location.pathname);
  var FILE_RE = /^\/anleitungen\/datei\/\d+(\/[^\s()]*)?$/;
  var IMG_RE = /^\/anleitungen\/datei\/\d+$/;
  var mode = 'visual', dirty = false, savedRange = null;

  try { document.execCommand('defaultParagraphSeparator', false, 'p'); } catch (e) { /* alte Browser */ }

  function say(msg, cls) {
    if (!statusEl) return;
    statusEl.textContent = msg || '';
    statusEl.className = 'ed-status small ' + (cls || 'muted');
  }
  function markDirty() {
    if (!dirty) { dirty = true; say('Nicht gespeichert', 'warn'); }
    scheduleDraft();
  }

  // ------------------------------------------------------------ HTML -> Markdown
  function normHref(h) {
    h = (h || '').trim();
    if (!h) return '';
    try {
      var u = new URL(h, location.href);
      if (u.origin === location.origin && /^https?:$/.test(u.protocol)) return u.pathname + u.search + u.hash;
      if (/^(https?|mailto):$/.test(u.protocol)) return u.href;
    } catch (e) { return ''; }
    return '';
  }
  function escText(t) { return t.replace(/([\\`*_~\[\]|])/g, '\\$1'); }
  function escLineStart(line) {
    return line
      .replace(/^(\s*)(#|>)/, '$1\\$2')
      .replace(/^(\s*)([-+])(\s)/, '$1\\$2$3')
      .replace(/^(\s*\d+)([.)])(\s)/, '$1\\$2$3')
      .replace(/^(\s*)(-{3,})/, '$1\\$2');
  }
  function wrap(s, m) {
    if (!s.trim()) return s;
    return s.split('\n').map(function (line) {
      var t = line.trim();
      if (!t) return line;
      var lead = line.match(/^\s*/)[0], trail = line.match(/\s*$/)[0];
      return lead + m + t + m + trail;
    }).join('\n');
  }
  function styleFlags(n) {
    var st = (n.getAttribute && n.getAttribute('style')) || '';
    return { b: /font-weight:\s*(bold|[6-9]00)/i.test(st), i: /font-style:\s*italic/i.test(st),
             s: /line-through/i.test(st) };
  }
  function inl(node) {
    var out = '';
    for (var c = node.firstChild; c; c = c.nextSibling) out += inlNode(c);
    return out;
  }
  function inlNode(n) {
    if (n.nodeType === 3) return escText(n.nodeValue.replace(/ /g, ' ').replace(/[ \t\r\n]+/g, ' '));
    if (n.nodeType !== 1) return '';
    var tag = n.tagName, inner;
    switch (tag) {
      case 'BR': return '\n';
      case 'B': case 'STRONG': return wrap(inl(n), '**');
      case 'I': case 'EM': return wrap(inl(n), '_');
      case 'S': case 'DEL': case 'STRIKE': return wrap(inl(n), '~~');
      case 'CODE': case 'KBD': case 'SAMP': {
        var code = n.textContent.replace(/`/g, "'").replace(/\s+/g, ' ');
        return code.trim() ? '`' + code + '`' : '';
      }
      case 'A': {
        var href = normHref(n.getAttribute('href'));
        inner = inl(n).replace(/\n/g, ' ');
        if (!href || !inner.trim()) return inner;
        return '[' + inner.trim() + '](' + href.replace(/\(/g, '%28').replace(/\)/g, '%29').replace(/ /g, '%20') + ')';
      }
      case 'IMG': {
        var s = normHref(n.getAttribute('src'));
        if (!IMG_RE.test(s)) return '';
        var alt = (n.getAttribute('alt') || 'Bild').replace(/[\[\]\\]/g, '').trim() || 'Bild';
        return '![' + alt + '](' + s + ')';
      }
      case 'INPUT': case 'SCRIPT': case 'STYLE': case 'TEMPLATE': return '';
      default: {
        inner = inl(n);
        var f = styleFlags(n);
        if (f.b) inner = wrap(inner, '**');
        if (f.i) inner = wrap(inner, '_');
        if (f.s) inner = wrap(inner, '~~');
        return inner;
      }
    }
  }
  var BLOCK = { P: 1, DIV: 1, H1: 1, H2: 1, H3: 1, H4: 1, H5: 1, H6: 1, UL: 1, OL: 1, BLOCKQUOTE: 1, PRE: 1, TABLE: 1,
                HR: 1, SECTION: 1, ARTICLE: 1, HEADER: 1, FOOTER: 1, FIGURE: 1, LI: 1, DL: 1, ADDRESS: 1, MAIN: 1, ASIDE: 1, NAV: 1 };
  function hasBlockChild(n) {
    for (var c = n.firstChild; c; c = c.nextSibling) if (c.nodeType === 1 && BLOCK[c.tagName]) return true;
    return false;
  }
  function para(text, out) {
    var lines = text.split('\n').map(function (l) { return l.trim(); });
    while (lines.length && !lines[0]) lines.shift();
    while (lines.length && !lines[lines.length - 1]) lines.pop();
    if (!lines.length) return;
    var cur = [];
    lines.forEach(function (l) {                // Leerzeile im Absatz = neuer Absatz
      if (!l) { if (cur.length) { out.push(cur.join('\n')); cur = []; } }
      else cur.push(escLineStart(l));
    });
    if (cur.length) out.push(cur.join('\n'));
  }
  function listMd(n, depth, lines) {
    var ordered = n.tagName === 'OL';
    var num = parseInt(n.getAttribute('start') || '1', 10) || 1;
    for (var li = n.firstChild; li; li = li.nextSibling) {
      if (li.nodeType !== 1) continue;
      if (li.tagName === 'UL' || li.tagName === 'OL') { listMd(li, depth + 1, lines); continue; }
      var parts = [], nested = [], task = '';
      for (var c = li.firstChild; c; c = c.nextSibling) {
        if (c.nodeType === 1 && (c.tagName === 'UL' || c.tagName === 'OL')) nested.push(c);
        else if (c.nodeType === 1 && c.tagName === 'INPUT' && c.type === 'checkbox' && !parts.join('').trim() && !task) {
          task = c.checked ? '[x] ' : '[ ] ';
        } else if (c.nodeType === 1 && BLOCK[c.tagName]) parts.push(' ' + inl(c) + ' ');
        else parts.push(inlNode(c));
      }
      var text = parts.join('').replace(/\s+/g, ' ').trim();
      if (text || task || !nested.length) {
        lines.push(new Array(depth + 1).join('  ') + (ordered ? (num++) + '. ' : '- ') + task + text);
      }
      nested.forEach(function (sub) { listMd(sub, depth + 1, lines); });
    }
  }
  function tableMd(t) {
    var rows = [];
    Array.prototype.forEach.call(t.querySelectorAll('tr'), function (tr) {
      if (tr.closest('table') !== t) return;
      var cells = [];
      for (var c = tr.firstChild; c; c = c.nextSibling) {
        if (c.nodeType === 1 && (c.tagName === 'TD' || c.tagName === 'TH')) {
          var tmp = [];
          for (var x = c.firstChild; x; x = x.nextSibling) tmp.push(x.nodeType === 1 && BLOCK[x.tagName] ? ' ' + inl(x) + ' ' : inlNode(x));
          cells.push(tmp.join('').replace(/\s+/g, ' ').trim());
        }
      }
      if (cells.length) rows.push(cells);
    });
    if (!rows.length) return '';
    var cols = Math.max.apply(null, rows.map(function (r) { return r.length; }));
    var line = function (r) {
      var c = r.slice(); while (c.length < cols) c.push('');
      return '| ' + c.map(function (x) { return x || ' '; }).join(' | ') + ' |';
    };
    var sep = '|' + new Array(cols + 1).join('---|');
    return [line(rows[0]), sep].concat(rows.slice(1).map(line)).join('\n');
  }
  function blocks(container, out) {
    var run = [];
    function flush() {
      if (!run.length) return;
      var text = run.map(inlNode).join('');
      run = [];
      para(text, out);
    }
    for (var n = container.firstChild; n; n = n.nextSibling) {
      if (n.nodeType === 3) { run.push(n); continue; }
      if (n.nodeType !== 1) continue;
      var tag = n.tagName;
      if (!BLOCK[tag]) { run.push(n); continue; }
      flush();
      if (/^H[1-6]$/.test(tag)) {
        var level = Math.min(Math.max(parseInt(tag[1], 10) - 1, 1), 3);
        var h = inl(n).replace(/\s*\n\s*/g, ' ').trim();
        if (h) out.push(new Array(level + 1).join('#') + ' ' + h);
      } else if (tag === 'UL' || tag === 'OL') {
        var lines = []; listMd(n, 0, lines); if (lines.length) out.push(lines.join('\n'));
      } else if (tag === 'BLOCKQUOTE') {
        var inner = []; blocks(n, inner);
        if (inner.length) out.push(inner.join('\n\n').split('\n').map(function (l) { return l ? '> ' + l : '>'; }).join('\n'));
      } else if (tag === 'PRE') {
        var code = n.textContent.replace(/```/g, "'''").replace(/\s+$/, '');
        if (code.trim()) out.push('```\n' + code + '\n```');
      } else if (tag === 'TABLE') {
        var tm = tableMd(n); if (tm) out.push(tm);
      } else if (tag === 'HR') {
        out.push('---');
      } else if (tag === 'LI') {
        var l2 = []; var fake = document.createElement('ul'); fake.appendChild(n.cloneNode(true)); listMd(fake, 0, l2);
        if (l2.length) out.push(l2.join('\n'));
      } else if (hasBlockChild(n)) {
        blocks(n, out);
      } else {
        para(inl(n), out);
      }
    }
    flush();
  }
  function toMarkdown() {
    var out = [];
    blocks(ed, out);
    return out.join('\n\n').replace(/\n{3,}/g, '\n\n').trim() + '\n';
  }
  window.handbuchToMarkdown = toMarkdown;   // für Tests

  // ------------------------------------------------------------ Einfügen aus Word, Webseiten …
  var KEEP = { P: 'P', H1: 'H2', H2: 'H2', H3: 'H3', H4: 'H4', H5: 'H4', H6: 'H4', UL: 'UL', OL: 'OL', LI: 'LI', B: 'B',
               STRONG: 'B', I: 'I', EM: 'I', S: 'S', DEL: 'S', STRIKE: 'S', A: 'A', TABLE: 'TABLE', THEAD: 'THEAD',
               TBODY: 'TBODY', TR: 'TR', TD: 'TD', TH: 'TH', BR: 'BR', BLOCKQUOTE: 'BLOCKQUOTE', CODE: 'CODE', PRE: 'PRE',
               HR: 'HR', IMG: 'IMG' };
  var DROP = { SCRIPT: 1, STYLE: 1, META: 1, TITLE: 1, HEAD: 1, LINK: 1, OBJECT: 1, IFRAME: 1, SVG: 1, TEMPLATE: 1,
               BUTTON: 1, SELECT: 1, TEXTAREA: 1, INPUT: 1, NOSCRIPT: 1 };
  function clean(from, to) {
    for (var n = from.firstChild; n; n = n.nextSibling) {
      if (n.nodeType === 3) { to.appendChild(document.createTextNode(n.nodeValue)); continue; }
      if (n.nodeType !== 1 || DROP[n.tagName]) continue;
      var tag = KEEP[n.tagName];
      if (!tag) {
        var f = styleFlags(n), target = to;
        if (f.b) { var b = document.createElement('b'); to.appendChild(b); target = b; }
        if (f.i) { var i = document.createElement('i'); target.appendChild(i); target = i; }
        if (n.tagName === 'DIV' && !hasBlockChild(n)) { var p = document.createElement('p'); target.appendChild(p); target = p; }
        clean(n, target);
        continue;
      }
      if (tag === 'IMG') {
        var s = normHref(n.getAttribute('src'));
        if (IMG_RE.test(s)) { var img = document.createElement('img'); img.src = s; img.alt = n.getAttribute('alt') || 'Bild'; to.appendChild(img); }
        continue;
      }
      var e = document.createElement(tag);
      if (tag === 'A') {
        var h = normHref(n.getAttribute('href'));
        if (!h) { clean(n, to); continue; }
        e.setAttribute('href', h);
      }
      clean(n, e);
      to.appendChild(e);
    }
  }
  function cleanHtml(html) {
    var doc = new DOMParser().parseFromString(html, 'text/html');   // führt nichts aus
    var box = document.createElement('div');
    clean(doc.body, box);
    return box.innerHTML;
  }
  function escHtml(t) { return String(t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  ed.addEventListener('paste', function (e) {
    var cd = e.clipboardData;
    if (!cd) return;
    var files = Array.prototype.filter.call(cd.files || [], function (f) { return /^image\//.test(f.type); });
    e.preventDefault();
    if (files.length) { files.forEach(function (f) { upload(f, true); }); return; }
    var html = cd.getData('text/html');
    if (html) exec('insertHTML', cleanHtml(html));
    else exec('insertText', cd.getData('text/plain'));
  });
  ed.addEventListener('dragover', function (e) { e.preventDefault(); });
  ed.addEventListener('drop', function (e) {
    e.preventDefault();
    var files = (e.dataTransfer && e.dataTransfer.files) || [];
    if (!files.length) return;
    placeCaretAt(e.clientX, e.clientY);
    Array.prototype.forEach.call(files, function (f) { upload(f, true); });
  });
  function placeCaretAt(x, y) {
    var r = null;
    if (document.caretRangeFromPoint) r = document.caretRangeFromPoint(x, y);
    else if (document.caretPositionFromPoint) {
      var p = document.caretPositionFromPoint(x, y);
      if (p) { r = document.createRange(); r.setStart(p.offsetNode, p.offset); }
    }
    if (r && ed.contains(r.startContainer)) { var s = window.getSelection(); s.removeAllRanges(); s.addRange(r); saveSel(); }
  }

  // ------------------------------------------------------------ Befehle
  function saveSel() {
    var s = window.getSelection();
    if (s.rangeCount && ed.contains(s.getRangeAt(0).commonAncestorContainer)) savedRange = s.getRangeAt(0).cloneRange();
  }
  function selInEditor() {
    var s = window.getSelection();
    return s.rangeCount > 0 && ed.contains(s.getRangeAt(0).commonAncestorContainer);
  }
  function restoreSel() {
    var s = window.getSelection();
    if (selInEditor()) { if (document.activeElement !== ed) ed.focus(); return; }   // Markierung ist noch da: nehmen
    ed.focus();
    if (savedRange && ed.contains(savedRange.commonAncestorContainer)) { s.removeAllRanges(); s.addRange(savedRange); return; }
    if (!s.rangeCount || !ed.contains(s.getRangeAt(0).commonAncestorContainer)) {
      var r = document.createRange(); r.selectNodeContents(ed); r.collapse(false); s.removeAllRanges(); s.addRange(r);
    }
  }
  function exec(cmd, val) {
    restoreSel();
    try { document.execCommand(cmd, false, val === undefined ? null : val); } catch (e) { /* nicht unterstützt */ }
    saveSel(); markDirty(); refresh();
  }
  function currentEl() {
    var s = window.getSelection();
    if (!s.rangeCount) return null;
    var n = s.getRangeAt(0).startContainer;
    if (n.nodeType === 3) n = n.parentNode;
    return ed.contains(n) ? n : null;
  }
  function closest(tag) {
    var n = currentEl();
    while (n && n !== ed) { if (n.tagName === tag) return n; n = n.parentNode; }
    return null;
  }
  function inside(tags) {
    var n = currentEl();
    while (n && n !== ed) { if (tags.indexOf(n.tagName) >= 0) return n; n = n.parentNode; }
    return null;
  }

  var actions = {
    undo: function () { exec('undo'); },
    redo: function () { exec('redo'); },
    bold: function () { exec('bold'); },
    italic: function () { exec('italic'); },
    strike: function () { exec('strikeThrough'); },
    code: function () {
      restoreSel();
      var s = window.getSelection(), text = s.toString();
      if (closest('CODE')) { var c = closest('CODE'); c.replaceWith(document.createTextNode(c.textContent)); markDirty(); return; }
      exec('insertHTML', '<code>' + escHtml(text || 'Text') + '</code>&nbsp;');
    },
    ul: function () { exec('insertUnorderedList'); },
    ol: function () { exec('insertOrderedList'); },
    task: function () {
      if (!closest('LI')) exec('insertUnorderedList');
      var li = closest('LI');
      if (!li) return;
      var first = li.firstChild;
      if (first && first.nodeType === 1 && first.tagName === 'INPUT') { first.remove(); markDirty(); return; }
      var cb = document.createElement('input'); cb.type = 'checkbox';
      li.insertBefore(document.createTextNode(' '), li.firstChild); li.insertBefore(cb, li.firstChild);
      markDirty();
    },
    indent: function () { if (closest('LI')) exec('indent'); else say('Einrücken geht in Listen.', 'muted'); },
    outdent: function () { if (closest('LI')) exec('outdent'); },
    quote: function () {
      if (closest('BLOCKQUOTE')) exec('formatBlock', '<p>');
      else exec('formatBlock', '<blockquote>');
    },
    hr: function () { exec('insertHTML', '<hr><p><br></p>'); },
    link: function () {
      saveSel();
      var a = closest('A');
      var url = window.prompt('Adresse für den Link (z. B. https://… oder /anleitungen/…):', a ? a.getAttribute('href') : 'https://');
      if (url === null) return;
      url = url.trim();
      if (!url) { if (a) { restoreSel(); exec('unlink'); } return; }
      if (!/^(https?:\/\/|mailto:|\/)/i.test(url)) url = (url.indexOf('@') > 0 ? 'mailto:' : 'https://') + url;
      if (!normHref(url)) { say('Diese Adresse geht nicht.', 'warn'); return; }
      restoreSel();
      if (window.getSelection().isCollapsed && !a) exec('insertHTML', '<a href="' + escHtml(url) + '">' + escHtml(url) + '</a>&nbsp;');
      else exec('createLink', url);
    },
    file: function () {
      saveSel();
      if (!uploadUrl) { say('Bilder und PDFs gehen, sobald die Seite einmal gespeichert ist.', 'warn'); return; }
      fileInput.click();
    },
    table: function () {
      var head = '<tr><th>Spalte 1</th><th>Spalte 2</th><th>Spalte 3</th></tr>';
      var row = '<tr><td><br></td><td><br></td><td><br></td></tr>';
      exec('insertHTML', '<table><thead>' + head + '</thead><tbody>' + row + row + '</tbody></table><p><br></p>');
    },
    clear: function () { exec('removeFormat'); exec('formatBlock', '<p>'); },
    rowAdd: function () { tableOp('rowAdd'); },
    colAdd: function () { tableOp('colAdd'); },
    rowDel: function () { tableOp('rowDel'); },
    colDel: function () { tableOp('colDel'); },
    tableDel: function () { tableOp('tableDel'); },
    source: function () { toggleSource(); }
  };

  function tableOp(op) {
    var cell = inside(['TD', 'TH']), table = closest('TABLE');
    if (!cell || !table) return;
    var tr = cell.parentNode, idx = Array.prototype.indexOf.call(tr.children, cell);
    var rows = Array.prototype.slice.call(table.querySelectorAll('tr'));
    if (op === 'rowAdd') {
      var nr = document.createElement('tr');
      for (var i = 0; i < tr.children.length; i++) { var td = document.createElement('td'); td.innerHTML = '<br>'; nr.appendChild(td); }
      if (tr.parentNode.tagName === 'THEAD') {
        var body = table.tBodies[0] || table.appendChild(document.createElement('tbody'));
        body.insertBefore(nr, body.firstChild);
      } else tr.parentNode.insertBefore(nr, tr.nextSibling);
    } else if (op === 'colAdd') {
      rows.forEach(function (r) {
        var ref = r.children[idx];
        var c = document.createElement(r.parentNode.tagName === 'THEAD' ? 'th' : 'td'); c.innerHTML = '<br>';
        r.insertBefore(c, ref ? ref.nextSibling : null);
      });
    } else if (op === 'rowDel') {
      if (rows.length <= 1 || tr.parentNode.tagName === 'THEAD') { say('Die Kopfzeile bleibt. Ganze Tabelle: „Tabelle löschen“.', 'muted'); return; }
      tr.remove();
    } else if (op === 'colDel') {
      if (tr.children.length <= 1) { table.remove(); }
      else rows.forEach(function (r) { if (r.children[idx]) r.children[idx].remove(); });
    } else if (op === 'tableDel') {
      if (!window.confirm('Ganze Tabelle löschen?')) return;
      table.remove();
    }
    markDirty(); refresh();
  }

  bar.addEventListener('mousedown', function (e) {
    if (e.target.closest('button')) e.preventDefault();       // Markierung im Text behalten
  });
  bar.addEventListener('click', function (e) {
    var b = e.target.closest('button[data-cmd]');
    if (!b || b.disabled) return;
    e.preventDefault();
    var fn = actions[b.dataset.cmd];
    if (fn) fn();
  });
  if (tableTools) {
    tableTools.addEventListener('mousedown', function (e) { if (e.target.closest('button')) e.preventDefault(); });
    tableTools.addEventListener('click', function (e) {
      var b = e.target.closest('button[data-cmd]');
      if (b && actions[b.dataset.cmd]) { e.preventDefault(); actions[b.dataset.cmd](); }
    });
  }
  blockSel.addEventListener('change', function () {
    var v = blockSel.value;
    exec('formatBlock', '<' + v + '>');
    ed.focus();
  });

  function refresh() {
    if (mode !== 'visual') return;
    ['bold', 'italic', 'strikeThrough', 'insertUnorderedList', 'insertOrderedList'].forEach(function (c) {
      var b = bar.querySelector('[data-state="' + c + '"]');
      if (!b) return;
      var on = false;
      try { on = document.queryCommandState(c); } catch (e) { /* egal */ }
      b.classList.toggle('on', !!on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    var blk = inside(['H1', 'H2', 'H3', 'H4', 'H5', 'H6']);
    blockSel.value = blk ? (blk.tagName === 'H1' ? 'H2' : (blk.tagName > 'H4' ? 'H4' : blk.tagName)) : 'P';
    var q = bar.querySelector('[data-cmd="quote"]'); if (q) q.classList.toggle('on', !!closest('BLOCKQUOTE'));
    if (tableTools) tableTools.hidden = !closest('TABLE');
  }
  document.addEventListener('selectionchange', function () {
    if (currentEl()) { saveSel(); refresh(); }
  });
  ed.addEventListener('input', function () { saveSel(); markDirty(); });
  ed.addEventListener('keyup', function () { saveSel(); refresh(); });
  ed.addEventListener('mouseup', function () { setTimeout(function () { saveSel(); refresh(); }, 0); });
  ed.addEventListener('blur', saveSel);
  ed.addEventListener('click', function (e) {
    if (e.target.tagName === 'INPUT' && e.target.type === 'checkbox') {
      if (e.target.checked) e.target.setAttribute('checked', ''); else e.target.removeAttribute('checked');
      markDirty();
    }
    if (e.target.tagName === 'A') e.preventDefault();          // Links im Editor nicht öffnen
  });
  ed.addEventListener('keydown', function (e) {
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'k') { e.preventDefault(); actions.link(); }
    if (e.key === 'Enter' && !e.shiftKey && closest('BLOCKQUOTE')) {     // Enter in leerer Zeile beendet den Hinweis
      var blk = inside(['P', 'DIV', 'BLOCKQUOTE']);
      if (blk && !blk.textContent.trim() && !blk.querySelector('img')) { e.preventDefault(); exec('formatBlock', '<p>'); }
    }
  });
  document.addEventListener('keydown', function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); submitForm(); }
  });

  // ------------------------------------------------------------ Hochladen (Bilder, Anhänge)
  var attachInput = document.getElementById('ed-attach');
  var fileList = document.getElementById('ed-files');
  var deleteUrl = form.dataset.delete || '';
  fileInput.addEventListener('change', function () {
    Array.prototype.forEach.call(fileInput.files, function (f) { upload(f, true); });
    fileInput.value = '';
  });
  if (attachInput) attachInput.addEventListener('change', function () {
    Array.prototype.forEach.call(attachInput.files, function (f) { upload(f, false); });
    attachInput.value = '';
  });
  function insertFile(d) {
    if (d.image || d.kind === 'bild') exec('insertHTML', '<img src="' + escHtml(d.url) + '" alt="' + escHtml(d.name.replace(/\.[^.]+$/, '')) + '"><br>');
    else exec('insertHTML', '<a href="' + escHtml(d.url) + '">' + escHtml(d.name) + '</a>&nbsp;');
  }
  function addFileRow(d) {
    if (!fileList) return;
    var li = document.createElement('li');
    li.dataset.id = d.id; li.dataset.url = d.url; li.dataset.name = d.name; li.dataset.kind = d.kind;
    var a = document.createElement('a'); a.href = d.url; a.target = '_blank'; a.rel = 'noopener'; a.textContent = d.name;
    var acts = document.createElement('span'); acts.className = 'ed-file-acts';
    acts.innerHTML = '<button type="button" class="linkbtn accent small" data-insert>einfügen</button><button type="button" class="linkbtn small" data-delete>löschen</button>';
    li.appendChild(a); li.appendChild(acts); fileList.appendChild(li);
    var empty = document.getElementById('ed-files-empty'); if (empty) empty.hidden = true;
  }
  if (fileList) fileList.addEventListener('click', function (e) {
    var li = e.target.closest('li'); if (!li) return;
    var d = { id: li.dataset.id, url: li.dataset.url, name: li.dataset.name, kind: li.dataset.kind };
    if (e.target.closest('[data-insert]')) { e.preventDefault(); insertFile(d); say('„' + d.name + '“ in den Text eingefügt.', 'warn'); }
    if (e.target.closest('[data-delete]')) {
      e.preventDefault();
      if (!window.confirm('„' + d.name + '“ löschen? Wo die Datei im Text steht, fehlt sie danach.')) return;
      var fd = new FormData(); fd.append('csrf', csrf);
      fetch(deleteUrl.replace(/\/0\/loeschen$/, '/' + d.id + '/loeschen'), { method: 'POST', body: fd, credentials: 'same-origin',
            headers: { 'X-Requested-With': 'fetch', 'X-CSRF-Token': csrf } })
        .then(function (r) { if (!r.ok) throw new Error(); li.remove(); say('„' + d.name + '“ gelöscht.'); })
        .catch(function () { say('Löschen hat nicht geklappt.', 'warn'); });
    }
  });
  function upload(file, insert) {
    if (!uploadUrl) { say('Bilder und Anhänge gehen, sobald die Seite einmal gespeichert ist.', 'warn'); return; }
    var fd = new FormData();
    fd.append('datei', file, file.name || 'bild.png');
    fd.append('csrf', csrf);
    say('Lade „' + (file.name || 'Bild') + '“ hoch …');
    fetch(uploadUrl, { method: 'POST', body: fd, credentials: 'same-origin',
                       headers: { 'X-Requested-With': 'fetch', 'X-CSRF-Token': csrf } })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }, function () { return { ok: false, d: {} }; }); })
      .then(function (x) {
        if (!x.ok || !x.d.url) { say(x.d.error || 'Hochladen hat nicht geklappt (zu groß? abgemeldet?).', 'warn'); return; }
        if (insert) insertFile(x.d);
        if (!x.d.image || !insert) addFileRow(x.d);
        say('„' + x.d.name + '“ ' + (insert ? 'eingefügt' : 'angehängt') + '. Nicht vergessen: Speichern.', 'warn');
      })
      .catch(function () { say('Hochladen hat nicht geklappt. Internetverbindung prüfen.', 'warn'); });
  }

  // ------------------------------------------------------------ Textmodus (Markdown direkt)
  function toggleSource() {
    var b = bar.querySelector('[data-cmd="source"]');
    if (mode === 'visual') {
      src.value = toMarkdown();
      mode = 'source';
      ed.hidden = true; src.hidden = false; src.focus();
      bar.classList.add('source');
      if (tableTools) tableTools.hidden = true;
      b.classList.add('on');
    } else {
      say('Wird übernommen …');
      fetchPreview(src.value).then(function (html) {
        ed.innerHTML = html || '<p><br></p>';
        prepare();
        mode = 'visual';
        ed.hidden = false; src.hidden = true;
        bar.classList.remove('source');
        b.classList.remove('on');
        say(dirty ? 'Nicht gespeichert' : '', dirty ? 'warn' : 'muted');
        ed.focus();
      }).catch(function () { say('Umschalten hat nicht geklappt. Bitte im Textmodus speichern.', 'warn'); });
    }
  }
  src.addEventListener('input', markDirty);
  function fetchPreview(md) {
    var fd = new FormData(); fd.append('body', md); fd.append('csrf', csrf);
    return fetch(previewUrl, { method: 'POST', body: fd, credentials: 'same-origin', headers: { 'X-CSRF-Token': csrf } })
      .then(function (r) { if (!r.ok) throw new Error('vorschau'); return r.json(); })
      .then(function (d) { return d.html; });        // vom Server erzeugt und escaped
  }

  // ------------------------------------------------------------ Entwurf im Browser sichern
  var draftTimer = null;
  function scheduleDraft() {
    clearTimeout(draftTimer);
    draftTimer = setTimeout(saveDraft, 1500);
  }
  function currentMd() { return mode === 'visual' ? toMarkdown() : src.value; }
  function saveDraft() {
    try {
      localStorage.setItem(draftKey, JSON.stringify({ md: currentMd(), title: form.elements.title.value, t: Date.now(),
                                                       rev: form.elements.rev.value }));
    } catch (e) { /* privat-Modus o. ä. */ }
  }
  function clearDraft() { try { localStorage.removeItem(draftKey); } catch (e) { /* egal */ } }
  (function offerDraft() {
    var d = null;
    try { d = JSON.parse(localStorage.getItem(draftKey) || 'null'); } catch (e) { return; }
    if (!d || !d.md || Date.now() - d.t > 14 * 864e5) { clearDraft(); return; }
    if (d.md.trim() === src.value.trim() && d.title === form.elements.title.value) { clearDraft(); return; }
    var box = document.getElementById('ed-draft');
    if (!box) return;
    box.hidden = false;
    box.querySelector('[data-when]').textContent = new Date(d.t).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' });
    box.querySelector('[data-restore]').addEventListener('click', function () {
      form.elements.title.value = d.title || form.elements.title.value;
      src.value = d.md;
      fetchPreview(d.md).then(function (html) { ed.innerHTML = html || '<p><br></p>'; prepare(); dirty = false; markDirty(); });
      box.hidden = true;
    });
    box.querySelector('[data-discard]').addEventListener('click', function () { clearDraft(); box.hidden = true; });
  })();

  // ------------------------------------------------------------ Speichern
  function submitForm() {
    if (form.requestSubmit) form.requestSubmit(); else form.submit();
  }
  form.addEventListener('submit', function (e) {
    if (mode === 'visual' && dirty) {
      try { src.value = toMarkdown(); }
      catch (err) {
        e.preventDefault();
        window.alert('Der Text konnte nicht übernommen werden. Bitte oben auf „Textmodus“ wechseln und dort speichern.');
        return;
      }
    }
    if (mode === 'visual' && !dirty) { /* nichts geändert: Original-Text unverändert speichern */ }
    if (dirty) saveDraft();      // falls die Sitzung abgelaufen ist, bleibt der Text im Browser
    dirty = false;
    say('Wird gespeichert …');
  });
  form.elements.title.addEventListener('input', markDirty);
  Array.prototype.forEach.call(document.querySelectorAll('[form="doc-form"]'), function (el) {
    el.addEventListener('change', markDirty);
  });
  window.addEventListener('beforeunload', function (e) {
    if (dirty) { saveDraft(); e.preventDefault(); e.returnValue = ''; }
  });

  // ------------------------------------------------------------ Start
  function prepare() {
    Array.prototype.forEach.call(ed.querySelectorAll('input[type=checkbox]'), function (c) { c.disabled = false; });
    Array.prototype.forEach.call(ed.querySelectorAll('[id]'), function (n) { n.removeAttribute('id'); });
    Array.prototype.forEach.call(ed.querySelectorAll('div.md-table'), function (d) {
      while (d.firstChild) d.parentNode.insertBefore(d.firstChild, d); d.remove();
    });
    if (!ed.innerHTML.trim()) ed.innerHTML = '<p><br></p>';
  }
  prepare();
  refresh();
})();
