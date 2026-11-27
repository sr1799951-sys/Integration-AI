(() => {
  "use strict";

  const DEFAULT_API_BASE =
    window.location.protocol.startsWith("http") && window.location.port === "5000"
      ? window.location.origin
      : "http://127.0.0.1:5000";

  const STORAGE_KEY_API = "kavach_api_base";

  const VIEW_META = {
    dashboard: {
      title: "Dashboard Overview",
      subtitle: "Real-time cybercrime case telemetry & masked identifier analytics",
    },
    complaints: {
      title: "Complaints Registry",
      subtitle: "Search, filter, inspect, and manage logged cybercrime records",
    },
    create: {
      title: "File New Complaint",
      subtitle: "Log a complaint and extract masked Phone, UPI, and Bank identifiers",
    },
    intelligence: {
      title: "Identifier Intelligence",
      subtitle: "Cross-complaint identifier frequency & shared fraud-link detection",
    },
  };

  const SAMPLE_COMPLAINTS = [
    {
      complaint_ref: "KAV001",
      incident_date: "2026-11-01",
      description:
        "Received a fraud call from 9876543210. Money transferred to frauduser@upi.",
      amount_lost: 5000,
      status: "Pending",
    },
    {
      complaint_ref: "KAV002",
      incident_date: "2026-11-02",
      description:
        "Fraudster contacted me through 9123456780 and requested payment to scammer@upi.",
      amount_lost: 2500,
      status: "Under Review",
    },
    {
      complaint_ref: "KAV003",
      incident_date: "2026-11-03",
      description:
        "Fake bank representative called from 9988776655 and asked me to transfer to account 123456789012. I lost 10000 rupees.",
      amount_lost: 10000,
      status: "Pending",
    },
    {
      complaint_ref: "KAV004",
      incident_date: "2026-11-04",
      description:
        "Transferred money to unknownperson@upi after a fake investment offer. Follow-up call came from 9876543210.",
      amount_lost: 7500,
      status: "Resolved",
    },
    {
      complaint_ref: "KAV005",
      incident_date: "2026-11-05",
      description:
        "Received a suspicious call from 9876501234 regarding my bank account and paid via frauduser@upi.",
      amount_lost: 3000,
      status: "Pending",
    },
  ];

  const state = {
    apiBase: (localStorage.getItem(STORAGE_KEY_API) || DEFAULT_API_BASE).replace(/\/+$/, ""),
    activeView: "dashboard",
    page: 1,
    perPage: 10,
    totalPages: 1,
    totalComplaints: 0,
    filters: {
      search: "",
      status: "",
      sort: "newest",
      startDate: "",
      endDate: "",
      minAmount: "",
      maxAmount: "",
    },
    intelFilter: "ALL",
    stats: null,
    complaintsCache: new Map(),
    selectedComplaint: null,
    deleteTarget: null,
    previewTimer: null,
  };

  // DOM helpers
  const $ = (id) => document.getElementById(id);

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatCurrency(amount) {
    const num = Number(amount || 0);
    if (!Number.isFinite(num)) return "₹0.00";
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(num);
  }

  function formatDateTime(isoString) {
    if (!isoString) return "—";
    const parsed = new Date(isoString);
    if (Number.isNaN(parsed.getTime())) return isoString;
    return parsed.toLocaleString("en-IN", {
      year: "numeric",
      month: "short",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function statusClassName(status) {
    if (status === "Resolved") return "status-resolved";
    if (status === "Under Review") return "status-under-review";
    return "status-pending";
  }

  function identClassName(type) {
    if (type === "PHONE") return "ident-phone";
    if (type === "UPI") return "ident-upi";
    return "ident-bank";
  }

  function showToast(message, type = "info") {
    const container = $("toastContainer");
    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 3600);
  }

  async function apiRequest(path, options = {}) {
    const url = `${state.apiBase}${path}`;
    const config = {
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
      ...options,
    };

    const response = await fetch(url, config);
    const payload = await response.json().catch(() => ({}));

    if (!response.ok) {
      throw new Error(payload.error || `Request failed with HTTP ${response.status}`);
    }
    return payload;
  }

  function setConnectionStatus(online, detail = "") {
    const dot = $("backendStatusDot");
    const text = $("backendStatusText");
    const banner = $("offlineBanner");
    $("apiBaseDisplay").textContent = state.apiBase;

    dot.classList.remove("online", "offline", "checking");
    if (online === true) {
      dot.classList.add("online");
      text.textContent = "Backend Connected";
      banner.classList.add("hidden");
    } else if (online === false) {
      dot.classList.add("offline");
      text.textContent = "Backend Offline";
      if (detail) {
        $("offlineMessage").textContent = detail;
      }
      banner.classList.remove("hidden");
    } else {
      dot.classList.add("checking");
      text.textContent = "Checking API...";
    }
  }

  async function checkBackendHealth() {
    setConnectionStatus(null);
    try {
      const data = await apiRequest("/api/health");
      if (data && data.status) {
        setConnectionStatus(true);
        return true;
      }
      setConnectionStatus(false);
      return false;
    } catch (err) {
      setConnectionStatus(
        false,
        `Cannot reach ${state.apiBase}. Start Flask ('python run.py' inside backend/) or verify endpoint.`
      );
      return false;
    }
  }

  // Navigation
  function switchView(viewName) {
    if (!VIEW_META[viewName]) return;
    state.activeView = viewName;

    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === viewName);
    });

    document.querySelectorAll(".view-section").forEach((section) => {
      section.classList.toggle("active", section.id === `view-${viewName}`);
    });

    $("pageTitle").textContent = VIEW_META[viewName].title;
    $("pageSubtitle").textContent = VIEW_META[viewName].subtitle;

    closeMobileSidebar();

    if (viewName === "complaints") {
      loadPaginatedComplaints();
    } else if (viewName === "dashboard" || viewName === "intelligence") {
      loadStatsAndRecent();
    }
  }

  function openMobileSidebar() {
    $("sidebar").classList.add("open");
    $("sidebarBackdrop").classList.add("open");
  }

  function closeMobileSidebar() {
    $("sidebar").classList.remove("open");
    $("sidebarBackdrop").classList.remove("open");
  }

  // Rendering helpers
  function renderIdentifierChips(identifiers) {
    if (!identifiers || identifiers.length === 0) {
      return `<span class="muted-text" style="font-size:12px;">No identifiers extracted</span>`;
    }
    return `
      <div class="ident-chip-list">
        ${identifiers
          .map(
            (item) => `
            <span class="ident-chip">
              <span class="ident-badge ${identClassName(item.identifier_type)}">
                ${escapeHtml(item.identifier_type)}
              </span>
              <span>${escapeHtml(item.masked_value)}</span>
            </span>
          `
          )
          .join("")}
      </div>
    `;
  }

  function renderComplaintsRows(complaints, includeEditDelete = true) {
    if (!complaints || complaints.length === 0) {
      return `
        <tr>
          <td colspan="6" class="empty-cell">No matching complaints found.</td>
        </tr>
      `;
    }

    return complaints
      .map((c) => {
        state.complaintsCache.set(c.id, c);
        return `
          <tr>
            <td>
              <span class="ref-chip">${escapeHtml(c.complaint_ref)}</span>
            </td>
            <td class="mono" style="white-space:nowrap;">
              ${escapeHtml(c.incident_date || "—")}
            </td>
            <td>
              <div class="desc-snippet" title="${escapeHtml(c.description)}">
                ${escapeHtml(c.description)}
              </div>
              ${renderIdentifierChips(c.extracted_identifiers)}
            </td>
            <td class="mono" style="font-weight:600; white-space:nowrap;">
              ${formatCurrency(c.amount_lost)}
            </td>
            <td>
              <span class="status-badge ${statusClassName(c.status)}">
                ${escapeHtml(c.status)}
              </span>
            </td>
            <td class="text-right">
              <div class="row-actions">
                <button
                  type="button"
                  class="btn btn-secondary btn-sm"
                  data-action="view"
                  data-id="${c.id}"
                >
                  View
                </button>
                ${
                  includeEditDelete
                    ? `
                  <button
                    type="button"
                    class="btn btn-secondary btn-sm"
                    data-action="edit"
                    data-id="${c.id}"
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    class="btn btn-danger-outline btn-sm"
                    data-action="delete"
                    data-id="${c.id}"
                  >
                    Delete
                  </button>
                `
                    : ""
                }
              </div>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function updateDonutChart(total, pending, review, resolved) {
    const radius = 52;
    const circumference = 2 * Math.PI * radius;

    const segments = [
      { el: $("donutPending"), count: pending },
      { el: $("donutReview"), count: review },
      { el: $("donutResolved"), count: resolved },
    ];

    let offset = 0;
    segments.forEach(({ el, count }) => {
      const length = total > 0 ? (count / total) * circumference : 0;
      el.style.strokeDasharray = `${length} ${circumference}`;
      el.style.strokeDashoffset = `${-offset}`;
      offset += length;
    });

    const pct = (count) => (total > 0 ? Math.round((count / total) * 100) : 0);

    $("donutCenterCount").textContent = String(total);
    $("legendPendingVal").textContent = `${pending} (${pct(pending)}%)`;
    $("legendReviewVal").textContent = `${review} (${pct(review)}%)`;
    $("legendResolvedVal").textContent = `${resolved} (${pct(resolved)}%)`;

    $("barPending").style.width = `${pct(pending)}%`;
    $("barReview").style.width = `${pct(review)}%`;
    $("barResolved").style.width = `${pct(resolved)}%`;
  }

  function renderDashboardStats(stats) {
    state.stats = stats;
    const total = stats.total_complaints || 0;
    const pending = stats.status_counts?.Pending || 0;
    const review = stats.status_counts?.["Under Review"] || 0;
    const resolved = stats.status_counts?.Resolved || 0;

    const phoneCount = stats.identifier_counts?.PHONE || 0;
    const upiCount = stats.identifier_counts?.UPI || 0;
    const bankCount = stats.identifier_counts?.BANK || 0;
    const identTotal = stats.identifier_counts?.total || 0;

    $("kpiTotalComplaints").textContent = String(total);
    $("kpiTotalComplaintsSub").textContent = `${resolved} resolved case${resolved === 1 ? "" : "s"}`;
    $("kpiTotalAmount").textContent = formatCurrency(stats.total_amount_lost);
    $("kpiActiveCases").textContent = String(pending + review);
    $("kpiActiveCasesSub").textContent = `${pending} Pending · ${review} Under Review`;
    $("kpiTotalIdentifiers").textContent = String(identTotal);
    $("kpiIdentifiersSub").textContent = `${phoneCount} Phone · ${upiCount} UPI · ${bankCount} Bank`;

    updateDonutChart(total, pending, review, resolved);

    const maxIdent = Math.max(phoneCount, upiCount, bankCount, 1);
    $("barPhone").style.width = `${(phoneCount / maxIdent) * 100}%`;
    $("barUpi").style.width = `${(upiCount / maxIdent) * 100}%`;
    $("barBank").style.width = `${(bankCount / maxIdent) * 100}%`;
    $("countPhone").textContent = String(phoneCount);
    $("countUpi").textContent = String(upiCount);
    $("countBank").textContent = String(bankCount);

    const linked = stats.linked_identifiers || [];
    $("linkedBadgeCount").textContent = `${linked.length} Linked`;

    const linkedContainer = $("dashboardLinkedList");
    if (linked.length === 0) {
      linkedContainer.innerHTML = `<p class="muted-text" style="margin:0;">No repeated identifiers across multiple complaints yet.</p>`;
    } else {
      linkedContainer.innerHTML = linked
        .slice(0, 4)
        .map(
          (item) => `
          <div class="linked-row">
            <div class="linked-row-left">
              <span class="ident-badge ${identClassName(item.identifier_type)}">
                ${escapeHtml(item.identifier_type)}
              </span>
              <span class="mono" style="font-weight:600; font-size:12.5px;">
                ${escapeHtml(item.masked_value)}
              </span>
            </div>
            <div class="linked-row-refs">
              <strong>${item.complaint_count}</strong> cases · ${formatCurrency(item.total_amount_linked)}
            </div>
          </div>
        `
        )
        .join("");
    }

    renderIntelligenceTable();
  }

  function renderIntelligenceTable() {
    const tbody = $("intelligenceTableBody");
    const items = state.stats?.identifier_intelligence || [];

    const filtered = items.filter((item) => {
      if (state.intelFilter === "LINKED") return item.complaint_count >= 2;
      if (state.intelFilter === "PHONE") return item.identifier_type === "PHONE";
      if (state.intelFilter === "UPI") return item.identifier_type === "UPI";
      if (state.intelFilter === "BANK") return item.identifier_type === "BANK";
      return true;
    });

    if (filtered.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="5" class="empty-cell">No masked identifiers match the selected filter.</td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = filtered
      .map(
        (item) => `
        <tr>
          <td>
            <span class="ident-badge ${identClassName(item.identifier_type)}">
              ${escapeHtml(item.identifier_type)}
            </span>
          </td>
          <td class="mono" style="font-weight:600;">${escapeHtml(item.masked_value)}</td>
          <td>
            <span class="pill ${item.complaint_count >= 2 ? "pill-alert" : "pill-neutral"}">
              ${item.complaint_count} case${item.complaint_count === 1 ? "" : "s"}
            </span>
          </td>
          <td>
            <div class="refs-wrap">
              ${item.complaint_refs
                .map(
                  (ref) => `
                  <button
                    type="button"
                    class="ref-link-btn"
                    data-action="open-by-ref"
                    data-ref="${escapeHtml(ref)}"
                  >
                    ${escapeHtml(ref)}
                  </button>
                `
                )
                .join("")}
            </div>
          </td>
          <td class="text-right mono" style="font-weight:600;">
            ${formatCurrency(item.total_amount_linked)}
          </td>
        </tr>
      `
      )
      .join("");
  }

  // Data loading
  async function loadStatsAndRecent() {
    try {
      const [stats, recent] = await Promise.all([
        apiRequest("/api/stats"),
        apiRequest("/api/complaints/paginated?page=1&per_page=5&sort=newest"),
      ]);
      setConnectionStatus(true);
      renderDashboardStats(stats);
      $("recentComplaintsBody").innerHTML = renderComplaintsRows(recent.complaints, false);
    } catch (err) {
      setConnectionStatus(false, err.message);
      $("recentComplaintsBody").innerHTML = `
        <tr>
          <td colspan="6" class="empty-cell">Unable to load complaints from backend.</td>
        </tr>
      `;
    }
  }

  async function loadPaginatedComplaints() {
    const params = new URLSearchParams({
      page: String(state.page),
      per_page: String(state.perPage),
      sort: state.filters.sort,
    });

    if (state.filters.search) params.set("search", state.filters.search);
    if (state.filters.status) params.set("status", state.filters.status);
    if (state.filters.startDate) params.set("start_date", state.filters.startDate);
    if (state.filters.endDate) params.set("end_date", state.filters.endDate);
    if (state.filters.minAmount !== "") params.set("min_amount", state.filters.minAmount);
    if (state.filters.maxAmount !== "") params.set("max_amount", state.filters.maxAmount);

    try {
      const data = await apiRequest(`/api/complaints/paginated?${params.toString()}`);
      setConnectionStatus(true);

      state.totalComplaints = data.total_complaints;
      state.totalPages = Math.max(data.total_pages || 1, 1);
      if (state.page > state.totalPages) {
        state.page = state.totalPages;
      }

      $("registryCountBadge").textContent = `${data.total_complaints} record${
        data.total_complaints === 1 ? "" : "s"
      }`;
      $("complaintsTableBody").innerHTML = renderComplaintsRows(data.complaints, true);

      const hasAnyActiveFilter =
        state.filters.search ||
        state.filters.status ||
        state.filters.startDate ||
        state.filters.endDate ||
        state.filters.minAmount !== "" ||
        state.filters.maxAmount !== "";

      $("emptyDemoBox").classList.toggle(
        "hidden",
        data.total_complaints > 0 || Boolean(hasAnyActiveFilter)
      );

      $("paginationInfo").textContent = `Page ${data.page} of ${state.totalPages} (${data.total_complaints} total)`;
      $("prevPageBtn").disabled = data.page <= 1;
      $("nextPageBtn").disabled = data.page >= state.totalPages;
    } catch (err) {
      setConnectionStatus(false, err.message);
      showToast(err.message, "error");
    }
  }

  async function refreshAllData() {
    await loadStatsAndRecent();
    if (state.activeView === "complaints") {
      await loadPaginatedComplaints();
    }
  }

  // Modals
  function openModal(id) {
    $(id).classList.remove("hidden");
  }

  function closeModal(id) {
    $(id).classList.add("hidden");
  }

  async function openComplaintDetail(complaintId) {
    try {
      const data = await apiRequest(`/api/complaints/${complaintId}`);
      const c = data.complaint;
      state.selectedComplaint = c;
      state.complaintsCache.set(c.id, c);

      $("detailRefBadge").textContent = c.complaint_ref;
      $("detailIncidentDate").textContent = c.incident_date || "Not specified";
      $("detailAmountLost").textContent = formatCurrency(c.amount_lost);
      $("detailCreatedAt").textContent = formatDateTime(c.created_at);
      $("detailQuickStatus").value = c.status;
      $("detailDescription").textContent = c.description;

      const identifiers = c.extracted_identifiers || [];
      $("detailIdentCount").textContent = `${identifiers.length} extracted`;
      $("detailIdentifiersList").innerHTML =
        identifiers.length > 0
          ? identifiers
              .map(
                (ident) => `
              <div class="preview-item">
                <span class="ident-badge ${identClassName(ident.identifier_type)}">
                  ${escapeHtml(ident.identifier_type)}
                </span>
                <span class="mono" style="font-weight:600;">${escapeHtml(ident.masked_value)}</span>
              </div>
            `
              )
              .join("")
          : `<p class="muted-text" style="margin:0;">No identifiers extracted from this complaint.</p>`;

      openModal("detailModal");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function openComplaintByRef(ref) {
    try {
      const data = await apiRequest(
        `/api/complaints/search?complaint_ref=${encodeURIComponent(ref)}`
      );
      const exact = (data.complaints || []).find((c) => c.complaint_ref === ref) || data.complaints?.[0];
      if (!exact) {
        showToast(`Complaint ${ref} not found`, "error");
        return;
      }
      openComplaintDetail(exact.id);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function openEditModal(complaintId) {
    const c = state.complaintsCache.get(complaintId);
    if (!c) return;

    $("editId").value = c.id;
    $("editRef").value = c.complaint_ref;
    $("editDate").value = c.incident_date || "";
    $("editAmount").value = c.amount_lost;
    $("editStatus").value = c.status;
    $("editDescription").value = c.description;
    $("editFormError").classList.add("hidden");

    closeModal("detailModal");
    openModal("editModal");
  }

  function openDeleteModal(complaintId) {
    const c = state.complaintsCache.get(complaintId);
    if (!c) return;
    state.deleteTarget = c;
    $("deleteTargetRef").textContent = c.complaint_ref;
    openModal("deleteModal");
  }

  // Live identifier preview
  async function updateLivePreview(text) {
    const container = $("livePreviewBody");
    const badge = $("previewCountBadge");

    if (!text.trim()) {
      badge.textContent = "0 detected";
      container.innerHTML = `
        <div class="preview-empty">
          Start typing an incident description containing a 10-digit Indian mobile number,
          UPI ID, or 9-18 digit bank account number to preview masked extraction.
        </div>
      `;
      return;
    }

    try {
      const data = await apiRequest("/api/identifiers/preview", {
        method: "POST",
        body: JSON.stringify({ description: text }),
      });

      const items = data.identifiers || [];
      badge.textContent = `${items.length} detected`;

      if (items.length === 0) {
        container.innerHTML = `
          <div class="preview-empty">
            No phone numbers, UPI IDs, or bank account numbers detected in the current text.
          </div>
        `;
        return;
      }

      container.innerHTML = items
        .map(
          (item) => `
          <div class="preview-item">
            <span class="ident-badge ${identClassName(item.identifier_type)}">
              ${escapeHtml(item.identifier_type)}
            </span>
            <span class="mono" style="font-weight:600;">${escapeHtml(item.masked_value)}</span>
          </div>
        `
        )
        .join("");
    } catch {
      badge.textContent = "Preview offline";
    }
  }

  // Event bindings
  function bindEvents() {
    // Sidebar navigation
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });

    $("menuToggleBtn").addEventListener("click", openMobileSidebar);
    $("sidebarBackdrop").addEventListener("click", closeMobileSidebar);

    $("newComplaintTopBtn").addEventListener("click", () => switchView("create"));
    $("emptyCreateBtn").addEventListener("click", () => switchView("create"));
    $("viewAllComplaintsBtn").addEventListener("click", () => switchView("complaints"));
    $("viewAllIntelBtn").addEventListener("click", () => switchView("intelligence"));
    $("refreshBtn").addEventListener("click", refreshAllData);
    $("retryConnectionBtn").addEventListener("click", async () => {
      const ok = await checkBackendHealth();
      if (ok) refreshAllData();
    });

    // Topbar quick search
    $("topbarSearchForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const q = $("topbarSearchInput").value.trim();
      state.filters.search = q;
      $("filterSearch").value = q;
      state.page = 1;
      switchView("complaints");
    });

    // Registry filters & pagination
    $("filterForm").addEventListener("submit", (e) => {
      e.preventDefault();
      state.filters.search = $("filterSearch").value.trim();
      state.filters.status = $("filterStatus").value;
      state.filters.sort = $("filterSort").value;
      state.filters.startDate = $("filterStartDate").value;
      state.filters.endDate = $("filterEndDate").value;
      state.filters.minAmount = $("filterMinAmount").value.trim();
      state.filters.maxAmount = $("filterMaxAmount").value.trim();
      state.page = 1;
      loadPaginatedComplaints();
    });

    $("resetFiltersBtn").addEventListener("click", () => {
      $("filterForm").reset();
      state.filters = {
        search: "",
        status: "",
        sort: "newest",
        startDate: "",
        endDate: "",
        minAmount: "",
        maxAmount: "",
      };
      $("topbarSearchInput").value = "";
      state.page = 1;
      loadPaginatedComplaints();
    });

    $("perPageSelect").addEventListener("change", (e) => {
      state.perPage = Number(e.target.value) || 10;
      state.page = 1;
      loadPaginatedComplaints();
    });

    $("prevPageBtn").addEventListener("click", () => {
      if (state.page > 1) {
        state.page -= 1;
        loadPaginatedComplaints();
      }
    });

    $("nextPageBtn").addEventListener("click", () => {
      if (state.page < state.totalPages) {
        state.page += 1;
        loadPaginatedComplaints();
      }
    });

    // Delegated table & intelligence clicks
    document.body.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-action]");
      if (btn) {
        const action = btn.dataset.action;
        const id = Number(btn.dataset.id);
        if (action === "view") openComplaintDetail(id);
        if (action === "edit") openEditModal(id);
        if (action === "delete") openDeleteModal(id);
        if (action === "open-by-ref") openComplaintByRef(btn.dataset.ref);
      }

      const closeBtn = e.target.closest("[data-close-modal]");
      if (closeBtn) {
        closeModal(closeBtn.dataset.closeModal);
      }

      if (e.target.classList.contains("modal-overlay")) {
        e.target.classList.add("hidden");
      }
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        document.querySelectorAll(".modal-overlay").forEach((m) => m.classList.add("hidden"));
      }
    });

    // Create Complaint Form
    $("autoRefBtn").addEventListener("click", () => {
      const stamp = String(Date.now()).slice(-4);
      $("createRef").value = `KAV${stamp}`;
    });

    $("fillSampleBtn").addEventListener("click", () => {
      const stamp = String(Date.now()).slice(-3);
      $("createRef").value = `KAV${stamp}`;
      $("createDate").value = new Date().toISOString().slice(0, 10);
      $("createAmount").value = "12500";
      $("createStatus").value = "Pending";
      $("createDescription").value =
        "Received a KYC update call from +91 9876543210. Transferred Rs 12500 to frauduser@upi and suspect bank account 123456789012.";
      updateLivePreview($("createDescription").value);
    });

    $("clearCreateFormBtn").addEventListener("click", () => {
      $("createComplaintForm").reset();
      $("createFormError").classList.add("hidden");
      updateLivePreview("");
    });

    $("createDescription").addEventListener("input", (e) => {
      clearTimeout(state.previewTimer);
      const val = e.target.value;
      state.previewTimer = setTimeout(() => updateLivePreview(val), 240);
    });

    $("createComplaintForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = $("createFormError");
      errBox.classList.add("hidden");

      const payload = {
        complaint_ref: $("createRef").value.trim(),
        incident_date: $("createDate").value || null,
        amount_lost: $("createAmount").value === "" ? 0 : $("createAmount").value,
        status: $("createStatus").value,
        description: $("createDescription").value.trim(),
      };

      const submitBtn = $("submitCreateBtn");
      submitBtn.disabled = true;
      submitBtn.textContent = "Submitting...";

      try {
        const res = await apiRequest("/api/complaints", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        showToast(
          `Complaint ${res.complaint.complaint_ref} created (${res.identifiers_extracted} identifier(s) extracted)`,
          "success"
        );
        $("createComplaintForm").reset();
        updateLivePreview("");
        await refreshAllData();
        switchView("complaints");
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.remove("hidden");
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Submit Complaint & Extract Identifiers";
      }
    });

    // Detail Modal actions
    $("detailQuickStatus").addEventListener("change", async (e) => {
      if (!state.selectedComplaint) return;
      const newStatus = e.target.value;
      try {
        const res = await apiRequest(`/api/complaints/${state.selectedComplaint.id}`, {
          method: "PUT",
          body: JSON.stringify({ status: newStatus }),
        });
        state.selectedComplaint = res.complaint;
        state.complaintsCache.set(res.complaint.id, res.complaint);
        showToast(`Status updated to "${newStatus}"`, "success");
        await refreshAllData();
      } catch (err) {
        e.target.value = state.selectedComplaint.status;
        showToast(err.message, "error");
      }
    });

    $("detailEditBtn").addEventListener("click", () => {
      if (state.selectedComplaint) openEditModal(state.selectedComplaint.id);
    });

    $("detailDeleteBtn").addEventListener("click", () => {
      if (state.selectedComplaint) {
        closeModal("detailModal");
        openDeleteModal(state.selectedComplaint.id);
      }
    });

    // Edit Modal submit
    $("editComplaintForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = $("editFormError");
      errBox.classList.add("hidden");

      const id = Number($("editId").value);
      const payload = {
        complaint_ref: $("editRef").value.trim(),
        incident_date: $("editDate").value || null,
        amount_lost: $("editAmount").value,
        status: $("editStatus").value,
        description: $("editDescription").value.trim(),
      };

      const saveBtn = $("saveEditBtn");
      saveBtn.disabled = true;

      try {
        const res = await apiRequest(`/api/complaints/${id}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        showToast(`Complaint ${res.complaint.complaint_ref} updated`, "success");
        closeModal("editModal");
        await refreshAllData();
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.remove("hidden");
      } finally {
        saveBtn.disabled = false;
      }
    });

    // Delete Modal confirm
    $("confirmDeleteBtn").addEventListener("click", async () => {
      if (!state.deleteTarget) return;
      const btn = $("confirmDeleteBtn");
      btn.disabled = true;

      try {
        await apiRequest(`/api/complaints/${state.deleteTarget.id}`, {
          method: "DELETE",
        });
        showToast(`Complaint ${state.deleteTarget.complaint_ref} deleted`, "success");
        state.complaintsCache.delete(state.deleteTarget.id);
        state.deleteTarget = null;
        closeModal("deleteModal");
        await refreshAllData();
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    });

    // Intelligence filter tabs
    document.querySelectorAll("[data-intel-filter]").forEach((tab) => {
      tab.addEventListener("click", () => {
        document.querySelectorAll("[data-intel-filter]").forEach((t) => {
          t.classList.toggle("active", t === tab);
        });
        state.intelFilter = tab.dataset.intelFilter;
        renderIntelligenceTable();
      });
    });

    // Seed Demo Data
    $("seedDemoBtn").addEventListener("click", async () => {
      const btn = $("seedDemoBtn");
      btn.disabled = true;
      btn.textContent = "Loading...";
      let created = 0;

      for (const sample of SAMPLE_COMPLAINTS) {
        try {
          await apiRequest("/api/complaints", {
            method: "POST",
            body: JSON.stringify(sample),
          });
          created += 1;
        } catch {
          // Skip duplicates if any already exist
        }
      }

      btn.disabled = false;
      btn.textContent = "Load 5 Sample Complaints";
      showToast(`Loaded ${created} sample complaint(s)`, "success");
      await refreshAllData();
    });

    // API Settings Modal
    $("openSettingsBtn").addEventListener("click", () => {
      $("apiUrlInput").value = state.apiBase;
      openModal("settingsModal");
    });

    $("resetApiUrlBtn").addEventListener("click", () => {
      $("apiUrlInput").value = DEFAULT_API_BASE;
    });

    $("settingsForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const raw = $("apiUrlInput").value.trim().replace(/\/+$/, "");
      if (!raw) return;
      state.apiBase = raw;
      localStorage.setItem(STORAGE_KEY_API, raw);
      closeModal("settingsModal");
      const ok = await checkBackendHealth();
      if (ok) {
        showToast("Connected to backend API", "success");
        await refreshAllData();
      } else {
        showToast("Could not connect to the specified API URL", "error");
      }
    });
  }

  // Bootstrap
  async function init() {
    bindEvents();
    $("apiBaseDisplay").textContent = state.apiBase;
    await checkBackendHealth();
    await loadStatsAndRecent();
  }

  document.addEventListener("DOMContentLoaded", init);
})();

