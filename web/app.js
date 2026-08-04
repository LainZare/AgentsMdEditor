let state = {
  common_config: "",
  agents: [],
  selectedIndex: "common" // "common" 或数字索引 0, 1, 2...
};

let isSaving = false;
let isCorruptedState = false;
let isCommonPreviewExpanded = false; // 默认折叠

// DOM 元素引用
const navCommon = document.getElementById("nav-common");
const agentListEl = document.getElementById("agent-list");
const itemTitle = document.getElementById("item-title");
const itemTitleInput = document.getElementById("item-title-input");
const syncControl = document.getElementById("sync-control");
const headerSyncToggle = document.getElementById("header-sync-toggle");
const filePathEl = document.getElementById("file-path");
const syncStatusBadge = document.getElementById("sync-status-badge");
const editorWrapper = document.getElementById("editor-wrapper");
const commonPreviewContainer = document.getElementById("common-preview-container");
const commonPreviewBody = document.getElementById("common-preview-body");
const commonPreviewTextarea = document.getElementById("common-preview-textarea");
const textarea = document.getElementById("editor-textarea");
const statusText = document.getElementById("status-text");

// 确保 DOM 加载后运行
document.addEventListener("DOMContentLoaded", () => {
  if (window.pywebview) {
    initApp();
  } else {
    window.addEventListener("pywebviewready", initApp);
  }
});

async function initApp() {
  try {
    const data = await window.pywebview.api.load_config();
    if (data) {
      if (data.corrupted) {
        isCorruptedState = true;
        showStatus("错误：" + data.message, true);
        alert(`【配置文件损坏警告】\n${data.message}\n\n为保护您的原有数据，已禁用保存功能。请检查 config.json 文件格式或还原备份。`);
        textarea.disabled = true;
        disableAllButtons();
        return;
      }

      state.common_config = data.common_config || "";
      state.agents = data.agents || [];

      if (!data.writable) {
        showStatus("警告：当前目录不可写，保存操作可能失败", true);
      }
    }
  } catch (err) {
    showStatus("加载配置失败: " + err, true);
    return;
  }
  
  bindEvents();
  render();
}

function disableAllButtons() {
  const buttons = document.querySelectorAll("button, input[type='checkbox']");
  buttons.forEach(b => b.disabled = true);
}

function bindEvents() {
  // 快捷键 Ctrl+S / Cmd+S 保存
  window.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
      e.preventDefault();
      saveAll();
    }
  });

  // 标题修改
  itemTitle.addEventListener("click", () => {
    if (typeof state.selectedIndex === "number" && !isCorruptedState) {
      startRenamingAgent();
    }
  });

  itemTitleInput.addEventListener("blur", finishRenamingAgent);
  itemTitleInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      finishRenamingAgent();
    }
  });
}

function saveCurrentTextareaToState() {
  if (isCorruptedState) return;

  if (state.selectedIndex === "common") {
    state.common_config = textarea.value;
  } else if (typeof state.selectedIndex === "number" && state.agents[state.selectedIndex]) {
    state.agents[state.selectedIndex].specific_config = textarea.value;
  }
}

function render() {
  renderSidebar();
  renderEditor();
}

function renderSidebar() {
  if (state.selectedIndex === "common") {
    navCommon.classList.add("active");
  } else {
    navCommon.classList.remove("active");
  }

  agentListEl.innerHTML = "";
  state.agents.forEach((agent, index) => {
    const item = document.createElement("div");
    item.className = `agent-item ${state.selectedIndex === index ? "active" : ""}`;
    item.onclick = () => selectItem(index);

    const isChecked = agent.sync_enabled ? "checked" : "";

    item.innerHTML = `
      <div class="agent-info">
        <label class="toggle-switch" onclick="event.stopPropagation()">
          <input type="checkbox" ${isChecked} ${isCorruptedState ? "disabled" : ""} onchange="toggleAgentSync(${index}, this.checked)">
          <span class="slider"></span>
        </label>
        <span class="agent-name" title="${escapeHtml(agent.name)}">${escapeHtml(agent.name)}</span>
      </div>
      <div class="agent-actions">
        <button class="btn-icon" title="移除 Agent" ${isCorruptedState ? "disabled" : ""} onclick="removeAgent(${index}, event)">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="3 6 5 6 21 6"></polyline>
            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
          </svg>
        </button>
      </div>
    `;

    agentListEl.appendChild(item);
  });
}

