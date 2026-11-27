/* Share page QR code and link actions (LSB v3.0) */

document.addEventListener("DOMContentLoaded", () => {
  const { showToast, copyText } = window.LSB;

  const shareLinkInput = document.getElementById("share-link-input");
  const copyLinkBtn = document.getElementById("copy-share-link");
  const nativeShareBtn = document.getElementById("native-share-btn");
  const fullscreenBtn = document.getElementById("fullscreen-btn");
  const shareImg = document.getElementById("share-image");
  const qrContainer = document.getElementById("qrcode");
  const downloadQrBtn = document.getElementById("download-qr-btn");

  const pageUrl = shareLinkInput ? shareLinkInput.value : window.location.href;

  if (copyLinkBtn && shareLinkInput) {
    copyLinkBtn.addEventListener("click", () => {
      copyText(shareLinkInput.value, "تم نسخ رابط المشاركة");
    });
  }

  if (nativeShareBtn) {
    nativeShareBtn.addEventListener("click", async () => {
      if (navigator.share) {
        try {
          await navigator.share({
            title: "صورة تحتوي على رسالة مخفية (LSB v3.0)",
            url: pageUrl,
          });
        } catch (_err) {
          // User canceled native share dialog
        }
      } else {
        copyText(pageUrl, "تم نسخ رابط المشاركة");
      }
    });
  }

  if (fullscreenBtn && shareImg) {
    fullscreenBtn.addEventListener("click", () => {
      if (shareImg.requestFullscreen) shareImg.requestFullscreen();
    });
  }

  if (qrContainer && typeof window.QRCode === "function") {
    new window.QRCode(qrContainer, {
      text: pageUrl,
      width: 192,
      height: 192,
      colorDark: "#1e1b4b",
      colorLight: "#ffffff",
      correctLevel: window.QRCode.CorrectLevel.M,
    });
  }

  if (downloadQrBtn) {
    downloadQrBtn.addEventListener("click", () => {
      const canvas = qrContainer && qrContainer.querySelector("canvas");
      if (!canvas) {
        showToast("تعذّر تجهيز رمز QR للتحميل", "error");
        return;
      }
      const link = document.createElement("a");
      link.download = "lsb-share-qr.png";
      link.href = canvas.toDataURL("image/png");
      link.click();
      showToast("تم تحميل رمز QR", "success");
    });
  }
});
