"use strict";

const root = document.documentElement;
const themeKey = "cloudsentinel-al1-theme";

try {
  const saved = localStorage.getItem(themeKey);
  if (saved === "light" || saved === "dark") root.dataset.theme = saved;
} catch {
  // The prototype still works when browser storage is unavailable.
}

document.addEventListener("DOMContentLoaded", () => {
  const themeToggle = document.querySelector("[data-theme-toggle]");

  function syncTheme() {
    const dark = root.dataset.theme === "dark";
    themeToggle.setAttribute("aria-pressed", String(dark));
  }

  themeToggle.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    try {
      localStorage.setItem(themeKey, root.dataset.theme);
    } catch {
      // Keep the selection for this page even if it cannot be saved.
    }
    syncTheme();
  });
  syncTheme();

  const toast = document.querySelector("[data-toast]");
  let toastTimer;
  function notify(title, detail, error = false) {
    clearTimeout(toastTimer);
    toast.classList.toggle("is-error", error);
    toast.hidden = false;
    toast.querySelector("[data-toast-title]").textContent = title;
    toast.querySelector("[data-toast-text]").textContent = detail;
    toastTimer = setTimeout(() => {
      if (!toast.contains(document.activeElement)) toast.hidden = true;
    }, 4000);
  }
  toast.querySelector("[data-close-toast]").addEventListener("click", () => {
    clearTimeout(toastTimer);
    toast.hidden = true;
  });

  function openDialog(id) {
    const dialog = document.getElementById(id);
    if (dialog && !dialog.open) dialog.showModal();
  }
  for (const trigger of document.querySelectorAll("[data-dialog]")) {
    trigger.addEventListener("click", () => openDialog(trigger.dataset.dialog));
  }
  for (const close of document.querySelectorAll("[data-close-dialog]")) {
    close.addEventListener("click", () => close.closest("dialog").close());
  }

  const palette = document.getElementById("palette");
  if (palette) {
    const query = document.getElementById("palette-query");
    const results = Array.from(palette.querySelectorAll("li"));
    const noResults = document.getElementById("palette-empty");

    function filterPages() {
      const term = query.value.trim().toLowerCase();
      for (const item of results)
        item.hidden = !item.textContent.toLowerCase().includes(term);
      noResults.hidden = results.some((item) => !item.hidden);
    }

    query.addEventListener("input", filterPages);
    palette.addEventListener("close", () => {
      query.value = "";
      filterPages();
    });
    query.addEventListener("keydown", (event) => {
      const first = results.find((item) => !item.hidden)?.querySelector("a");
      if (event.key === "ArrowDown" && first) {
        event.preventDefault();
        first.focus();
      }
      if (event.key === "Enter" && first) first.click();
    });
    document.addEventListener("keydown", (event) => {
      if (!(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== "k")
        return;
      if (document.querySelector("dialog[open]") && !palette.open) return;
      event.preventDefault();
      openDialog("palette");
      query.focus();
    });
  }

  function setPreview(group, state) {
    for (const section of document.querySelectorAll("[data-state-group]")) {
      if (section.dataset.stateGroup !== group) continue;
      section.hidden = section.dataset.state !== state;
      const container = section.closest("[data-variant-container]");
      if (container) container.hidden = state === "ready";
    }
  }

  if (new URLSearchParams(location.search).get("source") === "verdict") {
    for (const match of document.querySelectorAll("[data-agent-match]"))
      match.hidden = true;
  }

  const statePickers = Array.from(
    document.querySelectorAll("[data-state-picker]"),
  );
  for (const select of statePickers) {
    select.addEventListener("change", () =>
      setPreview(select.dataset.statePicker, select.value),
    );
  }
  for (const retry of document.querySelectorAll("[data-retry]")) {
    retry.addEventListener("click", () => {
      const group = retry.dataset.retry;
      const picker = statePickers.find(
        (item) => item.dataset.statePicker === group,
      );
      picker.value = "loading";
      picker.focus();
      setPreview(group, "loading");
      setTimeout(() => {
        if (picker.value !== "loading") return;
        picker.value = "ready";
        setPreview(group, "ready");
      }, 350);
    });
  }

  for (const tablist of document.querySelectorAll('[role="tablist"]')) {
    const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
    function activateTab(tab) {
      for (const candidate of tabs) {
        const active = candidate === tab;
        candidate.setAttribute("aria-selected", String(active));
        candidate.tabIndex = active ? 0 : -1;
        document.getElementById(
          candidate.getAttribute("aria-controls"),
        ).hidden = !active;
      }
      if (tablist.hasAttribute("data-settings-tabs")) {
        for (const picker of document.querySelectorAll(
          "[data-settings-picker]",
        )) {
          picker.hidden = tab.id !== "tab-" + picker.dataset.settingsPicker;
        }
      }
    }

    for (const tab of tabs)
      tab.addEventListener("click", () => activateTab(tab));
    tablist.addEventListener("keydown", (event) => {
      const index = tabs.indexOf(document.activeElement);
      if (index < 0) return;
      let next;
      switch (event.key) {
        case "ArrowLeft":
          next = (index + tabs.length - 1) % tabs.length;
          break;
        case "ArrowRight":
          next = (index + 1) % tabs.length;
          break;
        case "Home":
          next = 0;
          break;
        case "End":
          next = tabs.length - 1;
          break;
        default:
          return;
      }
      event.preventDefault();
      activateTab(tabs[next]);
      tabs[next].focus();
    });
    const requested = new URLSearchParams(location.search).get("tab");
    const requestedTab = tabs.find((tab) => tab.id === "tab-" + requested);
    if (requestedTab) activateTab(requestedTab);
  }

  setupReplay(notify);
  setupAlerts(notify);
  setupImport(notify);

  for (const example of document.querySelectorAll("[data-example-toast]")) {
    example.addEventListener("click", () => {
      if (example.dataset.exampleToast === "save") {
        notify("Draft saved", "The example change is ready for review.");
      } else {
        notify("Test alert delivered", "Receiver responded with HTTP 200.");
      }
    });
  }

  const killReason = document.getElementById("kill-reason");
  const confirmKill = document.querySelector("[data-example-confirm]");
  if (killReason) {
    killReason.addEventListener("input", () => {
      confirmKill.disabled = !killReason.value.trim();
    });
    confirmKill.addEventListener("click", () => {
      confirmKill.closest("dialog").close();
      notify("Kill confirmed in preview", "No agent was changed.");
    });
    killReason.closest("dialog").addEventListener("close", () => {
      killReason.value = "";
      confirmKill.disabled = true;
    });
  }
});

