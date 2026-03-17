const storageKeys = {
  endpoint: "lrag_api_endpoint",
  uploadEndpoint: "lrag_upload_endpoint",
  messages: "lrag_chat_messages",
};

const dom = {
  form: document.querySelector("#chat-form"),
  messages: document.querySelector("#messages"),
  questionInput: document.querySelector("#question-input"),
  sendBtn: document.querySelector("#send-btn"),
  saveSettingsBtn: document.querySelector("#save-settings-btn"),
  apiEndpointInput: document.querySelector("#api-endpoint-input"),
  uploadEndpointInput: document.querySelector("#upload-endpoint-input"),
  fileInput: document.querySelector("#file-input"),
  uploadStatus: document.querySelector("#upload-status"),
  statusText: document.querySelector("#status-text"),
  connectionStatus: document.querySelector("#connection-status"),
  template: document.querySelector("#message-template"),
  // 新组件
  openLoginBtn: document.querySelector("#open-login-btn"),
  loginModal: document.querySelector("#login-modal"),
  openSettingsBtn: document.querySelector("#open-settings-btn"),
  settingsModal: document.querySelector("#settings-modal"),
  closeModalBtns: document.querySelectorAll(".close-modal"),
  suggestions: document.querySelectorAll(".suggestion"),
  newChatBtn: document.querySelector("#new-chat-btn"),
  historyList: document.querySelector("#history-list"),
};

const state = {
  inflight: false,
  messages: [],
};

init();

function init() {
  loadSettings();
  hydrateMessages();
  bindEvents();
  autoResizeInput();
}

function bindEvents() {
  dom.form.addEventListener("submit", onSubmit);
  dom.saveSettingsBtn.addEventListener("click", () => {
    saveSettings();
    dom.settingsModal.classList.add("hidden");
  });

  dom.suggestions.forEach(btn => {
    btn.addEventListener("click", () => {
      dom.questionInput.value = btn.textContent;
      dom.form.requestSubmit();
    });
  });

  dom.openLoginBtn.addEventListener("click", () => dom.loginModal.classList.remove("hidden"));
  dom.openSettingsBtn.addEventListener("click", () => dom.settingsModal.classList.remove("hidden"));
  dom.closeModalBtns.forEach(btn => {
    btn.addEventListener("click", () => {
      dom.loginModal.classList.add("hidden");
      dom.settingsModal.classList.add("hidden");
    });
  });

  dom.fileInput.addEventListener("change", onUploadFile);
  dom.newChatBtn.addEventListener("click", clearChat);

  dom.questionInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      dom.form.requestSubmit();
    }
  });
}

function autoResizeInput() {
  dom.questionInput.addEventListener("input", function() {
    this.style.height = 'auto';
    this.style.height = (this.scrollHeight) + 'px';
  });
}

function loadSettings() {
  const savedEndpoint = localStorage.getItem(storageKeys.endpoint);
  const savedUploadEndpoint = localStorage.getItem(storageKeys.uploadEndpoint);
  if (savedEndpoint) dom.apiEndpointInput.value = savedEndpoint;
  if (savedUploadEndpoint) dom.uploadEndpointInput.value = savedUploadEndpoint;
}

function saveSettings() {
  localStorage.setItem(storageKeys.endpoint, dom.apiEndpointInput.value.trim());
  localStorage.setItem(storageKeys.uploadEndpoint, dom.uploadEndpointInput.value.trim());
  setStatus("success", "配置已保存");
}

function hydrateMessages() {
  const saved = localStorage.getItem(storageKeys.messages);
  if (!saved) return;
  try {
    state.messages = JSON.parse(saved);
    if (state.messages.length > 0) {
      document.querySelector(".welcome-card")?.remove();
      state.messages.forEach(appendMessage);
      updateHistorySidebar();
    }
  } catch (e) { console.error(e); }
}

async function onSubmit(event) {
  event.preventDefault();
  if (state.inflight) return;

  const question = dom.questionInput.value.trim();
  if (!question) return;

  document.querySelector(".welcome-card")?.remove();

  const userMessage = { role: "user", content: question };
  state.messages.push(userMessage);
  appendMessage(userMessage);
  persistMessages();

  dom.questionInput.value = "";
  dom.questionInput.style.height = 'auto';

  setInflight(true);
  setStatus("loading", "正在思考...");

  try {
    const response = await sendChatRequest(question);
    const assistantMessage = {
      role: "assistant",
      content: response.answer,
      citations: response.citations || [],
    };
    state.messages.push(assistantMessage);
    appendMessage(assistantMessage);
    persistMessages();
    updateHistorySidebar();
    setStatus("success", "就绪");
  } catch (error) {
    appendMessage({ role: "assistant", content: `抱歉，请求失败：${error.message}` });
    setStatus("error", "请求错误");
  } finally {
    setInflight(false);
  }
}

async function sendChatRequest(question) {
  const endpoint = dom.apiEndpointInput.value.trim();
  const response = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: question, history: state.messages.slice(-5) }),
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return await response.json();
}

async function onUploadFile() {
  const file = dom.fileInput.files[0];
  if (!file) return;

  dom.uploadStatus.textContent = "正在处理...";
  const formData = new FormData();
  formData.append("file", file);

  try {
    const response = await fetch(dom.uploadEndpointInput.value, {
      method: "POST",
      body: formData,
    });
    if (!response.ok) throw new Error("上传失败");
    dom.uploadStatus.textContent = "已索引 ✅";
    setTimeout(() => dom.uploadStatus.textContent = "支持 PDF/TXT", 3000);
  } catch (e) {
    dom.uploadStatus.textContent = "处理失败 ❌";
  }
}

function appendMessage(message) {
  const fragment = dom.template.content.cloneNode(true);
  const wrapper = fragment.querySelector(".message-wrapper");
  const content = fragment.querySelector(".message-content");
  const avatar = fragment.querySelector(".message-avatar");
  const citationArea = fragment.querySelector(".citation-area");
  const citationList = fragment.querySelector(".citation-list");

  wrapper.classList.add(message.role);
  content.innerText = message.content;

  if (message.role === 'user') {
    avatar.innerText = 'YS';
  }

  if (message.citations?.length > 0) {
    citationArea.classList.remove("hidden");
    message.citations.forEach(c => {
      const li = document.createElement("li");
      li.textContent = `${c.title || '文档'} - ${c.snippet?.slice(0, 50)}...`;
      citationList.appendChild(li);
    });
  }

  dom.messages.appendChild(fragment);
  dom.messages.scrollTop = dom.messages.scrollHeight;
  if (window.lucide) window.lucide.createIcons();
  return dom.messages.lastElementChild;
}

function updateHistorySidebar() {
  const userMessages = state.messages.filter(m => m.role === "user");
  if (userMessages.length === 0) return;

  dom.historyList.innerHTML = '<div class="history-group">最近对话</div>';
  const latest = userMessages.slice(-8).reverse();
  latest.forEach(msg => {
    const div = document.createElement("div");
    div.className = "history-item";
    div.textContent = msg.content;
    dom.historyList.appendChild(div);
  });
}

function clearChat() {
  state.messages = [];
  localStorage.removeItem(storageKeys.messages);
  location.reload();
}

function persistMessages() {
  localStorage.setItem(storageKeys.messages, JSON.stringify(state.messages));
}

function setInflight(value) {
  state.inflight = value;
  dom.sendBtn.disabled = value;
}

function setStatus(kind, text) {
  dom.connectionStatus.className = `status-indicator ${kind}`;
  dom.statusText.textContent = text;
}
