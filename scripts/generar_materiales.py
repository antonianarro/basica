#!/usr/bin/env python3
"""
Generador todo-en-uno para los apuntes de IPE (FP Grado Básico, código 3159).
A partir de los archivos Markdown de ./unidades/ crea:
  1. web/          -> Web HTML navegable + cuadernillo-completo.html listo para imprimir a PDF
  2. diapositivas/ -> Presentaciones HTML interactivas 16:9 (1 por unidad + índice)
  3. documentos/odt/          -> Archivos editables OpenDocument (.odt) para LibreOffice Writer
  4. documentos/docx/         -> Archivos editables Word (.docx)
  5. documentos/aules-moodle/ -> Paquete HTML .zip para Aules/Moodle + Banco de preguntas GIFT

Sin dependencias externas: funciona 100 % offline con Python 3 estándar.
"""

from __future__ import annotations

import argparse
import html
import pathlib
import re
import zipfile
from dataclasses import dataclass
from typing import Dict, List, Tuple
from xml.sax.saxutils import escape as xml_escape

from md_parser import Block, blocks_to_html, inline_to_html, inline_to_plain, parse_markdown, split_inline_runs

ROOT = pathlib.Path(__file__).resolve().parent.parent
UNIDADES_DIR = ROOT / "unidades"
WEB_DIR = ROOT / "web"
SLIDES_DIR = ROOT / "diapositivas"
DOCS_DIR = ROOT / "documentos"
ODT_DIR = DOCS_DIR / "odt"
DOCX_DIR = DOCS_DIR / "docx"
AULES_DIR = DOCS_DIR / "aules-moodle"


@dataclass
class UnitDoc:
    course: int          # 1 o 2
    course_slug: str     # "primero" o "segundo"
    course_label: str    # "1.º FP Básica" o "2.º FP Básica"
    num: int
    slug: str            # ej. "1-01-trabajo-salud-y-prl"
    file_stem: str       # ej. "01-trabajo-salud-y-prl"
    title: str
    short_title: str
    ra_text: str
    md_path: pathlib.Path
    md_text: str
    blocks: List[Block]


COURSE_META = [
    (1, "primero", "1.º FP Básica", "1.º Curso · Prevención y Orientación Profesional (RA 1–RA 7)"),
    (2, "segundo", "2.º FP Básica", "2.º Curso · Empleabilidad y Relaciones Laborales (RA 8–RA 9)"),
]


def load_units() -> List[UnitDoc]:
    units: List[UnitDoc] = []
    for course_num, c_slug, c_label, _ in COURSE_META:
        c_dir = UNIDADES_DIR / c_slug
        if not c_dir.is_dir():
            continue
        for idx, md_path in enumerate(sorted(c_dir.glob("*.md")), start=1):
            md_text = md_path.read_text(encoding="utf-8")
            blocks = parse_markdown(md_text, strip_nav=True)
            title = md_path.stem
            ra_text = ""
            for b in blocks:
                if b.kind == "heading" and b.level == 1:
                    title = inline_to_plain(b.text)
                    break
            for b in blocks:
                if b.kind == "quote" and "Resultado de Aprendizaje" in b.text:
                    ra_text = inline_to_plain(b.text)
                    break
            short_title = re.sub(r"^(UD|Tema)\s+\d+:\s*", "", title)
            units.append(
                UnitDoc(
                    course=course_num,
                    course_slug=c_slug,
                    course_label=c_label,
                    num=idx,
                    slug=f"{course_num}-{md_path.stem}",
                    file_stem=md_path.stem,
                    title=title,
                    short_title=short_title,
                    ra_text=ra_text,
                    md_path=md_path,
                    md_text=md_text,
                    blocks=blocks,
                )
            )
    return units


# ============================================================================
# 1. WEB HTML MODERNA CON BOOTSTRAP 5.3 + CUADERNILLO IMPRIMIBLE A PDF
# ============================================================================

BS_CSS_CDN = "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
BS_ICONS_CDN = "https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css"
BS_JS_CDN = "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"

WEB_CSS = """
:root {
  --ipe-primary: #1d4ed8;
  --ipe-secondary: #0f766e;
  --ipe-hero-start: #1e3a8a;
  --ipe-hero-mid: #1d4ed8;
  --ipe-hero-end: #0f766e;
  --ipe-code-bg: #0f172a;
  --ipe-code-fg: #e2e8f0;
}
html { scroll-behavior: smooth; }
body {
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", Ubuntu, sans-serif;
  background-color: var(--bs-tertiary-bg, #f4f7fb);
  color: var(--bs-body-color, #1e293b);
  line-height: 1.65;
}
/* Barra de progreso de lectura */
#read-progress {
  position: fixed;
  top: 0;
  left: 0;
  height: 4px;
  width: 0%;
  background: linear-gradient(90deg, #38bdf8, #2dd4bf);
  z-index: 1080;
  transition: width 0.1s linear;
}
/* Navbar moderna */
.ipe-navbar {
  background: linear-gradient(90deg, #0f172a 0%, #1e3a8a 60%, #0f766e 100%);
}
/* Hero moderno */
.ipe-hero {
  background: linear-gradient(135deg, var(--ipe-hero-start) 0%, var(--ipe-hero-mid) 58%, var(--ipe-hero-end) 100%);
  color: #fff;
  border-radius: 1.15rem;
  padding: 2.25rem 2.25rem;
  box-shadow: 0 14px 36px rgba(29, 78, 216, 0.18);
  position: relative;
  overflow: hidden;
}
.ipe-hero::after {
  content: "";
  position: absolute;
  right: -60px;
  top: -60px;
  width: 240px;
  height: 240px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.08);
  pointer-events: none;
}
.ipe-ra-box {
  background: rgba(255, 255, 255, 0.14);
  border: 1px solid rgba(255, 255, 255, 0.25);
  border-radius: 0.75rem;
  padding: 0.85rem 1.1rem;
  backdrop-filter: blur(4px);
}
/* Sidebar TOC sticky */
.toc-sticky {
  position: sticky;
  top: 5.2rem;
  max-height: calc(100vh - 6.5rem);
  overflow-y: auto;
}
.toc-link {
  display: block;
  padding: 0.42rem 0.7rem;
  border-radius: 0.5rem;
  color: var(--bs-secondary-color, #475569);
  text-decoration: none;
  font-size: 0.9rem;
  border-left: 3px solid transparent;
  transition: all 0.15s ease;
}
.toc-link:hover, .toc-link.active {
  background: rgba(29, 78, 216, 0.09);
  color: var(--ipe-primary);
  border-left-color: var(--ipe-primary);
  font-weight: 600;
}
/* Tarjetas de sección */
.section-card {
  border-radius: 1rem;
  scroll-margin-top: 5rem;
}
.section-card h2 {
  font-size: 1.4rem;
  font-weight: 700;
  color: var(--bs-emphasis-color, #0f172a);
  margin-bottom: 1rem;
  padding-bottom: 0.55rem;
  border-bottom: 2px solid var(--bs-border-color, #dbe3ee);
  display: flex;
  align-items: center;
  gap: 0.55rem;
}
.section-card h3 {
  font-size: 1.12rem;
  font-weight: 700;
  color: var(--ipe-secondary);
  margin-top: 1.35rem;
  margin-bottom: 0.55rem;
}
.section-card h4 {
  font-size: 1rem;
  font-weight: 700;
  margin-top: 1rem;
}
.section-activities { border-top: 4px solid #0f766e !important; }
.section-quiz { border-top: 4px solid #4f46e5 !important; }
.section-summary { border-top: 4px solid #1d4ed8 !important; }
.section-glossary { border-top: 4px solid #d97706 !important; }
/* Callouts y esquemas */
blockquote.callout {
  margin: 1rem 0;
  padding: 0.95rem 1.15rem;
  background: rgba(29, 78, 216, 0.08);
  border-left: 4px solid var(--ipe-primary);
  border-radius: 0 0.65rem 0.65rem 0;
}
pre.schema {
  background: var(--ipe-code-bg);
  color: var(--ipe-code-fg);
  padding: 1.05rem 1.25rem;
  border-radius: 0.85rem;
  overflow-x: auto;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.87rem;
  line-height: 1.48;
}
pre.schema code { background: transparent; color: inherit; padding: 0; }
li.subitem { margin-left: 1.25rem; list-style-type: circle; }
/* Test interactivo */
.quiz-option {
  cursor: pointer;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}
.quiz-option:hover { background-color: rgba(29, 78, 216, 0.06); }
.quiz-option.opt-correct {
  background-color: rgba(25, 135, 84, 0.15) !important;
  border-color: #198754 !important;
  font-weight: 600;
}
.quiz-option.opt-wrong {
  background-color: rgba(220, 53, 69, 0.14) !important;
  border-color: #dc3545 !important;
}
/* Tarjetas de inicio */
.unit-card {
  transition: transform 0.18s ease, box-shadow 0.18s ease;
  border-radius: 1rem;
}
.unit-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 12px 26px rgba(15, 23, 42, 0.1) !important;
}
/* Cuadernillo imprimible */
.cover {
  text-align: center;
  padding: 3rem 1.5rem 2.25rem;
  border-bottom: 3px solid var(--ipe-primary);
  margin-bottom: 2rem;
}
.unit-break { page-break-before: always; break-before: page; }
/* Botón volver arriba */
#back-to-top {
  position: fixed;
  right: 1.25rem;
  bottom: 1.25rem;
  z-index: 1050;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.2s ease, transform 0.2s ease;
  transform: translateY(10px);
}
#back-to-top.show {
  opacity: 1;
  pointer-events: auto;
  transform: translateY(0);
}
.ipe-navbar .nav-link.active {
  background: rgba(255, 255, 255, 0.18);
  border-radius: 0.5rem;
  font-weight: 600;
}
.unit-mini-link {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.35rem 0.55rem;
  border-radius: 0.45rem;
  text-decoration: none;
  font-size: 0.84rem;
  color: var(--bs-secondary-color, #475569);
}
.unit-mini-link:hover { background: rgba(29, 78, 216, 0.08); color: var(--ipe-primary); }
.unit-mini-link.current {
  background: rgba(29, 78, 216, 0.12);
  color: var(--ipe-primary);
  font-weight: 700;
}
/* Fallback mínimo por si se abre sin conexión a CDN */
.fallback-wrap { max-width: 1180px; margin: 0 auto; padding: 1.25rem; }
body.hide-solutions details.solutions { display: none !important; }
@media print {
  body { background: #fff !important; color: #000 !important; font-size: 10.5pt; line-height: 1.45; }
  body.hide-solutions details.solutions { display: none !important; }
  .no-print, #read-progress, #back-to-top, .ipe-navbar, .toc-col, .interactive-only { display: none !important; }
  .print-full-width { width: 100% !important; max-width: 100% !important; flex: 0 0 100% !important; }
  .ipe-hero {
    background: #eff6ff !important;
    color: #0f172a !important;
    box-shadow: none !important;
    border: 1.5px solid #1d4ed8 !important;
    padding: 1.2rem !important;
  }
  .ipe-ra-box { background: #fff !important; color: #1e293b !important; border-color: #cbd5e1 !important; }
  .section-card { box-shadow: none !important; border: 1px solid #e2e8f0 !important; break-inside: auto; }
  pre.schema { background: #f8fafc !important; color: #0f172a !important; border: 1px solid #cbd5e1; white-space: pre-wrap; }
  blockquote.callout { background: #f8fafc !important; color: #0f172a !important; }
  h2, h3 { page-break-after: avoid; break-after: avoid; }
  table, blockquote, pre { page-break-inside: avoid; break-inside: avoid; }
}
""".strip()