function setupReplay(notify) {
  const slider = document.querySelector("[data-replay-range]");
  if (!slider) return;
  const timeline = Array.from(document.querySelectorAll("[data-event]"));
  const details = Array.from(document.querySelectorAll("[data-event-panel]"));
  const play = document.querySelector("[data-replay-toggle]");
  const speed = document.querySelector("[data-replay-speed]");
  const draft = document.getElementById("memory-draft");
  const value = document.getElementById("draft-value");
  const useFix = document.querySelector("[data-use-fix]");
  let timer;

  const pauseIcon = document.getElementById("pause-icon").innerHTML;
  const playIcon = play.innerHTML;

  function showEvent(index) {
    slider.value = String(index);
    const button = timeline[index];
    const time = button.parentElement.querySelector("time").textContent;
    slider.setAttribute(
      "aria-valuetext",
      time + " · " + button.querySelector("strong").textContent,
    );
    for (const item of timeline) {
      if (item === button) item.setAttribute("aria-current", "step");
      else item.removeAttribute("aria-current");
    }
    for (const panel of details)
      panel.hidden = Number(panel.dataset.eventPanel) !== index;
  }

  function pause() {
    clearInterval(timer);
    timer = undefined;
    play.setAttribute("aria-pressed", "false");
    play.setAttribute("aria-label", "Play timeline");
    play.innerHTML = playIcon;
  }

  function start() {
    if (Number(slider.value) === timeline.length - 1) showEvent(0);
    play.setAttribute("aria-pressed", "true");
    play.setAttribute("aria-label", "Pause timeline");
    play.innerHTML = pauseIcon;
    timer = setInterval(
      () => {
        showEvent(Number(slider.value) + 1);
        if (Number(slider.value) === timeline.length - 1) pause();
      },
      2400 / Number(speed.value),
    );
  }

  play.addEventListener("click", () => (timer ? pause() : start()));
  slider.addEventListener("input", () => {
    pause();
    showEvent(Number(slider.value));
  });
  speed.addEventListener("change", () => {
    if (timer) {
      pause();
      start();
    }
  });
  for (const item of timeline) {
    item.addEventListener("click", () => {
      pause();
      showEvent(Number(item.dataset.event));
    });
  }
  document
    .querySelector('[data-state-picker="replay"]')
    .addEventListener("change", pause);
  useFix.addEventListener("click", () => {
    pause();
    if (draft.hidden) value.value = "cancelled - skip it and move on";
    draft.hidden = false;
    value.focus();
  });
  document.querySelector("[data-save-draft]").addEventListener("click", () => {
    notify(
      "Memory draft saved",
      "The preview did not write memory or resume beta.",
    );
  });
  document
    .querySelector("[data-discard-draft]")
    .addEventListener("click", () => {
      value.value = "";
      draft.hidden = true;
      if (details[2].hidden) timeline[2].focus();
      else useFix.focus();
    });
}

