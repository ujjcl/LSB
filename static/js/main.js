/* Main encrypt/decrypt interactions and live capacity estimator (LSB v3.0) */

document.addEventListener("DOMContentLoaded", () => {
  const { showToast, copyText, formatFileSize, fetchFernetKey, setupDropzone } = window.LSB;

  // --- Tabs ---
  const encryptTab = document.getElementById("encrypt-tab");
  const decryptTab = document.getElementById("decrypt-tab");
  const encryptSection = document.getElementById("encrypt-section");
  const decryptSection = document.getElementById("decrypt-section");

  function switchTab(tab) {
    const isEncrypt = tab === "encrypt";
    encryptSection.classList.toggle("hidden", !isEncrypt);
    decryptSection.classList.toggle("hidden", isEncrypt);
    encryptTab.classList.toggle("active", isEncrypt);
    decryptTab.classList.toggle("active", !isEncrypt);
    encryptTab.setAttribute("aria-selected", String(isEncrypt));
    decryptTab.setAttribute("aria-selected", String(!isEncrypt));
  }

  encryptTab.addEventListener("click", () => switchTab("encrypt"));
  decryptTab.addEventListener("click", () => switchTab("decrypt"));

  // Allow deep-linking to decrypt tab via #decrypt
  if (window.location.hash === "#decrypt") {
    switchTab("decrypt");
  }

  // --- Live Image Capacity Estimator ---
  let maxCiphertextBytes = 0;
  let secretFileByteSize = null;

  const textArea = document.getElementById("secret-text");
  const capacityBox = document.getElementById("capacity-box");
  const capacityLabel = document.getElementById("capacity-label");
  const capacityBar = document.getElementById("capacity-bar");
  const capacityWarn = document.getElementById("capacity-warning");
  const encryptSubmitBtn = document.getElementById("encrypt-submit");

  function estimateFernetBytes(utf8Len) {
    if (utf8Len <= 0) return 0;
    const padded = Math.floor(utf8Len / 16 + 1) * 16;
    const rawToken = 1 + 8 + 16 + padded + 32;
    return Math.ceil(rawToken / 3) * 4;
  }

  function updateCapacityUI() {
    if (!maxCiphertextBytes || !capacityBox) return;
    capacityBox.classList.remove("hidden");

    const plainBytes =
      secretFileByteSize !== null
        ? secretFileByteSize
        : new TextEncoder().encode(textArea.value).length;
    const estCipherBytes = estimateFernetBytes(plainBytes);
    const pct = Math.min(100, (estCipherBytes / maxCiphertextBytes) * 100);
    const overflow = estCipherBytes > maxCiphertextBytes;

    capacityLabel.textContent = `المقدّر بعد التشفير: ${formatFileSize(estCipherBytes)} / السعة المتاحة: ${formatFileSize(maxCiphertextBytes)}`;
    capacityBar.style.width = `${pct.toFixed(1)}%`;
    capacityBar.style.backgroundColor = overflow
      ? "#ef4444"
      : pct > 75
        ? "#f59e0b"
        : "#22c55e";

    capacityWarn.classList.toggle("hidden", !overflow);
    if (encryptSubmitBtn) {
      encryptSubmitBtn.disabled = overflow;
    }
  }

  textArea.addEventListener("input", updateCapacityUI);

  // --- Image Preview & Dropzones ---
  function renderImagePreview(file, prefix) {
    const preview = document.getElementById(`${prefix}-preview`);
    const info = document.getElementById(`${prefix}-file-info`);
    const reader = new FileReader();

    reader.onload = (ev) => {
      const dataUrl = ev.target.result;
      const img = new Image();
      img.onload = () => {
        preview.replaceChildren();
        const imgEl = document.createElement("img");
        imgEl.src = dataUrl;
        imgEl.alt = "معاينة الصورة";
        imgEl.className = "max-h-52 mx-auto rounded-lg object-contain shadow-md";
        preview.appendChild(imgEl);

        info.classList.remove("hidden");
        info.querySelector(".filename").textContent = file.name;
        info.querySelector(".filesize").textContent = formatFileSize(file.size);
        info.querySelector(".dimensions").textContent = `${img.naturalWidth} × ${img.naturalHeight}`;

        if (prefix === "encrypt") {
          maxCiphertextBytes = Math.max(
            0,
            Math.floor((img.naturalWidth * img.naturalHeight * 3) / 8) - 8
          );
          updateCapacityUI();
        }
      };
      img.src = dataUrl;
    };
    reader.readAsDataURL(file);
  }

  setupDropzone(
    document.getElementById("encrypt-dropzone"),
    document.getElementById("encrypt-image"),
    (file) => renderImagePreview(file, "encrypt")
  );

  setupDropzone(
    document.getElementById("decrypt-dropzone"),
    document.getElementById("decrypt-image"),
    (file) => renderImagePreview(file, "decrypt")
  );

  // --- Secret .txt File Dropzone ---
  const secretFileInput = document.getElementById("secret-file");
  const secretFileNameEl = document.getElementById("secret-filename");
  const clearSecretFileBtn = document.getElementById("clear-secret-file");

  function setSecretFileInfo(file) {
    if (!file) {
      secretFileByteSize = null;
      secretFileNameEl.textContent = "";
      clearSecretFileBtn.classList.add("hidden");
    } else {
      secretFileByteSize = file.size;
      secretFileNameEl.textContent = `الملف المختار: ${file.name} (${formatFileSize(file.size)})`;
      clearSecretFileBtn.classList.remove("hidden");
    }
    updateCapacityUI();
  }

  setupDropzone(
    document.getElementById("secret-file-dropzone"),
    secretFileInput,
    setSecretFileInfo
  );

  clearSecretFileBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    secretFileInput.value = "";
    setSecretFileInfo(null);
  });

  // --- Key Controls ---
  const keyInput = document.getElementById("key-input");
  const generateKeyBtn = document.getElementById("generate-key");
  const copyKeyBtn = document.getElementById("copy-key");

  generateKeyBtn.addEventListener("click", async () => {
    generateKeyBtn.disabled = true;
    try {
      const key = await fetchFernetKey();
      keyInput.value = key;
      showToast("تم توليد مفتاح Fernet جديد", "success");
    } finally {
      generateKeyBtn.disabled = false;
    }
  });

  copyKeyBtn.addEventListener("click", () => {
    copyText(keyInput.value.trim(), "تم نسخ المفتاح");
  });

  // Show/hide key toggles
  document.querySelectorAll("[data-toggle-visibility]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = document.getElementById(btn.getAttribute("data-toggle-visibility"));
      if (!target) return;
      const hidden = target.type === "password";
      target.type = hidden ? "text" : "password";
      const icon = btn.querySelector("i");
      if (icon) {
        icon.className = hidden ? "fas fa-eye-slash" : "fas fa-eye";
      }
    });
  });

  // --- Decrypt Form (AJAX + XSS-safe DOM rendering) ---
  const decryptForm = document.getElementById("decrypt-form");
  const decryptResults = document.getElementById("decrypt-results");

  function renderDecryptError(message) {
    decryptResults.replaceChildren();
    const box = document.createElement("div");
    box.className = "bg-red-900/30 border border-red-700/60 p-4 rounded-xl text-red-200";
    box.textContent = message;
    decryptResults.appendChild(box);
  }

  function renderDecryptSuccess(text) {
    decryptResults.replaceChildren();

    const wrapper = document.createElement("div");
    wrapper.className = "sub-card p-5 space-y-4";

    const header = document.createElement("div");
    header.className = "flex flex-wrap items-center justify-between gap-3";

    const title = document.createElement("h3");
    title.className = "text-lg font-bold text-emerald-300";
    title.textContent = "النص المستخرج";
    header.appendChild(title);

    const actions = document.createElement("div");
    actions.className = "flex gap-2";

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "btn-secondary px-3 py-1.5 rounded-lg text-sm flex items-center gap-1.5";
    copyBtn.innerHTML = '<i class="fas fa-copy"></i><span>نسخ</span>';
    copyBtn.addEventListener("click", () => copyText(text, "تم نسخ النص المستخرج"));

    const dlBtn = document.createElement("button");
    dlBtn.type = "button";
    dlBtn.className = "btn-secondary px-3 py-1.5 rounded-lg text-sm flex items-center gap-1.5";
    dlBtn.innerHTML = '<i class="fas fa-download"></i><span>تحميل .txt</span>';
    dlBtn.addEventListener("click", () => {
      const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "extracted_message.txt";
      link.click();
      URL.revokeObjectURL(url);
    });

    actions.appendChild(copyBtn);
    actions.appendChild(dlBtn);
    header.appendChild(actions);

    const pre = document.createElement("pre");
    pre.className =
      "bg-slate-900/80 border border-indigo-400/25 p-4 rounded-lg text-slate-100 whitespace-pre-wrap break-words text-sm leading-relaxed";
    pre.textContent = text; // Safe against XSS

    wrapper.appendChild(header);
    wrapper.appendChild(pre);
    decryptResults.appendChild(wrapper);
  }

  decryptForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const imgInput = document.getElementById("decrypt-image");
    const decryptKeyInput = document.getElementById("decrypt-key-input");
    const submitBtn = decryptForm.querySelector('button[type="submit"]');

    if (!imgInput.files || !imgInput.files[0]) {
      renderDecryptError("يرجى اختيار الصورة المشفّرة أولًا.");
      return;
    }
    if (!decryptKeyInput.value.trim()) {
      renderDecryptError("يرجى إدخال المفتاح السري.");
      return;
    }

    submitBtn.disabled = true;
    submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin ml-2"></i> جارٍ الاستخراج...';

    try {
      const formData = new FormData(decryptForm);
      const response = await fetch("/decrypt", {
        method: "POST",
        body: formData,
      });
      const data = await response.json();

      if (!response.ok || !data.success) {
        renderDecryptError(data.error || `حدث خطأ في الخادم (${response.status}).`);
        return;
      }

      renderDecryptSuccess(data.decrypted_text);
      showToast("تم استخراج النص بنجاح", "success");
    } catch (_err) {
      renderDecryptError("تعذّر الاتصال بالخادم. حاول مرة أخرى.");
    } finally {
      submitBtn.disabled = false;
      submitBtn.innerHTML = '<i class="fas fa-unlock-alt ml-2"></i> استخراج النص';
    }
  });
});