WEB_JS = """
// Modo oscuro / claro persistente
(function initTheme() {
  const saved = localStorage.getItem('ipe-theme') || 'light';
  document.documentElement.setAttribute('data-bs-theme', saved);
  const btn = document.getElementById('theme-toggle');
  if (btn) btn.innerHTML = saved === 'dark' ? '<i class="bi bi-sun-fill"></i>' : '<i class="bi bi-moon-stars-fill"></i>';
})();

function toggleTheme() {
  const cur = document.documentElement.getAttribute('data-bs-theme') || 'light';
  const next = cur === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-bs-theme', next);
  localStorage.setItem('ipe-theme', next);
  const btn = document.getElementById('theme-toggle');
  if (btn) btn.innerHTML = next === 'dark' ? '<i class="bi bi-sun-fill"></i>' : '<i class="bi bi-moon-stars-fill"></i>';
}

function applySolutionsState(show) {
  document.body.classList.toggle('hide-solutions', !show);
  document.querySelectorAll('details.solutions').forEach(d => { d.open = show; });
  const btn = document.getElementById('solutions-toggle');
  if (btn) {
    btn.classList.toggle('btn-warning', show);
    btn.classList.toggle('text-dark', show);
    btn.classList.toggle('btn-outline-light', !show);
    btn.innerHTML = show
      ? '<i class="bi bi-eye-fill me-1"></i>Soluciones: ON'
      : '<i class="bi bi-eye-slash-fill me-1"></i>Soluciones: OFF';
    btn.title = show ? 'Ocultar soluciones y pautas docentes' : 'Mostrar soluciones y pautas docentes';
  }
}

(function initSolutions() {
  const params = new URLSearchParams(window.location.search);
  let show = localStorage.getItem('ipe-solutions') === '1';
  if (params.get('soluciones') === '1') show = true;
  else if (params.get('soluciones') === '0') show = false;
  applySolutionsState(show);
})();

function toggleSolutions() {
  const show = document.body.classList.contains('hide-solutions');
  localStorage.setItem('ipe-solutions', show ? '1' : '0');
  applySolutionsState(show);
}

function toggleAllSolutions(openState) {
  applySolutionsState(Boolean(openState));
}

function printDocument(includeSolutions) {
  const prevShow = !document.body.classList.contains('hide-solutions');
  if (typeof includeSolutions === 'boolean') applySolutionsState(includeSolutions);
  window.print();
  if (typeof includeSolutions === 'boolean') applySolutionsState(prevShow);
}

// Barra de progreso de lectura + TOC activo + botón volver arriba
window.addEventListener('scroll', () => {
  const bar = document.getElementById('read-progress');
  if (bar) {
    const h = document.documentElement;
    const pct = (h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight)) * 100;
    bar.style.width = Math.min(100, Math.max(0, pct)) + '%';
  }
  const topBtn = document.getElementById('back-to-top');
  if (topBtn) topBtn.classList.toggle('show', window.scrollY > 360);
  const tocLinks = document.querySelectorAll('.toc-link');
  if (tocLinks.length) {
    let activeId = null;
    document.querySelectorAll('.section-card[id]').forEach(sec => {
      if (sec.getBoundingClientRect().top <= 130) activeId = sec.id;
    });
    tocLinks.forEach(a => a.classList.toggle('active', a.getAttribute('href') === '#' + activeId));
  }
});

// Respaldo ligero si Bootstrap JS no carga (modo 100 % sin conexión)
(function offlineBootstrapFallback() {
  if (typeof window.bootstrap !== 'undefined') return;
  document.querySelectorAll('[data-bs-toggle="dropdown"]').forEach(btn => {
    btn.addEventListener('click', e => {
      e.preventDefault();
      const menu = btn.nextElementSibling;
      if (menu) menu.classList.toggle('show');
    });
  });
  document.querySelectorAll('[data-bs-toggle="pill"]').forEach(tabBtn => {
    tabBtn.addEventListener('click', () => {
      const targetSel = tabBtn.getAttribute('data-bs-target');
      const nav = tabBtn.closest('.nav');
      if (nav) nav.querySelectorAll('.nav-link').forEach(b => b.classList.remove('active'));
      tabBtn.classList.add('active');
      const pane = document.querySelector(targetSel);
      if (pane && pane.parentElement) {
        pane.parentElement.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('show', 'active'));
        pane.classList.add('show', 'active');
      }
    });
  });
})();

// Test interactivo autocorregible
function checkInteractiveQuiz() {
  const questions = document.querySelectorAll('.iq-card');
  if (!questions.length) return;
  let correct = 0;
  let answered = 0;
  questions.forEach(card => {
    const ans = card.dataset.answer;
    const fb = card.dataset.feedback || '';
    const chosen = card.querySelector('input[type="radio"]:checked');
    const fbBox = card.querySelector('.iq-feedback');
    card.querySelectorAll('.quiz-option').forEach(lbl => lbl.classList.remove('opt-correct', 'opt-wrong'));
    if (chosen) {
      answered++;
      const chosenLbl = chosen.closest('.quiz-option');
      if (chosen.value === ans) {
        correct++;
        chosenLbl.classList.add('opt-correct');
        fbBox.className = 'iq-feedback alert alert-success py-2 px-3 mt-2 mb-0 small';
        fbBox.innerHTML = '<strong>¡Correcto!</strong> ' + fb;
      } else {
        chosenLbl.classList.add('opt-wrong');
        const rightInput = card.querySelector('input[value="' + ans + '"]');
        if (rightInput) rightInput.closest('.quiz-option').classList.add('opt-correct');
        fbBox.className = 'iq-feedback alert alert-danger py-2 px-3 mt-2 mb-0 small';
        fbBox.innerHTML = '<strong>Respuesta correcta: ' + ans + ')</strong> — ' + fb;
      }
      fbBox.classList.remove('d-none');
    } else {
      fbBox.className = 'iq-feedback alert alert-warning py-2 px-3 mt-2 mb-0 small';
      fbBox.innerHTML = 'Sin responder. Selecciona una opción y vuelve a corregir.';
      fbBox.classList.remove('d-none');
    }
  });
  const total = questions.length;
  const pct = Math.round((correct / total) * 100);
  const res = document.getElementById('iq-result');
  if (res) {
    const tone = pct >= 80 ? 'success' : (pct >= 50 ? 'warning' : 'danger');
    const msg = pct >= 80 ? '¡Excelente dominio de la unidad!' : (pct >= 50 ? 'Buen trabajo, repasa las preguntas marcadas.' : 'Conviene repasar el resumen antes de intentarlo de nuevo.');
    res.className = 'alert alert-' + tone + ' mt-3 mb-0';
    res.innerHTML = '<div class="d-flex justify-content-between align-items-center flex-wrap gap-2"><div><strong>Resultado: ' + correct + ' / ' + total + ' (' + pct + '%)</strong> — ' + msg + '</div><span class="badge text-bg-' + tone + ' fs-6">Nota: ' + (correct * 10 / total).toFixed(1) + '</span></div>';
    res.classList.remove('d-none');
  }
}

function resetInteractiveQuiz() {
  document.querySelectorAll('.iq-card').forEach(card => {
    card.querySelectorAll('input[type="radio"]').forEach(r => r.checked = false);
    card.querySelectorAll('.quiz-option').forEach(l => l.classList.remove('opt-correct', 'opt-wrong'));
    const fbBox = card.querySelector('.iq-feedback');
    if (fbBox) fbBox.classList.add('d-none');
  });
  const res = document.getElementById('iq-result');
  if (res) res.classList.add('d-none');
}

// Laboratorio interactivo UD 1: Calculadora RIASEC + Borrador DAFO guardado en localStorage
function calcRiasec() {
  const labels = {
    R: ['Realista (Práctico)', 'Electricidad, mecánica, mantenimiento, informática de sistemas, cocina o jardinería.'],
    I: ['Investigador (Analítico)', 'Soporte informático, diagnóstico de averías, laboratorio o control técnico.'],
    A: ['Artístico (Creativo)', 'Peluquería y estética, cocina creativa, diseño gráfico, escaparatismo o carpintería.'],
    S: ['Social (Personas)', 'Comercio, recepción, atención a clientes, hostelería o atención sociosanitaria.'],
    E: ['Emprendedor (Iniciativa)', 'Ventas, encargado de tienda, gestión de proyectos o trabajo autónomo.'],
    C: ['Convencional (Organizado)', 'Servicios administrativos, archivo digital, almacén o control de pedidos.']
  };
  const scores = Object.keys(labels).map(k => {
    const el = document.getElementById('riasec-' + k);
    return { key: k, val: el ? parseInt(el.value, 10) : 3 };
  }).sort((a, b) => b.val - a.val);
  const top1 = scores[0], top2 = scores[1];
  const out = document.getElementById('riasec-result');
  if (out) {
    out.innerHTML =
      '<div class="alert alert-primary mb-0">' +
      '<h6 class="fw-bold mb-2"><i class="bi bi-compass-fill me-1"></i>Tus dos perfiles predominantes: ' + top1.key + ' + ' + top2.key + '</h6>' +
      '<p class="mb-1"><strong>1.º ' + labels[top1.key][0] + ' (' + top1.val + '/5):</strong> ' + labels[top1.key][1] + '</p>' +
      '<p class="mb-0"><strong>2.º ' + labels[top2.key][0] + ' (' + top2.val + '/5):</strong> ' + labels[top2.key][1] + '</p>' +
      '</div>';
  }
}

(function initDafoDraft() {
  const fields = ['dafo-f', 'dafo-d', 'dafo-o', 'dafo-a'];
  fields.forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    el.value = localStorage.getItem('ipe-' + id) || '';
    el.addEventListener('input', () => localStorage.setItem('ipe-' + id, el.value));
  });
})();

function clearDafoDraft() {
  ['dafo-f', 'dafo-d', 'dafo-o', 'dafo-a'].forEach(id => {
    localStorage.removeItem('ipe-' + id);
    const el = document.getElementById(id);
    if (el) el.value = '';
  });
}
""".strip()


