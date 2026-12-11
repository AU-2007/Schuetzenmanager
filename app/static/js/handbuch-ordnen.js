/* Handbuch: Reihenfolge von Seiten, Kapiteln und Büchern per Ziehen (Maus) oder Pfeil-Knöpfen (Handy, Tastatur). */
(function () {
  'use strict';
  var csrf = (document.querySelector('meta[name=csrf]') || {}).content || '';

  document.querySelectorAll('[data-ord-open]').forEach(function (btn) {
    var ord = document.getElementById(btn.dataset.ordOpen);
    if (!ord) return;
    var view = document.getElementById(ord.dataset.back);
    var snapshot = ord.innerHTML, dirty = false, dragged = null;

    function open() { ord.hidden = false; if (view) view.hidden = true; btn.disabled = true; ord.scrollIntoView({ block: 'start' }); }
    function close() { ord.hidden = true; if (view) view.hidden = false; btn.disabled = false; }
    btn.addEventListener('click', open);

    function setDirty() { dirty = true; ord.classList.add('dirty'); }

    // ---- Ziehen mit der Maus
    function afterElement(list, y, sel) {
      var best = null, bestOff = -Infinity;
      list.querySelectorAll(sel).forEach(function (el) {
        if (el === dragged) return;
        var r = el.getBoundingClientRect(), off = y - r.top - r.height / 2;
        if (off < 0 && off > bestOff) { bestOff = off; best = el; }
      });
      return best;
    }
    ord.addEventListener('dragstart', function (e) {
      var item = e.target.closest('.ord-item');
      var head = e.target.closest('.ord-head[draggable]');
      dragged = item || (head && head.parentNode) || null;
      if (!dragged) return;
      dragged.classList.add('dragging');
      try { e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', ''); } catch (err) { /* alte Browser */ }
    });
    ord.addEventListener('dragend', function () {
      if (dragged) dragged.classList.remove('dragging');
      dragged = null;
      ord.querySelectorAll('.drop-on').forEach(function (x) { x.classList.remove('drop-on'); });
    });
    ord.addEventListener('dragover', function (e) {
      if (!dragged) return;
      if (dragged.classList.contains('ord-item')) {
        var list = e.target.closest('.ord-list') || (e.target.closest('.ord-group') || {}).querySelector && e.target.closest('.ord-group').querySelector('.ord-list');
        if (!list || !ord.contains(list)) return;
        e.preventDefault();
        var after = afterElement(list, e.clientY, '.ord-item');
        if (after) { if (after.previousElementSibling !== dragged) list.insertBefore(dragged, after); }
        else if (list.lastElementChild !== dragged) list.appendChild(dragged);
        ord.querySelectorAll('.drop-on').forEach(function (x) { if (x !== list) x.classList.remove('drop-on'); });
        list.classList.add('drop-on');
        setDirty();
      } else {                                   // Kapitel verschieben
        var box = ord.querySelector('.ord-chapters');
        if (!box || !box.contains(e.target) && e.target !== box) return;
        e.preventDefault();
        var a = afterElement(box, e.clientY, ':scope > .ord-group');
        if (a) { if (a.previousElementSibling !== dragged) box.insertBefore(dragged, a); }
        else if (box.lastElementChild !== dragged) box.appendChild(dragged);
        setDirty();
      }
    });
    ord.addEventListener('drop', function (e) { if (dragged) e.preventDefault(); });

    // ---- Pfeil-Knöpfe (auch am Handy)
    ord.addEventListener('click', function (e) {
      var b = e.target.closest('button');
      if (!b) return;
      if (b.dataset.mv) {
        var item = b.closest('.ord-item'), list = item.parentNode, up = b.dataset.mv === '-1';
        var sib = up ? item.previousElementSibling : item.nextElementSibling;
        if (sib) { up ? list.insertBefore(item, sib) : list.insertBefore(sib, item); }
        else {                                   // am Rand: ins vorige / nächste Kapitel wechseln
          var lists = Array.prototype.slice.call(ord.querySelectorAll('.ord-list'));
          var next = lists[lists.indexOf(list) + (up ? -1 : 1)];
          if (!next) return;
          up ? next.appendChild(item) : next.insertBefore(item, next.firstChild);
        }
        b.focus(); setDirty(); flash(item);
      } else if (b.dataset.cmv) {
        var g = b.closest('.ord-group'), cup = b.dataset.cmv === '-1';
        var s = cup ? g.previousElementSibling : g.nextElementSibling;
        if (!s) return;
        cup ? g.parentNode.insertBefore(g, s) : g.parentNode.insertBefore(s, g);
        b.focus(); setDirty(); flash(g.querySelector('.ord-head'));
      } else if (b.hasAttribute('data-ord-cancel')) {
        if (dirty && !window.confirm('Änderungen an der Reihenfolge verwerfen?')) return;
        ord.innerHTML = snapshot; dirty = false; ord.classList.remove('dirty'); close();
      } else if (b.hasAttribute('data-ord-save')) {
        save(b);
      }
    });
    function flash(el) { el.classList.remove('moved'); void el.offsetWidth; el.classList.add('moved'); }

    // ---- Speichern
    function collect() {
      var ids = function (list) { return Array.prototype.map.call(list.querySelectorAll('.ord-item'), function (li) { return +li.dataset.id; }); };
      if (ord.dataset.mode === 'books') return { books: ids(ord.querySelector('.ord-list')) };
      return { groups: Array.prototype.map.call(ord.querySelectorAll('.ord-group'), function (g) {
        return { chapter: g.dataset.chapter ? +g.dataset.chapter : null, pages: ids(g.querySelector('.ord-list')) };
      }) };
    }
    function save(b) {
      b.disabled = true;
      fetch(ord.dataset.url, { method: 'POST', credentials: 'same-origin', body: JSON.stringify(collect()),
                               headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf } })
        .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }, function () { return { ok: false, d: {} }; }); })
        .then(function (x) {
          if (!x.ok) throw new Error(x.d.error || 'Speichern hat nicht geklappt.');
          dirty = false; location.reload();
        })
        .catch(function (err) { b.disabled = false; window.alert(err.message || 'Speichern hat nicht geklappt.'); });
    }
    window.addEventListener('beforeunload', function (e) { if (dirty && !ord.hidden) { e.preventDefault(); e.returnValue = ''; } });
  });
})();