function setupAlerts(notify) {
  const form = document.querySelector("[data-alert-form]");
  if (!form) return;
  const input = document.getElementById("webhook-url");
  const host = document.querySelector("[data-webhook-host]");
  const response = document.querySelector("[data-test-response]");

  input.addEventListener("input", () => input.setCustomValidity(""));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (input.value.trim()) {
      const url = new URL(input.value);
      const isLocal = ["localhost", "127.0.0.1", "[::1]"].includes(
        url.hostname,
      );
      if (
        url.username ||
        url.password ||
        !(url.protocol === "https:" || (url.protocol === "http:" && isLocal))
      ) {
        input.setCustomValidity(
          "Use HTTPS without credentials. HTTP is allowed for loopback only.",
        );
        input.reportValidity();
        return;
      }
      host.textContent = url.host;
      input.value = "";
    }
    notify("Alert settings saved", "Changes apply to this preview only.");
  });
  document.querySelector("[data-test-alert]").addEventListener("click", () => {
    if (response.value === "failure") {
      notify(
        "Test alert failed",
        "Receiver returned HTTP 503. Check the webhook and retry.",
        true,
      );
    } else {
      notify(
        "Test alert delivered",
        "Preview receiver responded with HTTP 200.",
      );
    }
  });
}

const importFields = [
  "agent_id",
  "pattern",
  "symptoms",
  "root_cause",
  "fix",
  "outcome",
  "created_at",
];

function parseCsv(text) {
  const rows = [];
  let fields = [];
  let field = "";
  let line = 1;
  let quoted = false;
  let closedQuote = false;

  for (let index = 0; index < text.length; index++) {
    const char = text[index];
    if (quoted) {
      if (char === '"' && text[index + 1] === '"') {
        field += '"';
        index++;
      } else if (char === '"') {
        quoted = false;
        closedQuote = true;
      } else {
        field += char;
        if (char === "\n") line++;
      }
      continue;
    }

    if (char === ",") {
      fields.push(field);
      field = "";
      closedQuote = false;
    } else if (char === "\n") {
      if (field || fields.length || closedQuote)
        rows.push({ line, cells: [...fields, field] });
      fields = [];
      field = "";
      closedQuote = false;
      line++;
    } else if (char === '"' && !field && !closedQuote) {
      quoted = true;
    } else {
      if (closedQuote || char === '"')
        return { rows, error: { line, message: "Invalid CSV row" } };
      field += char;
    }
  }

  if (quoted) return { rows, error: { line, message: "Unclosed CSV field" } };
  if (field || fields.length || closedQuote)
    rows.push({ line, cells: [...fields, field] });
  return { rows };
}

function decodeRows(text, format) {
  if (format === "jsonl") {
    return {
      rows: text.split("\n").flatMap((raw, index) => {
        if (!raw.trim()) return [];
        try {
          return [{ line: index + 1, value: JSON.parse(raw) }];
        } catch {
          return [{ line: index + 1, message: "Invalid JSON" }];
        }
      }),
    };
  }

  const parsed = parseCsv(text);
  const [header, ...lines] = parsed.rows;
  if (
    !header ||
    new Set(header.cells).size !== header.cells.length ||
    !importFields.every((field) => header.cells.includes(field))
  ) {
    return {
      rows: [],
      error: {
        line: 1,
        message: "CSV header must contain each required column once",
      },
    };
  }
  return {
    rows: lines.map(({ line, cells }) =>
      cells.length === header.cells.length
        ? {
            line,
            value: Object.fromEntries(
              header.cells.map((name, index) => [name, cells[index]]),
            ),
          }
        : { line, message: "CSV column count does not match the header" },
    ),
    error: parsed.error,
  };
}