function renderEditor() {
  if (state.selectedIndex === "common") {
    itemTitle.textContent = "通用配置";
    itemTitle.style.cursor = "default";
    itemTitle.classList.remove("hidden");
    itemTitleInput.classList.add("hidden");

    syncControl.classList.add("hidden");
    filePathEl.textContent = "全局通用设置 (保存在 config.json，同步写入已开启同步的 AGENTS.md 顶部)";
    
    syncStatusBadge.classList.add("hidden");
    commonPreviewContainer.classList.add("hidden");
    editorWrapper.classList.remove("with-preview");
    textarea.value = state.common_config;
  } else if (typeof state.selectedIndex === "number" && state.agents[state.selectedIndex]) {
    const agent = state.agents[state.selectedIndex];
    
    itemTitle.textContent = agent.name;
    itemTitle.style.cursor = isCorruptedState ? "default" : "pointer";
    itemTitle.title = isCorruptedState ? "" : "点击可修改名称";
    itemTitle.classList.remove("hidden");
    itemTitleInput.classList.add("hidden");

    syncControl.classList.remove("hidden");
    headerSyncToggle.checked = agent.sync_enabled;
    headerSyncToggle.disabled = isCorruptedState;

    filePathEl.textContent = agent.path;

    syncStatusBadge.classList.remove("hidden");
    if (agent.sync_enabled) {
      syncStatusBadge.textContent = "通用配置 + 独有配置";
      syncStatusBadge.className = "sync-badge active";

      // 开启同步时显示通用配置只读折叠卡片
      commonPreviewContainer.classList.remove("hidden");
      editorWrapper.classList.add("with-preview");
      commonPreviewTextarea.value = state.common_config || "";

      if (isCommonPreviewExpanded) {
        commonPreviewContainer.classList.add("expanded");
        commonPreviewBody.classList.remove("hidden");
      } else {
        commonPreviewContainer.classList.remove("expanded");
        commonPreviewBody.classList.add("hidden");
      }
    } else {
      syncStatusBadge.textContent = "仅独有配置";
      syncStatusBadge.className = "sync-badge inactive";

      commonPreviewContainer.classList.add("hidden");
      editorWrapper.classList.remove("with-preview");
    }

    textarea.value = agent.specific_config || "";
  }
}

function toggleCommonPreview() {
  isCommonPreviewExpanded = !isCommonPreviewExpanded;
  renderEditor();
}

function selectItem(index) {
  if (state.selectedIndex === index) return;
  saveCurrentTextareaToState();
  state.selectedIndex = index;
  render();
}

function toggleAgentSync(index, enabled) {
  if (isCorruptedState) return;
  if (state.agents[index]) {
    state.agents[index].sync_enabled = enabled;
    if (state.selectedIndex === index) {
      headerSyncToggle.checked = enabled;
    }
    renderSidebar();
    if (state.selectedIndex === index) {
      renderEditor();
    }
  }
}

function handleHeaderSyncToggle(checkbox) {
  if (typeof state.selectedIndex === "number" && state.agents[state.selectedIndex]) {
    toggleAgentSync(state.selectedIndex, checkbox.checked);
  }
}

function startRenamingAgent() {
  if (isCorruptedState) return;
  if (typeof state.selectedIndex === "number" && state.agents[state.selectedIndex]) {
    const agent = state.agents[state.selectedIndex];
    itemTitleInput.value = agent.name;
    itemTitle.classList.add("hidden");
    itemTitleInput.classList.remove("hidden");
    itemTitleInput.focus();
    itemTitleInput.select();
  }
}

function finishRenamingAgent() {
  if (typeof state.selectedIndex === "number" && state.agents[state.selectedIndex]) {
    const newName = itemTitleInput.value.trim();
    if (newName) {
      state.agents[state.selectedIndex].name = newName;
    }
    itemTitleInput.classList.add("hidden");
    itemTitle.classList.remove("hidden");
    renderSidebar();
    renderEditor();
  }
}

