const storageKeys = {
  endpoint: "lrag_api_endpoint",
  uploadEndpoint: "lrag_upload_endpoint",
  messages: "lrag_chat_messages",
  currentFile: "lrag_current_file",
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
  activeDocument: document.querySelector("#active-document"),
  activeDocumentName: document.querySelector("#active-document-name"),
  clearActiveDocumentBtn: document.querySelector("#clear-active-document"),
  statusText: document.querySelector("#status-text"),
  connectionStatus: document.querySelector("#connection-status"),
  template: document.querySelector("#message-template"),
  openLoginBtn: document.querySelector("#open-login-btn"),
  loginModal: document.querySelector("#login-modal"),
  openSettingsBtn: document.querySelector("#open-settings-btn"),
  settingsModal: document.querySelector("#settings-modal"),
  closeModalBtns: document.querySelectorAll(".close-modal"),
  suggestions: document.querySelectorAll(".suggestion"),
  newChatBtn: document.querySelector("#new-chat-btn"),
  historyList: document.querySelector("#history-list"),
  welcomeCard: document.querySelector("#welcome-card"),
  toggleSidebarBtn: document.querySelector("#toggle-sidebar"),
  sidebar: document.querySelector("#sidebar"),
};

const state = {
  inflight: false,
  messages: [],
  currentAssistantMessage: null,
  uploadInflight: false,
  requestController: null,
  loadingBubble: null,
  stopRequested: false,
  activeFile: null,
  speakingMessageId: null,
};

init();

function init() {
  loadSettings();
  hydrateMessages();
  bindEvents();
  autoResizeInput();
  checkApiHealth();
}

