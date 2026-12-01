(function () {
  "use strict";

  var $ = function (id) { return document.getElementById(id); };
  var sessionId = null;
  var activeController = null;
  var activeAbortReason = null;

  // Estado do modo API / A2A
  var apiKey = "";
  var apiConversationId = null;
  var apiSelectedIds = new Set();

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }

  // ---------- Cliente único de API (ADR-015, RNF-08) ----------
  function newRequestId() {
    if (window.crypto && window.crypto.randomUUID) {
      return "fe_" + window.crypto.randomUUID().replace(/-/g, "").slice(0, 12);
    }
    return "fe_" + Math.random().toString(16).slice(2, 14);
  }

  function ApiError(message, details) {
    var err = new Error(message);
    err.name = "ApiError";
    err.code = (details && details.code) || "HTTP_ERROR";
    err.errorId = (details && details.error_id) || "";
    err.requestId = (details && details.request_id) || "";
    err.status = (details && details.status) || 0;
    err.retryable = !!(details && details.retryable);
    return err;
  }

  function formatError(err) {
    var msg = (err && err.message) || "Não foi possível concluir a solicitação.";
    if (err && err.errorId) {
      return msg + " (código: " + err.errorId + ")";
    }
    return msg;
  }

  async function apiFetch(url, options) {
    var opts = Object.assign({}, options || {});
    var headers = new Headers(opts.headers || {});
    var reqId = headers.get("X-Request-ID") || newRequestId();
    headers.set("X-Request-ID", reqId);
    opts.headers = headers;

    var res;
    try {
      res = await fetch(url, opts);
    } catch (networkErr) {
      if (networkErr && networkErr.name === "AbortError") {
        throw ApiError("Operação interrompida.", { code: "ABORT", request_id: reqId });
      }
      throw ApiError("Falha de conexão com o servidor.", { code: "NETWORK_ERROR", request_id: reqId, retryable: true });
    }

    var responseReqId = res.headers.get("X-Request-ID") || reqId;
    if (!res.ok) {
      var body = null;
      try { body = await res.json(); } catch (e) { /* corpo não-JSON */ }
      throw ApiError((body && body.error) || ("Erro " + res.status), {
        code: (body && body.code) || "HTTP_ERROR",
        error_id: (body && body.error_id) || "",
        request_id: (body && body.request_id) || responseReqId,
        status: res.status,
        retryable: !!(body && body.retryable),
      });
    }
    return res;
  }

  function abortActiveStream(reason) {
    if (activeController) {
      activeAbortReason = reason || "user_abort";
      activeController.abort();
      activeController = null;
    }
  }

  // ---------- Troca de abas (Demo vs API / A2A) ----------
  function switchMode(mode) {
    var isDemo = mode === "demo";
    $("panel-demo").hidden = !isDemo;
    $("panel-api").hidden = isDemo;
    $("tab-demo").classList.toggle("active", isDemo);
    $("tab-api").classList.toggle("active", !isDemo);
    $("tab-demo").setAttribute("aria-selected", String(isDemo));
    $("tab-api").setAttribute("aria-selected", String(!isDemo));
  }

  $("tab-demo").addEventListener("click", function () { switchMode("demo"); });
  $("tab-api").addEventListener("click", function () { switchMode("api"); });

  // ---------- Renderizadores compartilhados (Gráfico + Feedback) ----------
  function renderChart(container, spec) {
    var box = el("div", "chart-box");
    var canvas = el("canvas");
    box.appendChild(canvas);
    container.appendChild(box);
    if (!window.Chart) {
      box.textContent = "Gráfico indisponível (biblioteca não carregou).";
      return;
    }
    var palette = ["#2874a6", "#e67e22", "#27ae60", "#8e44ad", "#c0392b", "#16a085"];
    var type = spec.kind === "scatter" ? "scatter" : spec.kind;
    var datasets = spec.datasets.map(function (d, i) {
      var color = palette[i % palette.length];
      var isPie = spec.kind === "pie";
      return {
        label: d.label,
        data: d.data,
        backgroundColor: isPie ? d.data.map(function (_, j) { return palette[j % palette.length]; }) : color,
        borderColor: isPie ? undefined : color,
      };
    });
    var dark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    window.Chart.defaults.color = dark ? "#e6ebf1" : "#1c2430";
    new window.Chart(canvas, {
      type: type,
      data: { labels: spec.labels, datasets: datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { title: { display: !!spec.title, text: spec.title } },
      },
    });
  }

  function renderFeedback(container, traceId, opts) {
    if (!traceId) return;
    var bar = el("div", "feedback");
    var label = el("span", null, "Esta resposta ajudou?");
    var yesBtn = el("button", null, "👍 Útil");
    var noBtn = el("button", null, "👎 Não ajudou");
    yesBtn.type = "button";
    noBtn.type = "button";
    yesBtn.setAttribute("aria-pressed", "false");
    noBtn.setAttribute("aria-pressed", "false");

    async function sendVote(helpful) {
      yesBtn.disabled = true;
      noBtn.disabled = true;
      try {
        var headers = { "Content-Type": "application/json" };
        var payload = { trace_id: traceId, helpful: helpful };
        if (opts && opts.apiKey) {
          headers["X-API-Key"] = opts.apiKey;
        } else if (opts && opts.sessionId) {
          payload.session_id = opts.sessionId;
        }
        await apiFetch("/api/v1/feedback", {
          method: "POST",
          headers: headers,
          body: JSON.stringify(payload),
        });
        yesBtn.setAttribute("aria-pressed", String(helpful));
        noBtn.setAttribute("aria-pressed", String(!helpful));
        label.textContent = "Obrigado pelo feedback!";
      } catch (err) {
        label.textContent = formatError(err);
      } finally {
        yesBtn.disabled = false;
        noBtn.disabled = false;
      }
    }

    yesBtn.addEventListener("click", function () { sendVote(true); });
    noBtn.addEventListener("click", function () { sendVote(false); });
    bar.appendChild(label);
    bar.appendChild(yesBtn);
    bar.appendChild(noBtn);
    container.appendChild(bar);
  }

  // ---------- MODO DEMO (/api/v1/demo/*) ----------
  function setStatus(text, isError) {
    var s = $("upload-status");
    s.textContent = text;
    s.className = "status" + (isError ? " error" : "");
  }

  async function uploadDemo(file) {
    if (!file) return;
    setStatus("Enviando e carregando no DuckDB…");
    var body = new FormData();
    body.append("file", file);
    try {
      var res = await apiFetch("/api/v1/demo/upload", { method: "POST", body: body });
      var data = await res.json();
      startDemo(data);
    } catch (err) {
      setStatus(formatError(err), true);
    }
  }

  function startDemo(data) {
    sessionId = data.session_id;
    $("upload-box").hidden = true;
    $("workspace").hidden = false;
    $("filename").textContent = data.filename;
    $("report").href = "/api/v1/demo/sessions/" + sessionId + "/report.md";
    renderTables(data.tables);
    renderExamples(data.tables);
    $("log").textContent = "";
    $("question").focus();
  }

  function renderTables(tables) {
    var box = $("tables");
    box.textContent = "";
    tables.forEach(function (t) {
      var d = el("details");
      d.appendChild(el("summary", null, t.name + " · " + t.rows.toLocaleString("pt-BR") + " linhas · " + t.columns.length + " colunas"));
      var ul = el("ul");
      t.columns.forEach(function (c) {
        var li = el("li");
        li.appendChild(document.createTextNode(c.name + " "));
        li.appendChild(el("code", null, c.type));
        ul.appendChild(li);
      });
      d.appendChild(ul);
      box.appendChild(d);
    });
  }

  function renderExamples(tables) {
    var box = $("examples");
    box.textContent = "";
    var first = tables[0] && tables[0].name;
    [
      "Faça um resumo geral desta planilha",
      "Quais colunas têm dados faltando ou inconsistentes?",
      first ? "Mostre um gráfico com os principais números de " + first : "Mostre um gráfico dos principais números",
    ].forEach(function (q) {
      var b = el("button", null, q);
      b.type = "button";
      b.addEventListener("click", function () { $("question").value = q; $("form").requestSubmit(); });
      var li = el("li");
      li.appendChild(b);
      box.appendChild(li);
    });
  }

  async function runSseChat(cfg) {
    abortActiveStream("new_question");
    var log = $(cfg.logId);
    log.appendChild(el("div", "msg user", cfg.question));
    var bot = el("div", "msg bot");
    var steps = el("div", "steps");
    var text = el("span", null, "…");
    bot.appendChild(steps);
    bot.appendChild(text);
    log.appendChild(bot);
    var started = false;
    var traceId = null;
    activeAbortReason = null;
    activeController = new AbortController();
    $(cfg.sendId).disabled = true;
    $(cfg.stopId).hidden = false;

    function scroll() { bot.scrollIntoView({ block: "end" }); }

    try {
      var res = await apiFetch(cfg.url, {
        method: "POST",
        headers: cfg.headers,
        body: JSON.stringify(cfg.body),
        signal: activeController.signal,
      });
      var reader = res.body.getReader();
      var decoder = new TextDecoder();
      var buffer = "";
      for (;;) {
        var r = await reader.read();
        if (r.done) break;
        buffer += decoder.decode(r.value, { stream: true });
        var blocks = buffer.split("\n\n");
        buffer = blocks.pop();
        blocks.forEach(function (block) {
          var m = /^event: (\w+)\ndata: (.*)$/s.exec(block);
          if (!m) return;
          var data = JSON.parse(m[2]);
          if (m[1] === "meta") {
            traceId = data.trace_id || null;
          } else if (m[1] === "datasets" && data.datasets) {
            data.datasets.forEach(function (d) {
              steps.appendChild(el("span", "step", d.urn));
            });
          } else if (m[1] === "delta") {
            if (!started) { text.textContent = ""; started = true; }
            text.textContent += data.text;
          } else if (m[1] === "tool") {
            var label = data.name === "run_sql" ? "SQL" : data.name === "make_chart" ? "gráfico" : "perfil da tabela";
            var chip = el("span", "step", label);
            if (data.name === "run_sql" && data.input && (data.input.sql || data.input.query)) {
              chip.title = data.input.sql || data.input.query;
            }
            steps.appendChild(chip);
          } else if (m[1] === "chart") {
            renderChart(bot, data);
          } else if (m[1] === "warning") {
            bot.appendChild(el("div", "warning", "Atenção: " + data.unverified.join(", ") +
              " não aparece(m) nos resultados das consultas desta resposta. Confira antes de usar."));
          } else if (m[1] === "done") {
            if (data.conversation_id) apiConversationId = data.conversation_id;
            renderFeedback(bot, traceId || data.trace_id, cfg.feedbackOpts);
          } else if (m[1] === "error") {
            bot.className = "msg error";
            if (!started) text.textContent = "";
            text.textContent += (text.textContent ? "\n\n" : "") + (data.error || "Erro na análise.");
            if (data.error_id) {
              bot.appendChild(el("span", "error-ref", "Código de referência: " + data.error_id));
            }
          }
          scroll();
        });
      }
    } catch (err) {
      if (err && (err.code === "ABORT" || err.name === "AbortError")) {
        if (!started) text.textContent = "";
        text.textContent += (text.textContent ? "\n\n" : "") + "[Resposta interrompida pelo usuário.]";
      } else {
        bot.className = "msg error";
        text.textContent = err.message || "Não foi possível falar com o agente.";
        if (err && err.errorId) {
          bot.appendChild(el("span", "error-ref", "Código de referência: " + err.errorId));
        }
      }
    } finally {
      activeController = null;
      $(cfg.sendId).disabled = false;
      $(cfg.stopId).hidden = true;
      $(cfg.inputId).focus();
    }
  }

  // ---------- MODO PLATAFORMA API / A2A ----------
  function setApiStatus(id, text, isError) {
    var s = $(id);
    s.textContent = text;
    s.className = "status small" + (isError ? " error" : "");
  }

  function updateSnippets() {
    var origin = window.location.origin;
    var ids = Array.from(apiSelectedIds);
    var bodyRest = { question: "Qual o total por categoria?", stream: false };
    if (ids.length) bodyRest.dataset_ids = ids;
    var bodyA2A = {
      jsonrpc: "2.0",
      id: "agent-1",
      method: "message/send",
      params: {
        message: { role: "user", parts: [{ kind: "text", text: "Qual o total por categoria?" }] },
        metadata: ids.length ? { dataset_ids: ids } : {},
      },
    };
    $("api-snippets").textContent =
      "# 1. REST (/api/v1/query)\n" +
      "curl -X POST " + origin + "/api/v1/query \\\n" +
      "  -H \"X-API-Key: <SUA_API_KEY>\" -H \"Content-Type: application/json\" \\\n" +
      "  -d '" + JSON.stringify(bodyRest) + "'\n\n" +
      "# 2. Google A2A (POST /a2a · JSON-RPC 2.0)\n" +
      "curl -X POST " + origin + "/a2a \\\n" +
      "  -H \"X-API-Key: <SUA_API_KEY>\" -H \"Content-Type: application/json\" \\\n" +
      "  -d '" + JSON.stringify(bodyA2A) + "'";
  }

  async function refreshApiDatasets(q) {
    if (!apiKey) return;
    var url = "/api/v1/datasets" + (q ? "?q=" + encodeURIComponent(q) : "");
    try {
      var res = await apiFetch(url, { headers: { "X-API-Key": apiKey } });
      var data = await res.json();
      renderApiDatasets(data.items || []);
    } catch (err) {
      setApiStatus("api-upload-status", formatError(err), true);
    }
  }

  function renderApiDatasets(items) {
    var box = $("api-datasets");
    box.textContent = "";
    if (!items.length) {
      box.appendChild(el("p", "muted small", "Nenhum dataset encontrado neste projeto. Suba uma planilha acima."));
      updateSnippets();
      return;
    }
    items.forEach(function (ds) {
      var row = el("div", "dataset-item");
      var lbl = el("label");
      var cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = apiSelectedIds.has(ds.dataset_id);
      cb.addEventListener("change", function () {
        if (cb.checked) {
          if (apiSelectedIds.size >= 5) {
            cb.checked = false;
            setApiStatus("api-upload-status", "Máximo de 5 datasets simultâneos.", true);
            return;
          }
          apiSelectedIds.add(ds.dataset_id);
        } else {
          apiSelectedIds.delete(ds.dataset_id);
        }
        updateSnippets();
      });
      var info = el("div");
      var title = ds.slug + " (v" + ds.version + ")" + (ds.score !== undefined ? " · score " + ds.score.toFixed(2) : "");
      info.appendChild(el("strong", null, title));
      info.appendChild(el("span", "dataset-meta", ds.urn));
      if (ds.description) info.appendChild(el("span", "muted small", ds.description));
      lbl.appendChild(cb);
      lbl.appendChild(info);

      var delBtn = el("button", "btn", "Excluir");
      delBtn.type = "button";
      delBtn.addEventListener("click", async function () {
        try {
          await apiFetch("/api/v1/datasets/" + ds.dataset_id + "?purge=true", {
            method: "DELETE",
            headers: { "X-API-Key": apiKey },
          });
          apiSelectedIds.delete(ds.dataset_id);
          await refreshApiDatasets();
        } catch (err) {
          setApiStatus("api-upload-status", formatError(err), true);
        }
      });

      row.appendChild(lbl);
      row.appendChild(delBtn);
      box.appendChild(row);
    });
    updateSnippets();
  }

  $("api-connect-form").addEventListener("submit", async function (e) {
    e.preventDefault();
    var candidate = $("api-key-input").value.trim();
    if (!candidate) return;
    setApiStatus("api-auth-status", "Validando credencial…");
    try {
      var res = await apiFetch("/api/v1/auth/me", { headers: { "X-API-Key": candidate } });
      var me = await res.json();
      apiKey = candidate;
      apiConversationId = null;
      apiSelectedIds.clear();
      $("api-project-title").textContent = me.tenant_slug + " / " + me.project_slug;
      $("api-project-meta").textContent = " · cota " + me.daily_query_limit + "/dia · escopos: " + me.scopes.join(", ");
      $("api-workspace").hidden = false;
      $("api-disconnect-btn").hidden = false;
      setApiStatus("api-auth-status", "Conectado com sucesso.");
      await refreshApiDatasets();
    } catch (err) {
      setApiStatus("api-auth-status", formatError(err), true);
    }
  });

  $("api-disconnect-btn").addEventListener("click", function () {
    apiKey = "";
    apiConversationId = null;
    apiSelectedIds.clear();
    $("api-key-input").value = "";
    $("api-workspace").hidden = true;
    $("api-disconnect-btn").hidden = true;
    $("api-log").textContent = "";
    setApiStatus("api-auth-status", "Desconectado.");
  });

  $("api-refresh-btn").addEventListener("click", function () { refreshApiDatasets(); });
  $("api-search-btn").addEventListener("click", function () { refreshApiDatasets($("api-search").value.trim()); });
  $("api-clear-search-btn").addEventListener("click", function () { $("api-search").value = ""; refreshApiDatasets(); });

  $("api-upload-form").addEventListener("submit", async function (e) {
    e.preventDefault();
    var file = $("api-file").files[0];
    if (!file || !apiKey) return;
    setApiStatus("api-upload-status", "Ingerindo Parquet (DP-01) e indexando pgvector (DP-02)…");
    var fd = new FormData();
    fd.append("file", file);
    fd.append("slug", $("api-slug").value.trim());
    fd.append("description", $("api-desc").value.trim());
    try {
      var res = await apiFetch("/api/v1/datasets", {
        method: "POST",
        headers: { "X-API-Key": apiKey },
        body: fd,
      });
      var created = await res.json();
      setApiStatus("api-upload-status", "Dataset gravado: " + created.urn + " (v" + created.version + ")");
      $("api-file").value = "";
      await refreshApiDatasets();
    } catch (err) {
      setApiStatus("api-upload-status", formatError(err), true);
    }
  });

  $("api-query-form").addEventListener("submit", function (e) {
    e.preventDefault();
    var q = $("api-question").value.trim();
    if (!q || !apiKey) return;
    $("api-question").value = "";
    var payload = { question: q, stream: true };
    if (apiSelectedIds.size > 0) payload.dataset_ids = Array.from(apiSelectedIds);
    if (apiConversationId) payload.conversation_id = apiConversationId;
    runSseChat({
      url: "/api/v1/query",
      headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
      body: payload,
      question: q,
      logId: "api-log",
      sendId: "api-send",
      stopId: "api-stop",
      inputId: "api-question",
      feedbackOpts: { apiKey: apiKey },
    });
  });

  $("api-stop").addEventListener("click", function () { abortActiveStream("user_abort"); });

  // ---------- Eventos do Modo Demo ----------
  $("file").addEventListener("change", function (e) { uploadDemo(e.target.files[0]); });
  var drop = $("drop");
  ["dragenter", "dragover"].forEach(function (n) {
    drop.addEventListener(n, function (e) { e.preventDefault(); drop.classList.add("over"); });
  });
  ["dragleave", "drop"].forEach(function (n) {
    drop.addEventListener(n, function (e) { e.preventDefault(); drop.classList.remove("over"); });
  });
  drop.addEventListener("drop", function (e) { uploadDemo(e.dataTransfer.files[0]); });

  $("form").addEventListener("submit", function (e) {
    e.preventDefault();
    var q = $("question").value.trim();
    if (!q) return;
    $("question").value = "";
    runSseChat({
      url: "/api/v1/demo/chat",
      headers: { "Content-Type": "application/json" },
      body: { session_id: sessionId, message: q },
      question: q,
      logId: "log",
      sendId: "send",
      stopId: "stop",
      inputId: "question",
      feedbackOpts: { sessionId: sessionId },
    });
  });

  $("stop").addEventListener("click", function () { abortActiveStream("user_abort"); });

  $("reset").addEventListener("click", async function () {
    abortActiveStream("session_reset");
    if (sessionId) {
      try { await apiFetch("/api/v1/demo/sessions/" + sessionId, { method: "DELETE" }); } catch (e) { /* ignora */ }
    }
    sessionId = null;
    $("workspace").hidden = true;
    $("upload-box").hidden = false;
    $("file").value = "";
    setStatus("");
  });
})();
