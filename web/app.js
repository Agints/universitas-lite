(() => {
  const state = {
    courses: [],
    activeCourseId: null,
    activeCourse: null,
    activeView: "player",
    activeModuleIndex: 0,
    completedModules: new Set(),
    passedCourses: new Set(),
    quizAnswers: {},
    lastBanner: null,
    qtiXml: "",
    xapiStatements: [],
    ltiConfig: null,
    jwks: null,
  };

  const els = {
    courseNav: document.getElementById("course-nav"),
    courseCode: document.getElementById("course-code"),
    courseTitle: document.getElementById("course-title"),
    progressLabel: document.getElementById("progress-label"),
    progressFill: document.getElementById("progress-fill"),
    focalSheet: document.getElementById("focal-sheet"),
    pathSpine: document.getElementById("path-spine"),
    learnerName: document.getElementById("learner-name"),
    learnerEmail: document.getElementById("learner-email"),
  };

  function learnerPayload() {
    return {
      actor_name: (els.learnerName.value || "Public Sector Learner").trim(),
      actor_email: (els.learnerEmail.value || "learner@example.gov").trim(),
    };
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function api(path, options = {}) {
    const res = await fetch(path, options);
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const err = await res.json();
        if (err.detail) detail = err.detail;
      } catch (_) {}
      throw new Error(detail);
    }
    const contentType = res.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      return res.json();
    }
    return res.text();
  }

  async function loadCatalog() {
    const data = await api("/api/courses");
    state.courses = data.courses || [];
    if (state.courses.length && !state.activeCourseId) {
      await selectCourse(state.courses[0].id);
    }
  }

  async function selectCourse(courseId) {
    state.activeCourseId = courseId;
    state.activeCourse = await api(`/api/courses/${courseId}`);
    state.activeModuleIndex = 0;
    state.quizAnswers = {};
    state.lastBanner = null;
    state.qtiXml = "";
    renderSidebar();
    renderHeader();
    renderPathRail();
    await renderView();
  }

  function renderSidebar() {
    els.courseNav.innerHTML = state.courses
      .map(
        (c) => `
        <button type="button" class="nav-item ${c.id === state.activeCourseId ? "active" : ""}" data-course="${escapeHtml(c.id)}">
          ${escapeHtml(c.code)}
          <span class="nav-sub">${escapeHtml(c.title)}</span>
        </button>`
      )
      .join("");

    els.courseNav.querySelectorAll("[data-course]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeView = "player";
        syncTabButtons();
        selectCourse(btn.dataset.course);
      });
    });
  }

  function renderHeader() {
    if (!state.activeCourse) return;
    els.courseCode.textContent = state.activeCourse.code;
    els.courseTitle.textContent = state.activeCourse.title;

    const totalSteps = state.activeCourse.modules.length + 1;
    let doneSteps = 0;
    state.activeCourse.modules.forEach((m) => {
      if (state.completedModules.has(m.id)) doneSteps += 1;
    });
    if (state.passedCourses.has(state.activeCourse.id)) doneSteps += 1;

    const ratio = totalSteps > 0 ? doneSteps / totalSteps : 0;
    els.progressLabel.textContent = `${doneSteps} of ${totalSteps} steps complete`;
    els.progressFill.style.transform = `scaleX(${ratio.toFixed(3)})`;
    els.progressFill.parentElement.setAttribute("aria-valuenow", String(Math.round(ratio * 100)));
  }

  function renderPathRail() {
    if (!state.activeCourse) return;
    const nodes = state.activeCourse.modules.map((m, idx) => {
      const isDone = state.completedModules.has(m.id);
      const isActive = state.activeView === "player" && state.activeModuleIndex === idx;
      return `
        <li>
          <button type="button" class="path-node ${isDone ? "done" : ""} ${isActive ? "active" : ""}" data-mod-idx="${idx}">
            <span class="spine-dot">${isDone ? "&#10003;" : idx + 1}</span>
            <span class="spine-text">
              <span class="spine-title">${escapeHtml(m.title)}</span>
              <span class="spine-sub">${m.duration_mins} min &middot; ${isDone ? "Logged via xAPI" : "Module"}</span>
            </span>
          </button>
        </li>`;
    });

    const quizPassed = state.passedCourses.has(state.activeCourse.id);
    const quizActive = state.activeView === "quiz";
    nodes.push(`
      <li>
        <button type="button" class="path-node ${quizPassed ? "done" : ""} ${quizActive ? "active" : ""}" data-open-quiz="1">
          <span class="spine-dot">${quizPassed ? "&#10003;" : "Q"}</span>
          <span class="spine-text">
            <span class="spine-title">QTI 3.0 Assessment</span>
            <span class="spine-sub">${state.activeCourse.quiz_items.length} items &middot; ${quizPassed ? "Passed" : "70% pass mark"}</span>
          </span>
        </button>
      </li>`);

    els.pathSpine.innerHTML = nodes.join("");

    els.pathSpine.querySelectorAll("[data-mod-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeModuleIndex = Number(btn.dataset.modIdx);
        state.activeView = "player";
        state.lastBanner = null;
        syncTabButtons();
        renderPathRail();
        renderView();
      });
    });

    const quizBtn = els.pathSpine.querySelector("[data-open-quiz]");
    if (quizBtn) {
      quizBtn.addEventListener("click", () => {
        state.activeView = "quiz";
        state.lastBanner = null;
        syncTabButtons();
        renderPathRail();
        renderView();
      });
    }
  }

  function syncTabButtons() {
    document.querySelectorAll("[data-view]").forEach((el) => {
      const isActive = el.dataset.view === state.activeView;
      el.classList.toggle("active", isActive);
      if (el.getAttribute("role") === "tab") {
        el.setAttribute("aria-selected", String(isActive));
      }
    });
  }

  function renderBannerHtml() {
    if (!state.lastBanner) return "";
    return `<div class="outcome-banner ${state.lastBanner.type}">${escapeHtml(state.lastBanner.text)}</div>`;
  }

  async function renderView() {
    if (!state.activeCourse) return;
    if (state.activeView === "player") {
      renderModulePlayer();
    } else if (state.activeView === "quiz") {
      renderQuizView();
    } else if (state.activeView === "qti-exchange") {
      await renderQtiExchangeView();
    } else if (state.activeView === "xapi-ledger") {
      await renderXapiLedgerView();
    } else if (state.activeView === "lti-discovery") {
      await renderLtiDiscoveryView();
    }
  }

  function renderModulePlayer() {
    const mod = state.activeCourse.modules[state.activeModuleIndex];
    const isDone = state.completedModules.has(mod.id);
    const paragraphs = mod.body_markdown
      .split(/\n\n+/)
      .map((p) => `<p class="sheet-prose">${escapeHtml(p)}</p>`)
      .join("");
    const objectives = (mod.objectives || [])
      .map((o) => `<li>${escapeHtml(o)}</li>`)
      .join("");

    els.focalSheet.innerHTML = `
      <div class="sheet-header">
        <h2 class="sheet-title">${escapeHtml(mod.title)}</h2>
        <span class="sheet-meta">Module ${mod.position} of ${state.activeCourse.modules.length} &middot; ${mod.duration_mins} min</span>
      </div>
      ${paragraphs}
      <div>
        <div class="rail-heading" style="margin-bottom:8px;">Learning Objectives</div>
        <ul class="objectives-list">${objectives}</ul>
      </div>
      ${renderBannerHtml()}
      <div class="action-dock">
        <div class="btn-row">
          <button type="button" id="btn-prev-mod" class="btn btn-secondary" ${state.activeModuleIndex === 0 ? "disabled" : ""}>Previous</button>
          <button type="button" id="btn-next-mod" class="btn btn-secondary">${state.activeModuleIndex < state.activeCourse.modules.length - 1 ? "Next Module" : "Go to QTI Assessment"}</button>
        </div>
        <button type="button" id="btn-complete-mod" class="btn btn-primary">${isDone ? "Log Completion Again (xAPI)" : "Mark Module Complete (xAPI)"}</button>
      </div>
    `;

    document.getElementById("btn-prev-mod").addEventListener("click", () => {
      if (state.activeModuleIndex > 0) {
        state.activeModuleIndex -= 1;
        state.lastBanner = null;
        renderPathRail();
        renderModulePlayer();
      }
    });

    document.getElementById("btn-next-mod").addEventListener("click", () => {
      if (state.activeModuleIndex < state.activeCourse.modules.length - 1) {
        state.activeModuleIndex += 1;
        state.lastBanner = null;
        renderPathRail();
        renderModulePlayer();
      } else {
        state.activeView = "quiz";
        state.lastBanner = null;
        syncTabButtons();
        renderPathRail();
        renderView();
      }
    });

    document.getElementById("btn-complete-mod").addEventListener("click", async () => {
      try {
        const res = await api(`/api/courses/${state.activeCourse.id}/modules/${mod.id}/complete`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(learnerPayload()),
        });
        state.completedModules.add(mod.id);
        state.lastBanner = {
          type: "success",
          text: `Module completed and recorded as xAPI statement ${res.statement.id.slice(0, 8)}.`,
        };
        renderHeader();
        renderPathRail();
        renderModulePlayer();
      } catch (err) {
        state.lastBanner = { type: "warn", text: err.message };
        renderModulePlayer();
      }
    });
  }

  function renderQuizView() {
    const items = state.activeCourse.quiz_items || [];
    const blocks = items
      .map((item, idx) => {
        const chosen = state.quizAnswers[item.qti_identifier] || "";
        const rows = item.choices
          .map(
            (ch) => `
            <label class="choice-row">
              <input type="radio" name="${escapeHtml(item.qti_identifier)}" value="${escapeHtml(ch.id)}" ${chosen === ch.id ? "checked" : ""} />
              <span><strong>${escapeHtml(ch.id)}.</strong> ${escapeHtml(ch.text)}</span>
            </label>`
          )
          .join("");
        return `
          <section class="quiz-block">
            <p class="quiz-prompt">${idx + 1}. ${escapeHtml(item.prompt)}</p>
            <div class="hairline-group">${rows}</div>
          </section>`;
      })
      .join("");

    els.focalSheet.innerHTML = `
      <div class="sheet-header">
        <h2 class="sheet-title">IMS QTI 3.0 Competency Check</h2>
        <span class="sheet-meta">${items.length} items &middot; 70% pass threshold</span>
      </div>
      ${blocks}
      ${renderBannerHtml()}
      <div class="action-dock">
        <button type="button" id="btn-export-qti-inline" class="btn btn-secondary">Inspect QTI 3.0 XML</button>
        <button type="button" id="btn-submit-quiz" class="btn btn-primary">Submit Assessment &amp; Log xAPI</button>
      </div>
    `;

    els.focalSheet.querySelectorAll('input[type="radio"]').forEach((input) => {
      input.addEventListener("change", () => {
        state.quizAnswers[input.name] = input.value;
      });
    });

    document.getElementById("btn-export-qti-inline").addEventListener("click", () => {
      state.activeView = "qti-exchange";
      syncTabButtons();
      renderView();
    });

    document.getElementById("btn-submit-quiz").addEventListener("click", async () => {
      try {
        const res = await api(`/api/courses/${state.activeCourse.id}/quiz/submit`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            ...learnerPayload(),
            answers: state.quizAnswers,
          }),
        });
        if (res.passed) state.passedCourses.add(state.activeCourse.id);
        const pct = Math.round(res.score_scaled * 100);
        state.lastBanner = {
          type: res.passed ? "success" : "warn",
          text: `Score: ${res.earned_score}/${res.max_score} (${pct}%) — ${res.passed ? "Passed" : "Below 70% pass mark"}. Logged xAPI statement ${res.statement.id.slice(0, 8)}.`,
        };
        renderHeader();
        renderPathRail();
        renderQuizView();
      } catch (err) {
        state.lastBanner = { type: "warn", text: err.message };
        renderQuizView();
      }
    });
  }

  async function renderQtiExchangeView() {
    state.qtiXml = await api(`/api/courses/${state.activeCourse.id}/qti/export`);
    const sampleImport = `<?xml version="1.0" encoding="UTF-8"?>
<qti-assessment-item xmlns="http://www.imsglobal.org/xsd/imsqtiasi_v3p0"
  identifier="QTI_CUSTOM_01" title="Incident Log Verification" adaptive="false" time-dependent="false">
  <qti-response-declaration identifier="RESPONSE" cardinality="single" base-type="identifier">
    <qti-correct-response><qti-value>A</qti-value></qti-correct-response>
  </qti-response-declaration>
  <qti-outcome-declaration identifier="MAXSCORE" cardinality="single" base-type="float">
    <qti-default-value><qti-value>1.0</qti-value></qti-default-value>
  </qti-outcome-declaration>
  <qti-item-body>
    <qti-choice-interaction response-identifier="RESPONSE" shuffle="false" max-choices="1">
      <qti-prompt>Which details belong in a complete workplace near-miss entry?</qti-prompt>
      <qti-simple-choice identifier="A">Location, timestamp, hazard description, and immediate mitigation</qti-simple-choice>
      <qti-simple-choice identifier="B">Only the employee department name</qti-simple-choice>
    </qti-choice-interaction>
  </qti-item-body>
</qti-assessment-item>`;

    els.focalSheet.innerHTML = `
      <div class="sheet-header">
        <h2 class="sheet-title">IMS QTI 3.0 XML Export &amp; Import</h2>
        <span class="sheet-meta">Deterministic imsqtiasi_v3p0</span>
      </div>
      <p class="sheet-prose">Export the current course assessment bank as portable IMS QTI 3.0 XML, or paste a valid <code>&lt;qti-assessment-item&gt;</code> document to add an item directly to this course.</p>
      <pre class="code-block">${escapeHtml(state.qtiXml)}</pre>
      <label class="rail-heading" for="qti-import-input">Import QTI 3.0 Assessment Item</label>
      <textarea id="qti-import-input" class="code-textarea">${escapeHtml(sampleImport)}</textarea>
      ${renderBannerHtml()}
      <div class="action-dock">
        <a class="btn btn-secondary" href="/api/courses/${encodeURIComponent(state.activeCourse.id)}/qti/export" download>Download QTI 3.0 XML</a>
        <button type="button" id="btn-import-qti" class="btn btn-primary">Parse &amp; Import QTI Item</button>
      </div>
    `;

    document.getElementById("btn-import-qti").addEventListener("click", async () => {
      const xml = document.getElementById("qti-import-input").value;
      try {
        const res = await api(`/api/courses/${state.activeCourse.id}/qti/import`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ xml }),
        });
        state.activeCourse = await api(`/api/courses/${state.activeCourse.id}`);
        state.lastBanner = {
          type: "success",
          text: `Imported QTI 3.0 item ${res.item.qti_identifier} ("${res.item.title}").`,
        };
        renderPathRail();
        await renderQtiExchangeView();
      } catch (err) {
        state.lastBanner = { type: "warn", text: err.message };
        await renderQtiExchangeView();
      }
    });
  }

  async function renderXapiLedgerView() {
    const data = await api(`/api/xapi/statements?course_id=${encodeURIComponent(state.activeCourse.id)}`);
    state.xapiStatements = data.statements || [];

    const rows = state.xapiStatements.length
      ? state.xapiStatements
          .map((s) => {
            const score = s.result && s.result.score ? `${Math.round(s.result.score.scaled * 100)}%` : "—";
            return `
              <tr>
                <td>${escapeHtml(s.timestamp)}</td>
                <td>${escapeHtml(s.actor.name)}</td>
                <td>${escapeHtml(s.verb.display["en-US"])}</td>
                <td>${escapeHtml(s.object.definition.name["en-US"])}</td>
                <td>${escapeHtml(score)}</td>
              </tr>`;
          })
          .join("")
      : `<tr><td colspan="5">No xAPI statements recorded for this course yet. Complete a module or submit the assessment to generate statements.</td></tr>`;

    els.focalSheet.innerHTML = `
      <div class="sheet-header">
        <h2 class="sheet-title">xAPI 1.0.3 / SCORM Completion Ledger</h2>
        <span class="sheet-meta">${state.xapiStatements.length} recorded statements</span>
      </div>
      <table class="ledger-table">
        <thead>
          <tr>
            <th>Timestamp (UTC)</th>
            <th>Actor</th>
            <th>Verb</th>
            <th>Activity</th>
            <th>Score</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
      <div class="action-dock">
        <button type="button" id="btn-refresh-xapi" class="btn btn-secondary">Refresh Ledger</button>
        <a class="btn btn-primary" href="/api/xapi/statements?course_id=${encodeURIComponent(state.activeCourse.id)}" target="_blank" rel="noopener">Export xAPI JSON</a>
      </div>
    `;

    document.getElementById("btn-refresh-xapi").addEventListener("click", () => renderXapiLedgerView());
  }

  async function renderLtiDiscoveryView() {
    const [config, jwks] = await Promise.all([
      api("/api/lti/config"),
      api("/.well-known/jwks.json"),
    ]);
    state.ltiConfig = config;
    state.jwks = jwks;

    els.focalSheet.innerHTML = `
      <div class="sheet-header">
        <h2 class="sheet-title">LTI 1.3 OIDC Configuration &amp; JWKS Discovery</h2>
        <span class="sheet-meta">RS256 &middot; RFC 7517</span>
      </div>
      <p class="sheet-prose">Register Universitas Lite with an LTI 1.3 platform using the OIDC configuration metadata and public RSA-2048 JSON Web Key Set below.</p>
      <div class="rail-heading">OIDC Tool Configuration (/api/lti/config)</div>
      <pre class="code-block">${escapeHtml(JSON.stringify(config, null, 2))}</pre>
      <div class="rail-heading">Public JWKS (/.well-known/jwks.json)</div>
      <pre class="code-block">${escapeHtml(JSON.stringify(jwks, null, 2))}</pre>
      <div class="action-dock">
        <a class="btn btn-secondary" href="/.well-known/jwks.json" target="_blank" rel="noopener">Open Raw JWKS</a>
        <a class="btn btn-primary" href="/api/lti/config" target="_blank" rel="noopener">Open OIDC JSON</a>
      </div>
    `;
  }

  document.querySelectorAll("[data-view]").forEach((el) => {
    el.addEventListener("click", () => {
      state.activeView = el.dataset.view;
      state.lastBanner = null;
      syncTabButtons();
      renderPathRail();
      renderView();
    });
  });

  loadCatalog().catch((err) => {
    els.focalSheet.innerHTML = `<div class="outcome-banner warn">Failed to initialize Universitas Lite: ${escapeHtml(err.message)}</div>`;
  });
})();
