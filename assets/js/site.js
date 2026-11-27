/* ==========================================================================
   YourPersonalInformation.com — concept redesign
   Public site interactions + demo vault preview
   ========================================================================== */

(function () {
  "use strict";

  /* --- Small helpers ------------------------------------------------------ */
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const esc = (value) =>
    String(value).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[ch]));

  /* --- Year --------------------------------------------------------------- */
  $$("[data-year]").forEach((el) => {
    el.textContent = new Date().getFullYear();
  });

  /* --- Mobile navigation -------------------------------------------------- */
  const menuToggle = $(".menu-toggle");
  const siteNav = $(".site-nav");

  if (menuToggle && siteNav) {
    const closeNav = () => {
      siteNav.classList.remove("is-open");
      menuToggle.setAttribute("aria-expanded", "false");
    };

    menuToggle.addEventListener("click", () => {
      const isOpen = siteNav.classList.toggle("is-open");
      menuToggle.setAttribute("aria-expanded", String(isOpen));
    });

    $$("a", siteNav).forEach((link) => link.addEventListener("click", closeNav));

    document.addEventListener("click", (event) => {
      if (!siteNav.classList.contains("is-open")) return;
      if (siteNav.contains(event.target) || menuToggle.contains(event.target)) return;
      closeNav();
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && siteNav.classList.contains("is-open")) {
        closeNav();
        menuToggle.focus();
      }
    });

    window.addEventListener("resize", () => {
      if (window.innerWidth > 960) closeNav();
    });
  }

  /* --- Hero vault dial ---------------------------------------------------- */
  const dial = $("[data-dial-svg]");
  if (dial) {
    const angles = {
      banking: 0,
      cards: 60,
      insurance: 120,
      investments: 180,
      vehicles: 240,
      wills: 300,
    };
    const labels = $$("[data-dial-label]", dial);
    const rest = () => {
      dial.style.setProperty("--needle-angle", "0deg");
      labels.forEach((label) => label.classList.remove("is-active"));
    };
    const pointAt = (key) => {
      if (!(key in angles)) return;
      dial.style.setProperty("--needle-angle", angles[key] + "deg");
      labels.forEach((label) => {
        label.classList.toggle("is-active", label.dataset.dialLabel === key);
      });
    };

    $$("[data-dial-target]").forEach((target) => {
      const key = target.dataset.dialTarget;
      ["mouseenter", "focus"].forEach((eventName) =>
        target.addEventListener(eventName, () => pointAt(key))
      );
      ["mouseleave", "blur"].forEach((eventName) =>
        target.addEventListener(eventName, rest)
      );
    });
  }

  /* --- Password visibility ------------------------------------------------ */
  $$("[data-toggle-password]").forEach((button) => {
    const input = document.getElementById(button.dataset.togglePassword);
    if (!input) return;
    button.addEventListener("click", () => {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.textContent = show ? "Hide" : "Show";
      button.setAttribute("aria-pressed", String(show));
    });
  });

  /* --- Demo auth forms ---------------------------------------------------- */
  $$("[data-demo-auth]").forEach((form) => {
    const status = $("[data-auth-status]", form);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!form.reportValidity()) return;

      const confirmation = $("#password-confirm", form);
      if (confirmation) {
        const password = $("#password", form);
        if (password && password.value !== confirmation.value) {
          if (status) {
            status.textContent = "Those passwords do not match. Try once more.";
            status.classList.add("is-visible");
          }
          confirmation.focus();
          return;
        }
      }

      const submit = $('button[type="submit"]', form);
      if (submit) {
        submit.disabled = true;
        submit.textContent = "Opening the vault…";
      }
      if (status) {
        status.textContent = "Design preview — opening the sample vault. No credentials are sent.";
        status.classList.add("is-visible");
      }
      window.setTimeout(() => {
        window.location.href = "vault.html";
      }, 700);
    });
  });

  /* ======================================================================
     Demo vault
     ====================================================================== */
  const vaultView = $("#vault-view");
  if (!vaultView) return;

  const GROUPS = [
    { name: "Money", keys: ["banks", "cards", "insurance", "investments"] },
    { name: "Property", keys: ["vehicles", "storage"] },
    { name: "People & pets", keys: ["contacts", "physicians", "pets"] },
    { name: "Legal & later", keys: ["wills", "attorneys", "funerals", "obituaries", "eulogies", "dnr", "cemeteries", "funeralhomes"] },
    { name: "Documents & accounts", keys: ["documents", "webaccounts", "software", "subscriptions"] },
    { name: "Stories & sayings", keys: ["stories", "recipes", "sayings"] },
  ];

  const CATEGORIES = {
    banks: {
      name: "Banks",
      description: "Accounts, routing numbers, branch contacts, and where the statements live.",
      items: [
        { name: "Joint checking", detail: "First Colorado Bank · acct •••• 4821", updated: "Nov 12" },
        { name: "Home savings", detail: "First Colorado Bank · acct •••• 9077", updated: "Oct 28" },
      ],
    },
    cards: {
      name: "Credit & debit cards",
      description: "Every card, its limit, and the number to call when one goes missing.",
      items: [
        { name: "Everyday Visa", detail: "•••• 4412 · expires 08/28", updated: "Nov 03" },
        { name: "Hardware store card", detail: "•••• 1180 · paid in full", updated: "Sep 16" },
      ],
    },
    insurance: {
      name: "Insurance",
      description: "Home, auto, health, and life — policies, agents, and renewal dates.",
      items: [
        { name: "Homeowners policy", detail: "Foothills Mutual · policy •••• 2291", updated: "Nov 20" },
        { name: "Auto policy", detail: "Foothills Mutual · 2 vehicles", updated: "Nov 20" },
        { name: "Term life", detail: "Mountain Life · beneficiary: J. Reed", updated: "Aug 02" },
      ],
    },
    investments: {
      name: "Investments",
      description: "Brokerages, retirement accounts, and the people who manage them.",
      items: [
        { name: "Employer 401(k)", detail: "Summit Retirement · 70/30 allocation", updated: "Oct 31" },
        { name: "Brokerage account", detail: "Cedar & Co. · managed", updated: "Oct 31" },
      ],
    },
    vehicles: {
      name: "Vehicles",
      description: "Titles, registrations, VINs, and the boat that lives at the lake.",
      items: [
        { name: "2016 Tacoma", detail: "Title in filing cabinet · plate ••• 482", updated: "Jun 14" },
        { name: "The lake boat", detail: "Storage: Lot 12 · registration current", updated: "May 30" },
      ],
    },
    storage: {
      name: "Storage units",
      description: "Facilities, unit numbers, codes, and what is actually inside.",
      items: [
        { name: "Unit 114, Bluebird Storage", detail: "Climate controlled · entry code on file", updated: "Apr 09" },
      ],
    },
    contacts: {
      name: "Contacts",
      description: "The people your family would need to reach, and how to reach them.",
      items: [
        { name: "Jamie Reed", detail: "Daughter · (555) 014-2280", updated: "Nov 18" },
        { name: "Marcus Reed", detail: "Son · (555) 014-6612", updated: "Nov 18" },
        { name: "Harborview Law", detail: "Estate attorney · M. Ortiz", updated: "Aug 12" },
      ],
    },
    physicians: {
      name: "Physicians",
      description: "Doctors, clinics, and the details that make an appointment easier.",
      items: [
        { name: "Dr. Ellen Park", detail: "Family medicine · annual visit in March", updated: "Sep 24" },
      ],
    },
    pets: {
      name: "Pets",
      description: "Vets, sitters, care instructions, and the small creatures who run the house.",
      items: [
        { name: "Mabel", detail: "Golden retriever · vet: Alpine Animal Clinic", updated: "Jul 08" },
      ],
    },
    wills: {
      name: "Wills & papers",
      description: "Wills, deeds, powers of attorney, and letters meant for later.",
      items: [
        { name: "Last will & testament", detail: "Signed 2022 · original with Harborview Law", updated: "May 2022" },
        { name: "Health care power of attorney", detail: "Jamie Reed, agent", updated: "May 2022" },
      ],
    },
    attorneys: {
      name: "Attorneys",
      description: "The people who know the paperwork, and where the originals live.",
      items: [
        { name: "Harborview Law", detail: "M. Ortiz · estate & probate", updated: "Aug 12" },
      ],
    },
    funerals: {
      name: "Funeral wishes",
      description: "Services, songs, readings, and the details you would rather decide yourself.",
      items: [
        { name: "Cremation & celebration", detail: "Service notes saved for the family", updated: "Jan 2024" },
      ],
    },
    obituaries: {
      name: "Obituaries",
      description: "A draft, a photograph, and the facts your family should not have to reconstruct.",
      items: [
        { name: "Draft obituary", detail: "Saved for the family to edit", updated: "Jan 2024" },
      ],
    },
    eulogies: {
      name: "Eulogies",
      description: "Words for the people you love, kept somewhere they can be found.",
      items: [
        { name: "A few words for Dad", detail: "Draft · about two minutes", updated: "Jan 2024" },
      ],
    },
    dnr: {
      name: "DNR forms",
      description: "Do-not-resuscitate paperwork, stored where the right people can find it.",
      items: [
        { name: "Colorado DNR form", detail: "Signed copy in Documents", updated: "Mar 2023" },
      ],
    },
    cemeteries: {
      name: "Cemeteries",
      description: "Family plots, section numbers, and the people to call.",
      items: [
        { name: "Family plot", detail: "Evergreen Cemetery · Section 4", updated: "Feb 2023" },
      ],
    },
    funeralhomes: {
      name: "Funeral homes",
      description: "Pre-arrangements, directors, and the practical details.",
      items: [
        { name: "Evergreen Funeral Home", detail: "Pre-arrangement on file", updated: "Feb 2023" },
      ],
    },
    documents: {
      name: "Documents",
      description: "Deeds, passports, certificates, and the scans you would not want to lose.",
      items: [
        { name: "Deed — 118 Alder Street", detail: "PDF · 2.4 MB", updated: "Nov 01" },
        { name: "Passports (2)", detail: "Scans · expire 2029", updated: "Oct 05" },
      ],
    },
    webaccounts: {
      name: "Web accounts",
      description: "Logins, recovery details, and the accounts that outlive us.",
      items: [
        { name: "Primary email", detail: "Login saved · recovery set", updated: "Nov 22" },
        { name: "Family photo archive", detail: "Login saved", updated: "Oct 19" },
      ],
    },
    software: {
      name: "Software",
      description: "Licenses, purchases, and the programs you actually rely on.",
      items: [
        { name: "Password manager", detail: "Family plan · 5 seats", updated: "Oct 19" },
      ],
    },
    subscriptions: {
      name: "Subscriptions",
      description: "Newspapers, magazines, and the renewals that quietly keep charging.",
      items: [
        { name: "The Sunday paper", detail: "Monthly · auto-renew", updated: "Nov 09" },
        { name: "Streaming", detail: "Monthly · shared with Jamie", updated: "Nov 09" },
      ],
    },
    stories: {
      name: "Stories",
      description: "The ones you tell at dinner, written down before they fade.",
      items: [
        { name: "The summer we built the dock", detail: "Story · 3 min read", updated: "Jun 21" },
        { name: "How Mom and Dad met", detail: "Story · 5 min read", updated: "Jun 21" },
      ],
    },
    recipes: {
      name: "Recipes",
      description: "The dishes that taste like home, in the handwriting they should stay in.",
      items: [
        { name: "Grandma's apple cake", detail: "Recipe · serves 8", updated: "Dec 2023" },
      ],
    },
    sayings: {
      name: "Sayings",
      description: "Mottos, proverbs, and the things your family always says.",
      items: [
        { name: "Measure twice, cut once", detail: "Dad's motto", updated: "Dec 2023" },
      ],
    },
  };

  const FEATURED = ["banks", "cards", "insurance", "investments", "vehicles", "wills"];
  const STORE_KEY = "ypi-demo-additions-v1";

  const loadAdditions = () => {
    try {
      const parsed = JSON.parse(window.localStorage.getItem(STORE_KEY) || "[]");
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  };

  const additions = loadAdditions();
  additions.forEach((entry) => {
    if (!CATEGORIES[entry.category]) return;
    CATEGORIES[entry.category].items.unshift({
      name: entry.name,
      detail: entry.detail,
      updated: "Today",
    });
  });

  const allKeys = GROUPS.flatMap((group) => group.keys);
  const countFor = (key) => CATEGORIES[key].items.length;
  const totalRecords = allKeys.reduce((sum, key) => sum + countFor(key), 0);

  const nav = $("#vault-nav");
  const mobileSelect = $("#vault-mobile-select");
  const breadcrumb = $("#vault-breadcrumb");
  const view = $("#vault-view");
  const dialog = $("#add-dialog");
  const toast = $("#vault-toast");
  let toastTimer = null;
  let currentKey = null;

  const showToast = (message) => {
    if (!toast) return;
    toast.textContent = message;
    toast.classList.add("is-visible");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => toast.classList.remove("is-visible"), 3200);
  };

  const updateNav = (key) => {
    $$("[data-open-key]", nav).forEach((button) => {
      const isCurrent = button.dataset.openKey === (key || "overview");
      if (isCurrent) button.setAttribute("aria-current", "true");
      else button.removeAttribute("aria-current");
    });
    if (mobileSelect) mobileSelect.value = key || "overview";
  };

  const renderNav = () => {
    if (!nav) return;
    nav.innerHTML =
      `<div class="vault-nav-group">
        <h3>Overview</h3>
        <button type="button" data-open-key="overview">
          <span>Your vault</span><span class="count">${totalRecords}</span>
        </button>
      </div>` +
      GROUPS.map((group) => `
        <div class="vault-nav-group">
          <h3>${esc(group.name)}</h3>
          ${group.keys.map((key) => `
            <button type="button" data-open-key="${key}">
              <span>${esc(CATEGORIES[key].name)}</span>
              <span class="count">${countFor(key)}</span>
            </button>`).join("")}
        </div>`).join("");

    $$("[data-open-key]", nav).forEach((button) => {
      button.addEventListener("click", () => {
        window.location.hash = button.dataset.openKey === "overview" ? "" : button.dataset.openKey;
        if (button.dataset.openKey === "overview") window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });
  };

  const renderMobileSelect = () => {
    if (!mobileSelect) return;
    mobileSelect.innerHTML =
      `<option value="overview">Overview</option>` +
      GROUPS.map((group) => `
        <optgroup label="${esc(group.name)}">
          ${group.keys.map((key) => `<option value="${key}">${esc(CATEGORIES[key].name)} (${countFor(key)})</option>`).join("")}
        </optgroup>`).join("");
    mobileSelect.addEventListener("change", () => {
      window.location.hash = mobileSelect.value === "overview" ? "" : mobileSelect.value;
    });
  };

  const refreshMobileCounts = () => {
    if (!mobileSelect) return;
    $$("option", mobileSelect).forEach((option) => {
      if (CATEGORIES[option.value]) {
        option.textContent = `${CATEGORIES[option.value].name} (${countFor(option.value)})`;
      }
    });
  };

  const recent = [
    { key: "banks", name: "Joint checking", meta: "Banks · Nov 12" },
    { key: "documents", name: "Deed — 118 Alder Street", meta: "Documents · Nov 01" },
    { key: "webaccounts", name: "Primary email", meta: "Web accounts · Nov 22" },
    { key: "stories", name: "The summer we built the dock", meta: "Stories · Jun 21" },
  ];

  const renderOverview = () => {
    if (breadcrumb) breadcrumb.innerHTML = "<strong>Overview</strong>";    view.innerHTML = `
      <div class="vault-heading">
        <div>
          <h1>Your vault</h1>
          <p>A quiet place for everything that matters. This is a sample account.</p>
        </div>
        <button class="btn" type="button" data-add-record>Add a record</button>
      </div>

      <div class="stat-row">
        <div class="stat-cell"><span>Records</span><strong>${totalRecords}</strong></div>
        <div class="stat-cell"><span>Drawers</span><strong>${allKeys.length}</strong></div>
        <div class="stat-cell"><span>Designated people</span><strong>2</strong></div>
        <div class="stat-cell"><span>Release plan</span><strong style="font-size:1.35rem">Set</strong><small>Verified on release</small></div>
      </div>

      <div class="vault-grid">
        <div>
          <section class="panel">
            <div class="panel-head">
              <h2>Your drawers</h2>
              <span style="font-size:.6875rem;color:var(--muted)">${allKeys.length} in all</span>
            </div>
            <div class="drawer-cards">
              ${FEATURED.map((key) => `
                <button class="drawer-card" type="button" data-open-key="${key}">
                  <div class="drawer-card-top">
                    <h3>${esc(CATEGORIES[key].name)}</h3>
                    <span class="count">${countFor(key)}</span>
                  </div>
                  <p>${esc(CATEGORIES[key].description)}</p>
                </button>`).join("")}
            </div>
          </section>

          <section class="panel" style="margin-top:1.25rem">
            <div class="panel-head">
              <h2>Recently added</h2>
              <span style="font-size:.6875rem;color:var(--muted)">Sample records</span>
            </div>
            <div class="panel-body" style="padding-top:.35rem;padding-bottom:.35rem">
              <div class="recent-list">
                ${recent.map((item) => `
                  <button class="recent-item" type="button" data-open-key="${item.key}">
                    <span>
                      <strong>${esc(item.name)}</strong>
                      <small>${esc(item.meta)}</small>
                    </span>
                    <svg viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M2 8h11M9 3l5 5-5 5" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
                  </button>`).join("")}
              </div>
            </div>
          </section>
        </div>

        <aside>
          <section class="panel release-card">
            <div class="panel-head">
              <h2>If something happens</h2>
            </div>
            <div class="panel-body">
              <div class="release-people">
                <div class="release-person">
                  <span class="mono">JR</span>
                  <div><strong>Jamie Reed</strong><span>Daughter · house, documents, stories</span></div>
                </div>
                <div class="release-person">
                  <span class="mono">MR</span>
                  <div><strong>Marcus Reed</strong><span>Son · investments, vehicles</span></div>
                </div>
              </div>
              <p class="release-foot">Nothing is shared automatically. Release requires a certified death certificate, and only the items you chose are handed over.</p>
            </div>
          </section>

          <section class="panel" style="margin-top:1.25rem">
            <div class="panel-head"><h2>Security</h2></div>
            <div class="panel-body" style="font-size:.75rem;color:var(--muted);line-height:1.6">
              <p style="margin-bottom:.65rem"><strong style="color:var(--ink)">Encrypted at rest.</strong> Records are encrypted in storage, with passwords in protected areas.</p>
              <p><strong style="color:var(--ink)">A small team.</strong> Access is limited to the people who keep the vault running.</p>
            </div>
          </section>
        </aside>
      </div>

      <p class="vault-note">Design preview with sample data. Records you add stay in this browser only; nothing is sent to a server.</p>
    `;

    bindViewActions();
    updateNav("overview");
  };

  const renderCategory = (key) => {
    const category = CATEGORIES[key];
    if (!category) return renderOverview();
    currentKey = key;
    if (breadcrumb) breadcrumb.innerHTML = `<a href="#">Your vault</a> / <strong>${esc(category.name)}</strong>`;
    view.innerHTML = `
      <div class="vault-heading">
        <div>
          <h1>${esc(category.name)}</h1>
          <p>${esc(category.description)}</p>
        </div>
        <button class="btn" type="button" data-add-record>Add a record</button>
      </div>

      <div class="category-toolbar">
        <label class="search-field" aria-label="Search ${esc(category.name)}">
          <svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><circle cx="9" cy="9" r="5.5" stroke="currentColor" stroke-width="1.5"/><path d="m13 13 4 4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
          <input type="search" placeholder="Search this drawer" data-table-search>
        </label>
        <span style="font-size:.75rem;color:var(--muted)">${category.items.length} record${category.items.length === 1 ? "" : "s"}</span>
      </div>

      <div class="panel">
        <div class="table-wrap">
          <table class="item-table">
            <thead><tr><th scope="col">Record</th><th scope="col">Details</th><th scope="col">Updated</th></tr></thead>
            <tbody data-table-body>
              ${category.items.map((item) => `
                <tr>
                  <td class="item-name">${esc(item.name)}</td>
                  <td>${esc(item.detail)}</td>
                  <td>${esc(item.updated)}</td>
                </tr>`).join("")}
            </tbody>
          </table>
          <div class="empty-state" data-empty-state hidden>No records match that search.</div>
        </div>
      </div>

      <p class="vault-note">Sample data for the design preview. In the real vault, each drawer can also hold addresses, phone numbers, documents, notes, and login details.</p>
    `;

    const search = $("[data-table-search]", view);
    if (search) {
      search.addEventListener("input", () => {
        const term = search.value.trim().toLowerCase();
        let visible = 0;
        $$("[data-table-body] tr", view).forEach((row) => {
          const match = !term || row.textContent.toLowerCase().includes(term);
          row.hidden = !match;
          if (match) visible += 1;
        });
        const empty = $("[data-empty-state]", view);
        if (empty) empty.hidden = visible !== 0;
      });
    }

    bindViewActions();
    updateNav(key);
  };

  const openAddDialog = (key) => {
    if (!dialog) return;
    const select = $("#add-category", dialog);
    if (select) {
      select.value = key || "banks";
    }
    dialog.showModal();
    const nameField = $("#add-name", dialog);
    if (nameField) {
      window.setTimeout(() => nameField.focus(), 60);
    }
  };

  const bindViewActions = () => {
    $$("[data-open-key]", view).forEach((button) => {
      button.addEventListener("click", () => {
        window.location.hash = button.dataset.openKey;
      });
    });
    $$("[data-add-record]", view).forEach((button) => {
      button.addEventListener("click", () => openAddDialog(currentKey || "banks"));
    });
  };

  if (dialog) {
    const select = $("#add-category", dialog);
    if (select) {
      select.innerHTML = GROUPS.map((group) => `
        <optgroup label="${esc(group.name)}">
          ${group.keys.map((key) => `<option value="${key}">${esc(CATEGORIES[key].name)}</option>`).join("")}
        </optgroup>`).join("");
    }

    $$("[data-dialog-close]", dialog).forEach((button) => {
      button.addEventListener("click", () => dialog.close());
    });

    const addForm = $("#add-form", dialog);
    if (addForm) {
      addForm.addEventListener("submit", (event) => {
        event.preventDefault();
        const categoryKey = $("#add-category", dialog).value;
        const name = $("#add-name", dialog).value.trim();
        const detail = $("#add-detail", dialog).value.trim();
        if (!name) {
          $("#add-name", dialog).focus();
          return;
        }
        const entry = { category: categoryKey, name, detail: detail || "No details added", updated: "Today" };
        additions.push(entry);
        try {
          window.localStorage.setItem(STORE_KEY, JSON.stringify(additions));
        } catch {
          /* Storage can be unavailable for local files; the preview still works for this session. */
        }
        CATEGORIES[categoryKey].items.unshift({
          name: entry.name,
          detail: entry.detail,
          updated: entry.updated,
        });
        renderNav();
        refreshMobileCounts();
        dialog.close();
        addForm.reset();
        if (window.location.hash === "#" + categoryKey) {
          renderCategory(categoryKey);
        } else {
          window.location.hash = categoryKey;
        }
        showToast("Saved in this browser preview. Nothing was uploaded.");
      });
    }
  }

  const route = () => {
    const key = window.location.hash.replace(/^#/, "");
    if (key && CATEGORIES[key]) renderCategory(key);
    else renderOverview();
  };

  renderNav();
  renderMobileSelect();
  route();
  window.addEventListener("hashchange", route);
})();