/* =========================================================
   KAVACH-NET AI ANALYSIS
   POST /api/ai/analyze
   ========================================================= */

(() => {
  const runButton = document.getElementById("runAiAnalysisBtn");
  const statusElement = document.getElementById("aiAnalysisStatus");
  const summaryElement = document.getElementById("aiAnalysisSummary");
  const alertsElement = document.getElementById("aiAnalysisAlerts");

  if (!runButton || !statusElement || !summaryElement || !alertsElement) {
    return;
  }

  // Escape backend text before inserting it into HTML.
  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function setStatus(message, isError = false) {
    statusElement.textContent = message;
    statusElement.classList.toggle("error", isError);
  }

  function setSummaryValue(id, value) {
    const element = document.getElementById(id);
    if (element) {
      element.textContent = Number(value ?? 0).toLocaleString("en-IN");
    }
  }

  function renderSummary(summary = {}) {
    setSummaryValue("aiSummaryComplaints", summary.complaints_analyzed);
    setSummaryValue("aiSummaryAlerts", summary.alerts_generated);
    setSummaryValue("aiSummaryGhostLinks", summary.ghost_link_findings);
    setSummaryValue("aiSummarySharedEntities", summary.shared_entities_found);
    setSummaryValue("aiSummaryClusters", summary.clusters_found);
    setSummaryValue("aiSummaryTransactions", summary.transactions_analyzed);

    summaryElement.classList.remove("hidden");
  }

  function renderGhostLinkEvidence(findings = []) {
    if (!Array.isArray(findings) || findings.length === 0) {
      return "<p>No Ghost-Link evidence reported for this alert.</p>";
    }

    return findings.map((finding) => {
      const complaintIds = Array.isArray(finding.complaint_ids)
        ? finding.complaint_ids.join(", ")
        : "Not available";

      const commonSink = finding.common_sink || "Not available";
      const maxHops = finding.max_hops ?? "Not specified";

      return `
        <div class="ai-evidence-item">
          <p><strong>Signal:</strong>
            ${escapeHtml(finding.signal || "Ghost-Link")}
          </p>
          <p><strong>Common destination:</strong>
            <code>${escapeHtml(commonSink)}</code>
          </p>
          <p><strong>Complaints:</strong>
            ${escapeHtml(complaintIds)}
          </p>
          <p><strong>Maximum hops:</strong>
            ${escapeHtml(maxHops)}
          </p>
          <p>${escapeHtml(finding.disclaimer || "")}</p>
        </div>
      `;
    }).join("");
  }

  function renderAlerts(alerts = []) {
    if (!Array.isArray(alerts) || alerts.length === 0) {
      alertsElement.innerHTML = `
        <div class="ai-analysis-status">
          No AI alerts were generated for the stored records.
        </div>
      `;
      return;
    }

    alertsElement.innerHTML = alerts.map((alert) => {
      const riskLevel = String(alert.risk_level || "UNKNOWN").toLowerCase();
      const riskScore = Number(alert.risk_score ?? 0);
      const riskPercent = (riskScore * 100).toFixed(1);

      const complaintIds = Array.isArray(alert.complaint_ids)
        ? alert.complaint_ids.join(", ")
        : "Not available";

      const evidence = alert.evidence || {};
      const sharedEntities = Array.isArray(evidence.shared_entities)
        ? evidence.shared_entities
        : [];

      const ghostFindings = Array.isArray(evidence.ghost_link_findings)
        ? evidence.ghost_link_findings
        : [];

      return `
        <article class="ai-alert-card">
          <div class="ai-alert-top">
            <span class="ai-alert-id">
              ${escapeHtml(alert.alert_id || "AI Alert")}
              · ${escapeHtml(alert.cluster_id || "No cluster")}
            </span>

            <span class="ai-risk-pill ${escapeHtml(riskLevel)}">
              ${escapeHtml(alert.risk_level || "UNKNOWN")} RISK
            </span>
          </div>

          <p><strong>Alert type:</strong>
            ${escapeHtml(alert.alert_type || "Not specified")}
          </p>

          <p><strong>Risk score:</strong>
            ${escapeHtml(riskPercent)}%
          </p>

          <p><strong>Complaints:</strong>
            ${escapeHtml(complaintIds)}
          </p>

          <p>${escapeHtml(alert.explanation || "No explanation provided.")}</p>

          <div class="ai-alert-meta">
            ${escapeHtml(alert.complaint_count ?? 0)} complaints ·
            ${alert.requires_human_review ? "Human review required" : "Review status not specified"}
          </div>

          <details>
            <summary>View evidence</summary>

            <div class="ai-evidence-item">
              <strong>Shared identifiers</strong>
              <p>
                ${
                  sharedEntities.length
                    ? sharedEntities.map(escapeHtml).join("<br>")
                    : "No shared identifiers reported."
                }
              </p>
            </div>

            ${renderGhostLinkEvidence(ghostFindings)}

            ${
              evidence.common_sink
                ? `<div class="ai-evidence-item">
                    <strong>Common destination</strong>
                    <p><code>${escapeHtml(evidence.common_sink)}</code></p>
                  </div>`
                : ""
            }
          </details>

          <p class="ai-alert-meta">
            ${escapeHtml(alert.disclaimer || "")}
          </p>
        </article>
      `;
    }).join("");
  }

  async function runAiAnalysis() {
    runButton.disabled = true;
    runButton.textContent = "Analyzing...";
    alertsElement.innerHTML = "";
    summaryElement.classList.add("hidden");

    setStatus("Running AI analysis on complaints stored in the backend...");

    try {
      const savedBase = localStorage.getItem("kavach_api_base");
      const defaultBase =
        window.location.port === "5000"
          ? window.location.origin
          : "http://127.0.0.1:5000";

      const apiBase = (savedBase || defaultBase).replace(/\/+$/, "");

      const response = await fetch(`${apiBase}/api/ai/analyze`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        }
      });

      const payload = await response.json();

      if (!response.ok) {
        throw new Error(
          payload.error || `Request failed with status ${response.status}`
        );
      }

      const result = payload.result || {};
      const summary = result.summary || {};

      renderSummary(summary);
      renderAlerts(result.alerts || []);

      setStatus(
        `${payload.message || "AI analysis completed"} · Engine version ${
          result.engine_version || "unknown"
        }. ${payload.note || ""}`
      );
    } catch (error) {
      console.error("Kavach-Net AI analysis error:", error);

      setStatus(
        error.message || "AI analysis failed. Check the backend connection.",
        true
      );
    } finally {
      runButton.disabled = false;
      runButton.textContent = "Run AI Analysis";
    }
  }

  runButton.addEventListener("click", runAiAnalysis);
})();