function createMessage(role, content, extra = {}) {
  return {
    id: window.crypto?.randomUUID?.() || `msg-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
    role,
    content,
    citations: [],
    suggestions: [],
    feedback: null,
    prompt: null,
    contextFile: null,
    tone: null,
    ...extra,
  };
}

function normalizeMessage(raw, list, index) {
  const previousUser = [...list.slice(0, index)].reverse().find((item) => item.role === "user");
  return {
    id: raw.id || createMessage(raw.role || "assistant", raw.content || "").id,
    role: raw.role || "assistant",
    content: raw.content || "",
    citations: Array.isArray(raw.citations) ? raw.citations : [],
    suggestions: Array.isArray(raw.suggestions) ? raw.suggestions : [],
    feedback: raw.feedback || null,
    prompt: raw.prompt || (raw.role === "assistant" ? previousUser?.content || null : null),
    contextFile: raw.contextFile || null,
    tone: raw.tone || null,
  };
}

function buildAssistantTone(message) {
  if (message.contextFile) return `已结合当前文件《${message.contextFile}》为你梳理重点`;
  const seed = `${message.prompt || message.content}`.toLowerCase();
  if (seed.includes("风险")) return "我先帮你把关键风险点拆开来看";
  if (seed.includes("合同") || seed.includes("协议")) return "我先按合同与合规视角帮你梳理";
  if (seed.includes("数据") || seed.includes("保留") || seed.includes("隐私")) return "我先从数据合规要点帮你拆解";
  return "我先帮你把重点梳理清楚";
}

function buildFollowUpSuggestions(question, answer, currentFile) {
  const seed = `${question} ${answer}`.toLowerCase();
  const suggestions = [];

  if (currentFile) {
    suggestions.push(
      `这份文件里还有哪些高风险点？`,
      `请基于这份文件再帮我提炼一版执行清单`,
      `如果这份文件要对外签署，还建议补哪些条款？`,
    );
  }

  if (seed.includes("数据") || seed.includes("保留") || seed.includes("隐私") || seed.includes("供应商")) {
    suggestions.push(
      "如果超过保留期限还没有销毁，会有什么合规风险？",
      "这类要求应该怎么写进协议里才更稳妥？",
      "你可以再帮我列一个落地执行清单吗？",
    );
  }

  if (seed.includes("合同") || seed.includes("协议") || seed.includes("条款") || seed.includes("签署")) {
    suggestions.push(
      "这类合同里最容易漏掉的条款还有哪些？",
      "如果我要降低风险，最该优先改哪三处？",
      "你可以帮我整理成审查清单吗？",
    );
  }

  if (seed.includes("风险") || seed.includes("违规") || seed.includes("责任") || seed.includes("处罚")) {
    suggestions.push(
      "这些风险里，哪一项最需要优先处理？",
      "如果真的发生争议，证据上要先准备什么？",
      "你可以按轻重缓急帮我排个优先级吗？",
    );
  }

  suggestions.push(
    "你可以再帮我换成更口语一点的解释吗？",
    "如果我是业务负责人，下一步最该做什么？",
    "请你继续往下追问我几个关键信息点",
  );

  return [...new Set(suggestions)].slice(0, 3);
}

function bindEvents() {
  dom.form.addEventListener("submit", onSubmit);
  dom.sendBtn.addEventListener("click", (event) => {
    if (!state.inflight) return;
    event.preventDefault();
    stopGeneration();
  });
  dom.saveSettingsBtn.addEventListener("click", () => {
    saveSettings();
    closeModal(dom.settingsModal);
    showNotification("配置已保存", "success");
  });

  dom.suggestions.forEach((btn, index) => {
    btn.addEventListener("click", () => {
      dom.questionInput.value = extractSuggestionText(btn.textContent);
      highlightSuggestion(btn);
      setTimeout(() => dom.form.requestSubmit(), 200);
    });
  });

  dom.openLoginBtn.addEventListener("click", () => openModal(dom.loginModal));
  dom.openSettingsBtn.addEventListener("click", () => openModal(dom.settingsModal));
  dom.closeModalBtns.forEach(btn => {
    btn.addEventListener("click", () => {
      closeModal(dom.loginModal);
      closeModal(dom.settingsModal);
    });
  });

  // 点击模态框外部关闭
  dom.loginModal.addEventListener("click", (e) => {
    if (e.target === dom.loginModal) closeModal(dom.loginModal);
  });
  dom.settingsModal.addEventListener("click", (e) => {
    if (e.target === dom.settingsModal) closeModal(dom.settingsModal);
  });

  dom.fileInput.addEventListener("change", onUploadFile);
  dom.clearActiveDocumentBtn.addEventListener("click", clearActiveFile);
  dom.newChatBtn.addEventListener("click", clearChat);

  if (dom.toggleSidebarBtn) {
    dom.toggleSidebarBtn.addEventListener("click", toggleSidebar);
  }

  dom.questionInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      dom.form.requestSubmit();
    }
  });

  // ESC 关闭模态框
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeModal(dom.loginModal);
      closeModal(dom.settingsModal);
      closeAllMessageMenus();
    }
  });

  document.addEventListener("click", (event) => {
    if (!event.target.closest(".message-more-wrap")) {
      closeAllMessageMenus();
    }
  });
}

function openModal(modal) {
  modal.classList.remove("hidden");
  document.body.style.overflow = "hidden";
}

function closeModal(modal) {
  modal.classList.add("hidden");
  document.body.style.overflow = "";
}

function toggleSidebar() {
  dom.sidebar.classList.toggle("open");
}

function highlightSuggestion(btn) {
  dom.suggestions.forEach(s => s.style.transform = "");
  btn.style.transform = "scale(1.05)";
  setTimeout(() => {
    btn.style.transform = "";
  }, 200);
}

function extractSuggestionText(text) {
  const parts = text.trim().split(/\s+/);
  return parts.length > 1 ? parts.slice(1).join(" ") : text.trim();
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
  const savedCurrentFile = localStorage.getItem(storageKeys.currentFile);
  dom.apiEndpointInput.value = savedEndpoint || "/api/chat";
  dom.uploadEndpointInput.value = savedUploadEndpoint || "/api/upload";
  if (savedCurrentFile) {
    setActiveFile(savedCurrentFile, { silent: true });
  }
}

function saveSettings() {
  localStorage.setItem(storageKeys.endpoint, dom.apiEndpointInput.value.trim());
  localStorage.setItem(storageKeys.uploadEndpoint, dom.uploadEndpointInput.value.trim());
}

function setActiveFile(filename, options = {}) {
  state.activeFile = filename;
  localStorage.setItem(storageKeys.currentFile, filename);
  dom.activeDocumentName.textContent = filename;
  dom.activeDocument.classList.remove("hidden");
  if (!options.silent) {
    setUploadStatus(`${filename} 已就绪，可直接提问“这个文件讲了什么”`, "success");
  }
  if (window.lucide) window.lucide.createIcons();
}

function clearActiveFile() {
  state.activeFile = null;
  localStorage.removeItem(storageKeys.currentFile);
  dom.activeDocument.classList.add("hidden");
  setUploadStatus("支持 PDF/TXT/MD", "idle");
}

function resolveEndpoint(value, fallbackPath) {
  const trimmed = value.trim();
  if (!trimmed) return fallbackPath;
  if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) return trimmed;
  if (trimmed.startsWith("/")) return trimmed;
  return `/${trimmed}`;
}

function setUploadStatus(text, kind = "idle") {
  dom.uploadStatus.textContent = text;
  dom.uploadStatus.className = `upload-hint ${kind}`.trim();
}

function applyInlineFormatting(text) {
  const fragment = document.createDocumentFragment();

  // 处理行内代码 `code`
  let processed = text.replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>');

  // 处理加粗 **text**
  processed = processed.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

  // 创建临时元素来解析 HTML
  const temp = document.createElement('div');
  temp.innerHTML = processed;

  // 将内容移动到 fragment
  while (temp.firstChild) {
    fragment.appendChild(temp.firstChild);
  }

  return fragment;
}

function renderMessageContent(container, text) {
  container.innerHTML = "";
  container.classList.add("rich-text");

  const normalized = text.replace(/\r\n/g, "\n").trim();
  if (!normalized) return;

  // 首先处理代码块（避免代码块内的内容被其他规则误处理）
  const codeBlocks = [];
  let processedText = normalized.replace(/```(\w*)\n?([\s\S]*?)```/g, (match, lang, code) => {
    const index = codeBlocks.length;
    codeBlocks.push({ lang, code: code.trim() });
    return `\x00CODE_BLOCK_${index}\x00`;
  });

  // 处理行内代码（保护起来）
  const inlineCodes = [];
  processedText = processedText.replace(/`([^`]+)`/g, (match, code) => {
    const index = inlineCodes.length;
    inlineCodes.push(code);
    return `\x00INLINE_CODE_${index}\x00`;
  });

  // 按段落分割
  const blocks = processedText.split(/\n\s*\n/);

  blocks.forEach((block) => {
    const trimmedBlock = block.trim();
    if (!trimmedBlock) return;

    // 恢复行内代码
    const restoreInlineCodes = (str) => {
      return str.replace(/\x00INLINE_CODE_(\d+)\x00/g, (match, index) => {
        return '`' + inlineCodes[parseInt(index)] + '`';
      });
    };

    // 恢复代码块
    const restoreCodeBlocks = (str) => {
      return str.replace(/\x00CODE_BLOCK_(\d+)\x00/g, (match, index) => {
        return '```' + (codeBlocks[parseInt(index)].lang || '') + '\n' + codeBlocks[parseInt(index)].code + '\n```';
      });
    };

    const restoredBlock = restoreCodeBlocks(restoreInlineCodes(trimmedBlock));

    // 检查是否是代码块占位符
    const codeBlockMatch = restoredBlock.match(/^\x00CODE_BLOCK_(\d+)\x00$/);
    if (codeBlockMatch) {
      const { lang, code } = codeBlocks[parseInt(codeBlockMatch[1])];
      const pre = document.createElement("pre");
      pre.className = "code-block";
      if (lang) pre.dataset.lang = lang;
      const codeEl = document.createElement("code");
      codeEl.textContent = code;
      pre.appendChild(codeEl);
      container.appendChild(pre);
      return;
    }

    const lines = restoredBlock.split("\n").map((line) => line.trimEnd()).filter((line) => line !== "");

    if (lines.length === 0) return;

    // 检查是否是分隔线
    if (lines.length === 1 && /^[-*_]{3,}$/.test(lines[0].trim())) {
      const hr = document.createElement("hr");
      hr.className = "divider";
      container.appendChild(hr);
      return;
    }

    // 检查是否是标题 (### 或 ## 或 #)
    const headingMatch = lines[0].match(/^(#{1,3})\s+(.+)$/);
    if (lines.length === 1 && headingMatch) {
      const level = headingMatch[1].length;
      const heading = document.createElement(`h${Math.min(level + 1, 4)}`);
      heading.className = `message-heading level-${level}`;
      heading.appendChild(applyInlineFormatting(headingMatch[2]));
      container.appendChild(heading);
      return;
    }

    // 检查是否是引用块
    const quoteLines = lines.filter((line) => line.startsWith("> "));
    if (quoteLines.length === lines.length && quoteLines.length > 0) {
      const blockquote = document.createElement("blockquote");
      quoteLines.forEach((line, index) => {
        if (index > 0) blockquote.appendChild(document.createElement("br"));
        blockquote.appendChild(applyInlineFormatting(line.slice(2)));
      });
      container.appendChild(blockquote);
      return;
    }

    // 检查是否是无序列表
    const bulletLines = lines.filter((line) => /^[-*•]\s+/.test(line));
    if (bulletLines.length === lines.length && bulletLines.length > 0) {
      const ul = document.createElement("ul");
      lines.forEach((line) => {
        const li = document.createElement("li");
        li.appendChild(applyInlineFormatting(line.replace(/^[-*•]\s+/, "")));
        ul.appendChild(li);
      });
      container.appendChild(ul);
      return;
    }

    // 检查是否是有序列表
    const numberedLines = lines.filter((line) => /^\d+\.\s+/.test(line));
    if (numberedLines.length === lines.length && numberedLines.length > 0) {
      const ol = document.createElement("ol");
      lines.forEach((line) => {
        const li = document.createElement("li");
        li.appendChild(applyInlineFormatting(line.replace(/^\d+\.\s+/, "")));
        ol.appendChild(li);
      });
      container.appendChild(ol);
      return;
    }

    // 检查是否是小标题行（以：或：结尾的短行）
    if (lines.length === 1 && /[:：]$/.test(lines[0]) && lines[0].length <= 20) {
      const heading = document.createElement("p");
      heading.className = "message-heading";
      heading.appendChild(applyInlineFormatting(lines[0]));
      container.appendChild(heading);
      return;
    }

    // 普通段落
    const paragraph = document.createElement("p");
    lines.forEach((line, index) => {
      if (index > 0) paragraph.appendChild(document.createElement("br"));
      paragraph.appendChild(applyInlineFormatting(line));
    });
    container.appendChild(paragraph);
  });
}

function getMessageById(messageId) {
  return state.messages.find((item) => item.id === messageId);
}

function persistAndRefreshMessage(messageId) {
  persistMessages();
  const wrapper = dom.messages.querySelector(`[data-message-id="${messageId}"]`);
  const message = getMessageById(messageId);
  if (wrapper && message) {
    renderAssistantChrome(wrapper, message);
  }
}

function findPromptForMessage(message) {
  if (message.prompt) return message.prompt;
  const index = state.messages.findIndex((item) => item.id === message.id);
  if (index <= 0) return null;
  for (let i = index - 1; i >= 0; i -= 1) {
    if (state.messages[i].role === "user") return state.messages[i].content;
  }
  return null;
}

function closeAllMessageMenus() {
  dom.messages.querySelectorAll(".message-more-menu").forEach((menu) => menu.classList.add("hidden"));
}

function createActionButton({ icon, label, action, active = false, title = label }) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `message-action-btn${active ? " active" : ""}`;
  button.dataset.action = action;
  button.title = title;
  button.innerHTML = `<i data-lucide="${icon}" size="14"></i><span>${label}</span>`;
  return button;
}

async function copyMessageContent(message) {
  try {
    await navigator.clipboard.writeText(message.content || "");
    showNotification("回答内容已复制", "success");
  } catch (error) {
    showNotification("复制失败，请检查浏览器权限", "error");
  }
}

function regenerateMessage(message) {
  const prompt = findPromptForMessage(message);
  if (!prompt) {
    showNotification("暂时找不到这条回答对应的问题", "error");
    return;
  }
  dom.questionInput.value = prompt;
  dom.questionInput.focus();
  dom.form.requestSubmit();
}

function toggleMessageFeedback(messageId, value) {
  const message = getMessageById(messageId);
  if (!message) return;
  message.feedback = message.feedback === value ? null : value;
  persistAndRefreshMessage(messageId);
}

function stopSpeechPlayback() {
  if (!window.speechSynthesis) return;
  window.speechSynthesis.cancel();
  const previousId = state.speakingMessageId;
  state.speakingMessageId = null;
  if (previousId) persistAndRefreshMessage(previousId);
}

function toggleSpeechPlayback(message) {
  if (!("speechSynthesis" in window)) {
    showNotification("当前浏览器暂不支持朗读", "error");
    return;
  }

  if (state.speakingMessageId === message.id) {
    stopSpeechPlayback();
    return;
  }

  stopSpeechPlayback();

  const utterance = new SpeechSynthesisUtterance(message.content || "");
  utterance.lang = "zh-CN";
  utterance.rate = 1;
  utterance.onend = () => {
    const previousId = state.speakingMessageId;
    state.speakingMessageId = null;
    if (previousId) persistAndRefreshMessage(previousId);
  };
  utterance.onerror = () => {
    const previousId = state.speakingMessageId;
    state.speakingMessageId = null;
    if (previousId) persistAndRefreshMessage(previousId);
    showNotification("朗读失败，请稍后重试", "error");
  };

  state.speakingMessageId = message.id;
  persistAndRefreshMessage(message.id);
  window.speechSynthesis.speak(utterance);
}

async function shareMessageContent(message) {
  const prompt = findPromptForMessage(message);
  const text = `${prompt ? `问题：${prompt}\n\n` : ""}${message.content || ""}`;
  try {
    if (navigator.share) {
      await navigator.share({
        title: "LRAG 法律合规助手",
        text,
      });
    } else {
      await navigator.clipboard.writeText(text);
      showNotification("已复制分享内容", "success");
    }
  } catch (error) {
    if (error?.name !== "AbortError") {
      showNotification("转发失败，请稍后再试", "error");
    }
  }
}

function focusForFollowUp(message) {
  const nextQuestion = message.suggestions?.[0] || "请基于上一条回答继续展开说明。";
  dom.questionInput.value = nextQuestion;
  dom.questionInput.focus();
  dom.questionInput.dispatchEvent(new Event("input"));
  showNotification("已帮你准备好追问内容", "success");
}

function removeMessage(messageId) {
  state.messages = state.messages.filter((item) => item.id !== messageId);
  persistMessages();
  const wrapper = dom.messages.querySelector(`[data-message-id="${messageId}"]`);
  wrapper?.remove();
  if (state.messages.length === 0 && dom.welcomeCard) {
    dom.welcomeCard.style.display = "";
    dom.welcomeCard.style.opacity = "1";
    dom.welcomeCard.style.transform = "";
  }
}

function prefillFeedbackForMessage() {
  dom.questionInput.value = "我想反馈上一条回答的问题：";
  dom.questionInput.focus();
  dom.questionInput.dispatchEvent(new Event("input"));
}

function renderAssistantChrome(wrapper, message) {
  const head = wrapper.querySelector(".message-head");
  const note = wrapper.querySelector(".assistant-note");
  const actions = wrapper.querySelector(".message-actions");
  const followupPanel = wrapper.querySelector(".followup-panel");
  const followupList = wrapper.querySelector(".followup-list");

  if (message.role !== "assistant") return;

  head.classList.remove("hidden");
  note.textContent = message.tone || buildAssistantTone(message);

  actions.innerHTML = "";
  if (!message.content) {
    actions.classList.add("hidden");
  } else {
    actions.classList.remove("hidden");

    const prompt = findPromptForMessage(message);
    const buttonConfigs = [
      { icon: "copy", label: "复制", action: "copy", title: "复制这条回答" },
      { icon: "rotate-ccw", label: "重答", action: "regenerate", title: "基于同一问题重新生成" },
      {
        icon: state.speakingMessageId === message.id ? "square" : "volume-2",
        label: state.speakingMessageId === message.id ? "停止" : "朗读",
        action: "speak",
        title: state.speakingMessageId === message.id ? "停止朗读" : "朗读这条回答",
      },
      { icon: "forward", label: "转发", action: "share", title: "转发或分享这条回答" },
      { icon: "thumbs-up", label: "赞", action: "like", active: message.feedback === "up" },
      { icon: "thumbs-down", label: "踩", action: "dislike", active: message.feedback === "down" },
    ];

    buttonConfigs.forEach((config) => {
      const button = createActionButton(config);
      if (config.action === "regenerate" && !prompt) {
        button.disabled = true;
      }
      button.addEventListener("click", async () => {
        if (config.action === "copy") await copyMessageContent(message);
        if (config.action === "regenerate") regenerateMessage(message);
        if (config.action === "speak") toggleSpeechPlayback(message);
        if (config.action === "share") await shareMessageContent(message);
        if (config.action === "like") toggleMessageFeedback(message.id, "up");
        if (config.action === "dislike") toggleMessageFeedback(message.id, "down");
      });
      actions.appendChild(button);
    });

    const moreWrap = document.createElement("div");
    moreWrap.className = "message-more-wrap";
    const moreButton = createActionButton({
      icon: "ellipsis",
      label: "更多",
      action: "more",
      title: "更多操作",
    });
    const menu = document.createElement("div");
    menu.className = "message-more-menu hidden";
    menu.innerHTML = `
      <button type="button" class="menu-item" data-menu-action="followup"><i data-lucide="corner-down-left" size="14"></i><span>追问</span></button>
      <button type="button" class="menu-item" data-menu-action="delete"><i data-lucide="trash-2" size="14"></i><span>删除</span></button>
      <button type="button" class="menu-item" data-menu-action="report"><i data-lucide="flag" size="14"></i><span>反馈与举报</span></button>
    `;

    moreButton.addEventListener("click", (event) => {
      event.stopPropagation();
      const isHidden = menu.classList.contains("hidden");
      closeAllMessageMenus();
      if (isHidden) menu.classList.remove("hidden");
    });

    menu.querySelectorAll(".menu-item").forEach((item) => {
      item.addEventListener("click", () => {
        const action = item.dataset.menuAction;
        closeAllMessageMenus();
        if (action === "followup") focusForFollowUp(message);
        if (action === "delete") removeMessage(message.id);
        if (action === "report") {
          prefillFeedbackForMessage();
          showNotification("你可以直接补充反馈内容，我们会继续改进", "info");
        }
      });
    });

    moreWrap.appendChild(moreButton);
    moreWrap.appendChild(menu);
    actions.appendChild(moreWrap);
  }

  followupList.innerHTML = "";
  if (!message.content || !message.suggestions?.length) {
    followupPanel.classList.add("hidden");
  } else {
    followupPanel.classList.remove("hidden");
    message.suggestions.forEach((suggestion) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "followup-chip";
      button.innerHTML = `<i data-lucide="corner-down-left" size="14"></i><span>${suggestion}</span>`;
      button.addEventListener("click", () => {
        dom.questionInput.value = suggestion;
        dom.questionInput.focus();
        dom.questionInput.dispatchEvent(new Event("input"));
        dom.form.requestSubmit();
      });
      followupList.appendChild(button);
    });
  }

  if (window.lucide) window.lucide.createIcons();
}

function showNotification(message, type = "info") {
  const notification = document.createElement("div");
  notification.style.cssText = `
    position: fixed;
    top: 20px;
    right: 20px;
    padding: 12px 24px;
    background: ${type === "success" ? "#10B981" : type === "error" ? "#EF4444" : "#3B82F6"};
    color: white;
    border-radius: 12px;
    box-shadow: 0 10px 40px rgba(0,0,0,0.2);
    z-index: 10000;
    font-weight: 500;
    animation: slideInRight 0.3s ease;
  `;
  notification.textContent = message;
  document.body.appendChild(notification);

  setTimeout(() => {
    notification.style.animation = "slideOutRight 0.3s ease forwards";
    setTimeout(() => notification.remove(), 300);
  }, 3000);
}

function hydrateMessages() {
  const saved = localStorage.getItem(storageKeys.messages);
  if (!saved) return;
  try {
    const parsed = JSON.parse(saved);
    state.messages = parsed.map((item, index) => normalizeMessage(item, parsed, index));
    if (state.messages.length > 0 && dom.welcomeCard) {
      dom.welcomeCard.style.display = "none";
      state.messages.forEach((msg, index) => {
        setTimeout(() => appendMessage(msg), index * 100);
      });
      updateHistorySidebar();
    }
  } catch (e) { console.error(e); }
}

async function onSubmit(event) {
  event.preventDefault();
  if (state.inflight) return;

  const question = dom.questionInput.value.trim();
  if (!question) return;

  // 隐藏欢迎卡片
  if (dom.welcomeCard) {
    dom.welcomeCard.style.opacity = "0";
    dom.welcomeCard.style.transform = "translateY(-20px)";
    setTimeout(() => dom.welcomeCard.style.display = "none", 300);
  }

  const userMessage = createMessage("user", question);
  state.messages.push(userMessage);
  appendMessage(userMessage);
  persistMessages();

  dom.questionInput.value = "";
  dom.questionInput.style.height = 'auto';

  state.stopRequested = false;
  setInflight(true);
  setStatus("loading", "正在思考...");

  // 显示加载中的气泡
  const loadingBubble = appendLoadingBubble();
  state.loadingBubble = loadingBubble;

  try {
    const response = await sendChatRequest(question);
    if (state.stopRequested) return;

    // 移除加载气泡，创建新的助手消息
    if (state.loadingBubble) {
      state.loadingBubble.remove();
      state.loadingBubble = null;
    }

    const assistantMessage = createMessage("assistant", "", {
      citations: response.citations || [],
      prompt: question,
      contextFile: state.activeFile,
      tone: buildAssistantTone({ prompt: question, contextFile: state.activeFile }),
      suggestions: buildFollowUpSuggestions(question, response.answer, state.activeFile),
    });
    state.messages.push(assistantMessage);

    // 流式显示回答
    const stopped = await streamResponse(response.answer, assistantMessage);

    persistMessages();
    updateHistorySidebar();
    setStatus(stopped ? "idle" : "success", stopped ? "已停止" : "就绪");
  } catch (error) {
    if (state.loadingBubble) {
      state.loadingBubble.remove();
      state.loadingBubble = null;
    }
    if (error.message === "已停止生成") {
      setStatus("idle", "已停止");
      return;
    }
    const errorMessage = createMessage("assistant", `抱歉，请求失败：${error.message}`, {
      prompt: question,
      tone: "这次响应没有顺利完成，我先把问题留在这里",
    });
    state.messages.push(errorMessage);
    appendMessage(errorMessage);
    persistMessages();
    setStatus("error", "请求错误");
    showNotification("请求失败: " + error.message, "error");
  } finally {
    setInflight(false);
    state.requestController = null;
    state.loadingBubble = null;
  }
}

async function streamResponse(fullText, messageObj) {
  const wrapper = appendMessage({
    role: "assistant",
    content: "",
    citations: messageObj.citations,
  });

  const content = wrapper.querySelector(".message-content");
  content.classList.add("streaming");

  // 流式显示文字
  let currentText = "";
  const chars = fullText.split("");

  for (let i = 0; i < chars.length; i++) {
    if (state.stopRequested) {
      break;
    }
    currentText += chars[i];
    content.textContent = currentText;

    // 滚动到底部
    dom.messages.scrollTop = dom.messages.scrollHeight;

    // 控制打字速度
    const delay = chars[i] === ' ' ? 20 : 15;
    await sleep(delay);

    // 每20个字符暂停一下，模拟思考效果
    if (i > 0 && i % 20 === 0) {
      await sleep(50);
    }
  }

  content.classList.remove("streaming");

  // 更新消息对象
  messageObj.content = currentText;
  renderMessageContent(content, currentText);
  renderAssistantChrome(wrapper, messageObj);
  persistMessages();
  return state.stopRequested;
}

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

async function sendChatRequest(question) {
  const endpoint = resolveEndpoint(dom.apiEndpointInput.value, "/api/chat");
  const controller = new AbortController();
  state.requestController = controller;
  const timeoutId = setTimeout(() => controller.abort(), 120000);

  try {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: question,
        history: state.messages.slice(-5),
        current_file: state.activeFile,
      }),
      signal: controller.signal,
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || `HTTP ${response.status}`);
    }
    return await response.json();
  } catch (error) {
    if (error.name === 'AbortError') {
      throw new Error(state.stopRequested ? '已停止生成' : '请求超时');
    }
    throw error;
  } finally {
    clearTimeout(timeoutId);
  }
}

