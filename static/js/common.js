/* Shared UI utilities for LSB v3.0 */

(function () {
  let toastTimer = null;

  function showToast(message, type = "info") {
    let el = document.getElementById("app-toast");
    if (!el) {
      el = document.createElement("div");
      el.id = "app-toast";
      el.setAttribute("role", "status");
      el.setAttribute("aria-live", "polite");
      document.body.appendChild(el);
    }

    el.textContent = message;
    el.className = `toast toast-${type} show`;

    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.classList.remove("show");
    }, 2800);
  }

  async function copyText(text, successMsg = "تم النسخ بنجاح") {
    if (!text) {
      showToast("لا يوجد نص للنسخ", "error");
      return false;
    }
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
      }
      showToast(successMsg, "success");
      return true;
    } catch (_err) {
      showToast("تعذّر النسخ تلقائيًا، انسخه يدويًا.", "error");
      return false;
    }
  }

  function formatFileSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(2)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function generateClientFernetKey() {
    const bytes = new Uint8Array(32);
    window.crypto.getRandomValues(bytes);
    let binary = "";
    for (let i = 0; i < bytes.length; i += 1) {
      binary += String.fromCharCode(bytes[i]);
    }
    return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_");
  }

  async function fetchFernetKey() {
    try {
      const response = await fetch("/api/generate_key", { cache: "no-store" });
      if (!response.ok) throw new Error("API error");
      const data = await response.json();
      if (data.success && data.key) return data.key;
      throw new Error("Invalid key response");
    } catch (_err) {
      return generateClientFernetKey();
    }
  }

  function setupDropzone(zoneEl, inputEl, onFile) {
    if (!zoneEl || !inputEl) return;

    zoneEl.addEventListener("click", (e) => {
      if (e.target.closest("button, a")) return;
      inputEl.click();
    });

    zoneEl.addEventListener("dragover", (e) => {
      e.preventDefault();
      zoneEl.classList.add("drag-active");
    });

    zoneEl.addEventListener("dragleave", () => {
      zoneEl.classList.remove("drag-active");
    });

    zoneEl.addEventListener("drop", (e) => {
      e.preventDefault();
      zoneEl.classList.remove("drag-active");
      const files = e.dataTransfer && e.dataTransfer.files;
      if (!files || !files.length) return;
      const dt = new DataTransfer();
      dt.items.add(files[0]);
      inputEl.files = dt.files;
      onFile(files[0]);
    });

    inputEl.addEventListener("change", () => {
      if (inputEl.files && inputEl.files[0]) {
        onFile(inputEl.files[0]);
      }
    });
  }

  window.LSB = {
    showToast,
    copyText,
    formatFileSize,
    fetchFernetKey,
    setupDropzone,
  };
})();
