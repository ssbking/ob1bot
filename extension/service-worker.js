const HOST_NAME = "com.pda.agent";
const PROFILES = new Set(["personal", "tiaash"]);
const MESSAGE_TYPES = new Set([
  "profile.register",
  "profile.status",
  "capture.create",
  "task.submit",
  "task.cancel",
  "task.list",
  "approval.respond",
  "handoff.prepare",
  "workflow.resume",
]);

chrome.runtime.onInstalled.addListener(() => {
  chrome.sidePanel
    .setPanelBehavior({ openPanelOnActionClick: true })
    .catch((error) => console.error("Could not enable side panel action:", error));
});

function nativeRequest(profile, messageType, payload = {}) {
  if (!PROFILES.has(profile)) {
    return Promise.reject(new Error("Choose a supported profile."));
  }
  if (!MESSAGE_TYPES.has(messageType) || messageType === "profile.register") {
    return Promise.reject(new Error("Unsupported local-agent operation."));
  }

  const port = chrome.runtime.connectNative(HOST_NAME);
  return new Promise((resolve, reject) => {
    let stage = "register";
    let settled = false;
    const timeout = setTimeout(() => {
      if (!settled) {
        settled = true;
        port.disconnect();
        reject(new Error("The local agent timed out."));
      }
    }, 15000);

    function finish(error, result) {
      if (settled) {
        return;
      }
      settled = true;
      clearTimeout(timeout);
      port.disconnect();
      if (error) {
        reject(error);
      } else {
        resolve(result);
      }
    }

    port.onMessage.addListener((response) => {
      if (!response || response.version !== 1 || response.ok !== true) {
        finish(new Error(response?.error || "The local agent rejected the request."));
        return;
      }
      if (stage === "register") {
        stage = "request";
        port.postMessage({
          ...payload,
          version: 1,
          type: messageType,
        });
        return;
      }
      finish(null, response);
    });

    port.onDisconnect.addListener(() => {
      const reason = chrome.runtime.lastError?.message;
      finish(new Error(reason || "The native messaging host disconnected."));
    });

    port.postMessage({
      version: 1,
      type: "profile.register",
      profile,
    });
  });
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === "profile.get") {
    chrome.storage.local.get({ activeProfile: "personal" }).then(({ activeProfile }) => {
      const profile = PROFILES.has(activeProfile) ? activeProfile : "personal";
      sendResponse({ ok: true, result: { profile } });
    });
    return true;
  }

  if (message?.type === "profile.set") {
    if (!PROFILES.has(message.profile)) {
      sendResponse({ ok: false, error: "Choose a supported profile." });
      return false;
    }
    chrome.storage.local
      .set({ activeProfile: message.profile })
      .then(() => sendResponse({ ok: true, result: { profile: message.profile } }))
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  if (message?.type === "agent.request") {
    nativeRequest(message.profile, message.messageType, message.payload || {})
      .then((response) => sendResponse({ ok: true, result: response.result }))
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  return false;
});