async function onUploadFile() {
  const file = dom.fileInput.files[0];
  if (!file || state.uploadInflight) return;

  const uploadEndpoint = resolveEndpoint(dom.uploadEndpointInput.value, "/api/upload");

  state.uploadInflight = true;
  setUploadStatus(`正在上传 ${file.name}...`, "loading");

  const formData = new FormData();
  formData.append("file", file);

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 120000);

    const response = await fetch(uploadEndpoint, {
      method: "POST",
      body: formData,
      signal: controller.signal,
    });
    clearTimeout(timeoutId);

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || `HTTP ${response.status}`);
    }
    const data = await response.json();

    setActiveFile(data.filename);
    showNotification(`"${data.filename}" 已成功索引`, "success");
  } catch (e) {
    setUploadStatus(`上传失败：${e.name === 'AbortError' ? '处理超时' : e.message}`, "error");
    showNotification("上传失败: " + (e.name === 'AbortError' ? '处理超时' : e.message), "error");
    console.error('Upload error:', e);
  } finally {
    state.uploadInflight = false;
    dom.fileInput.value = '';
  }
}

function appendMessage(message) {
  const fragment = dom.template.content.cloneNode(true);
  const wrapper = fragment.querySelector(".message-wrapper");
  const head = fragment.querySelector(".message-head");
  const note = fragment.querySelector(".assistant-note");
  const content = fragment.querySelector(".message-content");
  const actions = fragment.querySelector(".message-actions");
  const followupPanel = fragment.querySelector(".followup-panel");
  const avatar = fragment.querySelector(".message-avatar");
  const citationArea = fragment.querySelector(".citation-area");

  wrapper.dataset.messageId = message.id;
  wrapper.classList.add(message.role);
  if (message.role === "assistant") {
    head.classList.remove("hidden");
    note.textContent = message.tone || buildAssistantTone(message);
    renderMessageContent(content, message.content || "");
  } else {
    content.textContent = message.content || "";
    head.classList.add("hidden");
    actions.classList.add("hidden");
    followupPanel.classList.add("hidden");
  }

  if (message.role === 'user') {
    avatar.textContent = '你';
  } else {
    avatar.innerHTML = '<i data-lucide="sparkles" size="16"></i>';
    renderAssistantChrome(wrapper, message);
  }
  citationArea.classList.add("hidden");

  dom.messages.appendChild(fragment);
  dom.messages.scrollTop = dom.messages.scrollHeight;

  if (window.lucide) window.lucide.createIcons();

  return wrapper;
}