function setupImport(notify) {
  const input = document.getElementById("memory-file");
  if (!input) return;
  const dropzone = document.querySelector("[data-dropzone]");
  const submit = document.querySelector("[data-import-file]");
  const fileName = document.querySelector("[data-file-name]");
  const result = document.querySelector("[data-result-rows]");
  const summary = document.querySelector("[data-import-summary]");
  const seen = new Set();
  let selected;

  function choose(file) {
    selected = file;
    fileName.textContent = file?.name ?? "No file selected";
    submit.disabled = !file;
  }

  function row(kind, count, detail) {
    const tr = document.createElement("tr");
    const label = document.createElement("th");
    label.scope = "row";
    label.textContent = kind;
    const number = document.createElement("td");
    number.className = "mono";
    number.textContent = count;
    const description = document.createElement("td");
    description.textContent = detail;
    tr.append(label, number, description);
    return tr;
  }

  input.addEventListener("change", () => choose(input.files[0]));
  dropzone.addEventListener("dragover", (event) => {
    event.preventDefault();
    dropzone.dataset.over = "";
  });
  dropzone.addEventListener("dragleave", (event) => {
    if (
      !(event.relatedTarget instanceof Node) ||
      !dropzone.contains(event.relatedTarget)
    )
      delete dropzone.dataset.over;
  });
  dropzone.addEventListener("drop", (event) => {
    event.preventDefault();
    delete dropzone.dataset.over;
    input.value = "";
    choose(event.dataTransfer.files[0]);
  });

  submit.addEventListener("click", async () => {
    const file = selected;
    if (!file) return;
    submit.disabled = true;
    let imported = 0;
    let skipped = 0;
    const errors = [];
    try {
      const format = file.name.split(".").pop().toLowerCase();
      if (!["csv", "jsonl"].includes(format))
        throw new Error("Choose CSV or JSONL format");
      if (file.size > 5 * 1024 * 1024)
        throw new Error("File exceeds the 5 MB limit");

      let text;
      try {
        text = new TextDecoder("utf-8", { fatal: true }).decode(
          await file.arrayBuffer(),
        );
      } catch {
        throw new Error("File must be readable UTF-8");
      }

      const { rows, error } = decodeRows(text.replace(/\r\n?/g, "\n"), format);
      for (const [index, { line, value, message }] of rows.entries()) {
        if (index === 10000) {
          errors.push({ line, message: "File exceeds the 10,000 row limit" });
          break;
        }
        const invalid = importFields.filter(
          (key) => typeof value?.[key] !== "string" || !value[key].trim(),
        );
        if (
          !invalid.includes("created_at") &&
          (!/T.*(?:Z|[+-]\d{2}:\d{2})$/i.test(value.created_at) ||
            !Number.isFinite(Date.parse(value.created_at)))
        ) {
          invalid.push("created_at");
        }
        if (message || invalid.length) {
          errors.push({
            line,
            message: message || "Invalid fields: " + invalid.join(", "),
          });
          continue;
        }

        const identity = JSON.stringify(
          importFields.map((key) => value[key].trim()),
        );
        if (seen.has(identity)) skipped++;
        else {
          seen.add(identity);
          imported++;
        }
      }
      if (error) errors.push(error);
    } catch (error) {
      errors.push({ line: 0, message: error.message });
    } finally {
      submit.disabled = !selected;
    }

    result.replaceChildren(
      row("Imported", imported, "—"),
      row("Skipped", skipped, skipped ? "Duplicate incident" : "—"),
      row("Errors", errors.length, errors.length ? "See details below" : "—"),
      ...errors.map(({ line, message }) =>
        row(
          "Error detail",
          "—",
          line ? "Line " + line + " · " + message : message,
        ),
      ),
    );
    summary.textContent =
      "Local preview for " +
      file.name +
      ". No records were sent to the server.";
    notify(
      "Import preview complete",
      errors.length
        ? "Review the line errors before retrying."
        : "The result table is up to date.",
      Boolean(errors.length),
    );
  });
}
