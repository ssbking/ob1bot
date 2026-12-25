const profileSelect = document.querySelector("#profile");
const activeProfileLabel = document.querySelector("#active-profile");
const textInput = document.querySelector("#text");
const previewInput = document.querySelector("#preview");
const statusLabel = document.querySelector("#status");
const captureButton = document.querySelector("#capture");
const prepareButton = document.querySelector("#prepare-handoff");
const copyButton = document.querySelector("#copy-preview");

function setActiveProfile(profile) {
  profileSelect.value = profile;
  activeProfileLabel.textContent = `Active profile: ${profile}`;
}

function sendToWorker(message) {
  return chrome.runtime.sendMessage(message).then((response) => {
    if (!response || response.ok !== true) {
      throw new Error(response?.error || "The local agent did not respond.");
    }
    return response.result;
  });
}

profileSelect.addEventListener("change", async () => {
  const profile = profileSelect.value;
  setActiveProfile(profile);
  try {
    await sendToWorker({ type: "profile.set", profile });
    statusLabel.textContent = `Active profile set to ${profile}.`;
  } catch (error) {
    statusLabel.textContent = error.message;
  }
});

captureButton.addEventListener("click", async () => {
  const profile = profileSelect.value;
  setActiveProfile(profile);
  const text = textInput.value;
  if (!text.trim()) {
    statusLabel.textContent = "Enter text before capturing.";
    return;
  }
  captureButton.disabled = true;
  try {
    const result = await sendToWorker({
      type: "agent.request",
      profile,
      messageType: "capture.create",
      payload: { text, source: "chrome-side-panel" },
    });
    statusLabel.textContent = `Captured locally in ${profile}.`;
  } catch (error) {
    statusLabel.textContent = error.message;
  } finally {
    captureButton.disabled = false;
  }
});

prepareButton.addEventListener("click", async () => {
  const profile = profileSelect.value;
  setActiveProfile(profile);
  const text = textInput.value;
  if (!text.trim()) {
    statusLabel.textContent = "Enter text before preparing a handoff.";
    return;
  }
  prepareButton.disabled = true;
  try {
    const result = await sendToWorker({
      type: "agent.request",
      profile,
      messageType: "handoff.prepare",
      payload: { text },
    });
    previewInput.value = result.preview;
    copyButton.disabled = false;
    statusLabel.textContent = result.approval_required
      ? `Preview prepared for ${profile}; review it before manually copying. Nothing was submitted.`
      : `Public preview prepared for ${profile}. Nothing was submitted.`;
  } catch (error) {
    statusLabel.textContent = error.message;
  } finally {
    prepareButton.disabled = false;
  }
});

copyButton.addEventListener("click", async () => {
  if (!previewInput.value) {
    return;
  }
  try {
    await navigator.clipboard.writeText(previewInput.value);
    statusLabel.textContent = "Preview copied. It has not been submitted.";
  } catch (error) {
    statusLabel.textContent = `Could not copy preview: ${error.message}`;
  }
});

sendToWorker({ type: "profile.get" })
  .then((result) => setActiveProfile(result.profile))
  .catch((error) => {
    statusLabel.textContent = error.message;
  });