function appendLoadingBubble() {
  const wrapper = document.createElement('div');
  wrapper.className = 'message-wrapper assistant loading-bubble';
  wrapper.innerHTML = `
    <div class="message-avatar">🤖</div>
    <div class="message-body">
      <div class="loading-dots">
        <span></span><span></span><span></span>
      </div>
    </div>
  `;
  dom.messages.appendChild(wrapper);
  dom.messages.scrollTop = dom.messages.scrollHeight;
  return wrapper;
}

function updateHistorySidebar() {
  const userMessages = state.messages.filter(m => m.role === "user");
  if (userMessages.length === 0) return;

  dom.historyList.innerHTML = '<div class="history-group">最近对话</div>';
  const latest = userMessages.slice(-8).reverse();

  latest.forEach((msg, index) => {
    const div = document.createElement("div");
    div.className = "history-item";
    div.textContent = msg.content;
    div.style.animationDelay = `${index * 0.05}s`;
    div.addEventListener("click", () => {
      dom.questionInput.value = msg.content;
      dom.questionInput.focus();
    });
    dom.historyList.appendChild(div);
  });
}

function clearChat() {
  stopSpeechPlayback();
  closeAllMessageMenus();
  state.messages = [];
  localStorage.removeItem(storageKeys.messages);

  // 清空消息区域但保留欢迎卡片
  const children = Array.from(dom.messages.children);
  children.forEach(child => {
    if (!child.classList.contains('welcome-card')) {
      child.style.opacity = '0';
      child.style.transform = 'translateY(10px)';
      setTimeout(() => child.remove(), 300);
    }
  });

  // 显示欢迎卡片
  if (dom.welcomeCard) {
    dom.welcomeCard.style.display = "";
    setTimeout(() => {
      dom.welcomeCard.style.opacity = "1";
      dom.welcomeCard.style.transform = "";
    }, 50);
  }

  showNotification("已开启新对话", "success");
}

