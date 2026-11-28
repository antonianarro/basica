#!/usr/bin/env python3
"""Analizador ligero de Markdown a bloques estructurados (sin dependencias externas)."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class Block:
    kind: str  # heading, paragraph, list, table, quote, code, hr, details
    level: int = 0
    text: str = ""
    items: List[Tuple[int, str]] = field(default_factory=list)  # (indent_level, text)
    ordered: bool = False
    rows: List[List[str]] = field(default_factory=list)
    summary: str = ""
    children: List["Block"] = field(default_factory=list)


NAV_LINE_RE = re.compile(r"^\[←\s*(Anterior|Volver al índice)\b")


def is_nav_line(line: str) -> bool:
    stripped = line.strip()
    return bool(NAV_LINE_RE.match(stripped))


def parse_markdown(md_text: str, strip_nav: bool = True) -> List[Block]:
    """Convierte Markdown en una lista de bloques estructurados."""
    lines = md_text.replace("\r\n", "\n").split("\n")
    return _parse_lines(lines, strip_nav=strip_nav)


def _parse_lines(lines: List[str], strip_nav: bool = True) -> List[Block]:
    blocks: List[Block] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if strip_nav and is_nav_line(stripped):
            i += 1
            continue

        # Horizontal rule
        if stripped in ("---", "***", "___"):
            blocks.append(Block(kind="hr"))
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            code_lines: List[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1  # consume closing ```
            blocks.append(Block(kind="code", text="\n".join(code_lines)))
            continue

        # <details> block
        if stripped.startswith("<details>"):
            i += 1
            summary = "Ver soluciones"
            inner_lines: List[str] = []
            while i < n and not lines[i].strip().startswith("</details>"):
                s = lines[i].strip()
                m = re.match(r"^<summary>(.*)</summary>$", s)
                if m:
                    summary = re.sub(r"<[^>]+>", "", m.group(1)).strip()
                else:
                    inner_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1  # consume </details>
            children = _parse_lines(inner_lines, strip_nav=False)
            blocks.append(Block(kind="details", summary=summary, children=children))
            continue

        # Heading
        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            blocks.append(Block(kind="heading", level=len(m.group(1)), text=m.group(2).strip()))
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            q_lines: List[str] = []
            while i < n and lines[i].strip().startswith(">"):
                content = re.sub(r"^>\s?", "", lines[i].strip())
                q_lines.append(content)
                i += 1
            blocks.append(Block(kind="quote", text="\n".join(q_lines).strip()))
            continue

        # Table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            rows: List[List[str]] = []
            header = [c.strip() for c in stripped.strip("|").split("|")]
            rows.append(header)
            i += 2  # skip header + separator
            while i < n and lines[i].strip().startswith("|"):
                row = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(row)
                i += 1
            blocks.append(Block(kind="table", rows=rows))
            continue

        # Unordered or ordered list
        ul_m = re.match(r"^(\s*)[-*]\s+(.*)$", line)
        ol_m = re.match(r"^(\s*)\d+\.\s+(.*)$", line)
        if ul_m or ol_m:
            ordered = bool(ol_m)
            items: List[Tuple[int, str]] = []
            while i < n:
                cur = lines[i]
                if not cur.strip():
                    break
                m_u = re.match(r"^(\s*)[-*]\s+(.*)$", cur)
                m_o = re.match(r"^(\s*)\d+\.\s+(.*)$", cur)
                if ordered and m_o:
                    indent = len(m_o.group(1)) // 2
                    items.append((indent, m_o.group(2).strip()))
                    i += 1
                elif not ordered and m_u:
                    indent = len(m_u.group(1)) // 2
                    items.append((indent, m_u.group(2).strip()))
                    i += 1
                elif m_u and ordered and len(m_u.group(1)) >= 2:
                    # nested bullet inside numbered list
                    indent = max(1, len(m_u.group(1)) // 2)
                    items.append((indent, m_u.group(2).strip()))
                    i += 1
                elif cur.startswith("  ") and items:
                    prev_indent, prev_txt = items[-1]
                    items[-1] = (prev_indent, prev_txt + " " + cur.strip())
                    i += 1
                else:
                    break
            blocks.append(Block(kind="list", ordered=ordered, items=items))
            continue

        # Paragraph (collect consecutive plain lines)
        p_lines: List[str] = []
        while i < n:
            cur = lines[i]
            s = cur.strip()
            if (
                not s
                or (strip_nav and is_nav_line(s))
                or s in ("---", "***", "___")
                or s.startswith("```")
                or s.startswith("<details>")
                or s.startswith(">")
                or re.match(r"^#{1,4}\s+", s)
                or (s.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()))
                or re.match(r"^\s*[-*]\s+", cur)
                or re.match(r"^\s*\d+\.\s+", cur)
            ):
                break
            p_lines.append(s)
            i += 1
        if p_lines:
            blocks.append(Block(kind="paragraph", text=" ".join(p_lines)))

    return blocks


def inline_to_html(text: str, link_rewrite: str = "html") -> str:
    """Convierte formato inline Markdown (**negrita**, *cursiva*, `código`, enlaces, <br>) a HTML."""
    # Preserve <br> tokens temporarily
    sentinel_br = "___BR_TOKEN___"
    text = re.sub(r"<br\s*/?>", sentinel_br, text, flags=re.IGNORECASE)
    escaped = html.escape(text)

    # Inline code first (protect content inside backticks)
    code_tokens: List[str] = []

    def _stash_code(match: re.Match) -> str:
        code_tokens.append(f"<code>{match.group(1)}</code>")
        return f"___CODE_{len(code_tokens) - 1}___"

    escaped = re.sub(r"`([^`]+)`", _stash_code, escaped)

    # Markdown links [label](href)
    def _replace_link(match: re.Match) -> str:
        label = match.group(1)
        href = match.group(2)
        if link_rewrite == "html":
            if href.endswith("README.md"):
                href = href.replace("README.md", "index.html")
            elif href.endswith(".md"):
                href = href[:-3] + ".html"
        elif link_rewrite == "strip":
            return label
        return f'<a href="{href}">{label}</a>'

    escaped = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _replace_link, escaped)

    # Bold + italic
    escaped = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", escaped)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"\*(.+?)\*", r"<em>\1</em>", escaped)

    # Restore code tokens and <br>
    for idx, tok in enumerate(code_tokens):
        escaped = escaped.replace(f"___CODE_{idx}___", tok)
    escaped = escaped.replace(sentinel_br, "<br>")
    return escaped


def inline_to_plain(text: str) -> str:
    """Limpia marcas Markdown para texto plano (ODT/DOCX/GIFT)."""
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*\*(.+?)\*\*\*", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"\*(.+?)\*", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    return text.strip()


def split_inline_runs(text: str) -> List[Tuple[str, bool, bool]]:
    """Devuelve lista de tuplas (texto, bold, italic) para ODT/DOCX."""
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    pattern = re.compile(r"(\*\*\*[^*]+\*\*\*|\*\*[^*]+\*\*|\*[^*]+\*)")
    runs: List[Tuple[str, bool, bool]] = []
    pos = 0
    for m in pattern.finditer(text):
        if m.start() > pos:
            runs.append((text[pos:m.start()], False, False))
        tok = m.group(0)
        if tok.startswith("***"):
            runs.append((tok[3:-3], True, True))
        elif tok.startswith("**"):
            runs.append((tok[2:-2], True, False))
        else:
            runs.append((tok[1:-1], False, True))
        pos = m.end()
    if pos < len(text):
        runs.append((text[pos:], False, False))
    return runs


def blocks_to_html(blocks: List[Block], link_rewrite: str = "html", skip_first_h1: bool = False) -> str:
    """Convierte bloques a HTML semántico limpio."""
    out: List[str] = []
    skipped_h1 = False
    for b in blocks:
        if b.kind == "heading":
            if skip_first_h1 and b.level == 1 and not skipped_h1:
                skipped_h1 = True
                continue
            tag = f"h{min(4, max(1, b.level))}"
            out.append(f"<{tag}>{inline_to_html(b.text, link_rewrite)}</{tag}>")
        elif b.kind == "paragraph":
            out.append(f"<p>{inline_to_html(b.text, link_rewrite)}</p>")
        elif b.kind == "hr":
            out.append("<hr>")
        elif b.kind == "code":
            out.append(f'<pre class="schema"><code>{html.escape(b.text)}</code></pre>')
        elif b.kind == "quote":
            paras = [inline_to_html(ln, link_rewrite) for ln in b.text.split("\n") if ln.strip()]
            out.append('<blockquote class="callout">' + "<br>".join(paras) + "</blockquote>")
        elif b.kind == "table":
            if not b.rows:
                continue
            t = ['<div class="table-responsive my-3"><table class="table table-hover table-bordered align-middle mb-0">']
            t.append('<thead class="table-primary"><tr>' + "".join(f"<th>{inline_to_html(c, link_rewrite)}</th>" for c in b.rows[0]) + "</tr></thead>")
            t.append("<tbody>")
            for row in b.rows[1:]:
                t.append("<tr>" + "".join(f"<td>{inline_to_html(c, link_rewrite)}</td>" for c in row) + "</tr>")
            t.append("</tbody></table></div>")
            out.append("".join(t))
        elif b.kind == "list":
            tag = "ol" if b.ordered else "ul"
            items_html: List[str] = [f"<{tag}>"]
            for indent, txt in b.items:
                cls = ' class="subitem"' if indent > 0 else ""
                items_html.append(f"<li{cls}>{inline_to_html(txt, link_rewrite)}</li>")
            items_html.append(f"</{tag}>")
            out.append("\n".join(items_html))
        elif b.kind == "details":
            inner = blocks_to_html(b.children, link_rewrite=link_rewrite)
            out.append(
                f'<details class="solutions card border-success-subtle bg-success-subtle bg-opacity-10 p-3 my-3"><summary class="fw-bold text-success-emphasis">{html.escape(b.summary)}</summary>'
                f'<div class="solutions-body mt-2">{inner}</div></details>'
            )
    return "\n".join(out)
