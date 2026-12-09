(() => {
  const form = document.querySelector("[data-journal-form]");
  if (!form) return;
  const body = form.querySelector("tbody");
  const template = body.rows[0].cloneNode(true);
  const maxRows = Number(form.dataset.maxLines);
  const tools = form.querySelector("[data-journal-tools]");
  const totals = form.querySelector("[data-journal-totals]");
  const status = form.querySelector("[data-journal-status]");
  const recover = form.querySelector("[data-draft-recover]");
  const discard = form.querySelector("[data-draft-discard]");
  const search = form.querySelector("[data-account-search]");
  const amountFormat = new Intl.NumberFormat("fa-IR");
  const rows = () => Array.from(body.rows);
  const fields = (row) => Array.from(row.querySelectorAll("input[name],select[name]"));
  const value = (name) => form.elements.namedItem(name);
  const scope = "hesabyar:draft:v1:" + form.dataset.draftUser + ":" + form.dataset.draftCompany + ":";
  const draftKey = scope + (form.dataset.draftRecord || value("source").value);
  let dirty = false;
  let focusedAccount = null;
  let storageAvailable = true;

  function read(key) {
    try { return JSON.parse(sessionStorage.getItem(key)); }
    catch { return null; }
  }

  function remove(key) {
    try { sessionStorage.removeItem(key); }
    catch { storageAvailable = false; }
  }

  function digits(text) {
    return text.replace(/[۰-۹٠-٩]/g, digit => String(digit.charCodeAt(0) & 15));
  }

  // Persian digits start at U+06F0 and Arabic-Indic digits at U+0660.
  function money(text) {
    const clean = digits(text.trim()).replace(/[٬,]/g, "");
    return /^[0-9]{0,18}$/.test(clean) ? BigInt(clean || "0") : null;
  }

  function update() {
    let debit = 0n;
    let credit = 0n;
    let valid = true;
    rows().forEach((row, i) => {
      const account = row.querySelector("[name=line_account]");
      account.setAttribute("aria-label", "حساب ردیف " + (i + 1));
      const removeButton = row.querySelector("button[value^='remove:']");
      removeButton.value = "remove:" + i;
      removeButton.disabled = body.rows.length <= 2;
      const d = money(row.querySelector("[name=line_debit]").value);
      const c = money(row.querySelector("[name=line_credit]").value);
      if (d === null || c === null) valid = false;
      debit += d ?? 0n;
      credit += c ?? 0n;
    });
    totals.dataset.unbalanced = String(valid && debit !== credit);
    totals.querySelector("[data-debit]").textContent = valid ? amountFormat.format(debit) : "—";
    totals.querySelector("[data-credit]").textContent = valid ? amountFormat.format(credit) : "—";
    totals.querySelector("[data-difference]").textContent = valid ? amountFormat.format(debit - credit) : "—";
  }

  function remember() {
    if (!dirty || !storageAvailable) return;
    const draft = {
      timestamp: Date.now(),
      key: value("key").value,
      version: value("version").value,
      date: value("date").value,
      description: value("description").value,
      rows: rows().map(row => fields(row).map(input => input.value)),
    };
    try {
      sessionStorage.setItem(draftKey, JSON.stringify(draft));
      discard.hidden = false;
    } catch { storageAvailable = false; }
  }

  function edited() {
    dirty = true;
    update();
    remember();
  }

  function append(values = [], after = null) {
    if (body.rows.length >= maxRows) return null;
    const row = template.cloneNode(true);
    fields(row).forEach((input, i) => { input.value = values[i] ?? ""; });
    row.querySelector("[data-copy-row]").hidden = false;
    if (after) after.after(row);
    else body.append(row);
    return row;
  }

  function paste() {
    const input = form.querySelector("[data-journal-paste]");
    const data = input.value.split(/\r?\n/).filter(line => line.trim());
    const accountOptions = Array.from(template.querySelector("[name=line_account]").options);
    const parsed = [];
    for (const [i, line] of data.entries()) {
      const cells = line.split("\t");
      const [code, debit, credit, description = ""] = cells.map(cell => cell.trim());
      const account = accountOptions.find(item => item.dataset.code === digits(code).toUpperCase());
      if (!account || cells.length < 3 || cells.length > 4 || money(debit) === null || money(credit) === null ||
          (money(debit) > 0n) === (money(credit) > 0n) || description.length > 200) {
        status.textContent = "کد حساب، مبلغ یا شرح در ردیف " + amountFormat.format(i + 1) + " معتبر نیست.";
        return;
      }
      parsed.push({line_account: account.value, line_debit: debit, line_credit: credit, line_description: description});
    }
    const empty = rows().filter(row => fields(row).every(input =>
      input.name === "line_account" || !input.value || (["line_debit", "line_credit"].includes(input.name) && money(input.value) === 0n)
    ));
    if (!parsed.length || parsed.length + body.rows.length - empty.length > maxRows) {
      status.textContent = "تعداد ردیف‌ها باید بین ۱ و " + amountFormat.format(maxRows) + " باشد.";
      return;
    }
    empty.forEach(row => row.remove());
    const first = parsed.map(line => {
      const row = append();
      fields(row).forEach(input => { if (input.name in line) input.value = line[input.name]; });
      return row;
    })[0];
    while (body.rows.length < 2) append();
    first.querySelector("select").focus();
    input.value = "";
    status.textContent = "ردیف‌ها به سند افزوده شدند.";
    edited();
  }

  const pending = read(scope + "pending");
  if (new URLSearchParams(location.search).has("saved") && pending?.key === form.dataset.draftRecord) {
    remove(pending.draftKey);
    remove(scope + "pending");
  }
  const saved = read(draftKey);
  const canRecover = saved && Date.now() - saved.timestamp < 12 * 60 * 60 * 1000 &&
    saved.version === value("version").value && Array.isArray(saved.rows) && saved.rows.length <= maxRows;
  recover.hidden = !canRecover;
  discard.hidden = !saved;
  recover.addEventListener("click", () => {
    body.replaceChildren();
    saved.rows.forEach(line => append(line));
    value("date").value = saved.date;
    value("description").value = saved.description;
    if (!form.dataset.draftRecord) value("key").value = saved.key;
    recover.hidden = true;
    status.textContent = "نسخهٔ همین تب بازیابی شد.";
    edited();
  });
  discard.addEventListener("click", () => {
    remove(draftKey);
    recover.hidden = true;
    discard.hidden = true;
    status.textContent = "نسخهٔ ذخیره‌شده در این تب کنار گذاشته شد.";
  });
  form.addEventListener("input", event => {
    if (!event.target.closest("[data-journal-tools]")) edited();
  });
  form.addEventListener("change", event => {
    if (!event.target.closest("[data-journal-tools]")) edited();
  });
  body.addEventListener("focusin", event => {
    focusedAccount = event.target.closest("tr")?.querySelector("[name=line_account]") ?? null;
  });
  search.addEventListener("keydown", event => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    const target = focusedAccount?.isConnected ? focusedAccount : body.rows[0].querySelector("[name=line_account]");
    const sought = digits(search.value.trim()).toLowerCase();
    const matches = Array.from(target.options).filter(option => option.dataset.code &&
      (option.dataset.code.toLowerCase() === sought || option.textContent.toLowerCase().includes(sought)));
    const option = matches.find(item => item.dataset.code.toLowerCase() === sought) || (matches.length === 1 ? matches[0] : null);
    if (!sought || !option) {
      status.textContent = matches.length > 1 ? "چند حساب پیدا شد؛ کد دقیق را وارد کنید." : "حساب پیدا نشد.";
      return;
    }
    target.value = option.value;
    status.textContent = "حساب انتخاب شد.";
    target.focus();
    edited();
  });
  form.querySelector("[data-apply-paste]").addEventListener("click", paste);
  form.addEventListener("click", event => {
    const button = event.target.closest("button");
    if (!button) return;
    if (button.value === "add" || button.hasAttribute("data-copy-row")) {
      event.preventDefault();
      const row = button.closest("tr");
      const result = append(row ? fields(row).map(input => input.value) : [], row);
      if (result) {
        result.querySelector("select").focus();
        edited();
      } else status.textContent = "به سقف تعداد ردیف رسیده‌اید.";
    } else if (button.value.startsWith("remove:") && body.rows.length > 2) {
      event.preventDefault();
      button.closest("tr").remove();
      edited();
    } else if (button.value === "calculate") {
      event.preventDefault();
      update();
    }
  });
  form.addEventListener("keydown", event => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      form.requestSubmit(form.querySelector("button[value=save]"));
    }
  });
  form.addEventListener("submit", () => {
    remember();
    try { sessionStorage.setItem(scope + "pending", JSON.stringify({key: value("key").value, draftKey})); }
    catch { storageAvailable = false; }
    dirty = false;
  });
  window.addEventListener("beforeunload", event => {
    if (!dirty) return;
    event.preventDefault();
    event.returnValue = "";
  });
  rows().forEach(row => { row.querySelector("[data-copy-row]").hidden = false; });
  tools.hidden = false;
  totals.hidden = false;
  update();
})();
