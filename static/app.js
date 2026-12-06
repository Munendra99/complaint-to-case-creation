(() => {
  const state = {
    intakeMode: "new_complaint",
    samples: [],
    bnsCatalog: [],
    buckets: [],
    outcomes: [],
    proposal: null,
    selectedOutcome: null,
    auditEvents: [],
    reviewStartTime: null,
    timerInterval: null,
    activeSpan: null,
    currentCase: null,
    storedCases: [],
  };

  const $ = (id) => document.getElementById(id);

  function escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function actorInfo() {
    return {
      actor: $("officerNameInput").value.trim() || "Duty Officer",
      role: $("officerRoleSelect").value,
      station: $("stationNameInput").value.trim() || "Andheri West PS",
    };
  }

  function logAudit(action, targetType, targetLabel, reason = "") {
    const { actor, role } = actorInfo();
    state.auditEvents.push({
      timestamp: new Date().toISOString(),
      actor,
      role,
      action,
      target_type: targetType,
      target_label: targetLabel,
      reason,
    });
  }

  function switchView(viewName) {
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    $(`view-${viewName}`).classList.add("active");
    document.querySelectorAll(".step-tab").forEach((t) => {
      t.classList.toggle("active", t.dataset.view === viewName);
    });
    if (viewName !== "summary" && window.location.hash.startsWith("#case=")) {
      history.replaceState(null, "", window.location.pathname + window.location.search);
    }
    if (viewName === "registry") {
      loadRegistry();
    }
  }

  function switchReviewTab(rtab) {
    document.querySelectorAll(".rtab").forEach((t) => t.classList.toggle("active", t.dataset.rtab === rtab));
    document.querySelectorAll(".rtab-panel").forEach((p) => p.classList.toggle("active", p.id === `rtab-${rtab}`));
  }

  function startReviewTimer() {
    if (state.timerInterval) clearInterval(state.timerInterval);
    state.reviewStartTime = Date.now();
    const renderTick = () => {
      const elapsed = Math.floor((Date.now() - state.reviewStartTime) / 1000);
      const mm = String(Math.floor(elapsed / 60)).padStart(2, "0");
      const ss = String(elapsed % 60).padStart(2, "0");
      $("reviewTimerPill").textContent = `Review: ${mm}:${ss}`;
    };
    renderTick();
    state.timerInterval = setInterval(renderTick, 1000);
  }

  function getElapsedSeconds() {
    if (!state.reviewStartTime) return 30;
    return Math.max(1, Math.round((Date.now() - state.reviewStartTime) / 100) / 10);
  }

  // Modal helper
  let modalConfirmHandler = null;
  function openModal(title, bodyHtml, onConfirm) {
    $("modalTitle").textContent = title;
    $("modalBody").innerHTML = bodyHtml;
    modalConfirmHandler = onConfirm;
    $("modalBackdrop").classList.remove("hidden");
  }
  function closeModal() {
    $("modalBackdrop").classList.add("hidden");
    modalConfirmHandler = null;
  }

  $("modalCancelBtn").addEventListener("click", closeModal);
  $("modalConfirmBtn").addEventListener("click", () => {
    if (modalConfirmHandler) modalConfirmHandler();
  });

  // Boot metadata & persisted cases
  async function init() {
    try {
      const [healthRes, samplesRes, casesRes, relRes] = await Promise.all([
        fetch("/health"),
        fetch("/api/samples"),
        fetch("/api/cases"),
        fetch("/api/law-releases"),
      ]);
      const health = await healthRes.json();
      const data = await samplesRes.json();
      const casesData = casesRes.ok ? await casesRes.json() : { cases: [] };
      const relData = relRes.ok ? await relRes.json() : { releases: [] };
      state.samples = data.samples || [];
      state.bnsCatalog = data.bns_catalog || [];
      state.buckets = data.buckets || [];
      state.outcomes = data.outcomes || [];
      state.storedCases = casesData.cases || [];

      const relSel = $("lawReleaseSelect");
      if (relSel && relData.releases?.length) {
        relSel.innerHTML = relData.releases
          .map((r) => `<option value="${escapeHtml(r.id)}">${escapeHtml(r.label)}</option>`)
          .join("");
      }

      $("engineStatusPill").textContent = health.groq_available
        ? "Groq LLM + Grounded BNS Engine"
        : "Grounded BNS Rule Engine (Local)";
      $("engineStatusPill").className = health.groq_available ? "pill pill-success" : "pill pill-accent";

      renderSamples();
      renderCatalogSelect();
      renderRecentCasesSidebar();

      const hashMatch = window.location.hash.match(/^#case=([^&]+)/);
      if (hashMatch) {
        await openStoredCase(decodeURIComponent(hashMatch[1]));
      }
    } catch (err) {
      $("engineStatusPill").textContent = "Server unreachable";
      $("engineStatusPill").className = "pill pill-danger";
    }
  }

  function renderRecentCasesSidebar() {
    const cases = state.storedCases || [];
    const countEl = $("navRegistryCount");
    if (countEl) countEl.textContent = String(cases.length);
    const listEl = $("recentCasesList");
    if (!listEl) return;
    if (!cases.length) {
      listEl.innerHTML = `<div class="muted small">No cases created yet. Approve a complaint to save it here.</div>`;
      return;
    }
    listEl.innerHTML = cases
      .slice(0, 4)
      .map(
        (c) => `
      <button type="button" class="sample-btn" data-sidebar-case="${escapeHtml(c.case_id)}">
        <div class="sample-top">
          <span>${escapeHtml(c.case_id)}</span>
          <span class="pill pill-accent">${escapeHtml(c.final_outcome)}</span>
        </div>
        <div class="sample-sub">${escapeHtml(c.officer_name)} · ${escapeHtml(c.station_name)} · ${escapeHtml(c.created_at.slice(0, 10))}</div>
      </button>`
      )
      .join("");
    listEl.querySelectorAll("[data-sidebar-case]").forEach((btn) => {
      btn.addEventListener("click", () => openStoredCase(btn.dataset.sidebarCase));
    });
  }

  async function openStoredCase(caseId) {
    try {
      const res = await fetch(`/api/cases/${encodeURIComponent(caseId)}`);
      if (!res.ok) throw new Error("Case not found");
      const c = await res.json();
      state.currentCase = c;
      window.location.hash = `case=${encodeURIComponent(c.case_id)}`;
      $("navSummaryBtn").disabled = false;
      renderCaseSummary(c);
      switchView("summary");
    } catch (err) {
      alert(`Could not open case ${caseId}: ${err.message}`);
    }
  }

  async function reopenCaseInWorkbench(c) {
    try {
      const res = await fetch(`/api/proposals/${encodeURIComponent(c.proposal_id)}`);
      if (!res.ok) throw new Error("Linked proposal record not found");
      const proposal = await res.json();
      state.proposal = proposal;
      state.selectedOutcome = c.final_outcome || proposal.outcome.recommended_outcome;
      state.auditEvents = Array.isArray(c.audit_events) ? [...c.audit_events] : [];
      state.activeSpan = null;
      $("navReviewBtn").disabled = false;
      $("humanOversightCheckbox").checked = false;
      $("overrideReasonInput").value = c.outcome_override_reason || "";
      $("officerNotesInput").value = c.officer_notes || "";
      $("approvalErrorText").textContent = "";
      renderWorkbench();
      startReviewTimer();
      switchView("review");
      switchReviewTab("entities");
    } catch (err) {
      alert(`Could not load case into workbench: ${err.message}`);
    }
  }

  function renderSamples() {
    const container = $("samplesList");
    container.innerHTML = state.samples
      .map(
        (s) => `
      <button type="button" class="sample-btn" data-sample-id="${escapeHtml(s.id)}">
        <div class="sample-top">
          <span>${escapeHtml(s.title)}</span>
          <span class="pill pill-neutral">${escapeHtml(s.expected_outcome)}</span>
        </div>
        <div class="sample-sub">Format: ${escapeHtml(s.format)} · ${escapeHtml(s.text.slice(0, 88))}...</div>
      </button>`
      )
      .join("");

    container.querySelectorAll(".sample-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sample = state.samples.find((s) => s.id === btn.dataset.sampleId);
        if (!sample) return;
        $("complaintTextInput").value = sample.text;
        $("sourceFormatSelect").value = sample.format;
        setIntakeMode(sample.intake_mode || "new_complaint");
        $("intakeStatusMsg").textContent = `Loaded sample case brief: ${sample.title}`;
      });
    });
  }

  function renderCatalogSelect() {
    const sel = $("catalogSectionSelect");
    sel.innerHTML = state.bnsCatalog
      .map((s) => `<option value="${escapeHtml(s.section_code)}">${escapeHtml(s.section_code)} — ${escapeHtml(s.title)}</option>`)
      .join("");
  }

  function setIntakeMode(mode) {
    state.intakeMode = mode;
    document.querySelectorAll("#intakeModeToggle .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.mode === mode);
    });
    $("existingFirGroup").classList.toggle("hidden", mode !== "fir_already_registered");
  }

  document.querySelectorAll("#intakeModeToggle .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => setIntakeMode(btn.dataset.mode));
  });

  document.querySelectorAll(".step-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      if (!tab.disabled) switchView(tab.dataset.view);
    });
  });

  document.querySelectorAll(".rtab").forEach((tab) => {
    tab.addEventListener("click", () => switchReviewTab(tab.dataset.rtab));
  });

  document.querySelectorAll("[data-goto-rtab]").forEach((btn) => {
    btn.addEventListener("click", () => switchReviewTab(btn.dataset.gotoRtab));
  });

  $("clearInputBtn").addEventListener("click", () => {
    $("complaintTextInput").value = "";
    $("fileUploadInput").value = "";
    $("intakeStatusMsg").textContent = "";
  });

  $("fileUploadInput").addEventListener("change", () => {
    const file = $("fileUploadInput").files[0];
    if (!file) return;
    const name = file.name.toLowerCase();
    if (name.endsWith(".pdf")) $("sourceFormatSelect").value = "scanned_document";
    else if (name.endsWith(".docx") || name.endsWith(".doc")) $("sourceFormatSelect").value = "word_document";
    else if (/\.(png|jpe?g|webp|bmp|tiff)$/.test(name)) $("sourceFormatSelect").value = "image";
    else if (/\.(wav|mp3|m4a|ogg|webm)$/.test(name)) $("sourceFormatSelect").value = "recording";
    else $("sourceFormatSelect").value = "text";
  });

  // Analyze complaint
  $("analyzeBtn").addEventListener("click", async () => {
    const text = $("complaintTextInput").value.trim();
    const file = $("fileUploadInput").files[0];
    if (!text && !file) {
      $("intakeStatusMsg").textContent = "Please enter complaint text or attach a file.";
      return;
    }

    const btn = $("analyzeBtn");
    btn.disabled = true;
    btn.textContent = "Analyzing complaint...";
    $("intakeStatusMsg").textContent = "";

    try {
      const form = new FormData();
      form.append("raw_text", text);
      form.append("intake_mode", state.intakeMode);
      form.append("source_format", $("sourceFormatSelect").value);
      form.append("existing_fir_number", $("existingFirInput").value.trim());
      if (file) form.append("file", file);

      const res = await fetch("/api/proposals", { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Analysis failed");

      state.proposal = data;
      state.selectedOutcome = data.outcome.recommended_outcome;
      state.auditEvents = [];
      state.activeSpan = null;
      logAudit("AI_PROPOSAL_GENERATED", "Proposal", data.proposal_id, `Mode: ${data.ai_mode}`);

      $("navReviewBtn").disabled = false;
      $("humanOversightCheckbox").checked = false;
      $("overrideReasonInput").value = "";
      $("officerNotesInput").value = "";
      $("approvalErrorText").textContent = "";

      renderWorkbench();
      startReviewTimer();
      switchView("review");
      switchReviewTab("entities");
    } catch (err) {
      $("intakeStatusMsg").textContent = `Error: ${err.message}`;
    } finally {
      btn.disabled = false;
      btn.textContent = "Analyze Complaint & Propose Case Structure";
    }
  });

  function highlightSourceSpan(start, end, quote) {
    const p = state.proposal;
    if (!p) return;
    const text = p.raw_text || "";
    let s = start;
    let e = end;
    if ((s < 0 || e <= s) && quote) {
      const idx = text.toLowerCase().indexOf(quote.toLowerCase());
      if (idx !== -1) {
        s = idx;
        e = idx + quote.length;
      }
    }
    state.activeSpan = s >= 0 && e > s ? { start: s, end: e } : null;
    renderSourceDocument();
    const mark = $("sourceDocumentViewer").querySelector("mark.active-span");
    if (mark) mark.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function renderSourceDocument() {
    const p = state.proposal;
    if (!p) return;
    const text = p.raw_text || "(No readable text extracted from attachment)";
    const span = state.activeSpan;
    if (!span || span.start < 0 || span.end > text.length || span.start >= span.end) {
      $("sourceDocumentViewer").textContent = text;
      return;
    }
    const before = escapeHtml(text.slice(0, span.start));
    const mid = escapeHtml(text.slice(span.start, span.end));
    const after = escapeHtml(text.slice(span.end));
    $("sourceDocumentViewer").innerHTML = `${before}<mark class="active-span">${mid}</mark>${after}`;
  }

  function renderQualityBanner() {
    const p = state.proposal;
    const banner = $("qualityBanner");
    const q = p.quality;
    if (q.readable && (!q.warnings || q.warnings.length === 0)) {
      banner.className = "quality-banner ok";
      banner.innerHTML = `<strong>Document Quality: ${q.completeness_score}%</strong> · Readable &amp; grounded.`;
    } else {
      banner.className = "quality-banner warn";
      banner.innerHTML = `
        <strong>Quality Warning (${q.completeness_score}% completeness · ${q.readable ? "Partial" : "Unreadable"})</strong>
        <ul style="margin:4px 0 0 18px;padding:0;">
          ${(q.warnings || []).map((w) => `<li>${escapeHtml(w)}</li>`).join("")}
        </ul>`;
    }
    banner.classList.remove("hidden");
  }

  function statusBadge(status) {
    if (status === "accepted") return `<span class="pill pill-success">Accepted</span>`;
    if (status === "rejected") return `<span class="pill pill-danger">Rejected</span>`;
    if (status === "edited") return `<span class="pill pill-warn">Edited</span>`;
    return `<span class="pill pill-neutral">Pending Review</span>`;
  }

  function promptRejectReason(label, onReject) {
    openModal(
      `Reject: ${label}`,
      `<p class="muted small">Provide a brief reason so the Case Creation Summary documents why this was excluded.</p>
       <input id="modalReasonInput" class="input" type="text" placeholder="e.g., Duplicate / unverified / not relevant to offence" />`,
      () => {
        const reason = $("modalReasonInput").value.trim() || "Rejected by officer during review";
        onReject(reason);
        closeModal();
      }
    );
  }

  function renderWorkbench() {
    const p = state.proposal;
    if (!p) return;

    $("proposalMetaText").textContent = `${p.proposal_id} · ${p.source_format} · ${p.processing_ms}ms (${p.ai_mode})`;
    renderQualityBanner();
    renderSourceDocument();

    const entityCount = p.people.length + p.identifiers.length + p.offences.length + p.facts.length;
    $("badgeEntities").textContent = String(entityCount);
    $("badgeSections").textContent = String(p.legal_sections.length);
    $("badgeOutcome").textContent = state.selectedOutcome || p.outcome.recommended_outcome;

    renderPeople();
    renderIdentifiers();
    renderOffencesAndFacts();
    renderLegalSections();
    renderOutcomePanel();
  }

  function renderPeople() {
    const list = state.proposal.people;
    $("peopleList").innerHTML = list.length
      ? list
          .map(
            (item, idx) => `
        <div class="item-card status-${escapeHtml(item.status)}">
          <div class="item-top">
            <div>
              <div class="item-title">
                ${escapeHtml(item.name)}
                <span class="pill pill-accent">${escapeHtml(item.role)}</span>
                ${item.is_minor ? `<span class="pill pill-warn">Minor (${item.age_estimate || "<18"})</span>` : ""}
                ${statusBadge(item.status)}
              </div>
              <div class="muted small">${escapeHtml(item.details || "")} ${item.age_estimate ? `· Age: ${item.age_estimate}` : ""}</div>
              ${item.exclusion_reason ? `<div class="error-text">Excluded reason: ${escapeHtml(item.exclusion_reason)}</div>` : ""}
            </div>
            <div class="item-actions">
              <button type="button" class="btn btn-outline btn-xs" data-act="accept-person" data-idx="${idx}">Accept</button>
              <button type="button" class="btn btn-outline btn-xs" data-act="edit-person" data-idx="${idx}">Edit</button>
              <button type="button" class="btn btn-danger-outline btn-xs" data-act="reject-person" data-idx="${idx}">Reject</button>
            </div>
          </div>
          ${
            item.source_quote
              ? `<button type="button" class="quote-btn" data-span-start="${item.start_char}" data-span-end="${item.end_char}" data-quote="${escapeHtml(item.source_quote)}">Source: "${escapeHtml(item.source_quote)}"</button>`
              : ""
          }
        </div>`
          )
          .join("")
      : `<div class="muted small">No people automatically extracted. Use "+ Add Person" if needed.</div>`;

    wireItemEvents($("peopleList"), "person", state.proposal.people);
  }

  function renderIdentifiers() {
    const list = state.proposal.identifiers;
    $("identifiersList").innerHTML = list.length
      ? list
          .map(
            (item, idx) => `
        <div class="item-card status-${escapeHtml(item.status)}">
          <div class="item-top">
            <div>
              <div class="item-title">
                ${escapeHtml(item.value)}
                <span class="pill pill-accent">${escapeHtml(item.kind)}</span>
                ${statusBadge(item.status)}
              </div>
              <div class="muted small">${escapeHtml(item.context || "")}</div>
              ${item.exclusion_reason ? `<div class="error-text">Excluded reason: ${escapeHtml(item.exclusion_reason)}</div>` : ""}
            </div>
            <div class="item-actions">
              <button type="button" class="btn btn-outline btn-xs" data-act="accept-id" data-idx="${idx}">Accept</button>
              <button type="button" class="btn btn-outline btn-xs" data-act="edit-id" data-idx="${idx}">Edit</button>
              <button type="button" class="btn btn-danger-outline btn-xs" data-act="reject-id" data-idx="${idx}">Reject</button>
            </div>
          </div>
          ${
            item.source_quote
              ? `<button type="button" class="quote-btn" data-span-start="${item.start_char}" data-span-end="${item.end_char}" data-quote="${escapeHtml(item.source_quote)}">Source: "${escapeHtml(item.source_quote)}"</button>`
              : ""
          }
        </div>`
          )
          .join("")
      : `<div class="muted small">No phone numbers or digital identifiers extracted.</div>`;

    wireItemEvents($("identifiersList"), "id", state.proposal.identifiers);
  }

  function renderOffencesAndFacts() {
    const offences = state.proposal.offences;
    $("offencesList").innerHTML = offences.length
      ? offences
          .map(
            (item, idx) => `
        <div class="item-card status-${escapeHtml(item.status)}">
          <div class="item-top">
            <div>
              <div class="item-title">${escapeHtml(item.label)} <span class="pill pill-warn">${escapeHtml(item.severity)}</span> ${statusBadge(item.status)}</div>
              <div class="muted small">${escapeHtml(item.summary)}</div>
              ${item.exclusion_reason ? `<div class="error-text">Excluded reason: ${escapeHtml(item.exclusion_reason)}</div>` : ""}
            </div>
            <div class="item-actions">
              <button type="button" class="btn btn-outline btn-xs" data-act="accept-off" data-idx="${idx}">Accept</button>
              <button type="button" class="btn btn-danger-outline btn-xs" data-act="reject-off" data-idx="${idx}">Reject</button>
            </div>
          </div>
          ${
            item.source_quote
              ? `<button type="button" class="quote-btn" data-span-start="${item.start_char}" data-span-end="${item.end_char}" data-quote="${escapeHtml(item.source_quote)}">Source: "${escapeHtml(item.source_quote)}"</button>`
              : ""
          }
        </div>`
          )
          .join("")
      : `<div class="muted small">No preliminary offence signals flagged.</div>`;

    const facts = state.proposal.facts;
    $("factsList").innerHTML = facts
      .map(
        (item, idx) => `
        <div class="item-card status-${escapeHtml(item.status)}">
          <div class="item-top">
            <div>
              <div class="item-title"><span class="pill pill-neutral">${escapeHtml(item.category)}</span> ${statusBadge(item.status)}</div>
              <div class="small" style="margin-top:4px;">${escapeHtml(item.statement)}</div>
              ${item.exclusion_reason ? `<div class="error-text">Excluded reason: ${escapeHtml(item.exclusion_reason)}</div>` : ""}
            </div>
            <div class="item-actions">
              <button type="button" class="btn btn-outline btn-xs" data-act="accept-fact" data-idx="${idx}">Accept</button>
              <button type="button" class="btn btn-danger-outline btn-xs" data-act="reject-fact" data-idx="${idx}">Reject</button>
            </div>
          </div>
        </div>`
      )
      .join("");

    wireItemEvents($("offencesList"), "off", state.proposal.offences);
    wireItemEvents($("factsList"), "fact", state.proposal.facts);
  }

  function wireItemEvents(container, kind, arr) {
    container.querySelectorAll(".quote-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        highlightSourceSpan(Number(btn.dataset.spanStart), Number(btn.dataset.spanEnd), btn.dataset.quote);
      });
    });

    container.querySelectorAll("[data-act]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.dataset.idx);
        const item = arr[idx];
        const act = btn.dataset.act;

        if (act.startsWith("accept-")) {
          item.status = "accepted";
          item.exclusion_reason = "";
          logAudit("ACCEPT_ITEM", kind, item.name || item.value || item.label || item.category);
          renderWorkbench();
        } else if (act.startsWith("reject-")) {
          const label = item.name || item.value || item.label || item.category;
          promptRejectReason(label, (reason) => {
            item.status = "rejected";
            item.exclusion_reason = reason;
            logAudit("REJECT_ITEM", kind, label, reason);
            renderWorkbench();
          });
        } else if (act === "edit-person") {
          openModal(
            "Edit Person Details",
            `<div class="form-group"><label class="label">Name</label><input id="editPName" class="input" value="${escapeHtml(item.name)}" /></div>
             <div class="form-group"><label class="label">Role</label>
               <select id="editPRole" class="input">
                 ${["Complainant", "Victim", "Suspect", "Witness", "Other Involved"]
                   .map((r) => `<option value="${r}" ${r === item.role ? "selected" : ""}>${r}</option>`)
                   .join("")}
               </select>
             </div>
             <label class="checkbox-row"><input type="checkbox" id="editPMinor" ${item.is_minor ? "checked" : ""} /> <span>Minor / Juvenile (under 18)</span></label>`,
            () => {
              item.name = $("editPName").value.trim() || item.name;
              item.role = $("editPRole").value;
              item.is_minor = $("editPMinor").checked;
              item.status = "edited";
              logAudit("EDIT_PERSON", "Person", item.name, `Role: ${item.role}`);
              closeModal();
              renderWorkbench();
            }
          );
        } else if (act === "edit-id") {
          openModal(
            "Edit Identifier",
            `<div class="form-group"><label class="label">Type</label><input id="editIdKind" class="input" value="${escapeHtml(item.kind)}" /></div>
             <div class="form-group"><label class="label">Value</label><input id="editIdVal" class="input" value="${escapeHtml(item.value)}" /></div>`,
            () => {
              item.kind = $("editIdKind").value.trim() || item.kind;
              item.value = $("editIdVal").value.trim() || item.value;
              item.status = "edited";
              logAudit("EDIT_IDENTIFIER", "Identifier", `${item.kind}: ${item.value}`);
              closeModal();
              renderWorkbench();
            }
          );
        }
      });
    });
  }

  // Add Person / Add Identifier
  $("addPersonBtn").addEventListener("click", () => {
    if (!state.proposal) return;
    openModal(
      "Add Person Manually",
      `<div class="form-group"><label class="label">Full Name</label><input id="newPName" class="input" placeholder="e.g., Ramesh Patil" /></div>
       <div class="form-group"><label class="label">Role</label>
         <select id="newPRole" class="input">
           <option value="Complainant">Complainant</option>
           <option value="Suspect">Suspect</option>
           <option value="Witness">Witness</option>
           <option value="Victim">Victim</option>
           <option value="Other Involved">Other Involved</option>
         </select>
       </div>
       <label class="checkbox-row"><input type="checkbox" id="newPMinor" /> <span>Minor / Juvenile (under 18)</span></label>`,
      () => {
        const name = $("newPName").value.trim();
        if (!name) return;
        const role = $("newPRole").value;
        const is_minor = $("newPMinor").checked;
        state.proposal.people.push({
          id: `per_manual_${Date.now()}`,
          name,
          role,
          age_estimate: is_minor ? 16 : null,
          is_minor,
          details: "Added manually by officer",
          source_quote: "",
          start_char: -1,
          end_char: -1,
          confidence: 1.0,
          status: "edited",
          exclusion_reason: "",
        });
        logAudit("ADD_PERSON", "Person", `${name} (${role})`);
        closeModal();
        renderWorkbench();
      }
    );
  });

  $("addIdentifierBtn").addEventListener("click", () => {
    if (!state.proposal) return;
    openModal(
      "Add Digital / Physical Identifier",
      `<div class="form-group"><label class="label">Identifier Type</label>
         <select id="newIdKind" class="input">
           <option value="Phone">Phone</option>
           <option value="UPI ID">UPI ID</option>
           <option value="Bank Account">Bank Account</option>
           <option value="Vehicle Reg">Vehicle Reg</option>
           <option value="IMEI">IMEI</option>
           <option value="Email">Email</option>
         </select>
       </div>
       <div class="form-group"><label class="label">Value</label><input id="newIdVal" class="input" placeholder="e.g., +91 9820000000" /></div>`,
      () => {
        const value = $("newIdVal").value.trim();
        if (!value) return;
        const kind = $("newIdKind").value;
        state.proposal.identifiers.push({
          id: `id_manual_${Date.now()}`,
          kind,
          value,
          context: "Added manually by officer",
          source_quote: "",
          start_char: -1,
          end_char: -1,
          confidence: 1.0,
          status: "edited",
          exclusion_reason: "",
        });
        logAudit("ADD_IDENTIFIER", "Identifier", `${kind}: ${value}`);
        closeModal();
        renderWorkbench();
      }
    );
  });

  // BNS Sections grouped by 4 buckets
  function renderLegalSections() {
    const sections = state.proposal.legal_sections;
    const container = $("legalBucketsContainer");
    const bucketColors = {
      "Going In": "pill-success",
      "May Also Apply": "pill-accent",
      "May Be Added Later": "pill-warn",
      "Considered but Not Applied": "pill-neutral",
    };

    container.innerHTML = state.buckets
      .map((bucketName) => {
        const items = sections
          .map((s, idx) => ({ s, idx }))
          .filter(({ s }) => s.bucket === bucketName);

        return `
        <div class="bucket-group">
          <div class="bucket-header">
            <div>
              <strong>${escapeHtml(bucketName)}</strong>
              <span class="pill ${bucketColors[bucketName] || "pill-neutral"}">${items.length}</span>
            </div>
          </div>
          <div class="item-stack">
            ${
              items.length
                ? items
                    .map(
                      ({ s, idx }) => `
              <div class="item-card status-${escapeHtml(s.status)}">
                <div class="item-top">
                  <div>
                    <div class="item-title">
                      ${escapeHtml(s.section_code)} — ${escapeHtml(s.title)}
                      <span class="pill pill-accent">${escapeHtml(s.probability)}</span>
                      ${statusBadge(s.status)}
                    </div>
                    <div class="small muted" style="margin-top:4px;">
                      <span class="pill pill-neutral">${escapeHtml(s.classification.cognizable)}</span>
                      <span class="pill pill-neutral">${escapeHtml(s.classification.bailable)}</span>
                      <span class="pill pill-neutral">${escapeHtml(s.classification.triable_by)}</span>
                    </div>
                  </div>
                  <div class="item-actions">
                    <select class="input input-sm" data-move-sec="${idx}" title="Move bucket">
                      ${state.buckets
                        .map((b) => `<option value="${escapeHtml(b)}" ${b === s.bucket ? "selected" : ""}>${escapeHtml(b)}</option>`)
                        .join("")}
                    </select>
                    <button type="button" class="btn btn-outline btn-xs" data-sec-accept="${idx}">Accept</button>
                    <button type="button" class="btn btn-danger-outline btn-xs" data-sec-reject="${idx}">Reject</button>
                  </div>
                </div>
                <p class="small" style="margin:8px 0 4px 0;"><strong>Reasoning:</strong> ${escapeHtml(s.reasoning)}</p>
                <p class="small muted" style="margin:0 0 4px 0;"><strong>Punishment:</strong> ${escapeHtml(s.punishment)}</p>
                <ul class="ingredients-list">
                  ${(s.ingredients || [])
                    .map(
                      (ing) => `<li><strong>[${escapeHtml(ing.met)}]</strong> ${escapeHtml(ing.text)}${
                        ing.evidence_quote ? ` — <em>"${escapeHtml(ing.evidence_quote)}"</em>` : ""
                      }</li>`
                    )
                    .join("")}
                </ul>
                ${s.exclusion_reason ? `<div class="error-text">Excluded reason: ${escapeHtml(s.exclusion_reason)}</div>` : ""}
              </div>`
                    )
                    .join("")
                : `<div class="muted small">No sections in "${escapeHtml(bucketName)}".</div>`
            }
          </div>
        </div>`;
      })
      .join("");

    container.querySelectorAll("[data-sec-accept]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const s = sections[Number(btn.dataset.secAccept)];
        s.status = "accepted";
        s.exclusion_reason = "";
        logAudit("ACCEPT_BNS_SECTION", "LegalSection", s.section_code);
        renderWorkbench();
      });
    });

    container.querySelectorAll("[data-sec-reject]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const s = sections[Number(btn.dataset.secReject)];
        promptRejectReason(s.section_code, (reason) => {
          s.status = "rejected";
          s.exclusion_reason = reason;
          logAudit("REJECT_BNS_SECTION", "LegalSection", s.section_code, reason);
          renderWorkbench();
        });
      });
    });

    container.querySelectorAll("[data-move-sec]").forEach((sel) => {
      sel.addEventListener("change", () => {
        const s = sections[Number(sel.dataset.moveSec)];
        const prev = s.bucket;
        s.bucket = sel.value;
        s.status = "edited";
        logAudit("MOVE_BNS_BUCKET", "LegalSection", s.section_code, `${prev} -> ${s.bucket}`);
        renderWorkbench();
      });
    });
  }

  $("addCatalogSectionBtn").addEventListener("click", () => {
    if (!state.proposal) return;
    const code = $("catalogSectionSelect").value;
    const cat = state.bnsCatalog.find((c) => c.section_code === code);
    if (!cat) return;
    if (state.proposal.legal_sections.some((s) => s.section_code === code)) {
      logAudit("SECTION_ALREADY_PRESENT", "LegalSection", code);
      return;
    }
    state.proposal.legal_sections.push({
      id: `sec_manual_${Date.now()}`,
      section_code: cat.section_code,
      act: cat.act,
      title: cat.title,
      bucket: "Going In",
      probability: "High",
      reasoning: "Added manually by officer from BNS 2023 catalog.",
      ingredients: (cat.ingredients || []).map((t) => ({ text: t, met: "needs_verification", evidence_quote: "" })),
      punishment: cat.punishment,
      classification: {
        cognizable: cat.cognizable,
        bailable: cat.bailable,
        triable_by: cat.triable_by,
      },
      status: "edited",
      exclusion_reason: "",
    });
    logAudit("ADD_BNS_SECTION", "LegalSection", code, "Added to Going In");
    renderWorkbench();
  });

  function renderOutcomePanel() {
    const out = state.proposal.outcome;
    $("recommendedOutcomePill").textContent = `AI Recommended: ${out.recommended_outcome} (${out.confidence})`;
    $("outcomeSummaryText").textContent = out.summary_reasoning;

    $("outcomesGrid").innerHTML = (out.alternatives || [])
      .map((alt) => {
        const isAi = alt.outcome === out.recommended_outcome;
        const isSelected = alt.outcome === state.selectedOutcome;
        return `
        <button type="button" class="outcome-card ${isAi ? "ai-picked" : ""} ${isSelected ? "selected" : ""}"
                data-outcome="${escapeHtml(alt.outcome)}">
          <div class="sample-top">
            <span>${escapeHtml(alt.outcome)}</span>
            <span>
              ${isAi ? `<span class="pill pill-accent">AI Pick</span>` : ""}
              ${isSelected ? `<span class="pill pill-success">Selected</span>` : ""}
            </span>
          </div>
          <div class="sample-sub">${escapeHtml(alt.reason)}</div>
        </button>`;
      })
      .join("");

    $("outcomesGrid").querySelectorAll(".outcome-card").forEach((card) => {
      card.addEventListener("click", () => {
        const chosen = card.dataset.outcome;
        if (chosen !== state.selectedOutcome) {
          state.selectedOutcome = chosen;
          logAudit("SELECT_OUTCOME", "Outcome", chosen);
          $("badgeOutcome").textContent = chosen;
          renderOutcomePanel();
        }
      });
    });
  }

  // Approve & Create Case
  $("approveCreateCaseBtn").addEventListener("click", async () => {
    const p = state.proposal;
    if (!p) return;
    const errEl = $("approvalErrorText");
    errEl.textContent = "";

    if (!$("humanOversightCheckbox").checked) {
      errEl.textContent = "Human oversight required: check the verification box before creating the case.";
      return;
    }

    const { actor, role, station } = actorInfo();
    const overrideReason = $("overrideReasonInput").value.trim();
    const isOverride = state.selectedOutcome !== p.outcome.recommended_outcome;
    const sensitiveOutcome = ["Close", "Juvenile Justice Board", "Inquest first", "More facts needed"].includes(
      state.selectedOutcome
    );

    if ((isOverride || (sensitiveOutcome && p.outcome.requires_confirmation_reason)) && !overrideReason) {
      errEl.textContent =
        "Justification required when overriding the AI outcome or finalizing a sensitive disposition (Close / JJB / Inquest / More facts).";
      return;
    }

    const btn = $("approveCreateCaseBtn");
    btn.disabled = true;
    btn.textContent = "Creating Case...";

    try {
      const payload = {
        proposal_id: p.proposal_id,
        officer_name: actor,
        officer_role: role,
        station_name: station,
        review_duration_sec: getElapsedSeconds(),
        people: p.people,
        identifiers: p.identifiers,
        offences: p.offences,
        facts: p.facts,
        legal_sections: p.legal_sections,
        final_outcome: state.selectedOutcome,
        outcome_override_reason: overrideReason,
        officer_notes: $("officerNotesInput").value.trim(),
        audit_events: state.auditEvents,
      };

      const res = await fetch("/api/cases", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(JSON.stringify(data.error || "Failed to create case"));

      if (state.timerInterval) clearInterval(state.timerInterval);
      state.currentCase = data;
      window.location.hash = `case=${encodeURIComponent(data.case_id)}`;
      $("navSummaryBtn").disabled = false;
      // Refresh stored cases list immediately
      const casesRes = await fetch("/api/cases");
      if (casesRes.ok) {
        const casesData = await casesRes.json();
        state.storedCases = casesData.cases || [];
        renderRecentCasesSidebar();
      }
      renderCaseSummary(data);
      switchView("summary");
    } catch (err) {
      errEl.textContent = `Error creating case: ${err.message}`;
    } finally {
      btn.disabled = false;
      btn.textContent = "Approve & Create Case Record";
    }
  });

  function renderCaseSummary(c) {
    const srcText = c.source_document?.raw_text || "";
    $("caseSummaryContent").innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h2>Step 7 · Case Dossier: ${escapeHtml(c.case_id)}</h2>
            <p class="muted small">
              Approved by <strong>${escapeHtml(c.officer_name)}</strong> (${escapeHtml(c.officer_role)}) ·
              ${escapeHtml(c.station_name)} · Created: ${escapeHtml(c.created_at.replace("T", " ").slice(0, 19))} UTC ·
              Review time: <strong>${c.review_duration_sec}s</strong>
            </p>
          </div>
          <div class="action-row">
            <span class="pill pill-success">Outcome: ${escapeHtml(c.final_outcome)}</span>
            ${c.outcome_overridden ? `<span class="pill pill-warn">Overridden from ${escapeHtml(c.ai_recommended_outcome)}</span>` : ""}
            <button type="button" class="btn btn-primary btn-sm" id="backToRegistryBtn">Case Registry (All Cases) &rarr;</button>
            <button type="button" class="btn btn-outline btn-sm" id="reopenWorkbenchBtn">Open in Review Workbench</button>
            <button type="button" class="btn btn-outline btn-sm" id="exportJsonCaseBtn">Export JSON</button>
            <button type="button" class="btn btn-outline btn-sm" id="printCaseBtn">Print Summary</button>
          </div>
        </div>
        ${c.outcome_override_reason ? `<p class="small"><strong>Disposition Justification:</strong> ${escapeHtml(c.outcome_override_reason)}</p>` : ""}
        ${c.officer_notes ? `<p class="small muted"><strong>Officer Remarks:</strong> ${escapeHtml(c.officer_notes)}</p>` : ""}
      </div>

      <div class="summary-grid-2">
        <div class="card">
          <h3>Approved People &amp; Roles (${c.accepted_people.length})</h3>
          ${
            c.accepted_people.length
              ? `<table class="table">
                  <thead><tr><th>Name</th><th>Role</th><th>Details</th></tr></thead>
                  <tbody>
                    ${c.accepted_people
                      .map(
                        (p) => `<tr>
                          <td><strong>${escapeHtml(p.name)}</strong>${p.is_minor ? ` <span class="pill pill-warn">Minor</span>` : ""}</td>
                          <td><span class="pill pill-accent">${escapeHtml(p.role)}</span></td>
                          <td class="small muted">${escapeHtml(p.details || "—")}${p.age_estimate ? ` (Age ${p.age_estimate})` : ""}</td>
                        </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>`
              : `<p class="muted small">No people recorded.</p>`
          }
        </div>

        <div class="card">
          <h3>Phone &amp; Digital Identifiers (${c.accepted_identifiers.length})</h3>
          ${
            c.accepted_identifiers.length
              ? `<table class="table">
                  <thead><tr><th>Type</th><th>Value</th><th>Context</th></tr></thead>
                  <tbody>
                    ${c.accepted_identifiers
                      .map(
                        (i) => `<tr>
                          <td><span class="pill pill-accent">${escapeHtml(i.kind)}</span></td>
                          <td><strong>${escapeHtml(i.value)}</strong></td>
                          <td class="small muted">${escapeHtml(i.context || "—")}</td>
                        </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>`
              : `<p class="muted small">No digital identifiers recorded.</p>`
          }
        </div>
      </div>

      <div class="card">
        <h3>Applicable BNS 2023 &amp; Allied Legal Sections (${c.accepted_legal_sections.length})</h3>
        ${
          c.accepted_legal_sections.length
            ? `<table class="table">
                <thead><tr><th>Section</th><th>Bucket</th><th>Probability</th><th>Classification</th><th>Reasoning</th></tr></thead>
                <tbody>
                  ${c.accepted_legal_sections
                    .map(
                      (s) => `<tr>
                        <td><strong>${escapeHtml(s.section_code)}</strong><div class="small muted">${escapeHtml(s.title)}</div></td>
                        <td><span class="pill pill-success">${escapeHtml(s.bucket)}</span></td>
                        <td><span class="pill pill-accent">${escapeHtml(s.probability)}</span></td>
                        <td class="small muted">${escapeHtml(s.classification.cognizable)} · ${escapeHtml(s.classification.bailable)}</td>
                        <td class="small">${escapeHtml(s.reasoning)}</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>`
            : `<p class="muted small">No legal sections applied.</p>`
        }
      </div>

      <div class="summary-grid-2">
        <div class="card">
          <h3>Verified Case Facts &amp; Offences (${c.accepted_facts.length + c.accepted_offences.length})</h3>
          <ul class="ingredients-list" style="color:var(--text);">
            ${c.accepted_offences.map((o) => `<li><strong>[Offence · ${escapeHtml(o.severity)}]</strong> ${escapeHtml(o.label)} — ${escapeHtml(o.summary)}</li>`).join("")}
            ${c.accepted_facts.map((f) => `<li><strong>[${escapeHtml(f.category)}]</strong> ${escapeHtml(f.statement)}</li>`).join("")}
          </ul>
        </div>

        <div class="card">
          <h3>Excluded / Not Applied (${c.excluded_items.length})</h3>
          <p class="muted small">Rejected extractions and non-applied legal sections preserved for auditability.</p>
          ${
            c.excluded_items.length
              ? `<table class="table">
                  <thead><tr><th>Category</th><th>Item</th><th>Reason</th></tr></thead>
                  <tbody>
                    ${c.excluded_items
                      .map(
                        (ex) => `<tr><td>${escapeHtml(ex.category)}</td><td>${escapeHtml(ex.label)}</td><td>${escapeHtml(ex.reason)}</td></tr>`
                      )
                      .join("")}
                  </tbody>
                </table>`
              : `<p class="muted small">No items were excluded.</p>`
          }
        </div>
      </div>

      ${
        srcText
          ? `<div class="card">
              <div class="card-header">
                <div>
                  <h3>Original Complaint Source</h3>
                  <p class="muted small">${escapeHtml(c.source_document?.original_filename || "Submitted text")} (${escapeHtml(c.source_document?.source_format || "text")})</p>
                </div>
              </div>
              <div class="source-preview-box">${escapeHtml(srcText)}</div>
            </div>`
          : ""
      }

      <div class="card">
        <div class="card-header">
          <div>
            <h3>Processed Analyses &amp; Case-Folder Artifacts (${(c.artifacts || []).length})</h3>
            <p class="muted small">Attach CDR leads, bank statements, witness notes, or IP/OSINT logs for Whole-Case Copilot reasoning.</p>
          </div>
          <div class="inline-picker">
            <button type="button" class="btn btn-outline btn-xs" id="attachSampleLeadBtn">+ Attach Sample CDR / Bank Lead</button>
            <button type="button" class="btn btn-primary btn-xs" id="addArtifactModalBtn">+ Add Analysis / Note</button>
          </div>
        </div>
        ${
          (c.artifacts || []).length
            ? `<div class="item-stack">
                ${(c.artifacts || [])
                  .map(
                    (art) => `<div class="item-card">
                      <div class="item-top">
                        <div class="item-title"><span class="pill pill-accent">${escapeHtml(art.artifact_type)}</span> ${escapeHtml(art.title)}</div>
                        <span class="muted small">${escapeHtml(art.added_by)} · ${escapeHtml(art.created_at.slice(0, 16).replace("T", " "))}</span>
                      </div>
                      <div class="small" style="margin-top:6px;white-space:pre-wrap;">${escapeHtml(art.content)}</div>
                    </div>`
                  )
                  .join("")}
              </div>`
            : `<p class="muted small">No supplemental analyses attached yet. Attach a CDR or Bank Statement to cross-check shared contacts in the Copilot.</p>`
        }
      </div>

      <div class="card">
        <h3>Audit Trail</h3>
        <table class="table">
          <thead><tr><th>Timestamp</th><th>Actor</th><th>Action</th><th>Target</th><th>Details</th></tr></thead>
          <tbody>
            ${c.audit_events
              .map(
                (ev) => `<tr>
                  <td class="small muted">${escapeHtml(ev.timestamp.replace("T", " ").slice(0, 19))}</td>
                  <td>${escapeHtml(ev.actor)} <span class="muted small">(${escapeHtml(ev.role)})</span></td>
                  <td><span class="pill pill-neutral">${escapeHtml(ev.action)}</span></td>
                  <td>${escapeHtml(ev.target_label)}</td>
                  <td class="small muted">${escapeHtml(ev.reason)}</td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>

      <div class="tab-footer">
        <span class="muted small">Case record saved in Case Registry.</span>
        <button type="button" class="btn btn-primary" id="bottomToRegistryBtn">
          Go to Case Registry (List of Cases) &rarr;
        </button>
      </div>
    `;

    $("backToRegistryBtn").addEventListener("click", () => switchView("registry"));
    $("bottomToRegistryBtn").addEventListener("click", () => switchView("registry"));
    $("reopenWorkbenchBtn").addEventListener("click", () => reopenCaseInWorkbench(c));
    $("exportJsonCaseBtn").addEventListener("click", () => {
      const blob = new Blob([JSON.stringify(c, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${c.case_id}.json`;
      a.click();
      URL.revokeObjectURL(url);
    });
    $("printCaseBtn").addEventListener("click", () => window.print());

    $("addArtifactModalBtn").addEventListener("click", () => {
      openModal(
        "Attach Case Analysis / Folder Note",
        `<div class="form-group"><label class="label">Analysis Type</label>
           <select id="artTypeInput" class="input">
             <option value="CDR Analysis">CDR Analysis (Call Records)</option>
             <option value="Bank Statement">Bank Statement</option>
             <option value="Witness Statement">Witness Statement</option>
             <option value="IP / OSINT Log">IP / OSINT Log</option>
             <option value="Investigation Plan">Investigation Plan</option>
             <option value="Evidence Note">Evidence Note</option>
           </select>
         </div>
         <div class="form-group"><label class="label">Title</label>
           <input id="artTitleInput" class="input" placeholder="e.g., Suspect CDR Tower & Contact Dump" />
         </div>
         <div class="form-group"><label class="label">Findings / Content</label>
           <textarea id="artContentInput" class="textarea" rows="4" placeholder="Paste CDR summary, phone numbers, UTRs, or witness statement..."></textarea>
         </div>`,
        async () => {
          const title = $("artTitleInput").value.trim();
          const content = $("artContentInput").value.trim();
          if (!title || !content) return;
          const res = await fetch(`/api/cases/${encodeURIComponent(c.case_id)}/artifacts`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              artifact_type: $("artTypeInput").value,
              title,
              content,
              added_by: actorInfo().actor,
            }),
          });
          if (res.ok) {
            closeModal();
            await openStoredCase(c.case_id);
          }
        }
      );
    });

    $("attachSampleLeadBtn").addEventListener("click", async () => {
      const firstPhone = (c.accepted_identifiers || []).find((i) => i.kind === "Phone")?.value || "+91 9820411223";
      const firstAcct = (c.accepted_identifiers || []).find((i) => i.kind === "Bank Account" || i.kind === "UPI ID")?.value || "50100488291044";
      await fetch(`/api/cases/${encodeURIComponent(c.case_id)}/artifacts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          artifact_type: "CDR Analysis",
          title: "CDR & Bank Trail Cross-Check (Lead)",
          content: `CDR dump shows repeated evening calls from ${firstPhone} co-located at Andheri West tower, plus outbound settlement link to ${firstAcct}. Treat as investigative lead pending nodal carrier certification.`,
          added_by: actorInfo().actor,
        }),
      });
      await openStoredCase(c.case_id);
    });

    updateBundleFreshnessUI(Boolean(c.bundle?.stale), c.bundle?.updated_at);
    resetCopilotThread(c);
  }

  function updateBundleFreshnessUI(stale, updatedAt) {
    const pill = $("bundleStatusPill");
    if (!pill) return;
    if (stale) {
      pill.className = "pill pill-warn";
      pill.innerHTML = `<span class="stale-dot"></span>Case data has changed`;
    } else {
      pill.className = "pill pill-success";
      pill.textContent = updatedAt ? `Bundle Fresh (${updatedAt.slice(11, 16)} UTC)` : "Bundle Fresh";
    }
  }

  function resetCopilotThread(c) {
    const box = $("copilotMessages");
    if (!box) return;
    box.innerHTML = `<div class="copilot-empty muted small">
      Whole-Case Copilot ready for <strong>${escapeHtml(c.case_id)}</strong>
      (${c.accepted_people.length} people, ${c.accepted_identifiers.length} IDs, ${(c.artifacts || []).length} analyses).
      Unsourced legal claims are automatically withheld.
    </div>`;
  }

  function formatCopilotText(text) {
    return escapeHtml(text)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\n/g, "<br/>");
  }

  async function sendCopilotQuery(questionText, webAction = "none", approvedWebQuery = "") {
    const c = state.currentCase;
    const q = (questionText || "").trim();
    if (!c || !q) return;

    const box = $("copilotMessages");
    const empty = box.querySelector(".copilot-empty");
    if (empty) empty.remove();

    if (webAction === "none") {
      const userDiv = document.createElement("div");
      userDiv.className = "copilot-msg-user";
      userDiv.textContent = q;
      box.appendChild(userDiv);
    }

    const loadingDiv = document.createElement("div");
    loadingDiv.className = "copilot-msg-bot muted small";
    loadingDiv.textContent = "Checking Whole-Case Bundle & active Law Release...";
    box.appendChild(loadingDiv);
    box.scrollTop = box.scrollHeight;

    try {
      const res = await fetch(`/api/cases/${encodeURIComponent(c.case_id)}/copilot`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: q,
          law_release: $("lawReleaseSelect")?.value || "national_2026_11",
          web_approval_action: webAction,
          approved_web_query: approvedWebQuery,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(JSON.stringify(data.error || "Copilot request failed"));
      updateBundleFreshnessUI(Boolean(data.bundle_stale), data.bundle_updated_at);

      loadingDiv.className = "copilot-msg-bot";
      loadingDiv.innerHTML = renderCopilotBotHtml(data);
      wireCopilotCardEvents(loadingDiv, data);
      box.scrollTop = box.scrollHeight;
    } catch (err) {
      loadingDiv.className = "copilot-msg-bot error-text";
      loadingDiv.textContent = `Copilot error: ${err.message}`;
    }
  }

  function renderCopilotBotHtml(d) {
    const verdictsHtml = (d.verdict_cards || [])
      .map((vc) => {
        const vClass = vc.verdict === "Does not apply" ? "pill-danger" : "pill-success";
        return `<div class="verdict-card">
          <div class="item-top">
            <strong>${escapeHtml(vc.section_code)} — ${escapeHtml(vc.title)}</strong>
            <span class="pill ${vClass}">${escapeHtml(vc.verdict)}</span>
          </div>
          <div class="muted small" style="margin-top:2px;">${escapeHtml(vc.advisory_label)} · ${escapeHtml(vc.punishment)}</div>
          ${vc.comparison_note ? `<p class="small" style="margin:6px 0 4px 0;">${escapeHtml(vc.comparison_note)}</p>` : ""}
          <ul class="ingredients-list">
            ${(vc.ingredients || [])
              .map((ing) => {
                const badge = ing.status === "Satisfied" ? "pill-success" : ing.status === "Not satisfied" ? "pill-danger" : "pill-warn";
                return `<li><span class="pill ${badge}">${escapeHtml(ing.status)}</span> ${escapeHtml(ing.ingredient)}${
                  ing.evidence_quote ? ` — <em>"${escapeHtml(ing.evidence_quote)}"</em>` : ""
                }</li>`;
              })
              .join("")}
          </ul>
        </div>`;
      })
      .join("");

    const sourcesHtml = (d.sources || []).length
      ? `<div style="margin-top:8px;">
          <strong class="small">Verified Sources (${d.sources.length}):</strong>
          <ul class="ingredients-list">
            ${d.sources
              .map(
                (s) => `<li><strong>[${escapeHtml(s.source_type)}]</strong> ${escapeHtml(s.citation)}${
                  s.page_ref ? ` · <em>${escapeHtml(s.page_ref)}</em>` : ""
                }</li>`
              )
              .join("")}
          </ul>
        </div>`
      : "";

    const withheldHtml = (d.withheld_claims || []).length
      ? `<div class="withheld-box">
          <strong>Not shown (${d.withheld_claims.length} unsourced / invalid claim(s) withheld):</strong>
          <ul class="ingredients-list" style="color:#fde68a;">
            ${d.withheld_claims
              .map(
                (w) => `<li><strong>[${escapeHtml(w.reason_code)}]</strong> ${escapeHtml(w.claim_text)} — ${escapeHtml(w.reason_detail)}</li>`
              )
              .join("")}
          </ul>
        </div>`
      : "";

    let webHtml = "";
    if (d.web_approval && d.web_approval.status === "pending_approval") {
      const wa = d.web_approval;
      webHtml = `<div class="web-approval-card">
        <strong>Web Search Approval Required (COP-14)</strong>
        ${
          wa.contains_pii
            ? `<div class="error-text" style="margin:4px 0;">PII Warning: ${escapeHtml(wa.pii_warnings.join("; "))} — edit out sensitive identifiers before approving.</div>`
            : ""
        }
        <input type="text" class="input input-sm web-query-edit" style="width:100%;margin:6px 0;" value="${escapeHtml(wa.proposed_query)}" />
        <div class="action-row">
          <button type="button" class="btn btn-primary btn-xs" data-web-act="approve">Approve &amp; Run Search</button>
          <button type="button" class="btn btn-danger-outline btn-xs" data-web-act="refuse">Refuse</button>
        </div>
      </div>`;
    }

    return `
      <div>${formatCopilotText(d.answer)}</div>
      ${d.leads_notice ? `<div class="muted small" style="margin-top:6px;"><em>${escapeHtml(d.leads_notice)}</em></div>` : ""}
      ${d.review_card_notice ? `<div class="muted small" style="margin-top:4px;"><em>${escapeHtml(d.review_card_notice)}</em></div>` : ""}
      ${verdictHtml}
      ${sourcesHtml}
      ${withheldHtml}
      ${webHtml}
      <div class="feedback-row">
        <span>Query FP: <code>${escapeHtml(d.query_fingerprint)}</code></span>
        <span class="inline-picker">
          <button type="button" class="btn btn-ghost btn-xs" data-fb="up" title="Helpful">&#128077;</button>
          <button type="button" class="btn btn-ghost btn-xs" data-fb="down" title="Needs improvement">&#128078;</button>
        </span>
      </div>
    `;
  }

  function wireCopilotCardEvents(container, data) {
    container.querySelectorAll("[data-web-act]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const edited = container.querySelector(".web-query-edit")?.value || data.web_approval?.proposed_query || "";
        sendCopilotQuery(edited, btn.dataset.webAct, edited);
      });
    });
    container.querySelectorAll("[data-fb]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const c = state.currentCase;
        if (!c) return;
        await fetch(`/api/cases/${encodeURIComponent(c.case_id)}/copilot/feedback`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query_id: data.query_id, rating: btn.dataset.fb, comment: "" }),
        });
        btn.parentElement.innerHTML = `<span class="pill pill-success">Feedback saved</span>`;
      });
    });
  }

  $("refreshBundleBtn")?.addEventListener("click", async () => {
    const c = state.currentCase;
    if (!c) return;
    const res = await fetch(`/api/cases/${encodeURIComponent(c.case_id)}/refresh-bundle`, { method: "POST" });
    if (res.ok) {
      const b = await res.json();
      c.bundle = b;
      updateBundleFreshnessUI(false, b.updated_at);
    }
  });

  $("copilotChips")?.querySelectorAll("[data-q]").forEach((btn) => {
    btn.addEventListener("click", () => {
      $("copilotQuestionInput").value = btn.dataset.q;
      sendCopilotQuery(btn.dataset.q);
    });
  });

  $("copilotSendBtn")?.addEventListener("click", () => {
    const q = $("copilotQuestionInput").value.trim();
    if (!q) return;
    $("copilotQuestionInput").value = "";
    sendCopilotQuery(q);
  });

  $("copilotQuestionInput")?.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && !ev.shiftKey) {
      ev.preventDefault();
      $("copilotSendBtn").click();
    }
  });

  function renderCasesTable(cases) {
    const query = ($("registrySearchInput")?.value || "").trim().toLowerCase();
    const filtered = query
      ? cases.filter((c) => {
          const blob = [
            c.case_id,
            c.final_outcome,
            c.officer_name,
            c.station_name,
            ...c.accepted_legal_sections.map((s) => s.section_code),
            ...c.accepted_people.map((p) => p.name),
          ]
            .join(" ")
            .toLowerCase();
          return blob.includes(query);
        })
      : cases;

    $("casesTableContainer").innerHTML = filtered.length
      ? `<table class="table">
          <thead><tr><th>Case ID</th><th>Outcome</th><th>Officer</th><th>BNS Sections</th><th>Created</th><th>Review Time</th><th></th></tr></thead>
          <tbody>
            ${filtered
              .map(
                (c) => `<tr class="case-row-clickable" data-open-case="${escapeHtml(c.case_id)}">
                  <td><strong class="case-id-link">${escapeHtml(c.case_id)}</strong></td>
                  <td><span class="pill pill-accent">${escapeHtml(c.final_outcome)}</span></td>
                  <td>${escapeHtml(c.officer_name)} <span class="muted small">(${escapeHtml(c.officer_role)})</span></td>
                  <td>${c.accepted_legal_sections.map((s) => escapeHtml(s.section_code)).join(", ") || "—"}</td>
                  <td class="small muted">${escapeHtml(c.created_at.replace("T", " ").slice(0, 16))}</td>
                  <td>${c.review_duration_sec}s</td>
                  <td><button type="button" class="btn btn-primary btn-xs" data-open-case="${escapeHtml(c.case_id)}">Open Case</button></td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>`
      : `<p class="muted small">${cases.length ? "No stored cases match your search." : "No cases created yet. Submit and approve a complaint in Step 1 &rarr; Step 2 to populate the registry."}</p>`;
  }

  $("casesTableContainer").addEventListener("click", (ev) => {
    const target = ev.target.closest("[data-open-case]");
    if (target) {
      openStoredCase(target.dataset.openCase);
    }
  });

  async function loadRegistry() {
    const casesRes = await fetch("/api/cases");
    const { cases } = await casesRes.json();
    state.storedCases = cases || [];
    renderRecentCasesSidebar();
    renderCasesTable(state.storedCases);
  }

  $("openRegistryQuickBtn")?.addEventListener("click", () => switchView("registry"));
  $("registrySearchInput")?.addEventListener("input", () => renderCasesTable(state.storedCases));
  $("refreshRegistryBtn").addEventListener("click", loadRegistry);
  init();
})();
