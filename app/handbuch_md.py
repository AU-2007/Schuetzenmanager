"""Markdown für die Handbuch-Seiten, ohne Zusatzpakete.

Sicher by design: Der Text wird zuerst komplett HTML-escaped, danach werden nur bekannte
Markdown-Zeichen in feste Tags übersetzt. Eigenes HTML im Text erscheint immer als Text.
Links nur auf http(s), mailto und Adressen innerhalb der App; Bilder nur aus den
Handbuch-Dateien (/anleitungen/datei/<id>).

Unterstützt: # Überschriften, Absätze (Zeilenumbruch bleibt erhalten), **fett**, *kursiv*,
~~durchgestrichen~~, `Code`, ```Codeblöcke```, Listen (auch verschachtelt, nummeriert,
- [ ] Aufgaben), > Hinweise, Tabellen mit |, --- Trennlinie, [Link](url), ![Bild](url).
"""
import html
import re

FILE_PREFIX = "/anleitungen/datei/"
_SAFE_URL = re.compile(r"^(https?://|mailto:|/(?!/)|#)", re.I)
_IMG_URL = re.compile(r"^" + re.escape(FILE_PREFIX) + r"\d+(/[\w.\-]*)?$")
_LIST = re.compile(r"^( *)([-*+]|\d{1,6}[.)])\s+(.*)$")
_HEAD = re.compile(r"^(#{1,4})\s+(.+?)\s*#*\s*$")
_HR = re.compile(r"^ {0,3}([-*_])( *\1){2,}\s*$")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")
_ESC = re.compile(r"\\([\\`*_~\[\]()#>|!\-+.{}])")      # \* usw. = Zeichen ohne Formatierung


def slugify(text):
    s = re.sub(r"[^\w\s-]", "", text.casefold()).strip()
    return re.sub(r"[\s_-]+", "-", s)[:60] or "abschnitt"


def plain(text):
    """Markdown grob zu reinem Text (für Suche und Vorschau-Ausschnitte)."""
    t = re.sub(r"```.*?```", " ", text or "", flags=re.S)
    t = _ESC.sub(r"\1", t)
    t = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"^\s*(#{1,6}|>|[-*+]|\d+[.)])\s+", "", t, flags=re.M)
    t = re.sub(r"\[[ xX]\]\s*", "", t)
    t = re.sub(r"[*_~`|]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def inline(text):
    """Eine Zeile Markdown -> sicheres HTML."""
    text = (text or "").replace("\x00", "")
    codes = []

    def raw(s):                      # fertiges HTML parken, damit spätere Regeln es nicht verändern
        codes.append(s)
        return f"\x00{len(codes) - 1}\x00"

    def link(m):
        label, url = m.group(1), html.unescape(m.group(2))
        if not _SAFE_URL.match(url):
            return label
        href = html.escape(url, quote=True)
        ext = ' target="_blank" rel="noopener noreferrer"' if url.lower().startswith(("http://", "https://")) else ""
        return raw(f'<a href="{href}"{ext}>') + label + raw("</a>")

    def image(m):
        alt, url = m.group(1), html.unescape(m.group(2))
        if not _IMG_URL.match(url):
            return alt
        return raw(f'<img src="{html.escape(url, quote=True)}" alt="{alt}" loading="lazy">')

    def autolink(m):
        url, tail = m.group(0), ""
        while url and url[-1] in ".,;:!?)":
            tail, url = url[-1] + tail, url[:-1]
        return raw(f'<a href="{url}" target="_blank" rel="noopener noreferrer">{url}</a>') + tail

    text = re.sub(r"(?<!\\)`([^`]+)`", lambda m: raw(f"<code>{html.escape(m.group(1))}</code>"), text)
    text = _ESC.sub(lambda m: raw(html.escape(m.group(1))), text)
    text = html.escape(text, quote=True)
    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", image, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)
    text = re.sub(r"(?<![=\"'>/\w\x00])https?://[^\s<\x00]+", autolink, text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\w)__(.+?)__(?!\w)", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)", r"<em>\1</em>", text)
    text = re.sub(r"~~(.+?)~~", r"<del>\1</del>", text)
    for _ in range(3):               # geparkte Teile können selbst Platzhalter enthalten
        text = re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)
    return text