async function addAgent() {
  if (isCorruptedState) return;
  try {
    const filePath = await window.pywebview.api.pick_file();
    if (!filePath) return;

    const normalizedPath = filePath.replace(/\\/g, "/").toLowerCase();
    const exists = state.agents.some(a => a.path.replace(/\\/g, "/").toLowerCase() === normalizedPath);
    if (exists) {
      showStatus("该 AGENTS.md 已经在管理列表中", true);
      alert("该 AGENTS.md 已经在管理列表中");
      return;
    }

    const res = await window.pywebview.api.read_file(filePath);
    if (!res || !res.success) {
      const msg = res ? res.message : "无法读取文件";
      showStatus("读取文件失败: " + msg, true);
      alert(`无法添加此文件：\n${msg}`);
      return;
    }

    let defaultName = inferAgentName(filePath);
    let content = res.content || "";

    saveCurrentTextareaToState();

    state.agents.push({
      name: defaultName,
      path: filePath,
      sync_enabled: true,
      specific_config: content
    });

    state.selectedIndex = state.agents.length - 1;
    render();
    showStatus(`已添加 ${defaultName}`);
  } catch (err) {
    showStatus("添加失败: " + err, true);
  }
}

function inferAgentName(filePath) {
  const lower = filePath.toLowerCase();
  if (lower.includes(".claude")) return "Claude Code";
  if (lower.includes(".pi")) return "Pi Agent";
  if (lower.includes(".gemini")) return "Antigravity";
  if (lower.includes("zed")) return "Zed Agent";

  const parts = filePath.split(/[/\\]/);
  if (parts.length >= 2) {
    const parentDir = parts[parts.length - 2];
    if (parentDir && !parentDir.startsWith(".")) {
      return parentDir + " Agent";
    }
  }
  return "Custom Agent";
}

function removeAgent(index, event) {
  if (isCorruptedState) return;
  event.stopPropagation();
  const agent = state.agents[index];
  if (!agent) return;

  if (confirm(`确定要在列表中移除 ${agent.name} 吗？\n（物理文件不会被删除）`)) {
    saveCurrentTextareaToState();
    state.agents.splice(index, 1);

    if (state.selectedIndex === index) {
      state.selectedIndex = "common";
    } else if (typeof state.selectedIndex === "number" && state.selectedIndex > index) {
      state.selectedIndex -= 1;
    }

    render();
    showStatus(`已移除 ${agent.name}`);
  }
}

async function saveAll(force = false) {
  if (isCorruptedState) {
    alert("配置文件处于损坏保护状态，禁止保存！");
    return;
  }
  if (isSaving) return;

  saveCurrentTextareaToState();

  isSaving = true;
  updateSaveButtonState(true);
  showStatus("正在保存...");

  try {
    const payload = {
      common_config: state.common_config,
      agents: state.agents
    };

    const res = await window.pywebview.api.save_all(payload, force);
    if (res && res.success) {
      const now = new Date();
      const timeStr = now.toTimeString().split(" ")[0];
      showStatus(`保存成功 (${timeStr})`);
    } else if (res && res.conflict) {
      const conflictNames = res.conflicts.map(c => `- ${c.name} (${c.path})`).join("\n");
      const confirmForce = confirm(
        `【外部修改冲突警告】\n检测到以下 Agent 配置文件在外部被修改：\n${conflictNames}\n\n点击【确定】强行覆盖外部改动；\n点击【取消】中止保存，您可以重新加载应用刷新文件。`
      );
      if (confirmForce) {
        isSaving = false;
        await saveAll(true);
        return;
      } else {
        showStatus("已取消保存（保留外部修改）", true);
      }
    } else {
      showStatus("保存失败: " + (res ? res.message : "未知错误"), true);
      alert("保存失败：\n" + (res ? res.message : "未知错误"));
    }
  } catch (err) {
    showStatus("保存异常: " + err, true);
    alert("保存出现异常：\n" + err);
  } finally {
    isSaving = false;
    updateSaveButtonState(false);
  }
}

function updateSaveButtonState(saving) {
  const btnSave = document.querySelector(".btn-save");
  if (btnSave) {
    btnSave.disabled = saving || isCorruptedState;
    btnSave.style.opacity = saving ? "0.6" : "1";
    btnSave.querySelector("span").textContent = saving ? "保存中..." : "保存全部 (Ctrl+S)";
  }
}

function showStatus(msg, isError = false) {
  statusText.textContent = msg;
  statusText.style.color = isError ? "var(--status-error)" : "var(--text-muted)";
}

function escapeHtml(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
