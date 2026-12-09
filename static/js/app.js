/* Progressive enhancement: form preservation across language switch, net-proceeds preview, Web Push opt-in, audio read-aloud */
(function () {
  "use strict";

  // 0. Declarative confirmation prompts (CSP-compatible without inline onclick)
  document.addEventListener("click", (e) => {
    const target = e.target && e.target.closest ? e.target.closest("[data-confirm]") : null;
    if (target && !window.confirm(target.dataset.confirm)) {
      e.preventDefault();
    }
  });

  // 1. Preserve draft inputs across mid-form language switches using sessionStorage
  const DRAFT_KEY = "ftm_draft:" + window.location.pathname;
  const draftForms = document.querySelectorAll("form[data-persist-draft]");
  draftForms.forEach((form) => {
    try {
      const saved = JSON.parse(sessionStorage.getItem(DRAFT_KEY) || "null");
      if (saved) {
        Object.keys(saved).forEach((name) => {
          const el = form.elements.namedItem(name);
          if (el && !el.value && el.type !== "hidden" && el.type !== "password") {
            el.value = saved[name];
          }
        });
      }
    } catch (_) {}

    form.addEventListener("input", () => {
      const data = {};
      Array.from(form.elements).forEach((el) => {
        if (el.name && el.type !== "hidden" && el.type !== "password" && el.name !== "csrfmiddlewaretoken") {
          data[el.name] = el.value;
        }
      });
      try { sessionStorage.setItem(DRAFT_KEY, JSON.stringify(data)); } catch (_) {}
    });

    form.addEventListener("submit", () => {
      try { sessionStorage.removeItem(DRAFT_KEY); } catch (_) {}
    });
  });

  // 2. Live transparent offer economics preview (gross - deductions = net)
  document.querySelectorAll("[data-offer-calc]").forEach((form) => {
    const out = form.querySelector("[data-calc-output]");
    if (!out) return;
    const val = (name) => parseFloat((form.elements.namedItem(name) || {}).value || "0") || 0;
    const update = () => {
      const qty = val("quantity");
      const rate = val("rate_rupees");
      const payer = (form.elements.namedItem("transport_payer") || {}).value;
      const transport = payer === "farmer" ? val("transport_cost_rupees") : 0;
      const comm = val("commission_rupees");
      const other = val("other_deductions_rupees");
      const gross = qty * rate;
      const net = gross - transport - comm - other;
      out.textContent = "₹" + gross.toFixed(2) + " gross − ₹" + (transport + comm + other).toFixed(2) + " deductions = ₹" + net.toFixed(2) + " est. net";
    };
    form.addEventListener("input", update);
    update();
  });

  // 3. Optional audio guidance using browser speechSynthesis (no paid API)
  const speakBtn = document.getElementById("ftm-read-aloud");
  if (speakBtn && "speechSynthesis" in window) {
    speakBtn.hidden = false;
    speakBtn.addEventListener("click", () => {
      window.speechSynthesis.cancel();
      const target = document.getElementById("main-content");
      const text = (target ? target.innerText : "").slice(0, 1200);
      const utt = new SpeechSynthesisUtterance(text);
      const lang = document.documentElement.lang || "en";
      utt.lang = lang === "pa" ? "pa-IN" : lang === "hi" ? "hi-IN" : "en-IN";
      window.speechSynthesis.speak(utt);
    });
  }

  // 4. Optional standards-based Web Push registration (in-app inbox always remains active)
  const pushBtn = document.getElementById("ftm-enable-push");
  const pushStatus = document.getElementById("ftm-push-status");
  if (pushBtn) {
    if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
      pushBtn.disabled = true;
      if (pushStatus) pushStatus.textContent = pushBtn.dataset.unsupported || "Browser push is not supported here. In-app notifications remain active.";
    } else {
      pushBtn.addEventListener("click", async () => {
        try {
          const perm = await Notification.requestPermission();
          if (perm !== "granted") {
            if (pushStatus) pushStatus.textContent = pushBtn.dataset.denied || "Permission not granted. You can continue using the in-app inbox.";
            return;
          }
          const reg = await navigator.serviceWorker.register("/sw.js", { scope: "/" });
          const vapidKey = pushBtn.dataset.vapid;
          if (!vapidKey) return;
          const raw = atob(vapidKey.replace(/-/g, "+").replace(/_/g, "/"));
          const keyBytes = Uint8Array.from(raw, (c) => c.charCodeAt(0));
          const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes });
          const csrf = (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || "";
          await fetch("/notifications/push/subscribe/", {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
            body: JSON.stringify(sub.toJSON()),
          });
          if (pushStatus) pushStatus.textContent = pushBtn.dataset.enabled || "Browser notifications enabled.";
        } catch (err) {
          if (pushStatus) pushStatus.textContent = "Could not enable browser push; in-app inbox remains active.";
        }
      });
    }
  }

  // 5. Password recovery completion (reads Supabase hash fragment once, clears URL immediately)
  const resetForm = document.getElementById("ftm-reset-password-form");
  if (resetForm) {
    const statusBox = document.getElementById("ftm-reset-status");
    const submitBtn = document.getElementById("ftm-reset-submit");
    const newPwInput = document.getElementById("id_reset_new_password");
    const confirmPwInput = document.getElementById("id_reset_confirm_password");

    const showStatus = (msg) => {
      if (!statusBox) return;
      statusBox.textContent = msg;
      statusBox.hidden = false;
    };

    const hideStatus = () => {
      if (!statusBox) return;
      statusBox.textContent = "";
      statusBox.hidden = true;
    };

    const rawHash = window.location.hash ? window.location.hash.slice(1) : "";
    const hashParams = new URLSearchParams(rawHash);
    let recoveryToken = (hashParams.get("access_token") || "").trim();
    const tokenType = (hashParams.get("type") || "").trim().toLowerCase();
    const hashError = hashParams.get("error") || hashParams.get("error_description");

    if (window.location.hash) {
      try {
        window.history.replaceState(null, "", window.location.pathname);
      } catch (_) {}
    }

    if (hashError || !recoveryToken || (tokenType && tokenType !== "recovery")) {
      recoveryToken = "";
      if (submitBtn) submitBtn.disabled = true;
      showStatus((statusBox && statusBox.dataset.missingMsg) || "This recovery link is missing or has expired.");
    }

    resetForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      hideStatus();
      if (!recoveryToken) {
        if (submitBtn) submitBtn.disabled = true;
        showStatus((statusBox && statusBox.dataset.missingMsg) || "This recovery link is missing or has expired.");
        return;
      }

      const newPassword = newPwInput ? newPwInput.value : "";
      const confirmPassword = confirmPwInput ? confirmPwInput.value : "";
      if (newPassword.length < 10 || /^\d+$/.test(newPassword)) {
        showStatus((statusBox && statusBox.dataset.weakMsg) || "Password must have at least 10 characters and cannot be only numbers.");
        return;
      }
      if (newPassword !== confirmPassword) {
        showStatus((statusBox && statusBox.dataset.mismatchMsg) || "Passwords do not match.");
        return;
      }

      const tokenToSend = recoveryToken;
      recoveryToken = "";
      if (submitBtn) submitBtn.disabled = true;
      const csrfInput = resetForm.elements.namedItem("csrfmiddlewaretoken");
      const csrf = (csrfInput && csrfInput.value) || (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || "";

      try {
        const resp = await fetch("/auth/reset-password/", {
          method: "POST",
          credentials: "same-origin",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrf,
            "Accept": "application/json",
          },
          body: JSON.stringify({
            recovery_token: tokenToSend,
            new_password: newPassword,
            confirm_password: confirmPassword,
          }),
        });
        const data = await resp.json().catch(() => ({}));
        if (resp.ok && data.ok) {
          window.location.assign(data.redirect || "/auth/login/");
          return;
        }
        showStatus(data.error || (statusBox && statusBox.dataset.networkMsg) || "Could not complete password reset.");
      } catch (_) {
        showStatus((statusBox && statusBox.dataset.networkMsg) || "Could not complete password reset.");
      } finally {
        recoveryToken = "";
        if (newPwInput) newPwInput.value = "";
        if (confirmPwInput) confirmPwInput.value = "";
      }
    });
  }
})();