def _cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def _list_html(items):
    """items: [(Einrückung, nummeriert, Startnummer, Inhalt)] -> verschachtelte Listen."""
    out, stack = [], []          # stack: (Einrückung, Tag)

    def open_list(indent, ordered, start):
        tag = "ol" if ordered else "ul"
        attr = f' start="{start}"' if ordered and start != 1 else ""
        out.append(f"<{tag}{attr}>")
        stack.append((indent, tag))

    for indent, ordered, start, content in items:
        while stack and indent < stack[-1][0]:
            out.append(f"</li></{stack.pop()[1]}>")
        if not stack or indent > stack[-1][0]:
            open_list(indent, ordered, start)
        else:
            out.append("</li>")
            if stack[-1][1] != ("ol" if ordered else "ul"):
                out.append(f"</{stack.pop()[1]}>")
                open_list(indent, ordered, start)
        task = re.match(r"^\[([ xX])\]\s+(.*)$", content)
        if task:
            checked = " checked" if task.group(1) in "xX" else ""
            out.append(f'<li class="task"><input type="checkbox" disabled{checked}> {inline(task.group(2))}')
        else:
            out.append(f"<li>{inline(content)}")
    while stack:
        out.append(f"</li></{stack.pop()[1]}>")
    return "".join(out)


def render(text):
    """Markdown -> (HTML, Inhaltsverzeichnis [(Ebene 2|3, Text, id)])."""
    lines = (text or "").replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "").split("\n")
    out, toc, used, para = [], [], set(), []
    i, n = 0, len(lines)

    def flush():
        if para:
            out.append("<p>" + "<br>".join(inline(p) for p in para) + "</p>")
            para.clear()

    while i < n:
        line = lines[i]
        if not line.strip():
            flush(); i += 1; continue
        if _FENCE.match(line):
            flush()
            fence = _FENCE.match(line).group(1)
            code, i = [], i + 1
            while i < n and not lines[i].strip().startswith(fence):
                code.append(lines[i]); i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>")
            i += 1; continue
        h = _HEAD.match(line)
        if h:
            flush()
            level = min(len(h.group(1)) + 1, 5)           # "#" wird zu h2: h1 ist der Seitentitel
            label = h.group(2)
            anchor = base = slugify(plain(label))
            k = 2
            while anchor in used:
                anchor = f"{base}-{k}"; k += 1
            used.add(anchor)
            if level <= 3:
                toc.append((level, plain(label), anchor))
            out.append(f'<h{level} id="{anchor}">{inline(label)}</h{level}>')
            i += 1; continue
        if _HR.match(line):
            flush(); out.append("<hr>"); i += 1; continue
        if line.lstrip().startswith("|") and i + 1 < n and _TABLE_SEP.match(lines[i + 1]):
            flush()
            head = _cells(line)
            rows, i = [], i + 2
            while i < n and lines[i].lstrip().startswith("|"):
                rows.append(_cells(lines[i])); i += 1
            th = "".join(f"<th>{inline(c)}</th>" for c in head)
            body = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in (r + [""] * len(head))[:len(head)]) + "</tr>"
                           for r in rows)
            out.append(f'<div class="md-table"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>')
            continue
        if line.lstrip().startswith(">"):
            flush()
            quote = []
            while i < n and lines[i].lstrip().startswith(">"):
                quote.append(re.sub(r"^\s*> ?", "", lines[i])); i += 1
            out.append(f"<blockquote>{render(chr(10).join(quote))[0]}</blockquote>")
            continue
        m = _LIST.match(line)
        if m:
            flush()
            items = []
            while i < n:
                m = _LIST.match(lines[i])
                if m:
                    num = m.group(2)
                    ordered = num[0].isdigit()
                    items.append((len(m.group(1)), ordered, int(num[:-1]) if ordered else 1, m.group(3)))
                    i += 1
                elif lines[i].strip() and lines[i].startswith("  ") and items:      # Fortsetzungszeile
                    ind, o, s, c = items[-1]
                    items[-1] = (ind, o, s, c + " " + lines[i].strip()); i += 1
                elif not lines[i].strip() and i + 1 < n and _LIST.match(lines[i + 1]):
                    i += 1
                else:
                    break
            out.append(_list_html(items))
            continue
        para.append(line.strip())
        i += 1
    flush()
    return "".join(out), toc
