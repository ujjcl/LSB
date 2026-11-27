/* Client-side Key Generator & Browser-Local Key Vault (localStorage only) */

document.addEventListener("DOMContentLoaded", () => {
  const { showToast, copyText, fetchFernetKey } = window.LSB;
  const STORAGE_KEY = "lsb_v3_saved_keys";

  const currentKeyEl = document.getElementById("generated-key");
  const regenBtn = document.getElementById("regen-key-btn");
  const copyCurrentBtn = document.getElementById("copy-generated-btn");
  const saveForm = document.getElementById("save-key-form");
  const labelInput = document.getElementById("key-label-input");
  const searchInput = document.getElementById("keys-search");
  const clearAllBtn = document.getElementById("clear-all-keys");
  const keysListEl = document.getElementById("saved-keys-list");

  function loadKeys() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch (_err) {
      return [];
    }
  }

  function persistKeys(keys) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(keys));
  }

  async function refreshGeneratedKey() {
    regenBtn.disabled = true;
    try {
      currentKeyEl.textContent = await fetchFernetKey();
    } finally {
      regenBtn.disabled = false;
    }
  }

  function renderKeys(filter = "") {
    const allKeys = loadKeys();
    const query = filter.trim().toLowerCase();
    const visible = query
      ? allKeys.filter(
          (item) =>
            (item.label || "").toLowerCase().includes(query) ||
            item.key.toLowerCase().includes(query)
        )
      : allKeys;

    clearAllBtn.classList.toggle("hidden", allKeys.length === 0);
    keysListEl.replaceChildren();

    if (visible.length === 0) {
      const empty = document.createElement("p");
      empty.className = "text-center text-slate-400 py-8 text-sm";
      empty.textContent =
        allKeys.length === 0
          ? "لا توجد مفاتيح محفوظة في هذا المتصفح."
          : "لا توجد نتائج مطابقة للبحث.";
      keysListEl.appendChild(empty);
      return;
    }

    visible.forEach((item) => {
      const row = document.createElement("div");
      row.className =
        "sub-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3";

      const meta = document.createElement("div");
      meta.className = "min-w-0 flex-1 space-y-1";

      const titleRow = document.createElement("div");
      titleRow.className = "flex items-center gap-2 flex-wrap";

      const labelSpan = document.createElement("span");
      labelSpan.className = "font-semibold text-indigo-300 text-sm";
      labelSpan.textContent = item.label || "مفتاح بدون تسمية";

      const dateSpan = document.createElement("span");
      dateSpan.className = "text-xs text-slate-400";
      dateSpan.textContent = item.createdAt;

      titleRow.appendChild(labelSpan);
      titleRow.appendChild(dateSpan);

      const codeEl = document.createElement("code");
      codeEl.className = "ltr-code block text-xs sm:text-sm text-slate-200 break-all";
      codeEl.textContent = item.key;

      meta.appendChild(titleRow);
      meta.appendChild(codeEl);

      const actions = document.createElement("div");
      actions.className = "flex gap-2 shrink-0";

      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "btn-secondary px-3 py-2 rounded-lg text-xs flex items-center gap-1.5";
      copyBtn.innerHTML = '<i class="fas fa-copy"></i><span>نسخ</span>';
      copyBtn.addEventListener("click", () => copyText(item.key, "تم نسخ المفتاح"));

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className =
        "bg-red-900/40 hover:bg-red-800/60 border border-red-700/40 text-red-200 px-3 py-2 rounded-lg text-xs flex items-center gap-1.5";
      delBtn.innerHTML = '<i class="fas fa-trash-alt"></i><span>حذف</span>';
      delBtn.addEventListener("click", () => {
        const updated = loadKeys().filter((k) => k.id !== item.id);
        persistKeys(updated);
        renderKeys(searchInput.value);
        showToast("تم حذف المفتاح من المتصفح", "info");
      });

      actions.appendChild(copyBtn);
      actions.appendChild(delBtn);

      row.appendChild(meta);
      row.appendChild(actions);
      keysListEl.appendChild(row);
    });
  }

  regenBtn.addEventListener("click", refreshGeneratedKey);
  copyCurrentBtn.addEventListener("click", () => {
    copyText(currentKeyEl.textContent.trim(), "تم نسخ المفتاح");
  });

  saveForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const key = currentKeyEl.textContent.trim();
    if (!key) return;

    const keys = loadKeys();
    if (keys.some((item) => item.key === key)) {
      showToast("هذا المفتاح محفوظ بالفعل", "info");
      return;
    }

    keys.unshift({
      id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
      key,
      label: labelInput.value.trim(),
      createdAt: new Date().toLocaleString("ar-SA"),
    });
    persistKeys(keys);
    labelInput.value = "";
    renderKeys(searchInput.value);
    showToast("تم حفظ المفتاح محليًا في متصفحك", "success");
    refreshGeneratedKey();
  });

  searchInput.addEventListener("input", () => renderKeys(searchInput.value));

  clearAllBtn.addEventListener("click", () => {
    if (!window.confirm("هل تريد حذف جميع المفاتيح المحفوظة في هذا المتصفح؟")) return;
    persistKeys([]);
    renderKeys("");
    showToast("تم مسح جميع المفاتيح المحلية", "info");
  });

  refreshGeneratedKey();
  renderKeys();
});
