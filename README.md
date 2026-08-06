# AGENTS.md Editor

一个用于集中管理各个 AI Agent 软件（如 Claude Code、Pi Agent、Antigravity、Zed Agent 等）全局 `AGENTS.md` / `CLAUDE.md` 配置文件的轻量级桌面工具。

支持设置**通用配置**，写在通用配置里的内容可以一键同步并置顶拼接写入到所有开启同步的各 Agent 配置文件中。

---

## ⬇️ 下载

**便携版**：[AgentsMdEditor.zip](https://github.com/LainZare/AgentsMdEditor/releases/download/0.0.1/AgentsMdEditor.zip)

**单文件版**：[AgentsMdEditor.exe](https://github.com/LainZare/AgentsMdEditor/releases/download/0.0.1/AgentsMdEditor.exe)

---

## ✨ 核心特性

- **通用配置同步**：在一处编写通用规则，保存时自动拼接写入各 Agent 的配置文件中（`通用配置 + 独有配置`）。
- **预设智能识别**：首次启动自动检测系统已安装的 Agent（Claude Code, Pi Agent, Antigravity, Zed Agent），不存在的文件自动隐藏。
- **自定义扩展**：支持通过文件对话框添加任意位置的 `AGENTS.md`，并支持行内修改显示名称。
- **无缝视图卡片**：开启同步的 Agent 页面上方提供只读的“通用配置预览框”，展开后与独有编辑区呈现无缝融合成整体的组合文本框。
- **跟随系统主题**：界面样式自动识别并匹配 Windows 系统的深色/浅色（Dark/Light）色彩主题。
- **数据安全保障**：
  - **原子写入 & 降级保护**：防止因中途崩溃导致文件截断损坏；兼容目标文件正被 IDE 占用的 Windows 文件锁定场景。
  - **外部修改冲突检测**：保存前校验磁盘文件哈希，文件在外部被修改时自动弹窗警示，防止覆盖丢失。
  - **配置文件防护**：若配置文件非法或损坏，自动开启只读保护，禁止静默覆写原文件。

---

## 🛠️ 技术栈

- **后端**：Python 3 (`pywebview`)
- **前端**：HTML5, CSS3, Vanilla JavaScript
- **打包**：PyInstaller（绿色便携版）

---

## 🚀 快速开始

### 方式一：运行可执行文件（推荐普通用户）

直接在 [Releases](../../releases) 页面下载编译好的便携版 `AgentsMdEditor.zip`，解压后双击 `AgentsMdEditor/AgentsMdEditor.exe` 即可运行。

### 方式二：从源码运行

1. 克隆本仓库：
   ```bash
   git clone https://github.com/your-username/AgentsMdEditor.git
   cd AgentsMdEditor
   ```

2. 安装依赖：
   ```bash
   pip install -r requirements.txt
   ```

3. 运行应用：
   ```bash
   python main.py
   ```

---

## 📦 打包绿色便携版

使用 PyInstaller 打包生成便携版目录：

```bash
pyinstaller build.spec
```

打包完成后，应用程序目录将生成在 `dist/AgentsMdEditor`。

---

## 📄 配置文件说明

运行后程序会在软件同目录下自动创建 `config.json`，保存您的通用配置内容及管理的 Agent 列表。

---

## 📜 许可证

本项目基于 [MIT License](LICENSE) 开源。