function persistMessages() {
  localStorage.setItem(storageKeys.messages, JSON.stringify(state.messages));
}

function setInflight(value) {
  state.inflight = value;
  if (value) {
    dom.sendBtn.classList.add("stop-mode");
    dom.sendBtn.title = "停止生成";
    dom.sendBtn.innerHTML = '<span class="stop-icon"></span>';
  } else {
    dom.sendBtn.classList.remove("stop-mode");
    dom.sendBtn.title = "发送";
    dom.sendBtn.innerHTML = '<i data-lucide="send"></i>';
    if (window.lucide) window.lucide.createIcons();
  }
}

function stopGeneration() {
  if (!state.inflight) return;
  state.stopRequested = true;
  if (state.requestController) {
    state.requestController.abort();
  }
}

function setStatus(kind, text) {
  dom.connectionStatus.className = `status-indicator ${kind}`;
  dom.statusText.textContent = text;
}

async function checkApiHealth() {
  const endpoint = resolveEndpoint(dom.apiEndpointInput.value, "/api/chat").replace('/api/chat', '/api/health');
  try {
    const response = await fetch(endpoint, { method: 'GET', signal: AbortSignal.timeout(5000) });
    if (response.ok) {
      setStatus("success", "已连接");
    }
  } catch (e) {
    setStatus("idle", "就绪");
  }
}

// 添加全局动画样式
const styleSheet = document.createElement("style");
styleSheet.textContent = `
  @keyframes spin {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
  }
  @keyframes slideInRight {
    from { transform: translateX(100px); opacity: 0; }
    to { transform: translateX(0); opacity: 1; }
  }
  @keyframes slideOutRight {
    from { transform: translateX(0); opacity: 1; }
    to { transform: translateX(100px); opacity: 0; }
  }
`;
document.head.appendChild(styleSheet);
