/* Runtime compartilhado da Documentação modular (Modelo Tipo 2 — funciona em file:// e http://). */
(function () {
  'use strict';
  var DATA = window.PLAN_DATA || { meta: {}, sections: [], stats: {}, search: [], audience_views: [] };
  var ROOT = (document.body && document.body.dataset.root) || '.';
  var CUR_SEC = (document.body && document.body.dataset.section) || '';
  var CUR_PAGE = (document.body && document.body.dataset.page) || '';
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); };
  var url = function (rel) { return ROOT === '.' ? rel : ROOT + '/' + rel; };
  var store = {
    get: function (k) { try { return localStorage.getItem('doc:' + k); } catch (e) { return null; } },
    set: function (k, v) { try { localStorage.setItem('doc:' + k, v); } catch (e) {} }
  };
  var STATUS = { vazio: 'Não iniciado', rascunho: 'Em revisão', decidido: 'Publicado' };
  var META = DATA.meta || {};
  var SECTIONS = DATA.sections || [];
  var project = META.project || '[Nome do projeto]';
  var mark = project.replace(/[^A-Za-zÀ-ú0-9 ]/g, '').split(/\s+/).filter(Boolean).slice(0, 2).map(function (w) { return w[0]; }).join('').toUpperCase() || 'DS';

  var flatViews = [];
  var secById = {};
  var pageById = {};
  SECTIONS.forEach(function (sec) {
    secById[sec.id] = sec;
    (sec.pages || []).forEach(function (pg) {
      var item = { id: pg.id, num: pg.num, title: pg.title, file: pg.file, sec: sec };
      flatViews.push(item);
      pageById[pg.id] = item;
    });
  });

  /* ---------- sidebar, topbar e viewer ---------- */
  var sidebar = $('#sidebar');
  if (sidebar) {
    var doneSec = (DATA.stats && DATA.stats.doneSections) || 0;
    var totalSec = (DATA.stats && DATA.stats.totalSections) || SECTIONS.length || 1;
    var totalTodos = (DATA.stats && DATA.stats.totalTodos) || 0;
    var navHtml = SECTIONS.map(function (sec) {
      var firstFile = (sec.pages && sec.pages[0]) ? sec.pages[0].file : 'index.html';
      var isSec = sec.id === CUR_SEC;
      var multi = (sec.pages || []).length > 1;
      var st = sec.status || 'vazio';
      var subsHtml = multi ? '<div class="nav-subs">' + sec.pages.map(function (pg) {
        return '<a class="nav-sub' + (pg.id === CUR_PAGE ? ' active' : '') + '" href="' + esc(url(pg.file)) + '" data-v="' + esc(pg.id) + '">' + esc(pg.num + ' ' + pg.title) + '</a>';
      }).join('') + '</div>' : '';
      return '<div class="nav-group' + (isSec ? ' open' : '') + '">' +
        '<a class="nav-page' + (isSec ? ' active' : '') + '" href="' + esc(url(firstFile)) + '" title="' + esc(sec.num + ' · ' + sec.title) + '">' +
        '<span class="num">' + sec.num + '</span><span class="label">' + esc(sec.title) + '</span>' +
        '<span class="cnt"' + (sec.todos ? '' : ' hidden') + ' title="' + sec.todos + ' pendência(s)">' + (sec.todos || '') + '</span>' +
        '<span class="dot st-' + esc(st) + '" title="' + esc(STATUS[st] || st) + '"></span></a>' + subsHtml + '</div>';
    }).join('');
    sidebar.innerHTML =
      '<div class="brand">' +
        '<a class="brand-link" href="' + esc(url('index.html')) + '" title="Ir para a capa e visões por público-alvo">' +
          '<div class="mark" id="brandMark">' + esc(mark) + '</div>' +
          '<div class="brand-text"><strong id="brandName">' + esc(project) + '</strong><small id="brandKind">' + esc((META.kind || 'Documentação') + ' · v' + (META.version || '1.0')) + '</small></div>' +
        '</a>' +
        '<button id="collapseBtn" title="Minimizar / expandir menu" aria-label="Minimizar ou expandir o menu lateral">' +
          '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 3 5 8l5 5"/></svg>' +
        '</button>' +
      '</div>' +
      '<div class="progress">' +
        '<div><span id="progText">' + doneSec + ' de ' + totalSec + ' seções publicadas</span></div>' +
        '<div class="bar"><i id="progBar" style="width:' + Math.round(doneSec / totalSec * 100) + '%"></i></div>' +
        '<div id="todoText">' + totalTodos + (totalTodos === 1 ? ' pendência a preencher' : ' pendências a preencher') + '</div>' +
      '</div>' +
      '<div class="search"><input id="q" type="search" placeholder="Buscar na documentação   ( / )" aria-label="Buscar na documentação" autocomplete="off"></div>' +
      '<nav id="nav">' + navHtml + '</nav>' +
      '<div id="results" aria-live="polite"></div>' +
      '<div class="side-foot">' +
        '<button id="themeBtn" type="button" title="Alternar tema claro/escuro"><span class="ic">◐</span><span class="lbl">Tema claro/escuro</span></button>' +
        '<button id="hintBtn" type="button" title="Mostrar ou ocultar as orientações"><span class="ic">✦</span><span class="lbl">Ocultar orientações</span></button>' +
        '<button id="printBtn" type="button" title="Imprimir ou salvar como PDF"><span class="ic">⎙</span><span class="lbl">Imprimir / PDF</span></button>' +
      '</div>';
  }

  var topbar = $('#topbar');
  if (topbar) {
    topbar.innerHTML =
      '<button id="menuBtn" type="button" aria-label="Abrir menu">☰</button>' +
      '<div class="crumb" id="crumb"></div>' +
      '<div class="docmeta"><span class="pill ver" id="metaVer">v' + esc(META.version || '1.0') + ' · ' + esc(META.updated || '') + '</span><span class="pill" id="metaStatus">' + esc(META.status || 'Em revisão') + '</span></div>';
  }

  var viewer = $('#viewer');
  if (viewer) {
    viewer.innerHTML =
      '<div class="vw-box">' +
        '<div class="vw-bar">' +
          '<strong id="vwTitle"></strong>' +
          '<button type="button" data-z="out" title="Diminuir (−)">−</button>' +
          '<span id="vwPct">100%</span>' +
          '<button type="button" data-z="in" title="Aumentar (+)">+</button>' +
          '<button type="button" data-z="fit" title="Ajustar à tela (0)">Ajustar</button>' +
          '<button type="button" data-z="one" title="Tamanho real (1)">100%</button>' +
          '<button type="button" id="vwClose" title="Fechar (Esc)" aria-label="Fechar">✕</button>' +
        '</div>' +
        '<div id="vwStage"><div id="vwCanvas"></div></div>' +
        '<div class="vw-help">Arraste para mover · roda do mouse ou <kbd>+</kbd>/<kbd>−</kbd> para zoom · <kbd>0</kbd> ajusta · <kbd>Esc</kbd> fecha</div>' +
      '</div>';
  }

  function guideEl(d) {
    var g = document.createElement('div'); g.className = 'hint guide';
    g.innerHTML = '<dl><dt>Coletar</dt><dd>' + esc(d.ask) + '</dd><dt>Documentar</dt><dd>' + esc(d.make) + '</dd><dt>Pronto quando</dt><dd>' + esc(d.done) + '</dd></dl>';
    return g;
  }

  if (CUR_PAGE === 'capa') {
    if ($('#crumb')) $('#crumb').innerHTML = '<b>Capa</b> · Visões por público-alvo e documentação completa';
    document.title = (META.kind || 'Documentação') + ' — ' + project;
    if ($('#coverProject')) $('#coverProject').textContent = project;
    if ($('#coverKind')) $('#coverKind').textContent = (META.kind || 'Documentação da Solução') + ' · v' + (META.version || '1.0');
    if ($('#coverMeta')) {
      $('#coverMeta').innerHTML =
        '<span class="pill st-rascunho">' + esc(META.status || 'Em revisão') + '</span>' +
        '<span class="pill">Atualizado em ' + esc(META.updated || '—') + '</span>' +
        '<span class="pill">' + SECTIONS.length + ' seções · ' + flatViews.length + ' subpáginas</span>' +
        (META.repo ? '<span class="pill">Repo: ' + esc(META.repo) + '</span>' : '') +
        (META.template ? '<span class="pill">Origem: ' + esc(META.template) + '</span>' : '');
    }
    var audBox = $('#audienceCards');
    if (audBox && DATA.audience_views) {
      audBox.innerHTML = DATA.audience_views.map(function (v) {
        return '<a class="audience-card aud-' + esc(v.key) + '" href="' + esc(url(v.file)) + '">' +
          '<span class="aud-tag">' + esc(v.audience) + '</span>' +
          '<h3>' + esc(v.title) + '</h3>' +
          '<p>' + esc(v.desc) + '</p>' +
          '<span class="aud-cta">Abrir visão →</span></a>';
      }).join('');
    }
    var secBox = $('#sectionCards');
    if (secBox) {
      secBox.innerHTML = SECTIONS.map(function (sec) {
        var firstFile = (sec.pages && sec.pages[0]) ? sec.pages[0].file : 'index.html';
        var st = sec.status || 'vazio';
        return '<a class="sec-card" href="' + esc(url(firstFile)) + '">' +
          '<span class="num">' + sec.num + '</span>' +
          '<div class="sec-body"><strong>' + esc(sec.title) + '</strong><p>' + esc(sec.desc || '') + '</p>' +
          '<div class="sec-foot"><span class="pill st-' + esc(st) + '">' + esc(STATUS[st] || st) + '</span>' +
          '<span>' + (sec.pages || []).length + ((sec.pages || []).length === 1 ? ' página' : ' subpáginas') + '</span>' +
          (sec.todos ? '<span>· ' + sec.todos + ' pendência(s)</span>' : '') + '</div></div></a>';
      }).join('');
    }
  } else {
    var sec = secById[CUR_SEC];
    var view = pageById[CUR_PAGE];
    var pageEl = $('#content > .page');
    var subEl = pageEl ? pageEl.querySelector('.sub') : null;
    if (sec && pageEl) {
      var multi = (sec.pages || []).length > 1;
      var st = sec.status || 'vazio';
      var head = document.createElement('header'); head.className = 'page-head';
      head.innerHTML = '<div class="eyebrow">Seção ' + sec.num + '</div><h1>' + esc(sec.title) + '</h1>' +
        (sec.desc ? '<p class="lead">' + esc(sec.desc) + '</p>' : '') +
        '<div class="head-row"><span class="pill st-' + esc(st) + '">' + esc(STATUS[st] || st) + '</span>' +
        (multi ? '<div class="subchips">' + sec.pages.map(function (pg) {
          return '<a href="' + esc(url(pg.file)) + '" data-v="' + esc(pg.id) + '" class="' + (pg.id === CUR_PAGE ? 'active' : '') + '">' + esc(pg.num + ' ' + pg.title) + '</a>';
        }).join('') + '</div>' : '') + '</div>';
      pageEl.insertBefore(head, pageEl.firstChild);
      if (sec.ask && sec.pages && sec.pages[0] && sec.pages[0].id === CUR_PAGE) head.appendChild(guideEl(sec));
    }
    if (subEl && view) {
      var h = document.createElement('h2'); h.className = 'sub-title';
      h.innerHTML = '<span class="subnum">' + esc(view.num) + '</span>' + esc(view.title);
      subEl.insertBefore(h, subEl.firstChild);
      if (subEl.dataset.ask) subEl.insertBefore(guideEl(subEl.dataset), h.nextSibling);
      if ($('#crumb')) {
        $('#crumb').innerHTML = '<a href="' + esc(url('index.html')) + '" style="text-decoration:none;color:inherit">Capa</a> › Seção ' + sec.num + ' · <b>' + esc(sec.title) + '</b>' + ((sec.pages || []).length > 1 ? ' › ' + esc(view.title) : '');
      }
      document.title = view.title + ' — ' + project;
      var idx = flatViews.indexOf(view), prev = flatViews[idx - 1], next = flatViews[idx + 1];
      var pgNav = document.createElement('nav'); pgNav.className = 'pager'; pgNav.setAttribute('aria-label', 'Anterior e próxima');
      pgNav.innerHTML =
        (prev ? '<a href="' + esc(url(prev.file)) + '"><small>← Anterior</small>' + esc(prev.num + ' ' + prev.title) + '</a>' : '<a href="' + esc(url('index.html')) + '"><small>← Capa</small>Visões por público-alvo</a>') +
        (next ? '<a class="next" href="' + esc(url(next.file)) + '"><small>Próxima →</small>' + esc(next.num + ' ' + next.title) + '</a>' : '');
      subEl.appendChild(pgNav);
    }
  }

  /* ---------- tabelas roláveis, botões de copiar, checklists ---------- */
  $$('#content table').forEach(function (t) {
    if (t.parentNode.classList.contains('tw')) return;
    var w = document.createElement('div'); w.className = 'tw';
    t.parentNode.insertBefore(w, t); w.appendChild(t);
  });
  $$('pre.code').forEach(function (pre) {
    if (pre.querySelector('.copy')) return;
    var b = document.createElement('button'); b.className = 'copy'; b.textContent = 'copiar'; b.type = 'button';
    b.addEventListener('click', function () {
      var txt = pre.cloneNode(true); var c = txt.querySelector('.copy'); if (c) c.remove();
      var done = function () { b.textContent = 'copiado'; setTimeout(function () { b.textContent = 'copiar'; }, 1400); };
      if (navigator.clipboard) navigator.clipboard.writeText(txt.textContent).then(done, function () {});
    });
    pre.appendChild(b);
  });
  $$('input[data-ck]').forEach(function (i) {
    i.checked = store.get('ck:' + i.dataset.ck) === '1';
    i.addEventListener('change', function () { store.set('ck:' + i.dataset.ck, i.checked ? '1' : '0'); });
  });

  /* ---------- painel da documentação ---------- */
  var LABELS = {
    CAP: 'Capacidades entregues', UC: 'Casos de uso / How-to', API: 'Endpoints / Contratos',
    DP: 'Pipelines de dados', ML: 'Modelos ML/DL (MLflow)', AGT: 'Agentes LLM/RAG',
    EV: 'Suites de avaliação (eval)', QAS: 'SLOs / Cenários de qualidade',
    S: 'Controles de segurança', A: 'Alertas operacionais', RB: 'Runbooks de incidentes',
    ADR: 'Decisões arquiteturais (ADR)'
  };
  function buildPainel() {
    var host = $('#painel'); if (!host) return;
    var h = '<h3>Situação por seção</h3><div class="tw"><table><tr><th>Seção</th><th>Status</th><th>Subpáginas</th><th>Pendências</th></tr>';
    SECTIONS.forEach(function (sec) {
      var firstFile = (sec.pages && sec.pages[0]) ? sec.pages[0].file : 'index.html';
      var st = sec.status || 'vazio';
      h += '<tr><td><a href="' + esc(url(firstFile)) + '">' + sec.num + ' · ' + esc(sec.title) + '</a></td>' +
        '<td><span class="pill st-' + esc(st) + '">' + esc(STATUS[st] || st) + '</span></td>' +
        '<td>' + (sec.pages || []).length + '</td><td>' + (sec.todos || 0) + '</td></tr>';
    });
    h += '</table></div>';

    var inv = DATA.inventory || {};
    h += '<h3>Inventário da solução documentada</h3><div class="tw"><table><tr><th>Prefixo</th><th>Artefato</th><th>Quantidade</th></tr>';
    Object.keys(LABELS).forEach(function (k) {
      h += '<tr><td class="mono">' + k + '-</td><td>' + LABELS[k] + '</td><td>' + (inv[k] || 0) + '</td></tr>';
    });
    h += '</table></div>';

    var dec = DATA.decisions || {};
    h += '<h3>Decisões arquiteturais (ADRs)</h3><div class="tw"><table><tr><th>Status</th><th>Quantidade</th></tr>' +
      '<tr><td>Aceitas</td><td>' + (dec.aceita || 0) + '</td></tr>' +
      '<tr><td>Propostas</td><td>' + (dec.proposta || 0) + '</td></tr>' +
      '<tr><td>Substituídas ou rejeitadas</td><td>' + ((dec.substituida || 0) + (dec.rejeitada || 0)) + '</td></tr></table></div>';

    var totalTodos = (DATA.stats && DATA.stats.totalTodos) || 0;
    h += '<h3>Prontidão para publicação no portfólio</h3>' + (totalTodos === 0
      ? '<div class="callout ok"><span class="t">Documentação pronta para publicação</span>Nenhuma pendência <code>.todo</code> restante nas seções ativas.</div>'
      : '<div class="callout warn"><span class="t">' + totalTodos + ' pendência(s) ainda abertas</span>Revise as seções com badge amarelo no menu lateral (começando pela Visão Executiva e Visão Técnica) antes de publicar no portfólio.</div>');
    host.innerHTML = h;
  }

  /* ---------- busca global ---------- */
  var qInput = $('#q');
  function clearSearch() { if (!qInput) return; qInput.value = ''; document.body.classList.remove('searching'); if ($('#results')) $('#results').innerHTML = ''; }
  function runSearch() {
    if (!qInput) return;
    var q = qInput.value.trim().toLowerCase();
    if (q.length < 2) { document.body.classList.remove('searching'); $('#results').innerHTML = ''; return; }
    var out = [];
    (DATA.search || []).forEach(function (item) {
      var low = (item.text || '').toLowerCase();
      var tl = (item.title || '').toLowerCase();
      var pos = low.indexOf(q), t = tl.indexOf(q) >= 0;
      if (pos >= 0 || t) out.push({ item: item, pos: pos, t: t });
    });
    out.sort(function (a, b) { return (b.t ? 1 : 0) - (a.t ? 1 : 0); });
    var html = out.slice(0, 25).map(function (o) {
      var p = o.pos < 0 ? 0 : o.pos, s = Math.max(0, p - 30);
      var raw = o.item.text || '';
      var snip = (s > 0 ? '… ' : '') + raw.substr(s, 110) + ' …';
      return '<a class="res" href="' + esc(url(o.item.file)) + '"><b>' + esc(o.item.num + ' ' + o.item.title) + '</b><small>' + esc(snip) + '</small></a>';
    }).join('');
    $('#results').innerHTML = out.length ? '<div class="rescount">' + out.length + (out.length === 1 ? ' resultado' : ' resultados') + '</div>' + html : '<p class="nores">Nada encontrado.</p>';
    document.body.classList.add('searching');
  }
  if (qInput) {
    qInput.addEventListener('input', runSearch);
    qInput.addEventListener('keydown', function (e) { if (e.key === 'Escape') { clearSearch(); qInput.blur(); } });
  }
  document.addEventListener('keydown', function (e) {
    var tag = (e.target && e.target.tagName) || '';
    if (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test(tag) && (!viewer || viewer.hidden) && qInput) {
      e.preventDefault(); setCollapsed(false); document.body.classList.add('nav-open'); qInput.focus();
    }
  });

  /* ---------- menu, tema e orientações ---------- */
  function setCollapsed(on) { document.body.classList.toggle('collapsed', on); store.set('collapsed', on ? '1' : '0'); if (on) clearSearch(); }
  setCollapsed(store.get('collapsed') === '1');
  if ($('#collapseBtn')) $('#collapseBtn').addEventListener('click', function () { setCollapsed(!document.body.classList.contains('collapsed')); });
  if ($('#menuBtn')) $('#menuBtn').addEventListener('click', function () { document.body.classList.toggle('nav-open'); });
  if ($('#main')) $('#main').addEventListener('click', function () { document.body.classList.remove('nav-open'); });
  if ($('#printBtn')) $('#printBtn').addEventListener('click', function () { window.print(); });
  function setHints(hide) {
    document.body.classList.toggle('hide-hints', hide);
    var lbl = $('#hintBtn .lbl'); if (lbl) lbl.textContent = hide ? 'Mostrar orientações' : 'Ocultar orientações';
    store.set('hints', hide ? '0' : '1');
  }
  setHints(store.get('hints') === '0');
  if ($('#hintBtn')) $('#hintBtn').addEventListener('click', function () { setHints(!document.body.classList.contains('hide-hints')); });
  var theme = function () { return document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light'; };
  if ($('#themeBtn')) $('#themeBtn').addEventListener('click', function () {
    document.documentElement.dataset.theme = theme() === 'dark' ? 'light' : 'dark';
    store.set('theme', theme()); renderAll();
  });

  /* ---------- filtro de ADRs ---------- */
  $$('#adrFilter button').forEach(function (b) {
    b.addEventListener('click', function () {
      $$('#adrFilter button').forEach(function (x) { x.classList.toggle('on', x === b); });
      $$('.adr').forEach(function (a) { a.style.display = (b.dataset.f === 'todas' || a.dataset.status === b.dataset.f) ? '' : 'none'; });
    });
  });

  /* ---------- Mermaid ---------- */
  var CLASSES = [
    'classDef client fill:#dbeafe,stroke:#2563eb,color:#0b2a5b,stroke-width:1.5px;',
    'classDef svc fill:#dcfce7,stroke:#16a34a,color:#0b3d1f,stroke-width:1.5px;',
    'classDef data fill:#fef3c7,stroke:#d97706,color:#4a2c00,stroke-width:1.5px;',
    'classDef ext fill:#ede9fe,stroke:#7c3aed,color:#2e1065,stroke-width:1.5px;',
    'classDef infra fill:#e5e7eb,stroke:#6b7280,color:#1f2937,stroke-width:1.5px;',
    'classDef obs fill:#fce7f3,stroke:#db2777,color:#500724,stroke-width:1.5px;',
    'classDef risk fill:#fee2e2,stroke:#dc2626,color:#5b0b0b,stroke-width:1.5px;'
  ].join('\n');
  function prepare(src) {
    if (!/^\s*(flowchart|graph)\b/.test(src)) return src;
    var i = src.indexOf('\n');
    return src.slice(0, i) + '\n' + CLASSES + src.slice(i);
  }
  function mermaidConfig(dark) {
    return {
      startOnLoad: false, securityLevel: 'strict', theme: 'base', fontFamily: 'system-ui, Segoe UI, sans-serif',
      flowchart: { curve: 'basis', htmlLabels: true, useMaxWidth: true, padding: 10 },
      sequence: { useMaxWidth: true, mirrorActors: false }, er: { useMaxWidth: true }, gantt: { useMaxWidth: true },
      themeVariables: dark ? {
        background: 'transparent', primaryColor: '#2b3270', primaryTextColor: '#e7eaf6', primaryBorderColor: '#8b85ff',
        lineColor: '#9aa3c2', secondaryColor: '#1c2340', tertiaryColor: '#161b2f', textColor: '#e7eaf6',
        clusterBkg: '#1a2040', clusterBorder: '#3a4470', edgeLabelBackground: '#161b2f', titleColor: '#e7eaf6',
        actorBkg: '#2b3270', actorBorder: '#8b85ff', actorTextColor: '#e7eaf6', signalColor: '#c5cbe6', signalTextColor: '#e7eaf6',
        noteBkgColor: '#33270b', noteTextColor: '#ffe9a0', labelBoxBkgColor: '#2b3270', labelTextColor: '#e7eaf6',
        attributeBackgroundColorOdd: '#1c2340', attributeBackgroundColorEven: '#161b2f', nodeBorder: '#8b85ff', mainBkg: '#2b3270'
      } : {
        background: 'transparent', primaryColor: '#e8e8fd', primaryTextColor: '#1b2033', primaryBorderColor: '#6366f1',
        lineColor: '#64708f', secondaryColor: '#eef0fb', tertiaryColor: '#ffffff', textColor: '#1b2033',
        clusterBkg: '#f5f6fd', clusterBorder: '#c7cbe6', edgeLabelBackground: '#ffffff', titleColor: '#1b2033',
        actorBkg: '#e8e8fd', actorBorder: '#6366f1', actorTextColor: '#1b2033', signalColor: '#3b4260', signalTextColor: '#1b2033',
        noteBkgColor: '#fff6dd', noteTextColor: '#5a4600', labelBoxBkgColor: '#e8e8fd', labelTextColor: '#1b2033',
        attributeBackgroundColorOdd: '#ffffff', attributeBackgroundColorEven: '#f1f3fb', nodeBorder: '#6366f1', mainBkg: '#e8e8fd'
      }
    };
  }
  var diagrams = $$('.diagram');
  diagrams.forEach(function (d) {
    var s = d.querySelector('script[type="text/mermaid"]');
    d.dataset.src = s ? s.textContent.replace(/^\s*\n/, '').replace(/\s+$/, '') : '';
    var cap = d.dataset.caption || 'Diagrama';
    d.innerHTML = '<div class="dg-head"><span class="dg-title">' + esc(cap) + '</span><span class="dg-hint">⤢ clique para ampliar, mover e dar zoom</span></div><div class="dg-body"><span class="dg-loading">Renderizando diagrama…</span></div>';
    d.tabIndex = 0; d.setAttribute('role', 'button'); d.setAttribute('aria-label', 'Ampliar diagrama: ' + cap);
    d.addEventListener('click', function () { openViewer(d); });
    d.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openViewer(d); } });
  });
  function thumb(svg) {
    var vb = svg.viewBox && svg.viewBox.baseVal;
    var w = vb && vb.width ? vb.width : 600;
    svg.removeAttribute('height'); svg.removeAttribute('width');
    svg.style.cssText = 'width:' + w + 'px;max-width:100%;height:auto;max-height:284px';
  }
  var mmId = 0, token = 0;
  async function renderOne(d, th) {
    var body = d.querySelector('.dg-body'), id = 'mmd' + (++mmId);
    try {
      var out = await mermaid.render(id, prepare(d.dataset.src));
      body.innerHTML = out.svg; thumb(body.querySelector('svg')); d.dataset.rendered = th; d.dataset.ok = '1';
    } catch (e) {
      var junk = document.getElementById('d' + id); if (junk) junk.remove();
      body.innerHTML = '<div class="dg-error">Não foi possível desenhar este diagrama (' + esc(e && e.message ? e.message.split('\n')[0] : 'erro') + ').<pre>' + esc(d.dataset.src) + '</pre></div>';
      d.dataset.rendered = th; d.dataset.ok = '0';
    }
  }
  async function renderAll() {
    if (!diagrams.length) return;
    var t = ++token, th = theme();
    if (typeof mermaid === 'undefined') {
      diagrams.forEach(function (d) {
        d.querySelector('.dg-body').innerHTML = '<div class="dg-error">O Mermaid não carregou (sem internet?). Código-fonte do diagrama:<pre>' + esc(d.dataset.src) + '</pre></div>';
      });
      return;
    }
    mermaid.initialize(mermaidConfig(th === 'dark'));
    for (var i = 0; i < diagrams.length; i++) {
      if (t !== token) return;
      if (diagrams[i].dataset.rendered !== th) await renderOne(diagrams[i], th);
    }
  }

  /* ---------- visualizador com zoom e arraste ---------- */
  var stage = $('#vwStage'), canvas = $('#vwCanvas');
  var W = 1, H = 1, k = 1, tx = 0, ty = 0, lastFocus = null, pointers = {};
  function apply() { if (!canvas) return; canvas.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + k + ')'; $('#vwPct').textContent = Math.round(k * 100) + '%'; }
  function zoomAt(px, py, nk) { nk = Math.max(0.08, Math.min(8, nk)); tx = px - (px - tx) * (nk / k); ty = py - (py - ty) * (nk / k); k = nk; apply(); }
  function fit() { if (!stage) return; var r = stage.getBoundingClientRect(); k = Math.min(r.width / W, r.height / H) * 0.94; k = Math.min(k, 2.5); tx = (r.width - W * k) / 2; ty = (r.height - H * k) / 2; apply(); }
  function center(nk) { if (!stage) return; var r = stage.getBoundingClientRect(); zoomAt(r.width / 2, r.height / 2, nk); }
  function openViewer(d) {
    if (!viewer) return;
    var svg = d.querySelector('svg'); if (!svg || d.dataset.ok !== '1') return;
    lastFocus = document.activeElement;
    $('#vwTitle').textContent = d.dataset.caption || 'Diagrama';
    canvas.innerHTML = ''; var c = svg.cloneNode(true);
    var vb = c.viewBox.baseVal; W = vb.width || 800; H = vb.height || 600;
    c.removeAttribute('style'); c.setAttribute('width', W); c.setAttribute('height', H); c.style.maxWidth = 'none'; c.style.maxHeight = 'none';
    canvas.appendChild(c); canvas.style.width = W + 'px'; canvas.style.height = H + 'px';
    viewer.hidden = false; document.body.classList.add('noscroll'); fit(); $('#vwClose').focus();
  }
  function closeViewer() { if (!viewer) return; viewer.hidden = true; document.body.classList.remove('noscroll'); canvas.innerHTML = ''; if (lastFocus && lastFocus.focus) lastFocus.focus(); }
  if (viewer && stage) {
    $('#vwClose').addEventListener('click', closeViewer);
    viewer.addEventListener('mousedown', function (e) { if (e.target === viewer) closeViewer(); });
    $$('.vw-bar [data-z]').forEach(function (b) {
      b.addEventListener('click', function () {
        var z = b.dataset.z;
        if (z === 'in') center(k * 1.25); else if (z === 'out') center(k / 1.25); else if (z === 'fit') fit(); else center(1);
      });
    });
    stage.addEventListener('wheel', function (e) {
      e.preventDefault(); var r = stage.getBoundingClientRect();
      zoomAt(e.clientX - r.left, e.clientY - r.top, k * Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0016)));
    }, { passive: false });
    var pinch0 = null;
    stage.addEventListener('pointerdown', function (e) {
      stage.setPointerCapture(e.pointerId); pointers[e.pointerId] = { x: e.clientX, y: e.clientY }; stage.classList.add('drag');
      var ids = Object.keys(pointers); if (ids.length === 2) { var a = pointers[ids[0]], b = pointers[ids[1]]; pinch0 = { d: Math.hypot(a.x - b.x, a.y - b.y), k: k }; }
    });
    stage.addEventListener('pointermove', function (e) {
      var p = pointers[e.pointerId]; if (!p) return;
      var ids = Object.keys(pointers);
      if (ids.length === 2 && pinch0) {
        pointers[e.pointerId] = { x: e.clientX, y: e.clientY };
        var a = pointers[ids[0]], b = pointers[ids[1]], r = stage.getBoundingClientRect();
        zoomAt((a.x + b.x) / 2 - r.left, (a.y + b.y) / 2 - r.top, pinch0.k * Math.hypot(a.x - b.x, a.y - b.y) / pinch0.d);
      } else { tx += e.clientX - p.x; ty += e.clientY - p.y; pointers[e.pointerId] = { x: e.clientX, y: e.clientY }; apply(); }
    });
    var endPtr = function (e) { delete pointers[e.pointerId]; pinch0 = null; if (!Object.keys(pointers).length) stage.classList.remove('drag'); };
    stage.addEventListener('pointerup', endPtr); stage.addEventListener('pointercancel', endPtr);
    stage.addEventListener('dblclick', function (e) { var r = stage.getBoundingClientRect(); zoomAt(e.clientX - r.left, e.clientY - r.top, k * 1.6); });
    window.addEventListener('resize', function () { if (!viewer.hidden) fit(); });
    document.addEventListener('keydown', function (e) {
      if (viewer.hidden) return;
      if (e.key === 'Escape') closeViewer();
      else if (e.key === '+' || e.key === '=') center(k * 1.25);
      else if (e.key === '-') center(k / 1.25);
      else if (e.key === '0') fit();
      else if (e.key === '1') center(1);
      else if (e.key === 'ArrowLeft') { tx += 60; apply(); } else if (e.key === 'ArrowRight') { tx -= 60; apply(); }
      else if (e.key === 'ArrowUp') { ty += 60; apply(); } else if (e.key === 'ArrowDown') { ty -= 60; apply(); }
    });
  }

  if ($('#painel')) buildPainel();
  renderAll();
  window.addEventListener('beforeprint', function () { renderAll(); });
})();