def slugify_id(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", inline_to_plain(text).lower()).strip("-")
    return s[:48] or "sec"


def build_unit_dropdown_items(units: List[UnitDoc], prefix: str, active_slug: str = "") -> str:
    items: List[str] = []
    for c_num, _, c_label, _ in COURSE_META:
        c_units = [u for u in units if u.course == c_num]
        if not c_units:
            continue
        items.append(f'<li><h6 class="dropdown-header">{html.escape(c_label)}</h6></li>')
        for u in c_units:
            is_act = u.slug == active_slug
            cls = "dropdown-item active" if is_act else "dropdown-item"
            badge = "badge text-bg-light text-primary me-1" if is_act else ("badge text-bg-primary me-1" if c_num == 1 else "badge text-bg-success me-1")
            check = ' <i class="bi bi-check2 ms-1"></i>' if is_act else ""
            items.append(
                f'<li><a class="{cls}" href="{prefix}{u.slug}.html"><span class="{badge}">{u.course}.º · T{u.num}</span> {html.escape(u.short_title)}{check}</a></li>'
            )
    return "".join(items)


def build_unit_mini_nav(units: List[UnitDoc], prefix: str, active_slug: str = "") -> str:
    parts: List[str] = []
    for c_num, _, c_label, _ in COURSE_META:
        c_units = [u for u in units if u.course == c_num]
        if not c_units:
            continue
        parts.append(f'<div class="small fw-bold text-body-secondary mt-2 mb-1">{html.escape(c_label)}</div>')
        for u in c_units:
            is_act = u.slug == active_slug
            cls = "unit-mini-link current" if is_act else "unit-mini-link"
            b_cls = "text-bg-primary" if is_act else ("text-bg-secondary" if c_num == 1 else "text-bg-success")
            parts.append(
                f'<a class="{cls}" href="{prefix}{u.slug}.html">'
                f'<span class="badge {b_cls}">T{u.num}</span>'
                f'<span class="text-truncate">{html.escape(u.short_title)}</span></a>'
            )
    return "".join(parts)


def build_downloads_dropdown(docs_prefix: str) -> str:
    return f"""
        <li class="nav-item dropdown">
          <a class="nav-link dropdown-toggle text-white" href="#" role="button" data-bs-toggle="dropdown" aria-expanded="false">
            <i class="bi bi-download me-1"></i>Descargas
          </a>
          <ul class="dropdown-menu dropdown-menu-end shadow">
            <li><h6 class="dropdown-header">1.º FP Básica (8 temas)</h6></li>
            <li><a class="dropdown-item" href="{docs_prefix}odt/primero/IPE_1_FPB_Completo.odt"><i class="bi bi-file-earmark-text text-success me-2"></i>1.º LibreOffice (.odt)</a></li>
            <li><a class="dropdown-item" href="{docs_prefix}docx/primero/IPE_1_FPB_Completo.docx"><i class="bi bi-file-earmark-word text-primary me-2"></i>1.º Word (.docx)</a></li>
            <li><a class="dropdown-item" href="{docs_prefix}aules-moodle/IPE_1_FPB_Preguntas_GIFT.txt"><i class="bi bi-ui-checks text-info me-2"></i>1.º Banco GIFT (80 preg.)</a></li>
            <li><hr class="dropdown-divider"></li>
            <li><h6 class="dropdown-header">2.º FP Básica (6 temas)</h6></li>
            <li><a class="dropdown-item" href="{docs_prefix}odt/segundo/IPE_2_FPB_Completo.odt"><i class="bi bi-file-earmark-text text-success me-2"></i>2.º LibreOffice (.odt)</a></li>
            <li><a class="dropdown-item" href="{docs_prefix}docx/segundo/IPE_2_FPB_Completo.docx"><i class="bi bi-file-earmark-word text-primary me-2"></i>2.º Word (.docx)</a></li>
            <li><a class="dropdown-item" href="{docs_prefix}aules-moodle/IPE_2_FPB_Preguntas_GIFT.txt"><i class="bi bi-ui-checks text-info me-2"></i>2.º Banco GIFT (60 preg.)</a></li>
            <li><hr class="dropdown-divider"></li>
            <li><h6 class="dropdown-header">Aules / Moodle (Completo)</h6></li>
            <li><a class="dropdown-item" href="{docs_prefix}aules-moodle/IPE_FP_Basica_Aules_Paquete_HTML.zip"><i class="bi bi-file-earmark-zip text-warning me-2"></i>Paquete HTML (.zip)</a></li>
            <li><a class="dropdown-item" href="{docs_prefix}aules-moodle/IPE_FP_Basica_Preguntas_GIFT.txt"><i class="bi bi-ui-checks-grid text-info me-2"></i>Banco completo GIFT (140 preg.)</a></li>
          </ul>
        </li>"""


def render_web_page(
    title: str,
    body_html: str,
    css_href: str,
    home_href: str,
    extra_nav: str = "",
    units_dropdown_html: str = "",
    use_wide_layout: bool = True,
    active_nav: str = "",
    offcanvas_body: str = "",
) -> str:
    home_cls = "nav-link text-white active" if active_nav == "home" else "nav-link text-white"
    units_cls = "nav-link dropdown-toggle text-white active" if active_nav == "units" else "nav-link dropdown-toggle text-white"
    dropdown_block = ""
    if units_dropdown_html:
        dropdown_block = f"""
        <li class="nav-item dropdown">
          <a class="{units_cls}" href="#" role="button" data-bs-toggle="dropdown" aria-expanded="false">
            <i class="bi bi-journal-bookmark-fill me-1"></i>Unidades
          </a>
          <ul class="dropdown-menu dropdown-menu-end shadow">
            {units_dropdown_html}
          </ul>
        </li>"""

    offcanvas_btn = ""
    offcanvas_drawer = ""
    if offcanvas_body:
        offcanvas_btn = """
        <button class="btn btn-sm btn-outline-light d-lg-none me-2" type="button" data-bs-toggle="offcanvas" data-bs-target="#ipeSidebarMenu" aria-controls="ipeSidebarMenu" title="Abrir índice y temario">
          <i class="bi bi-list fs-5"></i>
        </button>"""
        offcanvas_drawer = f"""
  <div class="offcanvas offcanvas-start no-print" tabindex="-1" id="ipeSidebarMenu" aria-labelledby="ipeSidebarMenuLabel">
    <div class="offcanvas-header border-bottom">
      <h5 class="offcanvas-title fw-bold" id="ipeSidebarMenuLabel"><i class="bi bi-compass me-1 text-primary"></i>Navegación IPE</h5>
      <button type="button" class="btn-close" data-bs-dismiss="offcanvas" aria-label="Cerrar"></button>
    </div>
    <div class="offcanvas-body">
      {offcanvas_body}
    </div>
  </div>"""

    container_cls = "container-xl py-4 fallback-wrap" if use_wide_layout else "container py-4 fallback-wrap"
    return f"""<!DOCTYPE html>
<html lang="es" data-bs-theme="light">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)} — IPE FP Básica</title>
  <link href="{BS_CSS_CDN}" rel="stylesheet">
  <link href="{BS_ICONS_CDN}" rel="stylesheet">
  <link rel="stylesheet" href="{css_href}">
</head>
<body class="hide-solutions">
  <div id="read-progress" class="no-print"></div>
  <nav class="navbar navbar-expand-lg navbar-dark ipe-navbar sticky-top shadow-sm no-print">
    <div class="container-xl">
      <div class="d-flex align-items-center">
        {offcanvas_btn}
        <a class="navbar-brand fw-bold d-flex align-items-center gap-2 mb-0" href="{home_href}">
          <i class="bi bi-mortarboard-fill"></i>
          <span>IPE · FP Básica</span>
          <span class="badge bg-light text-primary d-none d-sm-inline">3159</span>
        </a>
      </div>
      <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#ipeNav" aria-controls="ipeNav" aria-expanded="false" aria-label="Menú">
        <span class="navbar-toggler-icon"></span>
      </button>
      <div class="collapse navbar-collapse" id="ipeNav">
        <ul class="navbar-nav ms-auto align-items-lg-center gap-1">
          <li class="nav-item"><a class="{home_cls}" href="{home_href}"><i class="bi bi-house-door-fill me-1"></i>Inicio</a></li>
          {dropdown_block}
          {extra_nav}
          <li class="nav-item ms-lg-2 mt-2 mt-lg-0 d-flex flex-wrap gap-1">
            <button id="solutions-toggle" class="btn btn-sm btn-outline-light" onclick="toggleSolutions()" title="Mostrar u ocultar soluciones y pautas docentes">
              <i class="bi bi-eye-slash-fill me-1"></i>Soluciones: OFF
            </button>
            <button class="btn btn-sm btn-outline-light" onclick="printDocument(false)" title="Imprimir o guardar PDF sin soluciones">
              <i class="bi bi-printer me-1"></i>PDF
            </button>
            <button class="btn btn-sm btn-light text-primary fw-semibold" onclick="printDocument(true)" title="Imprimir o guardar PDF con soluciones">
              <i class="bi bi-file-earmark-check me-1"></i>PDF + Sol.
            </button>
            <button id="theme-toggle" class="btn btn-sm btn-outline-light" onclick="toggleTheme()" title="Cambiar modo claro/oscuro">
              <i class="bi bi-moon-stars-fill"></i>
            </button>
          </li>
        </ul>
      </div>
    </div>
  </nav>{offcanvas_drawer}
  <main class="{container_cls}">
    {body_html}
  </main>
  <button id="back-to-top" class="btn btn-primary rounded-circle shadow no-print" onclick="window.scrollTo({{top:0,behavior:'smooth'}})" title="Volver arriba" style="width:44px;height:44px;">
    <i class="bi bi-arrow-up"></i>
  </button>
  <footer class="text-center text-body-secondary small py-4 border-top mt-4 no-print">
    Módulo profesional <strong>3159 · Itinerario Personal para la Empleabilidad (IPE)</strong> — FP de Grado Básico (LO 3/2022 · RD 659/2023 · RD 498/2024)
  </footer>
  <script src="{BS_JS_CDN}"></script>
  <script>{WEB_JS}</script>
</body>
</html>
"""


def parse_quiz_questions(md_text: str) -> List[Tuple[int, str, List[Tuple[str, str]], str, str]]:
    """Extrae preguntas (num, enunciado, [(letra, texto)], correcta, explicacion) para el test interactivo."""
    m_test = re.search(r"## Test de autoevaluación(.*?)## Resumen rápido", md_text, flags=re.S)
    if not m_test:
        return []
    section = m_test.group(1)
    answers: Dict[int, Tuple[str, str]] = {}
    for m_ans in re.finditer(r"^\s*(\d+)\.\s+\*\*([a-d])\)\*\*\s*(.+)$", section, flags=re.M):
        answers[int(m_ans.group(1))] = (m_ans.group(2).lower(), m_ans.group(3).strip())

    out: List[Tuple[int, str, List[Tuple[str, str]], str, str]] = []
    for qb in re.split(r"(?=^\*\*\d+\.\s)", section, flags=re.M):
        first_line = qb.split("\n")[0].strip()
        m_q = re.match(r"^\*\*(\d+)\.\s+(.*?)\*\*\s*$", first_line)
        if not m_q:
            continue
        qnum = int(m_q.group(1))
        qtext = m_q.group(2).strip()
        opts = re.findall(r"^\s*-\s+([a-d])\)\s+(.+)$", qb, flags=re.M)
        if opts and qnum in answers:
            corr, fb = answers[qnum]
            out.append((qnum, qtext, opts, corr, fb))
    return out


def render_interactive_quiz_html(u: UnitDoc) -> str:
    questions = parse_quiz_questions(u.md_text)
    if not questions:
        return ""
    cards: List[str] = []
    for qnum, qtext, opts, corr, fb in questions:
        opts_html = []
        for letter, opt_txt in opts:
            oid = f"c{u.course}_t{u.num}_q{qnum}_{letter}"
            opts_html.append(
                f'<label class="list-group-item quiz-option d-flex align-items-start gap-2" for="{oid}">'
                f'<input class="form-check-input mt-1 flex-shrink-0" type="radio" name="c{u.course}_t{u.num}_q{qnum}" id="{oid}" value="{letter}">'
                f'<span><strong>{letter})</strong> {inline_to_html(opt_txt, "strip")}</span></label>'
            )
        cards.append(
            f'<div class="card border mb-3 iq-card" data-answer="{corr}" data-feedback="{html.escape(inline_to_plain(fb))}">'
            f'<div class="card-body">'
            f'<p class="fw-semibold mb-2"><span class="badge text-bg-primary me-2">{qnum}</span>{inline_to_html(qtext, "strip")}</p>'
            f'<div class="list-group list-group-flush border rounded">{"".join(opts_html)}</div>'
            f'<div class="iq-feedback d-none"></div>'
            f'</div></div>'
        )
    return (
        '<div class="interactive-only">'
        '<p class="text-body-secondary small mb-3"><i class="bi bi-lightning-charge-fill text-warning me-1"></i>Marca tus respuestas y pulsa <strong>Corregir test</strong> para obtener tu puntuación al instante.</p>'
        + "".join(cards)
        + '<div class="d-flex flex-wrap gap-2 mt-3">'
        '<button type="button" class="btn btn-primary" onclick="checkInteractiveQuiz()"><i class="bi bi-check2-circle me-1"></i>Corregir test</button>'
        '<button type="button" class="btn btn-outline-secondary" onclick="resetInteractiveQuiz()"><i class="bi bi-arrow-counterclockwise me-1"></i>Reiniciar</button>'
        '</div><div id="iq-result" class="d-none"></div>'
        '</div>'
    )


def render_ud1_interactive_lab() -> str:
    """Widget Bootstrap 5 exclusivo de la UD 1: Calculadora RIASEC + Borrador DAFO."""
    riasec_rows = [
        ("R", "Realista (Práctico)", "Trabajar con herramientas, máquinas, tecnología o actividades manuales"),
        ("I", "Investigador (Analítico)", "Investigar averías, entender cómo funcionan las cosas y resolver problemas"),
        ("A", "Artístico (Creativo)", "Diseñar, decorar, cocinar de forma creativa o cuidar la estética"),
        ("S", "Social (Personas)", "Atender al público, escuchar, ayudar, cuidar o enseñar a otros"),
        ("E", "Emprendedor (Iniciativa)", "Vender, convencer, coordinar equipos o impulsar un proyecto propio"),
        ("C", "Convencional (Organizado)", "Ordenar documentos, llevar control de datos, archivo o almacén"),
    ]
    sliders = "".join(
        f"""<div class="col-md-6">
          <label for="riasec-{k}" class="form-label fw-semibold mb-1 d-flex justify-content-between">
            <span><span class="badge text-bg-primary me-1">{k}</span> {name}</span>
            <span class="text-primary fw-bold" id="riasec-val-{k}">3</span>
          </label>
          <div class="small text-body-secondary mb-1">{desc}</div>
          <input type="range" class="form-range" min="1" max="5" value="3" id="riasec-{k}"
            oninput="document.getElementById('riasec-val-{k}').textContent=this.value">
        </div>"""
        for k, name, desc in riasec_rows
    )
    return f"""
    <section id="lab-autoconocimiento" class="card border-0 shadow-sm mb-4 section-card interactive-only" style="border-top: 4px solid #0ea5e9 !important;">
      <div class="card-body p-4">
        <h2><i class="bi bi-stars text-info"></i> Laboratorio interactivo: descubre tu perfil</h2>
        <ul class="nav nav-pills mb-3" role="tablist">
          <li class="nav-item" role="presentation">
            <button class="nav-link active" data-bs-toggle="pill" data-bs-target="#tab-riasec" type="button">
              <i class="bi bi-compass me-1"></i>Calculadora RIASEC
            </button>
          </li>
          <li class="nav-item" role="presentation">
            <button class="nav-link" data-bs-toggle="pill" data-bs-target="#tab-dafo" type="button">
              <i class="bi bi-grid-2x2 me-1"></i>Mi borrador DAFO
            </button>
          </li>
        </ul>
        <div class="tab-content">
          <div class="tab-pane fade show active" id="tab-riasec">
            <p class="small text-body-secondary">Puntúa del <strong>1 (nada)</strong> al <strong>5 (mucho)</strong> cuánto te atraen estas tareas y pulsa en calcular:</p>
            <div class="row g-3">{sliders}</div>
            <div class="mt-3 d-flex align-items-center gap-2">
              <button type="button" class="btn btn-primary" onclick="calcRiasec()"><i class="bi bi-magic me-1"></i>Calcular mi perfil RIASEC</button>
            </div>
            <div id="riasec-result" class="mt-3"></div>
          </div>
          <div class="tab-pane fade" id="tab-dafo">
            <p class="small text-body-secondary">Escribe tu borrador DAFO personal. Se guarda automáticamente en este navegador para que puedas continuarlo o imprimirlo.</p>
            <div class="row g-3">
              <div class="col-md-6">
                <div class="p-3 rounded border border-success-subtle bg-success-subtle bg-opacity-10 h-100">
                  <label for="dafo-f" class="form-label fw-bold text-success"><i class="bi bi-plus-circle-fill me-1"></i>Fortalezas (Interno +)</label>
                  <textarea id="dafo-f" class="form-control" rows="3" placeholder="Ej.: Soy puntual, aprendo rápido en taller..."></textarea>
                </div>
              </div>
              <div class="col-md-6">
                <div class="p-3 rounded border border-primary-subtle bg-primary-subtle bg-opacity-10 h-100">
                  <label for="dafo-o" class="form-label fw-bold text-primary"><i class="bi bi-lightbulb-fill me-1"></i>Oportunidades (Externo +)</label>
                  <textarea id="dafo-o" class="form-control" rows="3" placeholder="Ej.: Prácticas en empresa, acceso directo a Grado Medio..."></textarea>
                </div>
              </div>
              <div class="col-md-6">
                <div class="p-3 rounded border border-warning-subtle bg-warning-subtle bg-opacity-10 h-100">
                  <label for="dafo-d" class="form-label fw-bold text-warning-emphasis"><i class="bi bi-exclamation-triangle-fill me-1"></i>Debilidades (Interno -)</label>
                  <textarea id="dafo-d" class="form-control" rows="3" placeholder="Ej.: Me pongo nervioso al exponer, me distraigo con el móvil..."></textarea>
                </div>
              </div>
              <div class="col-md-6">
                <div class="p-3 rounded border border-danger-subtle bg-danger-subtle bg-opacity-10 h-100">
                  <label for="dafo-a" class="form-label fw-bold text-danger"><i class="bi bi-shield-exclamation me-1"></i>Amenazas (Externo -)</label>
                  <textarea id="dafo-a" class="form-control" rows="3" placeholder="Ej.: Pocos horarios de bus, candidatos con más experiencia..."></textarea>
                </div>
              </div>
            </div>
            <div class="mt-3">
              <button type="button" class="btn btn-sm btn-outline-danger" onclick="clearDafoDraft()"><i class="bi bi-trash me-1"></i>Limpiar borrador</button>
            </div>
          </div>
        </div>
      </div>
    </section>
    """


def render_unit_sections_bootstrap(u: UnitDoc, include_cross_links: bool) -> Tuple[str, str]:
    """Agrupa los bloques de una unidad en tarjetas Bootstrap 5 y devuelve (toc_html, sections_html)."""
    sections: List[Tuple[str, str, List[Block]]] = []
    cur_title = ""
    cur_blocks: List[Block] = []
    top_notes: List[Block] = []

    for b in u.blocks:
        if b.kind == "heading" and b.level == 1:
            continue
        if b.kind == "hr":
            continue
        if b.kind == "heading" and b.level == 2:
            if cur_title:
                sections.append((slugify_id(cur_title), cur_title, cur_blocks))
            cur_title = inline_to_plain(b.text)
            cur_blocks = []
            continue
        if not cur_title:
            # Skip the main RA blockquote (already shown in Hero), keep any extra callout like PRL warning
            if b.kind == "quote" and "Resultado de Aprendizaje" in b.text:
                continue
            top_notes.append(b)
        else:
            cur_blocks.append(b)
    if cur_title:
        sections.append((slugify_id(cur_title), cur_title, cur_blocks))

    toc_links: List[str] = []
    cards_html: List[str] = []

    if top_notes:
        cards_html.append(
            '<div class="alert alert-warning border-start border-4 border-warning shadow-sm mb-4">'
            + blocks_to_html(top_notes, link_rewrite="html")
            + "</div>"
        )

    for sec_id, sec_title, sec_blocks in sections:
        lower = sec_title.lower()
        icon = "bi-bookmark-fill text-primary"
        extra_cls = ""
        if "qué vas a aprender" in lower:
            icon = "bi-bullseye text-primary"
        elif "actividades" in lower:
            icon = "bi-pencil-square text-success"
            extra_cls = "section-activities"
        elif "test" in lower:
            icon = "bi-ui-checks-grid text-indigo"
            extra_cls = "section-quiz"
        elif "resumen" in lower:
            icon = "bi-card-checklist text-primary"
            extra_cls = "section-summary"
        elif "glosario" in lower:
            icon = "bi-book-half text-warning"
            extra_cls = "section-glossary"

        toc_links.append(f'<a class="toc-link" href="#{sec_id}">{html.escape(sec_title)}</a>')

        # For Test section, show interactive quiz on screen + printable version/solutions
        if "test" in lower:
            iq_html = render_interactive_quiz_html(u)
            details_blocks = [b for b in sec_blocks if b.kind == "details"]
            non_details = [b for b in sec_blocks if b.kind != "details"]
            body = (
                iq_html
                + '<div class="d-none d-print-block">'
                + blocks_to_html(non_details, link_rewrite="html")
                + "</div>"
                + blocks_to_html(details_blocks, link_rewrite="html")
            )
        else:
            body = blocks_to_html(sec_blocks, link_rewrite="html")

        cards_html.append(
            f'<section id="{sec_id}" class="card border-0 shadow-sm mb-4 section-card {extra_cls}">'
            f'<div class="card-body p-4">'
            f'<h2><i class="bi {icon}"></i> <span>{html.escape(sec_title)}</span></h2>'
            f"{body}</div></section>"
        )

        # Insert interactive RIASEC + DAFO lab right before "Actividades prácticas" in 1.º Tema 5
        if u.course == 1 and u.num == 5 and "dafo" in lower:
            toc_links.append('<a class="toc-link" href="#lab-autoconocimiento">Laboratorio interactivo</a>')
            cards_html.append(render_ud1_interactive_lab())

    return "\n".join(toc_links), "\n".join(cards_html)


def _render_booklet_file(
    units_subset: List[UnitDoc],
    out_path: pathlib.Path,
    page_title: str,
    cover_badge: str,
    cover_title: str,
    cover_subtitle: str,
    all_units: List[UnitDoc],
    include_cross_links: bool,
) -> None:
    toc_items = "\n".join(
        f'<li class="mb-1"><a class="text-decoration-none" href="#u{u.slug}"><strong>{html.escape(u.course_label)} · Tema {u.num}:</strong> {html.escape(u.short_title)}</a></li>'
        for u in units_subset
    )
    sections_html_list: List[str] = [
        f"""<section class="cover card border-0 shadow-sm mb-4">
          <div class="card-body py-5">
            <span class="badge text-bg-primary mb-3 fs-6">{html.escape(cover_badge)}</span>
            <h1 class="display-5 fw-bold text-primary mb-2">{html.escape(cover_title)}</h1>
            <p class="lead text-body-secondary mb-1">{html.escape(cover_subtitle)}</p>
            <p class="small text-body-secondary mb-4">LO 3/2022 · Real Decreto 659/2023 · Real Decreto 498/2024</p>
            <div class="d-flex justify-content-center flex-wrap gap-2 no-print">
              <button class="btn btn-primary btn-lg" onclick="printDocument(false)"><i class="bi bi-printer me-1"></i>Guardar PDF (alumnado, sin soluciones)</button>
              <button class="btn btn-outline-primary btn-lg" onclick="printDocument(true)"><i class="bi bi-file-earmark-check me-1"></i>Guardar PDF (docente, con soluciones)</button>
              <button class="btn btn-outline-secondary btn-lg" onclick="toggleSolutions()"><i class="bi bi-eye me-1"></i>Mostrar / ocultar soluciones</button>
            </div>
          </div>
        </section>
        <section class="card border-0 shadow-sm mb-4">
          <div class="card-body p-4">
            <h2 class="h4 fw-bold mb-3">Índice del cuadernillo</h2>
            <ol class="mb-3">{toc_items}</ol>
            <blockquote class="callout mb-0"><strong>Nota sobre PRL (1.º curso, Temas 1 a 4):</strong> Los contenidos de Prevención de Riesgos Laborales (70 % de 1.º) habilitan para funciones de nivel básico y deben superarse antes de iniciar la formación en empresa.</blockquote>
          </div>
        </section>"""
    ]
    for u in units_subset:
        u_html = blocks_to_html(u.blocks, link_rewrite="strip")
        sections_html_list.append(
            f'<article id="u{u.slug}" class="unit-break card border-0 shadow-sm mb-4"><div class="card-body p-4">{u_html}</div></article>'
        )

    booklet_extra_nav = '<li class="nav-item"><a class="nav-link text-white active" href="cuadernillo-completo.html"><i class="bi bi-book me-1"></i>Cuadernillos</a></li>'
    if include_cross_links:
        booklet_extra_nav += '<li class="nav-item"><a class="nav-link text-white" href="../diapositivas/index.html"><i class="bi bi-easel me-1"></i>Diapositivas</a></li>'
        booklet_extra_nav += build_downloads_dropdown("../documentos/")

    booklet_html = render_web_page(
        title=page_title,
        body_html="\n".join(sections_html_list),
        css_href="estilos.css",
        home_href="index.html",
        extra_nav=booklet_extra_nav,
        units_dropdown_html=build_unit_dropdown_items(all_units, prefix="unidades/"),
        use_wide_layout=False,
        offcanvas_body='<div class="fw-bold text-uppercase small text-body-secondary mb-2">Temario completo</div>' + build_unit_mini_nav(all_units, prefix="unidades/"),
    )
    out_path.write_text(booklet_html, encoding="utf-8")


def generate_web(units: List[UnitDoc], target_dir: pathlib.Path, include_cross_links: bool = True) -> None:
    u_dir = target_dir / "unidades"
    u_dir.mkdir(parents=True, exist_ok=True)
    for old_html in u_dir.glob("*.html"):
        old_html.unlink()
    (target_dir / "estilos.css").write_text(WEB_CSS, encoding="utf-8")

    # Individual unit pages with Bootstrap 5 Hero + Sticky Sidebar + Interactive Quiz
    for idx, u in enumerate(units):
        toc_html, sections_html = render_unit_sections_bootstrap(u, include_cross_links=include_cross_links)
        prev_btn = (
            f'<a class="btn btn-outline-primary" href="{units[idx - 1].slug}.html"><i class="bi bi-arrow-left me-1"></i>{html.escape(units[idx - 1].course_label)} · T{units[idx - 1].num}: {html.escape(units[idx - 1].short_title)}</a>'
            if idx > 0
            else "<span></span>"
        )
        next_btn = (
            f'<a class="btn btn-primary" href="{units[idx + 1].slug}.html">{html.escape(units[idx + 1].course_label)} · T{units[idx + 1].num}: {html.escape(units[idx + 1].short_title)}<i class="bi bi-arrow-right ms-1"></i></a>'
            if idx + 1 < len(units)
            else '<a class="btn btn-success" href="../index.html"><i class="bi bi-check-circle me-1"></i>Volver al índice</a>'
        )
        quick_links = ""
        if include_cross_links:
            quick_links = f"""
            <div class="d-flex flex-wrap gap-2 mt-3 no-print">
              <a class="btn btn-sm btn-light text-primary fw-semibold" href="../../diapositivas/{u.course}-{u.num:02d}.html"><i class="bi bi-easel2-fill me-1"></i>Diapositivas</a>
              <a class="btn btn-sm btn-outline-light" href="../../documentos/odt/{u.course_slug}/{u.file_stem}.odt"><i class="bi bi-file-earmark-text me-1"></i>LibreOffice (.odt)</a>
              <a class="btn btn-sm btn-outline-light" href="../../documentos/docx/{u.course_slug}/{u.file_stem}.docx"><i class="bi bi-file-earmark-word me-1"></i>Word (.docx)</a>
            </div>"""

        hero_html = f"""
        <header class="ipe-hero mb-4">
          <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
            <span class="badge bg-light text-primary fs-6">{html.escape(u.course_label)} · Tema {u.num}</span>
            <span class="badge bg-white bg-opacity-25 text-white">Módulo IPE · Dualizado</span>
          </div>
          <h1 class="display-6 fw-bold mb-3">{html.escape(u.short_title)}</h1>
          <div class="ipe-ra-box small">
            <i class="bi bi-award-fill me-1"></i> {html.escape(u.ra_text)}
          </div>
          {quick_links}
        </header>
        """

        mini_units_nav = build_unit_mini_nav(units, prefix="", active_slug=u.slug)
        sidebar_inner = f"""
                <div class="fw-bold text-uppercase small text-body-secondary mb-2">
                  <i class="bi bi-list-nested me-1"></i>En este tema
                </div>
                <nav class="d-flex flex-column gap-1">
                  {toc_html}
                </nav>
                <hr class="my-3">
                <div class="fw-bold text-uppercase small text-body-secondary mb-2">
                  <i class="bi bi-collection me-1"></i>Temario 1.º y 2.º
                </div>
                <nav class="d-flex flex-column gap-1">
                  {mini_units_nav}
                </nav>
                <hr class="my-3">
                <div class="d-grid gap-2">
                  <a class="btn btn-sm btn-outline-primary" href="../index.html"><i class="bi bi-house-door me-1"></i>Índice general</a>
                  <a class="btn btn-sm btn-outline-secondary" href="../cuadernillo-{u.course}-{u.course_slug}.html"><i class="bi bi-journal-text me-1"></i>Cuadernillo {html.escape(u.course_label)}</a>
                </div>"""

        breadcrumb_html = f"""
        <nav aria-label="breadcrumb" class="mb-3 no-print">
          <ol class="breadcrumb small mb-0">
            <li class="breadcrumb-item"><a class="text-decoration-none" href="../index.html"><i class="bi bi-house-door me-1"></i>Inicio</a></li>
            <li class="breadcrumb-item">{html.escape(u.course_label)}</li>
            <li class="breadcrumb-item active" aria-current="page">Tema {u.num}: {html.escape(u.short_title)}</li>
          </ol>
        </nav>"""

        body = f"""
        {breadcrumb_html}
        {hero_html}
        <div class="row g-4">
          <aside class="col-lg-3 toc-col d-none d-lg-block no-print">
            <div class="card border-0 shadow-sm toc-sticky">
              <div class="card-body p-3">
                {sidebar_inner}
              </div>
            </div>
          </aside>
          <div class="col-lg-9 print-full-width">
            {sections_html}
            <nav class="d-flex justify-content-between align-items-center flex-wrap gap-2 mt-4 pt-3 border-top no-print">
              {prev_btn}
              {next_btn}
            </nav>
          </div>
        </div>
        """

        extra_nav = f'<li class="nav-item"><a class="nav-link text-white" href="../cuadernillo-{u.course}-{u.course_slug}.html"><i class="bi bi-book me-1"></i>Cuadernillo {u.course}.º</a></li>'
        if include_cross_links:
            extra_nav += f'<li class="nav-item"><a class="nav-link text-white" href="../../diapositivas/{u.course}-{u.num:02d}.html"><i class="bi bi-easel me-1"></i>Diapositivas</a></li>'
            extra_nav += build_downloads_dropdown("../../documentos/")

        page_html = render_web_page(
            title=f"{u.course_label} · {u.title}",
            body_html=body,
            css_href="../estilos.css",
            home_href="../index.html",
            extra_nav=extra_nav,
            units_dropdown_html=build_unit_dropdown_items(units, prefix="", active_slug=u.slug),
            active_nav="units",
            offcanvas_body=sidebar_inner,
        )
        (u_dir / f"{u.slug}.html").write_text(page_html, encoding="utf-8")

    # Printable booklets: 1.º curso, 2.º curso, y completo
    c1_units = [u for u in units if u.course == 1]
    c2_units = [u for u in units if u.course == 2]
    _render_booklet_file(
        c1_units,
        target_dir / "cuadernillo-1-primero.html",
        "Cuadernillo 1.º FP Básica — IPE",
        "1.º Curso FP Básica · Dualización 5 % empresa / 95 % aula",
        "IPE 1.º — Prevención y Orientación Profesional",
        "8 temas completos (RA 1 a RA 7), fichas dualizadas, tests y glosarios",
        units,
        include_cross_links,
    )
    _render_booklet_file(
        c2_units,
        target_dir / "cuadernillo-2-segundo.html",
        "Cuadernillo 2.º FP Básica — IPE",
        "2.º Curso FP Básica · Dualización 10 % empresa / 90 % aula",
        "IPE 2.º — Empleabilidad y Relaciones Laborales",
        "6 temas completos (RA 9 y RA 8), fichas dualizadas, tests y glosarios",
        units,
        include_cross_links,
    )
    _render_booklet_file(
        units,
        target_dir / "cuadernillo-completo.html",
        "Cuadernillo completo 1.º y 2.º — IPE FP Básica",
        "Formación Profesional de Grado Básico · 1.º y 2.º Curso",
        "Itinerario Personal para la Empleabilidad (IPE)",
        "Temario completo de 1.º (8 temas) y 2.º (6 temas), actividades dualizadas, tests y glosarios",
        units,
        include_cross_links,
    )

    # Modern Bootstrap 5 Index page (index.html) con secciones para 1.º y 2.º
    c1_icons = [
        "bi-shield-plus",
        "bi-exclamation-triangle-fill",
        "bi-shield-check",
        "bi-heart-pulse-fill",
        "bi-person-check-fill",
        "bi-people-fill",
        "bi-signpost-split-fill",
        "bi-compass-fill",
    ]
    c2_icons = [
        "bi-file-earmark-ruled-fill",
        "bi-megaphone-fill",
        "bi-cash-coin",
        "bi-diagram-3-fill",
        "bi-search",
        "bi-briefcase-fill",
    ]

    def _course_cards_html(c_units: List[UnitDoc], icons: List[str], badge_cls: str) -> str:
        cards: List[str] = []
        for idx, u in enumerate(c_units):
            ic = icons[idx % len(icons)]
            slide_a = f'<a class="btn btn-sm btn-outline-secondary" href="../diapositivas/{u.course}-{u.num:02d}.html"><i class="bi bi-easel"></i> Diapos</a>' if include_cross_links else ""
            odt_a = f'<a class="btn btn-sm btn-outline-secondary" href="../documentos/odt/{u.course_slug}/{u.file_stem}.odt">ODT</a>' if include_cross_links else ""
            docx_a = f'<a class="btn btn-sm btn-outline-secondary" href="../documentos/docx/{u.course_slug}/{u.file_stem}.docx">DOCX</a>' if include_cross_links else ""
            cards.append(
                f"""<div class="col">
                  <article class="card h-100 border-0 shadow-sm unit-card">
                    <div class="card-body d-flex flex-column">
                      <div class="d-flex justify-content-between align-items-center mb-2">
                        <span class="badge {badge_cls}">{u.course}.º · Tema {u.num}</span>
                        <i class="bi {ic} fs-4 text-primary opacity-75"></i>
                      </div>
                      <h3 class="h5 fw-bold mb-2">{html.escape(u.short_title)}</h3>
                      <p class="small text-body-secondary flex-grow-1 mb-3">{html.escape(u.ra_text)}</p>
                      <div class="d-flex flex-wrap gap-1 pt-2 border-top">
                        <a class="btn btn-sm btn-primary" href="unidades/{u.slug}.html"><i class="bi bi-book-half me-1"></i>Abrir tema</a>
                        {slide_a}{odt_a}{docx_a}
                      </div>
                    </div>
                  </article>
                </div>"""
            )
        return "".join(cards)

    c1_cards = _course_cards_html(c1_units, c1_icons, "text-bg-primary")
    c2_cards = _course_cards_html(c2_units, c2_icons, "text-bg-success")

    extra_resources = ""
    if include_cross_links:
        extra_resources = """
        <section class="mt-5">
          <h2 class="h4 fw-bold mb-3"><i class="bi bi-collection-fill text-primary me-2"></i>Otros formatos listos para clase</h2>
          <div class="row row-cols-1 row-cols-md-2 row-cols-lg-4 g-3">
            <div class="col"><div class="card h-100 border-0 shadow-sm"><div class="card-body d-flex flex-column">
              <span class="badge text-bg-danger align-self-start mb-2">PDF / Impresión</span>
              <h3 class="h6 fw-bold">Cuadernillos por curso</h3>
              <p class="small text-body-secondary flex-grow-1">Imprime o guarda en PDF (alumnado o docente con soluciones) por curso o completo.</p>
              <div class="d-flex flex-wrap gap-1">
                <a class="btn btn-sm btn-outline-primary flex-fill" href="cuadernillo-1-primero.html">PDF 1.º</a>
                <a class="btn btn-sm btn-outline-success flex-fill" href="cuadernillo-2-segundo.html">PDF 2.º</a>
              </div>
            </div></div></div>
            <div class="col"><div class="card h-100 border-0 shadow-sm"><div class="card-body d-flex flex-column">
              <span class="badge text-bg-info align-self-start mb-2">Proyector / Aula</span>
              <h3 class="h6 fw-bold">Diapositivas 16:9</h3>
              <p class="small text-body-secondary flex-grow-1">Presentación interactiva para cada uno de los 14 temas (teclas ← → y F).</p>
              <a class="btn btn-sm btn-outline-primary" href="../diapositivas/index.html">Abrir diapositivas</a>
            </div></div></div>
            <div class="col"><div class="card h-100 border-0 shadow-sm"><div class="card-body d-flex flex-column">
              <span class="badge text-bg-success align-self-start mb-2">LibreOffice / Word</span>
              <h3 class="h6 fw-bold">Documentos editables</h3>
              <p class="small text-body-secondary flex-grow-1">Archivos .odt y .docx completos para 1.º y 2.º curso en LliureX o Word.</p>
              <div class="d-flex flex-wrap gap-1">
                <a class="btn btn-sm btn-outline-success flex-fill" href="../documentos/odt/primero/IPE_1_FPB_Completo.odt">1.º ODT</a>
                <a class="btn btn-sm btn-outline-success flex-fill" href="../documentos/odt/segundo/IPE_2_FPB_Completo.odt">2.º ODT</a>
                <a class="btn btn-sm btn-outline-primary flex-fill" href="../documentos/docx/primero/IPE_1_FPB_Completo.docx">1.º DOCX</a>
                <a class="btn btn-sm btn-outline-primary flex-fill" href="../documentos/docx/segundo/IPE_2_FPB_Completo.docx">2.º DOCX</a>
              </div>
            </div></div></div>
            <div class="col"><div class="card h-100 border-0 shadow-sm"><div class="card-body d-flex flex-column">
              <span class="badge text-bg-warning align-self-start mb-2">Aules / Moodle</span>
              <h3 class="h6 fw-bold">Paquete y bancos GIFT</h3>
              <p class="small text-body-secondary flex-grow-1">Paquete HTML .zip y 140 preguntas tipo test en formato GIFT (80 de 1.º + 60 de 2.º).</p>
              <div class="d-flex flex-wrap gap-1">
                <a class="btn btn-sm btn-outline-dark flex-fill" href="../documentos/aules-moodle/IPE_FP_Basica_Aules_Paquete_HTML.zip">.ZIP</a>
                <a class="btn btn-sm btn-outline-dark flex-fill" href="../documentos/aules-moodle/IPE_1_FPB_Preguntas_GIFT.txt">GIFT 1.º</a>
                <a class="btn btn-sm btn-outline-dark flex-fill" href="../documentos/aules-moodle/IPE_2_FPB_Preguntas_GIFT.txt">GIFT 2.º</a>
              </div>
            </div></div></div>
          </div>
        </section>
        """

    index_body = f"""
    <header class="ipe-hero mb-4">
      <span class="badge bg-light text-primary mb-2 fs-6">FP de Grado Básico · Dualizado (1.º y 2.º Curso)</span>
      <h1 class="display-5 fw-bold mb-2">Itinerario Personal para la Empleabilidad (IPE)</h1>
      <p class="lead mb-3 opacity-90">Apuntes adaptados por curso, fichas para la estancia en empresa, cuestionarios autocorregibles y glosarios (LO 3/2022, RD 659/2023 y RD 498/2024).</p>
      <div class="d-flex flex-wrap gap-2">
        <a class="btn btn-light text-primary fw-semibold" href="unidades/{c1_units[0].slug}.html"><i class="bi bi-play-circle-fill me-1"></i>Empezar 1.º Curso (Tema 1)</a>
        <a class="btn btn-light text-success fw-semibold" href="unidades/{c2_units[0].slug}.html"><i class="bi bi-play-circle-fill me-1"></i>Empezar 2.º Curso (Tema 1)</a>
        <a class="btn btn-outline-light" href="cuadernillo-1-primero.html"><i class="bi bi-file-earmark-pdf me-1"></i>PDF 1.º</a>
        <a class="btn btn-outline-light" href="cuadernillo-2-segundo.html"><i class="bi bi-file-earmark-pdf me-1"></i>PDF 2.º</a>
      </div>
    </header>
    <div class="alert alert-info border-0 shadow-sm d-flex align-items-center gap-2 mb-4">
      <i class="bi bi-info-circle-fill fs-5"></i>
      <div><strong>Distribución dualizada por cursos:</strong> <strong>1.º curso</strong> (8 temas · RA1–RA7 · 5 % empresa / 95 % aula, con PRL en 1T) y <strong>2.º curso</strong> (6 temas · RA9 en 1T y RA8 en 2T–3T · 10 % empresa / 90 % aula).</div>
    </div>

    <ul class="nav nav-pills mb-4" id="courseTabs" role="tablist">
      <li class="nav-item" role="presentation">
        <button class="nav-link active fw-semibold" data-bs-toggle="pill" data-bs-target="#tab-primero" type="button" role="tab">
          <i class="bi bi-1-circle-fill me-1"></i>1.º Curso — Prevención y Orientación (8 temas)
        </button>
      </li>
      <li class="nav-item" role="presentation">
        <button class="nav-link fw-semibold" data-bs-toggle="pill" data-bs-target="#tab-segundo" type="button" role="tab">
          <i class="bi bi-2-circle-fill me-1"></i>2.º Curso — Empleabilidad y RRLL (6 temas)
        </button>
      </li>
    </ul>

    <div class="tab-content">
      <div class="tab-pane fade show active" id="tab-primero" role="tabpanel">
        <div class="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
          <h2 class="h4 fw-bold mb-0"><i class="bi bi-shield-check text-primary me-2"></i>1.º FP Básica · RA 1 a RA 7 (5 % empresa / 95 % aula)</h2>
          <a class="btn btn-sm btn-outline-primary" href="cuadernillo-1-primero.html"><i class="bi bi-printer me-1"></i>Cuadernillo 1.º (PDF)</a>
        </div>
        <div class="row row-cols-1 row-cols-md-2 row-cols-lg-3 g-4">{c1_cards}</div>
      </div>
      <div class="tab-pane fade" id="tab-segundo" role="tabpanel">
        <div class="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
          <h2 class="h4 fw-bold mb-0"><i class="bi bi-briefcase-fill text-success me-2"></i>2.º FP Básica · RA 9 (1T) y RA 8 (2T–3T) (10 % empresa / 90 % aula)</h2>
          <a class="btn btn-sm btn-outline-success" href="cuadernillo-2-segundo.html"><i class="bi bi-printer me-1"></i>Cuadernillo 2.º (PDF)</a>
        </div>
        <div class="row row-cols-1 row-cols-md-2 row-cols-lg-3 g-4">{c2_cards}</div>
      </div>
    </div>
    {extra_resources}
    """
    index_extra_nav = '<li class="nav-item"><a class="nav-link text-white" href="cuadernillo-completo.html"><i class="bi bi-book me-1"></i>Cuadernillos</a></li>'
    if include_cross_links:
        index_extra_nav += '<li class="nav-item"><a class="nav-link text-white" href="../diapositivas/index.html"><i class="bi bi-easel me-1"></i>Diapositivas</a></li>'
        index_extra_nav += build_downloads_dropdown("../documentos/")

    index_html = render_web_page(
        title="Índice general",
        body_html=index_body,
        css_href="estilos.css",
        home_href="index.html",
        extra_nav=index_extra_nav,
        units_dropdown_html=build_unit_dropdown_items(units, prefix="unidades/"),
        active_nav="home",
        offcanvas_body='<div class="fw-bold text-uppercase small text-body-secondary mb-2">Temario 1.º y 2.º</div>' + build_unit_mini_nav(units, prefix="unidades/"),
    )
    (target_dir / "index.html").write_text(index_html, encoding="utf-8")


# ============================================================================
# 2. DIAPOSITIVAS INTERACTIVAS 16:9 (OFFLINE)
# ============================================================================

SLIDES_CSS = """
:root {
  --bg: #0f172a;
  --slide-bg: #ffffff;
  --primary: #1d4ed8;
  --accent: #0f766e;
  --text: #1e293b;
  --muted: #475569;
  --border: #dbe3ee;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, Ubuntu, sans-serif;
  overflow: hidden;
  height: 100vh;
  display: flex;
  flex-direction: column;
}
.deck-bar {
  height: 48px;
  padding: 0 1rem;
  background: #020617;
  color: #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 0.9rem;
  gap: 0.75rem;
}
.deck-bar a, .deck-bar button {
  color: #e2e8f0;
  background: rgba(255,255,255,0.1);
  border: 1px solid rgba(255,255,255,0.2);
  border-radius: 6px;
  padding: 0.28rem 0.65rem;
  text-decoration: none;
  cursor: pointer;
  font-size: 0.85rem;
  font-weight: 600;
}
.deck-bar button:hover, .deck-bar a:hover { background: rgba(255,255,255,0.22); }
.stage {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
  overflow: hidden;
}
.slide {
  display: none;
  width: min(1160px, 96vw);
  height: min(652px, calc(100vh - 86px));
  background: var(--slide-bg);
  border-radius: 16px;
  padding: 2.1rem 2.7rem;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.45);
  overflow-y: auto;
  flex-direction: column;
  justify-content: flex-start;
  position: relative;
}
.slide.active { display: flex; }
.slide.title-slide {
  background: linear-gradient(135deg, #1e3a8a 0%, #1d4ed8 55%, #0f766e 100%);
  color: #fff;
  justify-content: center;
  text-align: left;
  padding: 2.6rem 3.2rem;
}
.title-slide-grid {
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 2rem;
  align-items: center;
  width: 100%;
}
.title-slide-visual {
  background: rgba(255, 255, 255, 0.96);
  border-radius: 16px;
  padding: 0.8rem;
  box-shadow: 0 14px 36px rgba(2, 6, 23, 0.32);
  display: flex;
  align-items: center;
  justify-content: center;
}
.title-slide-visual img {
  width: 100%;
  max-height: 360px;
  object-fit: contain;
  border-radius: 10px;
  display: block;
}
.slide-split {
  display: grid;
  grid-template-columns: 1.12fr 0.88fr;
  gap: 1.5rem;
  align-items: center;
  margin-top: 0.35rem;
}
.slide-visual-card {
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  border-radius: 14px;
  padding: 0.75rem;
  box-shadow: 0 8px 20px rgba(15, 23, 42, 0.06);
  text-align: center;
}
.slide-visual-card img {
  width: 100%;
  max-height: 340px;
  object-fit: contain;
  border-radius: 10px;
  display: block;
}
.slide-visual-caption {
  font-size: 0.82rem;
  color: #475569;
  margin-top: 0.45rem;
  font-weight: 600;
}
.slide-diagram {
  margin: 0.75rem 0 0;
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  border-radius: 14px;
  padding: 0.65rem;
  text-align: center;
}
.slide-diagram img {
  max-width: 100%;
  max-height: 320px;
  object-fit: contain;
  border-radius: 10px;
  display: block;
  margin: 0 auto;
}
@media (max-width: 860px) {
  .title-slide-grid, .slide-split { grid-template-columns: 1fr; }
}
.slide.title-slide .tag {
  display: inline-block;
  background: rgba(255,255,255,0.2);
  padding: 0.35rem 0.85rem;
  border-radius: 999px;
  font-weight: 700;
  font-size: 0.95rem;
  width: fit-content;
  margin-bottom: 1rem;
}
.slide.title-slide h1 { font-size: 2.5rem; margin: 0 0 1rem; line-height: 1.18; color: #fff; border: none; }
.slide.title-slide p { font-size: 1.18rem; opacity: 0.95; max-width: 820px; }
.slide h2 {
  color: var(--primary);
  font-size: 1.75rem;
  margin: 0 0 1rem;
  padding-bottom: 0.45rem;
  border-bottom: 3px solid #dbeafe;
}
.slide h3 { color: var(--accent); font-size: 1.22rem; margin: 0.9rem 0 0.4rem; }
.slide p, .slide li { font-size: 1.05rem; line-height: 1.5; }
.slide ul, .slide ol { margin: 0.4rem 0 0.8rem; padding-left: 1.45rem; }
.slide li { margin: 0.32rem 0; }
.slide blockquote.callout {
  background: #eff6ff;
  border-left: 5px solid var(--primary);
  padding: 0.8rem 1rem;
  border-radius: 0 10px 10px 0;
  margin: 0.7rem 0;
  color: #1e3a8a;
}
.slide pre.schema {
  background: #0f172a;
  color: #e2e8f0;
  padding: 0.85rem 1rem;
  border-radius: 10px;
  font-size: 0.85rem;
  overflow-x: auto;
  line-height: 1.38;
}
.slide table { width: 100%; border-collapse: collapse; font-size: 0.93rem; margin: 0.5rem 0; }
.slide th, .slide td { border: 1px solid var(--border); padding: 0.5rem 0.65rem; text-align: left; }
.slide thead th { background: #eff6ff; color: #1e3a8a; }
.slide details.solutions {
  background: #f0fdf4;
  border: 1px solid #86efac;
  border-radius: 8px;
  padding: 0.6rem 0.9rem;
  margin-top: 0.7rem;
}
body.hide-solutions details.solutions { display: none !important; }
.deck-bar button.sol-active {
  background: #facc15;
  color: #0f172a;
  border-color: #eab308;
}
.progress { height: 4px; background: #1e293b; width: 100%; }
.progress-fill { height: 100%; background: #38bdf8; width: 0%; transition: width 0.2s; }
@media print {
  body { background: #fff; overflow: visible; height: auto; display: block; }
  .deck-bar, .progress { display: none !important; }
  .stage { display: block; padding: 0; overflow: visible; }
  .slide {
    display: flex !important;
    width: 100%;
    height: auto;
    min-height: 170mm;
    box-shadow: none;
    border: 1px solid #cbd5e1;
    border-radius: 0;
    margin: 0 0 10mm 0;
    page-break-after: always;
    break-after: page;
  }
}
""".strip()

SLIDES_JS = """
const slides = Array.from(document.querySelectorAll('.slide'));
let current = 0;
const counter = document.getElementById('counter');
const fill = document.getElementById('progress-fill');

function showSlide(idx) {
  current = Math.max(0, Math.min(slides.length - 1, idx));
  slides.forEach((s, i) => s.classList.toggle('active', i === current));
  if (counter) counter.textContent = (current + 1) + ' / ' + slides.length;
  if (fill) fill.style.width = (((current + 1) / slides.length) * 100) + '%';
}
function nextSlide() { showSlide(current + 1); }
function prevSlide() { showSlide(current - 1); }
function toggleFullscreen() {
  if (!document.fullscreenElement) document.documentElement.requestFullscreen();
  else document.exitFullscreen();
}
function applySlideSolutions(show) {
  document.body.classList.toggle('hide-solutions', !show);
  document.querySelectorAll('details.solutions').forEach(d => { d.open = show; });
  const btn = document.getElementById('slide-sol-toggle');
  if (btn) {
    btn.classList.toggle('sol-active', show);
    btn.textContent = show ? 'Soluciones: ON (S)' : 'Soluciones: OFF (S)';
  }
}
function toggleSlideSolutions() {
  const show = document.body.classList.contains('hide-solutions');
  localStorage.setItem('ipe-solutions', show ? '1' : '0');
  applySlideSolutions(show);
}
(function initSlideSolutions() {
  const params = new URLSearchParams(window.location.search);
  let show = localStorage.getItem('ipe-solutions') === '1';
  if (params.get('soluciones') === '1') show = true;
  else if (params.get('soluciones') === '0') show = false;
  applySlideSolutions(show);
})();
document.addEventListener('keydown', (e) => {
  if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') { e.preventDefault(); nextSlide(); }
  else if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); prevSlide(); }
  else if (e.key === 'Home') { showSlide(0); }
  else if (e.key === 'End') { showSlide(slides.length - 1); }
  else if (e.key.toLowerCase() === 'f') { toggleFullscreen(); }
  else if (e.key.toLowerCase() === 's') { toggleSlideSolutions(); }
});
showSlide(0);
""".strip()


def split_unit_into_slides(u: UnitDoc) -> List[Tuple[str, str]]:
    """Divide una unidad en diapositivas limpias (título, html_cuerpo)."""
    slides: List[Tuple[str, str]] = []
    cur_title = ""
    cur_blocks: List[Block] = []

    def flush():
        nonlocal cur_title, cur_blocks
        if not cur_title and not cur_blocks:
            return
        # If a slide has sub-sections (h3) and is long, split by h3 for readability in class
        h3_positions = [i for i, b in enumerate(cur_blocks) if b.kind == "heading" and b.level == 3]
        if len(h3_positions) >= 2 and len(cur_blocks) >= 6:
            # First part before first h3 (if substantial)
            lead = cur_blocks[: h3_positions[0]]
            if lead:
                slides.append((cur_title, blocks_to_html(lead, link_rewrite="strip")))
            for pos_idx, start in enumerate(h3_positions):
                end = h3_positions[pos_idx + 1] if pos_idx + 1 < len(h3_positions) else len(cur_blocks)
                chunk = cur_blocks[start:end]
                sub_title = f"{cur_title} — {inline_to_plain(chunk[0].text)}"
                slides.append((sub_title, blocks_to_html(chunk[1:], link_rewrite="strip")))
        else:
            slides.append((cur_title, blocks_to_html(cur_blocks, link_rewrite="strip")))
        cur_title = ""
        cur_blocks = []

    for b in u.blocks:
        if b.kind == "heading" and b.level == 1:
            continue
        if b.kind == "hr":
            continue
        if b.kind == "heading" and b.level == 2:
            flush()
            cur_title = inline_to_plain(b.text)
            continue
        if not cur_title:
            # Top-level callout before first h2 -> skipped because cover slide shows RA
            continue
        cur_blocks.append(b)
    flush()
    return slides


def _resolve_slide_cover(u: UnitDoc) -> str:
    """Devuelve la ruta relativa de la ilustración de portada de la unidad si existe."""
    img_dir = SLIDES_DIR / "img"
    for ext in ("jpg", "png", "svg", "webp"):
        cand = img_dir / f"{u.course}-{u.num:02d}.{ext}"
        if cand.is_file():
            return f"img/{cand.name}"
    return ""


# Tabla declarativa de recursos visuales por unidad y título de diapositiva:
# (fragmento_obligatorio, excluir_subapartados, nombre_archivo, usar_split_lateral, pie_de_imagen)
SLIDE_VISUALS: Dict[tuple, List[tuple]] = {
    (1, 1): [
        ("tres dimensiones de la salud", False, "ilus-1-01-salud.svg", False, "Dimensiones de la salud laboral (OMS)"),
        ("cinco palabras clave", False, "diag-1-01-prl.svg", False, "Relación peligro, riesgo, prevención y daño"),
        ("patologías más comunes", False, "diag-1-01-piramide.svg", False, "Pirámide de Heinrich y accidente in itinere"),
        ("marco normativo básico", True, "diag-1-01-derechos.svg", False, "Derechos, deberes LPRL y protección < 18 años"),
    ],
    (1, 2): [
        ("condiciones de trabajo y clasificación", True, "diag-1-02-riesgos.svg", False, "Los 4 grupos de factores de riesgo laboral"),
        ("levantar un peso", False, "ilus-1-02-ergonomia.svg", False, "Ergonomía visual en PVD y levantamiento de cargas"),
        ("inspeccionar tu puesto", False, "ilus-1-02-riesgos.jpg", True, "Inspección preventiva en el taller"),
        ("evaluación de riesgos?", True, "diag-1-02-matriz.svg", False, "Matriz Probabilidad × Gravedad y plazos"),
    ],
    (1, 3): [
        ("técnicas de prevención y protección", True, "diag-1-03-prioridad.svg", False, "Orden de prioridad preventiva (LPRL art. 15)"),
        ("equipos de protección individual (epi)", True, "ilus-1-03-epi.jpg", True, "Equipos de protección colectiva e individual"),
        ("elegir, revisar y cuidar", False, "ilus-1-03-epi.svg", False, "Mapa visual de EPIs de cabeza a pies"),
        ("señalización de seguridad", True, "diag-1-03-senales.svg", False, "Colores y formas de señalización europea"),
        ("etiqueta clp", False, "diag-1-03-clp.svg", False, "Categorías de EPI (CE) y pictogramas CLP"),
    ],
    (1, 4): [
        ("cómo actuar paso a paso en una evacuación", False, "ilus-1-04-emergencia.jpg", True, "Evacuación ordenada hacia el Punto de Reunión"),
        ("el fuego, clases", True, "diag-1-04-fuego.svg", False, "Tetraedro del fuego, clases A–F y peligro del agua"),
        ("conducta universal p.a.s.", False, "diag-1-04-pas.svg", False, "Secuencia P.A.S.: Proteger, Avisar y Socorrer"),
        ("valorar a una persona", False, "diag-1-04-rcp.svg", False, "Algoritmo PLS frente a RCP + DESA"),
        ("botiquín del taller", True, "ilus-1-04-evacuacion.svg", False, "Reglas de evacuación, 112 y botiquín laboral"),
    ],
    (1, 5): [
        ("modelo riasec (6 tipos", False, "diag-1-05-riasec.svg", False, "Hexágono RIASEC aplicado a FP Básica"),
        ("competencias técnicas, personales", True, "ilus-1-05-competencias.svg", False, "Bloques de competencias y mentalidad de crecimiento"),
        ("análisis dafo personal", True, "diag-1-05-dafo.svg", False, "Matriz DAFO personal y estrategia CAME"),
        ("objetivos smart", False, "diag-1-05-smart.svg", False, "Del DAFO/CAME a objetivos SMART y microhábitos"),
    ],
    (1, 6): [
        ("semáforo emocional", False, "diag-1-06-estilos.svg", False, "Estilos comunicativos, semáforo y asertividad"),
        ("hablar en público, imagen personal", False, "ilus-1-06-comunicacion.svg", False, "Comunicación no verbal y mensajes profesionales"),
        ("trabajo en equipo, flexibilidad", True, "ilus-1-06-equipo.jpg", True, "Colaboración asertiva en equipo"),
        ("las 5 «c»", False, "diag-1-06-conflictos.svg", False, "Las 5 «C» del equipo y resolución en 5 pasos"),
    ],
    (1, 7): [
        ("realidad sociolaboral actual", True, "ilus-1-07-fuentes.svg", False, "Doble titulación FPB y fuentes oficiales"),
        ("nuevo sistema de fp", True, "diag-1-07-fp.svg", False, "Escalera del Sistema de FP (Grados A–E)"),
        ("tus 4 caminos reales", False, "diag-1-07-dual.svg", False, "Salidas tras FP Básica y FP Dual"),
    ],
    (1, 8): [
        ("comparar opciones", True, "ilus-1-08-opciones.svg", False, "Comparativa de tus 4 itinerarios tras FPB"),
        ("cómo comparar opciones con números", False, "diag-1-08-decision.svg", False, "Filtros personales, sesgos y Proyecto Profesional"),
        ("diseño de tu proyecto profesional", True, "ilus-1-08-futuro.jpg", True, "Construyendo tu itinerario profesional"),
        ("calendario práctico", False, "diag-1-08-calendario.svg", False, "Calendario oficial de primavera a septiembre"),
    ],
    (2, 1): [
        ("cuándo existe relación laboral", True, "ilus-2-01-vias.svg", False, "Cuenta ajena, cuenta propia y empleo público"),
        ("modalidades básicas de contrato", False, "diag-2-01-contratos.svg", False, "Contratos vigentes, periodo de prueba e Import@ss"),
        ("derechos, deberes laborales", True, "diag-2-01-derechos.svg", False, "Menores de 18 años y derechos fundamentales"),
    ],
    (2, 2): [
        ("representación unitaria", True, "diag-2-02-representacion.svg", False, "Delegados, Comité de Empresa y huelga legal"),
        ("pirámide de tus normas", False, "diag-2-02-piramide.svg", False, "Pirámide normativa laboral y lectura del Convenio"),
        ("fragmento tipo de un convenio", False, "ilus-2-02-convenio.jpg", True, "Diálogo social y negociación colectiva"),
    ],
    (2, 3): [
        ("jornada laboral, registro", True, "diag-2-03-jornada.svg", False, "Límites de jornada, descansos, baja IT y finiquito"),
        ("12 pagas prorrateadas", False, "ilus-2-03-pagas.svg", False, "Comparativa 12 vs. 14 pagas y deducciones"),
        ("nómina desglosada", False, "diag-2-03-nomina.svg", False, "Estructura desglosada de la nómina"),
    ],
    (2, 4): [
        ("mercado de trabajo", True, "ilus-2-04-busqueda.jpg", True, "Planificación organizada de la búsqueda de empleo"),
        ("agenda semanal modelo", False, "ilus-2-04-agenda.svg", False, "Agenda semanal, hoja de control, SEPE y DARDE"),
        ("cómo seleccionan personal", True, "diag-2-04-embudo.svg", False, "Fases de búsqueda y embudo de selección en pymes"),
    ],
    (2, 5): [
        ("mercado oculto: networking", True, "diag-2-05-canales.svg", False, "Mercado visible vs. oculto y semáforo antifraude"),
        ("anatomía de una oferta", True, "ilus-2-05-oferta.svg", False, "Análisis de ofertas y autocandidatura eficaz"),
    ],
    (2, 6): [
        ("estructura modelo de un cv", False, "diag-2-06-cv.svg", False, "Estructura modelo de CV en 1 página"),
        ("la entrevista de trabajo", True, "ilus-2-06-entrevista.jpg", True, "Preparación de la entrevista de trabajo"),
        ("método car", False, "diag-2-06-entrevista.svg", False, "Carta en 3 párrafos, ATS, entrevista y método CAR"),
    ],
}


def _match_slide_diagram(u: UnitDoc, slide_title: str) -> tuple[str, bool, str]:
    """Asocia diagramas e ilustraciones a diapositivas teóricas clave del temario."""
    lower = slide_title.lower()
    if any(skip in lower for skip in ("actividades prácticas", "test de autoevaluación", "resumen rápido", "glosario", "dualización")):
        return "", False, ""
    for needle, only_base, fname, use_split, caption in SLIDE_VISUALS.get((u.course, u.num), []):
        part = lower if only_base else lower.split("—", 1)[-1]
        if needle in part and (not only_base or "—" not in lower):
            if (SLIDES_DIR / "img" / fname).is_file():
                return f"img/{fname}", use_split, caption
    return "", False, ""


def generate_slides(units: List[UnitDoc]) -> None:
    SLIDES_DIR.mkdir(parents=True, exist_ok=True)
    for old_slide in SLIDES_DIR.glob("*.html"):
        old_slide.unlink()
    (SLIDES_DIR / "slides.css").write_text(SLIDES_CSS, encoding="utf-8")

    for u in units:
        cover_img = _resolve_slide_cover(u)
        slide_pairs = split_unit_into_slides(u)
        cover_visual = (
            f'<div class="title-slide-visual">'
            f'<img src="{cover_img}" alt="Ilustración de {html.escape(u.short_title)}">'
            f"</div>"
            if cover_img
            else ""
        )
        slides_html: List[str] = [
            f"""<section class="slide title-slide active">
              <div class="title-slide-grid">
                <div>
                  <span class="tag">IPE · {html.escape(u.course_label)} · Tema {u.num}</span>
                  <h1>{html.escape(u.short_title)}</h1>
                  <p>{html.escape(u.ra_text)}</p>
                  <p style="margin-top:1.6rem;font-size:0.95rem;opacity:0.85;">Usa las flechas ← → o Espacio para avanzar · Pulsa F para pantalla completa</p>
                </div>
                {cover_visual}
              </div>
            </section>"""
        ]
        for s_title, s_body in slide_pairs:
            lower_title = s_title.lower()
            diag_img, use_split, diag_caption = _match_slide_diagram(u, s_title)
            if cover_img and ("qué vas a aprender" in lower_title or "resumen rápido" in lower_title):
                caption = "Mapa visual del tema" if "qué vas a aprender" in lower_title else "Ideas clave del tema"
                body_out = (
                    f'<div class="slide-split">'
                    f"<div>{s_body}</div>"
                    f'<figure class="slide-visual-card">'
                    f'<img src="{cover_img}" alt="{html.escape(u.short_title)}">'
                    f'<figcaption class="slide-visual-caption">{caption}</figcaption>'
                    f"</figure></div>"
                )
            elif diag_img and use_split:
                body_out = (
                    f'<div class="slide-split">'
                    f"<div>{s_body}</div>"
                    f'<figure class="slide-visual-card">'
                    f'<img src="{diag_img}" alt="{html.escape(diag_caption)}">'
                    f'<figcaption class="slide-visual-caption">{html.escape(diag_caption)}</figcaption>'
                    f"</figure></div>"
                )
            elif diag_img:
                body_out = (
                    f"{s_body}"
                    f'<figure class="slide-diagram">'
                    f'<img src="{diag_img}" alt="{html.escape(diag_caption)}">'
                    f'<figcaption class="slide-visual-caption">{html.escape(diag_caption)}</figcaption>'
                    f"</figure>"
                )
            else:
                body_out = s_body
            slides_html.append(f'<section class="slide"><h2>{html.escape(s_title)}</h2>{body_out}</section>')

        deck_html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Diapositivas {html.escape(u.course_label)} · Tema {u.num}: {html.escape(u.short_title)}</title>
  <link rel="stylesheet" href="slides.css">
</head>
<body class="hide-solutions">
  <header class="deck-bar">
    <div><strong>{html.escape(u.course_label)} · Tema {u.num}: {html.escape(u.short_title)}</strong></div>
    <div style="display:flex;gap:0.45rem;align-items:center;">
      <a href="index.html">Todos los temas</a>
      <a href="../web/unidades/{u.slug}.html">Apuntes</a>
      <button onclick="prevSlide()">←</button>
      <span id="counter" style="min-width:56px;text-align:center;">1 / {len(slides_html)}</span>
      <button onclick="nextSlide()">→</button>
      <button id="slide-sol-toggle" onclick="toggleSlideSolutions()" title="Mostrar u ocultar soluciones y pautas (tecla S)">Soluciones: OFF (S)</button>
      <button onclick="toggleFullscreen()">Pantalla completa (F)</button>
      <button onclick="window.print()">Imprimir / PDF</button>
    </div>
  </header>
  <div class="progress"><div class="progress-fill" id="progress-fill"></div></div>
  <main class="stage">
    {''.join(slides_html)}
  </main>
  <script>{SLIDES_JS}</script>
</body>
</html>
"""
        (SLIDES_DIR / f"{u.course}-{u.num:02d}.html").write_text(deck_html, encoding="utf-8")

    # Slides index page (Bootstrap 5) agrupada por cursos
    course_sections: List[str] = []
    for c_num, _, c_label, c_desc in COURSE_META:
        c_units = [u for u in units if u.course == c_num]
        if not c_units:
            continue
        cards = []
        b_cls = "text-bg-primary" if c_num == 1 else "text-bg-success"
        for u in c_units:
            n_slides = len(split_unit_into_slides(u)) + 1
            cover_img = _resolve_slide_cover(u)
            thumb_html = (
                f'<img src="{cover_img}" class="card-img-top" '
                f'style="height:175px;object-fit:contain;background:#f8fafc;padding:0.5rem;border-bottom:1px solid #e2e8f0;" '
                f'alt="{html.escape(u.short_title)}">'
                if cover_img
                else ""
            )
            cards.append(
                f"""<div class="col">
                  <article class="card h-100 border-0 shadow-sm unit-card overflow-hidden">
                    {thumb_html}
                    <div class="card-body d-flex flex-column">
                      <span class="badge {b_cls} align-self-start mb-2">{html.escape(u.course_label)} · Tema {u.num} · {n_slides} diapos</span>
                      <h3 class="h5 fw-bold mb-2">{html.escape(u.short_title)}</h3>
                      <p class="small text-body-secondary flex-grow-1 mb-3">{html.escape(u.ra_text)}</p>
                      <div class="d-flex flex-wrap gap-2 pt-2 border-top">
                        <a class="btn btn-sm btn-primary" href="{u.course}-{u.num:02d}.html"><i class="bi bi-play-fill me-1"></i>Proyectar</a>
                        <a class="btn btn-sm btn-outline-secondary" href="../web/unidades/{u.slug}.html">Ver apuntes</a>
                      </div>
                    </div>
                  </article>
                </div>"""
            )
        course_sections.append(
            f'<section class="mb-5"><h2 class="h4 fw-bold mb-3">{html.escape(c_desc)}</h2>'
            f'<div class="row row-cols-1 row-cols-md-2 row-cols-lg-3 g-4">{"".join(cards)}</div></section>'
        )

    idx_html = render_web_page(
        title="Diapositivas de clase",
        body_html=(
            '<header class="ipe-hero mb-4">'
            '<span class="badge bg-light text-primary mb-2">Proyector · Pizarra digital · 16:9</span>'
            '<h1 class="display-6 fw-bold mb-2">Diapositivas para clase — IPE FP Básica (1.º y 2.º)</h1>'
            '<p class="mb-0 opacity-90">Presentaciones listas para usar sin internet. Navega con <code>←</code>, <code>→</code>, <code>Espacio</code> y <code>F</code> (pantalla completa).</p>'
            '</header>'
            + "".join(course_sections)
        ),
        css_href="../web/estilos.css",
        home_href="../web/index.html",
        extra_nav=(
            '<li class="nav-item"><a class="nav-link text-white" href="../web/cuadernillo-completo.html"><i class="bi bi-book me-1"></i>Cuadernillos</a></li>'
            '<li class="nav-item"><a class="nav-link text-white active" href="index.html"><i class="bi bi-easel me-1"></i>Diapositivas</a></li>'
            + build_downloads_dropdown("../documentos/")
        ),
        units_dropdown_html=build_unit_dropdown_items(units, prefix="../web/unidades/"),
        offcanvas_body='<div class="fw-bold text-uppercase small text-body-secondary mb-2">Temario 1.º y 2.º</div>' + build_unit_mini_nav(units, prefix="../web/unidades/"),
    )
    (SLIDES_DIR / "index.html").write_text(idx_html, encoding="utf-8")


# ============================================================================
# 3. DOCUMENTOS EDITABLES .ODT (LIBREOFFICE WRITER)
# ============================================================================

ODT_MANIFEST = """<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">
  <manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/>
  <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>
  <manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>
</manifest:manifest>"""

ODT_STYLES = """<?xml version="1.0" encoding="UTF-8"?>
<office:document-styles xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
  xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
  xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
  xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
  office:version="1.2">
  <office:font-face-decls>
    <style:font-face style:name="Liberation Sans" svg:font-family="'Liberation Sans', Arial, sans-serif"/>
    <style:font-face style:name="Liberation Mono" svg:font-family="'Liberation Mono', monospace"/>
  </office:font-face-decls>
  <office:styles>
    <style:default-style style:family="paragraph">
      <style:paragraph-properties fo:margin-top="0cm" fo:margin-bottom="0.18cm" fo:line-height="120%"/>
      <style:text-properties style:font-name="Liberation Sans" fo:font-size="10.5pt" fo:color="#1e293b"/>
    </style:default-style>
    <style:style style:name="H1" style:family="paragraph">
      <style:paragraph-properties fo:margin-top="0.3cm" fo:margin-bottom="0.25cm" fo:keep-with-next="always"/>
      <style:text-properties style:font-name="Liberation Sans" fo:font-size="18pt" fo:font-weight="bold" fo:color="#1d4ed8"/>
    </style:style>
    <style:style style:name="H1Break" style:family="paragraph" style:parent-style-name="H1">
      <style:paragraph-properties fo:break-before="page"/>
    </style:style>
    <style:style style:name="H2" style:family="paragraph">
      <style:paragraph-properties fo:margin-top="0.4cm" fo:margin-bottom="0.18cm" fo:keep-with-next="always" fo:border-bottom="0.75pt solid #cbd5e1" fo:padding-bottom="0.06cm"/>
      <style:text-properties style:font-name="Liberation Sans" fo:font-size="13.5pt" fo:font-weight="bold" fo:color="#0f172a"/>
    </style:style>
    <style:style style:name="H3" style:family="paragraph">
      <style:paragraph-properties fo:margin-top="0.28cm" fo:margin-bottom="0.12cm" fo:keep-with-next="always"/>
      <style:text-properties style:font-name="Liberation Sans" fo:font-size="11.5pt" fo:font-weight="bold" fo:color="#0f766e"/>
    </style:style>
    <style:style style:name="H4" style:family="paragraph">
      <style:paragraph-properties fo:margin-top="0.2cm" fo:margin-bottom="0.1cm" fo:keep-with-next="always"/>
      <style:text-properties style:font-name="Liberation Sans" fo:font-size="10.5pt" fo:font-weight="bold" fo:color="#334155"/>
    </style:style>
    <style:style style:name="Body" style:family="paragraph"/>
    <style:style style:name="ListItem" style:family="paragraph">
      <style:paragraph-properties fo:margin-left="0.65cm" fo:text-indent="-0.35cm" fo:margin-bottom="0.1cm"/>
    </style:style>
    <style:style style:name="Quote" style:family="paragraph">
      <style:paragraph-properties fo:margin-left="0.4cm" fo:margin-right="0.2cm" fo:margin-top="0.15cm" fo:margin-bottom="0.2cm" fo:padding="0.2cm" fo:background-color="#eff6ff" fo:border-left="2.5pt solid #1d4ed8"/>
      <style:text-properties fo:color="#1e3a8a"/>
    </style:style>
    <style:style style:name="Code" style:family="paragraph">
      <style:paragraph-properties fo:margin-top="0.15cm" fo:margin-bottom="0.2cm" fo:padding="0.2cm" fo:background-color="#f1f5f9" fo:border="0.5pt solid #cbd5e1"/>
      <style:text-properties style:font-name="Liberation Mono" fo:font-size="8.5pt" fo:color="#0f172a"/>
    </style:style>
    <style:style style:name="TableHeaderText" style:family="paragraph">
      <style:paragraph-properties fo:margin-bottom="0.05cm"/>
      <style:text-properties fo:font-size="9.5pt" fo:font-weight="bold" fo:color="#1e3a8a"/>
    </style:style>
    <style:style style:name="TableCellText" style:family="paragraph">
      <style:paragraph-properties fo:margin-bottom="0.05cm"/>
      <style:text-properties fo:font-size="9.5pt"/>
    </style:style>
    <style:style style:name="Bold" style:family="text"><style:text-properties fo:font-weight="bold"/></style:style>
    <style:style style:name="Italic" style:family="text"><style:text-properties fo:font-style="italic"/></style:style>
    <style:style style:name="BoldItalic" style:family="text"><style:text-properties fo:font-weight="bold" fo:font-style="italic"/></style:style>
  </office:styles>
  <office:automatic-styles>
    <style:page-layout style:name="pm1">
      <style:page-layout-properties fo:page-width="21cm" fo:page-height="29.7cm" fo:margin-top="2cm" fo:margin-bottom="2cm" fo:margin-left="2cm" fo:margin-right="2cm"/>
    </style:page-layout>
  </office:automatic-styles>
  <office:master-styles>
    <style:master-page style:name="Standard" style:page-layout-name="pm1"/>
  </office:master-styles>
</office:document-styles>"""


def odt_runs_xml(text: str) -> str:
    parts: List[str] = []
    for seg, bold, italic in split_inline_runs(text):
        # Handle line breaks inside a cell/paragraph
        sublines = seg.split("\n")
        for idx, sub in enumerate(sublines):
            if idx > 0:
                parts.append("<text:line-break/>")
            esc = xml_escape(sub)
            if bold and italic:
                parts.append(f'<text:span text:style-name="BoldItalic">{esc}</text:span>')
            elif bold:
                parts.append(f'<text:span text:style-name="Bold">{esc}</text:span>')
            elif italic:
                parts.append(f'<text:span text:style-name="Italic">{esc}</text:span>')
            else:
                parts.append(esc)
    return "".join(parts)


def blocks_to_odt_xml(blocks: List[Block], page_break_first_h1: bool = False) -> str:
    out: List[str] = []
    first_h1_done = False
    tbl_idx = 0
    for b in blocks:
        if b.kind == "heading":
            lvl = min(4, max(1, b.level))
            style = f"H{lvl}"
            if lvl == 1 and page_break_first_h1 and not first_h1_done:
                style = "H1Break"
                first_h1_done = True
            out.append(f'<text:h text:style-name="{style}" text:outline-level="{lvl}">{odt_runs_xml(b.text)}</text:h>')
        elif b.kind == "paragraph":
            out.append(f'<text:p text:style-name="Body">{odt_runs_xml(b.text)}</text:p>')
        elif b.kind == "quote":
            out.append(f'<text:p text:style-name="Quote">{odt_runs_xml(b.text)}</text:p>')
        elif b.kind == "code":
            lines = b.text.split("\n")
            inner = "<text:line-break/>".join(xml_escape(ln).replace(" ", "<text:s/>") for ln in lines)
            out.append(f'<text:p text:style-name="Code">{inner}</text:p>')
        elif b.kind == "list":
            ord_idx = 0
            for indent, txt in b.items:
                if b.ordered and indent == 0:
                    ord_idx += 1
                    prefix = f"{ord_idx}. "
                elif indent > 0:
                    prefix = "   ◦ "
                else:
                    prefix = "• "
                out.append(f'<text:p text:style-name="ListItem">{xml_escape(prefix)}{odt_runs_xml(txt)}</text:p>')
        elif b.kind == "table" and b.rows:
            tbl_idx += 1
            ncols = max(len(r) for r in b.rows)
            cols_xml = f'<table:table-column table:number-columns-repeated="{ncols}"/>'
            rows_xml: List[str] = []
            for r_i, row in enumerate(b.rows):
                p_style = "TableHeaderText" if r_i == 0 else "TableCellText"
                c_style = "TblHdrCell" if r_i == 0 else "TblCell"
                cells: List[str] = []
                for c_i in range(ncols):
                    val = row[c_i] if c_i < len(row) else ""
                    cells.append(
                        f'<table:table-cell table:style-name="{c_style}" office:value-type="string">'
                        f'<text:p text:style-name="{p_style}">{odt_runs_xml(val)}</text:p></table:table-cell>'
                    )
                rows_xml.append("<table:table-row>" + "".join(cells) + "</table:table-row>")
            out.append(f'<table:table table:name="Tabla{tbl_idx}" table:style-name="Tbl">{cols_xml}{"".join(rows_xml)}</table:table>')
        elif b.kind == "details":
            out.append(f'<text:p text:style-name="H4">{xml_escape(b.summary)}</text:p>')
            out.append(blocks_to_odt_xml(b.children, page_break_first_h1=False))
    return "\n".join(out)


def write_odt(path: pathlib.Path, body_xml: str) -> None:
    content_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
  xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
  xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
  xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
  xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
  office:version="1.2">
  <office:automatic-styles>
    <style:style style:name="Tbl" style:family="table">
      <style:table-properties style:width="17cm" table:align="margins" fo:margin-top="0.15cm" fo:margin-bottom="0.25cm"/>
    </style:style>
    <style:style style:name="TblHdrCell" style:family="table-cell">
      <style:table-cell-properties fo:background-color="#eff6ff" fo:padding="0.15cm" fo:border="0.5pt solid #cbd5e1"/>
    </style:style>
    <style:style style:name="TblCell" style:family="table-cell">
      <style:table-cell-properties fo:padding="0.15cm" fo:border="0.5pt solid #cbd5e1"/>
    </style:style>
  </office:automatic-styles>
  <office:body><office:text>{body_xml}</office:text></office:body>
</office:document-content>"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as zf:
        # ODT spec requires mimetype uncompressed and first
        zf.writestr("mimetype", "application/vnd.oasis.opendocument.text", compress_type=zipfile.ZIP_STORED)
        zf.writestr("META-INF/manifest.xml", ODT_MANIFEST, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("styles.xml", ODT_STYLES, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("content.xml", content_xml, compress_type=zipfile.ZIP_DEFLATED)


def generate_odt(units: List[UnitDoc]) -> None:
    ODT_DIR.mkdir(parents=True, exist_ok=True)
    for old_odt in ODT_DIR.glob("*.odt"):
        old_odt.unlink()
    all_parts: List[str] = [
        '<text:h text:style-name="H1" text:outline-level="1">Itinerario Personal para la Empleabilidad (IPE) — FP Básica (1.º y 2.º)</text:h>',
        '<text:p text:style-name="Body">Ciclos Formativos de Grado Básico (LO 3/2022, RD 659/2023 y RD 498/2024).</text:p>',
    ]
    for c_num, c_slug, c_label, c_desc in COURSE_META:
        c_units = [u for u in units if u.course == c_num]
        if not c_units:
            continue
        c_dir = ODT_DIR / c_slug
        c_dir.mkdir(parents=True, exist_ok=True)
        for old_odt in c_dir.glob("*.odt"):
            old_odt.unlink()
        c_parts: List[str] = [
            f'<text:h text:style-name="H1" text:outline-level="1">{xml_escape(c_desc)}</text:h>',
            f'<text:p text:style-name="Body">{xml_escape(c_label)} · LO 3/2022, RD 659/2023 y RD 498/2024.</text:p>',
        ]
        for u in c_units:
            u_xml = blocks_to_odt_xml(u.blocks, page_break_first_h1=False)
            write_odt(c_dir / f"{u.file_stem}.odt", u_xml)
            u_break = blocks_to_odt_xml(u.blocks, page_break_first_h1=True)
            c_parts.append(u_break)
            all_parts.append(u_break)
        write_odt(c_dir / f"IPE_{c_num}_FPB_Completo.odt", "\n".join(c_parts))
    write_odt(ODT_DIR / "IPE_FP_Basica_Completo.odt", "\n".join(all_parts))


# ============================================================================
# 4. DOCUMENTOS EDITABLES .DOCX (WORD / LIBREOFFICE)
# ============================================================================

DOCX_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>"""

DOCX_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

DOCX_DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

DOCX_STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="21"/><w:color w:val="1E293B"/></w:rPr></w:rPrDefault>
    <w:pPrDefault><w:pPr><w:spacing w:after="110" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:keepNext/><w:spacing w:before="200" w:after="140"/></w:pPr><w:rPr><w:b/><w:color w:val="1D4ED8"/><w:sz w:val="34"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="100"/><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="4" w:color="CBD5E1"/></w:pBdr></w:pPr><w:rPr><w:b/><w:color w:val="0F172A"/><w:sz w:val="27"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:pPr><w:keepNext/><w:spacing w:before="180" w:after="80"/></w:pPr><w:rPr><w:b/><w:color w:val="0F766E"/><w:sz w:val="23"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading4"><w:name w:val="heading 4"/><w:pPr><w:keepNext/><w:spacing w:before="140" w:after="60"/></w:pPr><w:rPr><w:b/><w:color w:val="334155"/><w:sz w:val="21"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Quote"><w:name w:val="Quote"/><w:pPr><w:ind w:left="360"/><w:shd w:val="clear" w:fill="EFF6FF"/><w:pBdr><w:left w:val="single" w:sz="18" w:space="8" w:color="1D4ED8"/></w:pBdr></w:pPr><w:rPr><w:color w:val="1E3A8A"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Code"><w:name w:val="Code"/><w:pPr><w:shd w:val="clear" w:fill="F1F5F9"/></w:pPr><w:rPr><w:rFonts w:ascii="Courier New" w:hAnsi="Courier New"/><w:sz w:val="17"/></w:rPr></w:style>
</w:styles>"""


def docx_runs_xml(text: str, force_bold: bool = False) -> str:
    parts: List[str] = []
    for seg, bold, italic in split_inline_runs(text):
        rpr = []
        if bold or force_bold:
            rpr.append("<w:b/>")
        if italic:
            rpr.append("<w:i/>")
        rpr_xml = f"<w:rPr>{''.join(rpr)}</w:rPr>" if rpr else ""
        sublines = seg.split("\n")
        for idx, sub in enumerate(sublines):
            if idx > 0:
                parts.append("<w:r><w:br/></w:r>")
            parts.append(f'<w:r>{rpr_xml}<w:t xml:space="preserve">{xml_escape(sub)}</w:t></w:r>')
    return "".join(parts)


def blocks_to_docx_xml(blocks: List[Block], page_break_first_h1: bool = False) -> str:
    out: List[str] = []
    first_h1_done = False
    for b in blocks:
        if b.kind == "heading":
            lvl = min(4, max(1, b.level))
            pbr = ""
            if lvl == 1 and page_break_first_h1 and not first_h1_done:
                pbr = "<w:pageBreakBefore/>"
                first_h1_done = True
            out.append(f'<w:p><w:pPr><w:pStyle w:val="Heading{lvl}"/>{pbr}</w:pPr>{docx_runs_xml(b.text)}</w:p>')
        elif b.kind == "paragraph":
            out.append(f"<w:p>{docx_runs_xml(b.text)}</w:p>")
        elif b.kind == "quote":
            out.append(f'<w:p><w:pPr><w:pStyle w:val="Quote"/></w:pPr>{docx_runs_xml(b.text)}</w:p>')
        elif b.kind == "code":
            lines = b.text.split("\n")
            runs = "<w:r><w:br/></w:r>".join(
                f'<w:r><w:t xml:space="preserve">{xml_escape(ln)}</w:t></w:r>' for ln in lines
            )
            out.append(f'<w:p><w:pPr><w:pStyle w:val="Code"/></w:pPr>{runs}</w:p>')
        elif b.kind == "list":
            ord_idx = 0
            for indent, txt in b.items:
                left = 420 + indent * 320
                if b.ordered and indent == 0:
                    ord_idx += 1
                    prefix = f"{ord_idx}. "
                elif indent > 0:
                    prefix = "◦ "
                else:
                    prefix = "• "
                out.append(
                    f'<w:p><w:pPr><w:ind w:left="{left}" w:hanging="220"/><w:spacing w:after="60"/></w:pPr>'
                    f'<w:r><w:t xml:space="preserve">{xml_escape(prefix)}</w:t></w:r>{docx_runs_xml(txt)}</w:p>'
                )
        elif b.kind == "table" and b.rows:
            ncols = max(len(r) for r in b.rows)
            col_w = 9200 // max(1, ncols)
            grid = "".join(f'<w:gridCol w:w="{col_w}"/>' for _ in range(ncols))
            rows_xml: List[str] = []
            for r_i, row in enumerate(b.rows):
                cells: List[str] = []
                shd = '<w:shd w:val="clear" w:fill="EFF6FF"/>' if r_i == 0 else ""
                for c_i in range(ncols):
                    val = row[c_i] if c_i < len(row) else ""
                    cells.append(
                        f'<w:tc><w:tcPr><w:tcW w:w="{col_w}" w:type="dxa"/>{shd}</w:tcPr>'
                        f'<w:p><w:pPr><w:spacing w:after="40"/></w:pPr>{docx_runs_xml(val, force_bold=(r_i == 0))}</w:p></w:tc>'
                    )
                rows_xml.append("<w:tr>" + "".join(cells) + "</w:tr>")
            out.append(
                '<w:tbl><w:tblPr><w:tblW w:w="9200" w:type="dxa"/>'
                '<w:tblBorders><w:top w:val="single" w:sz="4" w:color="CBD5E1"/>'
                '<w:left w:val="single" w:sz="4" w:color="CBD5E1"/>'
                '<w:bottom w:val="single" w:sz="4" w:color="CBD5E1"/>'
                '<w:right w:val="single" w:sz="4" w:color="CBD5E1"/>'
                '<w:insideH w:val="single" w:sz="4" w:color="CBD5E1"/>'
                '<w:insideV w:val="single" w:sz="4" w:color="CBD5E1"/></w:tblBorders></w:tblPr>'
                f"<w:tblGrid>{grid}</w:tblGrid>{''.join(rows_xml)}</w:tbl>"
            )
        elif b.kind == "details":
            out.append(f'<w:p><w:pPr><w:pStyle w:val="Heading4"/></w:pPr>{docx_runs_xml(b.summary)}</w:p>')
            out.append(blocks_to_docx_xml(b.children, page_break_first_h1=False))
    return "\n".join(out)


def write_docx(path: pathlib.Path, body_xml: str) -> None:
    doc_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    {body_xml}
    <w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"/></w:sectPr>
  </w:body>
</w:document>"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", DOCX_CONTENT_TYPES)
        zf.writestr("_rels/.rels", DOCX_RELS)
        zf.writestr("word/_rels/document.xml.rels", DOCX_DOC_RELS)
        zf.writestr("word/styles.xml", DOCX_STYLES)
        zf.writestr("word/document.xml", doc_xml)


def generate_docx(units: List[UnitDoc]) -> None:
    DOCX_DIR.mkdir(parents=True, exist_ok=True)
    for old_docx in DOCX_DIR.glob("*.docx"):
        old_docx.unlink()
    all_parts: List[str] = [
        '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Itinerario Personal para la Empleabilidad (IPE) — FP Básica (1.º y 2.º)</w:t></w:r></w:p>',
        '<w:p><w:r><w:t>Ciclos Formativos de Grado Básico (LO 3/2022, RD 659/2023 y RD 498/2024).</w:t></w:r></w:p>',
    ]
    for c_num, c_slug, c_label, c_desc in COURSE_META:
        c_units = [u for u in units if u.course == c_num]
        if not c_units:
            continue
        c_dir = DOCX_DIR / c_slug
        c_dir.mkdir(parents=True, exist_ok=True)
        for old_docx in c_dir.glob("*.docx"):
            old_docx.unlink()
        c_parts: List[str] = [
            f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>{xml_escape(c_desc)}</w:t></w:r></w:p>',
            f'<w:p><w:r><w:t>{xml_escape(c_label)} · LO 3/2022, RD 659/2023 y RD 498/2024.</w:t></w:r></w:p>',
        ]
        for u in c_units:
            write_docx(c_dir / f"{u.file_stem}.docx", blocks_to_docx_xml(u.blocks, page_break_first_h1=False))
            u_break = blocks_to_docx_xml(u.blocks, page_break_first_h1=True)
            c_parts.append(u_break)
            all_parts.append(u_break)
        write_docx(c_dir / f"IPE_{c_num}_FPB_Completo.docx", "\n".join(c_parts))
    write_docx(DOCX_DIR / "IPE_FP_Basica_Completo.docx", "\n".join(all_parts))


# ============================================================================
# 5. PAQUETE AULES / MOODLE (ZIP HTML AUTOCONTENIDO + BANCO PREGUNTAS GIFT)
# ============================================================================

def gift_escape(text: str) -> str:
    text = inline_to_plain(text)
    for ch in ("\\", "~", "=", "#", "{", "}", ":"):
        text = text.replace(ch, "\\" + ch)
    return text


def extract_gift_for_unit(u: UnitDoc) -> Tuple[int, str]:
    """Extrae las preguntas del test y sus soluciones para exportar a formato Moodle GIFT."""
    text = u.md_text
    m_test = re.search(r"## Test de autoevaluación(.*?)## Resumen rápido", text, flags=re.S)
    if not m_test:
        return 0, ""
    section = m_test.group(1)

    # Parse answers from <details>
    answers: Dict[int, Tuple[str, str]] = {}
    for m_ans in re.finditer(r"^\s*(\d+)\.\s+\*\*([a-d])\)\*\*\s*(.+)$", section, flags=re.M):
        answers[int(m_ans.group(1))] = (m_ans.group(2).lower(), m_ans.group(3).strip())

    # Parse questions + options
    q_blocks = re.split(r"(?=^\*\*\d+\.\s)", section, flags=re.M)
    cat_slug = re.sub(r"[^A-Za-z0-9_]+", "_", u.file_stem)
    gift_lines: List[str] = [f"$CATEGORY: IPE_{u.course}_FPB/T{u.num:02d}_{cat_slug}\n"]
    count = 0
    for qb in q_blocks:
        m_q = re.match(r"^\*\*(\d+)\.\s+(.*?)\*\*\s*$", qb.split("\n")[0].strip())
        if not m_q:
            continue
        qnum = int(m_q.group(1))
        qtext = m_q.group(2).strip()
        opts = re.findall(r"^\s*-\s+([a-d])\)\s+(.+)$", qb, flags=re.M)
        if not opts or qnum not in answers:
            continue
        correct_letter, feedback = answers[qnum]
        count += 1
        gift_lines.append(f"::{u.course}FPB_T{u.num:02d}_P{qnum:02d}::{gift_escape(qtext)} {{")
        for letter, opt_txt in opts:
            prefix = "=" if letter.lower() == correct_letter else "~"
            fb = f" #{gift_escape(feedback)}" if letter.lower() == correct_letter and feedback else ""
            gift_lines.append(f"  {prefix}{gift_escape(opt_txt)}{fb}")
        gift_lines.append("}\n")
    return count, "\n".join(gift_lines)


def generate_aules_moodle(units: List[UnitDoc]) -> int:
    AULES_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Self-contained HTML ZIP package for Aules/Moodle (no broken external relative links)
    tmp_pkg = AULES_DIR / "_pkg_tmp"
    generate_web(units, tmp_pkg, include_cross_links=False)
    zip_path = AULES_DIR / "IPE_FP_Basica_Aules_Paquete_HTML.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(tmp_pkg.rglob("*")):
            if f.is_file():
                zf.write(f, arcname=str(f.relative_to(tmp_pkg)))
    # Clean temporary folder
    for f in sorted(tmp_pkg.rglob("*"), reverse=True):
        if f.is_file():
            f.unlink()
        elif f.is_dir():
            f.rmdir()
    tmp_pkg.rmdir()

    # 2. GIFT question banks for Aules/Moodle Quizzes (completo + por curso)
    total_q = 0
    gift_all: List[str] = [
        "// Banco de preguntas completo IPE - FP de Grado Básico (1.º y 2.º curso)\n"
        "// Importar en Aules / Moodle: Banco de preguntas -> Importar -> Formato GIFT\n"
    ]
    for c_num, _, c_label, _ in COURSE_META:
        c_units = [u for u in units if u.course == c_num]
        c_gift = [
            f"// Banco de preguntas IPE - {c_label}\n"
            "// Importar en Aules / Moodle: Banco de preguntas -> Importar -> Formato GIFT\n"
        ]
        for u in c_units:
            n_q, g_txt = extract_gift_for_unit(u)
            total_q += n_q
            c_gift.append(g_txt)
            gift_all.append(g_txt)
        (AULES_DIR / f"IPE_{c_num}_FPB_Preguntas_GIFT.txt").write_text("\n".join(c_gift), encoding="utf-8")

    (AULES_DIR / "IPE_FP_Basica_Preguntas_GIFT.txt").write_text("\n".join(gift_all), encoding="utf-8")
    return total_q


def strip_details_blocks(units: List[UnitDoc]) -> List[UnitDoc]:
    """Devuelve copias de las unidades sin bloques <details> (pautas docentes ni soluciones)."""
    out: List[UnitDoc] = []
    for u in units:
        out.append(
            UnitDoc(
                course=u.course,
                course_slug=u.course_slug,
                course_label=u.course_label,
                num=u.num,
                slug=u.slug,
                file_stem=u.file_stem,
                title=u.title,
                short_title=u.short_title,
                ra_text=u.ra_text,
                md_path=u.md_path,
                md_text=u.md_text,
                blocks=[b for b in u.blocks if b.kind != "details"],
            )
        )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera los materiales de IPE FP Básica (1.º y 2.º).")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--con-soluciones",
        action="store_true",
        help="Incluye los bloques de soluciones con interruptor visible/oculto (opción por defecto).",
    )
    group.add_argument(
        "--sin-soluciones",
        action="store_true",
        help="Omite por completo las pautas docentes y soluciones en web, diapositivas, ODT y DOCX.",
    )
    args = parser.parse_args()

    units_full = load_units()
    if not units_full:
        raise SystemExit("No se encontraron archivos .md en ./unidades/")

    units_out = strip_details_blocks(units_full) if args.sin_soluciones else units_full

    generate_web(units_out, WEB_DIR, include_cross_links=True)
    generate_slides(units_out)
    generate_odt(units_out)
    generate_docx(units_out)
    total_q = generate_aules_moodle(units_full if not args.sin_soluciones else units_out)

    modo = "SIN soluciones" if args.sin_soluciones else "CON soluciones opcionales (visibles/ocultas)"
    print(f"Unidades procesadas: {len(units_out)} ({modo})")
    print(f" - Web HTML + Cuadernillo PDF: {WEB_DIR}")
    print(f" - Diapositivas 16:9:          {SLIDES_DIR}")
    print(f" - Documentos LibreOffice ODT: {ODT_DIR}")
    print(f" - Documentos Word DOCX:       {DOCX_DIR}")
    print(f" - Paquete Aules/Moodle + GIFT ({total_q} preguntas): {AULES_DIR}")


if __name__ == "__main__":
    main()
