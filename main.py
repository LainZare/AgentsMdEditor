import os
import sys
import json
import hashlib
import tempfile
import webview

PRESET_AGENTS = [
    {
        "name": "Claude Code",
        "path_template": r"%USERPROFILE%\.claude\CLAUDE.md"
    },
    {
        "name": "Pi Agent",
        "path_template": r"%USERPROFILE%\.pi\agent\AGENTS.md"
    },
    {
        "name": "Antigravity",
        "path_template": r"%USERPROFILE%\.gemini\config\AGENTS.md"
    },
    {
        "name": "Zed Agent",
        "path_template": r"%USERPROFILE%\AppData\Roaming\Zed\AGENTS.md"
    }
]

def get_exe_dir():
    """获取程序运行或可执行文件所在的磁盘目录"""
    if "AGENTS_MD_CONFIG_DIR" in os.environ:
        return os.environ["AGENTS_MD_CONFIG_DIR"]
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))

def get_bundle_dir():
    """获取打包资源的目录"""
    if getattr(sys, 'frozen', False):
        return getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.dirname(os.path.abspath(__file__))

def compute_sha256(content_or_path, is_file=False):
    """计算字符串或文件的 SHA-256 哈希值"""
    hasher = hashlib.sha256()
    if is_file:
        if not os.path.exists(content_or_path):
            return None
        try:
            with open(content_or_path, 'rb') as f:
                while chunk := f.read(65536):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except Exception:
            return None
    else:
        hasher.update(content_or_path.encode('utf-8'))
        return hasher.hexdigest()

def safe_atomic_write(file_path, content):
    """安全写入：优先尝试临时文件原子替换(os.replace)，遇到 Windows WinError 5 锁时退回备份安全覆盖写入"""
    file_path = os.path.abspath(file_path)
    dir_name = os.path.dirname(file_path)
    os.makedirs(dir_name, exist_ok=True)

    # 1. 尝试同目录临时文件 + os.replace
    fd, tmp_path = tempfile.mkstemp(dir=dir_name, prefix=".tmp_", suffix=".tmp")
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())

        # 如果目标文件存在，确保解开只读属性
        if os.path.exists(file_path):
            try:
                os.chmod(file_path, 0o666)
            except Exception:
                pass

        try:
            os.replace(tmp_path, file_path)
            return
        except (PermissionError, OSError):
            # Windows 特性：当目标文件被其他进程锁定时，os.replace 会抛出 WinError 5
            pass
    except Exception as e:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass
        raise e

    # 2. 若 os.replace 被 Windows 锁定拦截，退回带备份的覆盖写入
    bak_path = file_path + ".bak"
    has_bak = False
    if os.path.exists(file_path):
        try:
            if os.path.exists(bak_path):
                os.remove(bak_path)
            os.replace(file_path, bak_path)
            has_bak = True
        except Exception:
            pass

    try:
        with open(file_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())

        # 成功后清理临时文件和备份
        if os.path.exists(tmp_path):
            try: os.remove(tmp_path)
            except Exception: pass
        if has_bak and os.path.exists(bak_path):
            try: os.remove(bak_path)
            except Exception: pass
    except Exception as e:
        # 写入失败尝试还原备份
        if has_bak and os.path.exists(bak_path):
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
                os.replace(bak_path, file_path)
            except Exception:
                pass
        if os.path.exists(tmp_path):
            try: os.remove(tmp_path)
            except Exception: pass
        raise e

def validate_schema(data):
    """校验 API 传入的数据模型是否合法"""
    if not isinstance(data, dict):
        return False, "数据必须是 JSON 对象"
    if "common_config" not in data or not isinstance(data["common_config"], str):
        return False, "common_config 字段必须是字符串"
    if "agents" not in data or not isinstance(data["agents"], list):
        return False, "agents 字段必须是数组"

    seen_paths = set()
    for idx, agent in enumerate(data["agents"]):
        if not isinstance(agent, dict):
            return False, f"agents[{idx}] 必须是对象"
        if "name" not in agent or not isinstance(agent["name"], str) or not agent["name"].strip():
            return False, f"agents[{idx}] 的 name 必须是非空字符串"
        if "path" not in agent or not isinstance(agent["path"], str) or not agent["path"].strip():
            return False, f"agents[{idx}] 的 path 必须是非空字符串"
        if "sync_enabled" not in agent or not isinstance(agent["sync_enabled"], bool):
            return False, f"agents[{idx}] 的 sync_enabled 必须是布尔值"
        if "specific_config" not in agent or not isinstance(agent["specific_config"], str):
            return False, f"agents[{idx}] 的 specific_config 必须是字符串"

        norm_path = os.path.normcase(os.path.abspath(agent["path"]))
        if norm_path in seen_paths:
            return False, f"路径冲突: 发现重复的文件路径 '{agent['path']}'"
        seen_paths.add(norm_path)

    return True, ""

class Api:
    def __init__(self):
        self._window = None
        self._file_hashes = {}  # 缓存上次保存或载入时的文件哈希值 {norm_path: hash_str}

    def set_window(self, window):
        self._window = window

    def load_config(self):
        exe_dir = get_exe_dir()
        config_path = os.path.join(exe_dir, 'config.json')

        writable = os.access(exe_dir, os.W_OK)

        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                valid, err_msg = validate_schema(data)
                if not valid:
                    return {
                        "success": False,
                        "corrupted": True,
                        "message": f"config.json 格式非法: {err_msg}",
                        "writable": writable
                    }

                self._file_hashes.clear()
                for agent in data.get("agents", []):
                    path = agent.get("path")
                    if path and os.path.exists(path):
                        norm_path = os.path.normcase(os.path.abspath(path))
                        self._file_hashes[norm_path] = compute_sha256(path, is_file=True)

                return {
                    "success": True,
                    "common_config": data.get("common_config", ""),
                    "agents": data.get("agents", []),
                    "writable": writable
                }
            except Exception as e:
                return {
                    "success": False,
                    "corrupted": True,
                    "message": f"读取 config.json 失败: {str(e)}",
                    "writable": writable
                }

        # 配置文件不存在时，才进行首次初始化
        agents = []
        self._file_hashes.clear()

        for preset in PRESET_AGENTS:
            expanded_path = os.path.expandvars(preset["path_template"])
            expanded_path = os.path.abspath(expanded_path)
            if os.path.exists(expanded_path):
                content = ""
                try:
                    with open(expanded_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                except Exception as e:
                    print(f"读取预设文件 {expanded_path} 失败: {e}")

                agents.append({
                    "name": preset["name"],
                    "path": expanded_path,
                    "sync_enabled": True,
                    "specific_config": content
                })
                norm_path = os.path.normcase(expanded_path)
                self._file_hashes[norm_path] = compute_sha256(content, is_file=False)

        initial_data = {
            "common_config": "",
            "agents": agents
        }

        if writable:
            try:
                safe_atomic_write(config_path, json.dumps(initial_data, ensure_ascii=False, indent=2))
            except Exception as e:
                print(f"写入初始 config.json 失败: {e}")

        return {
            "success": True,
            "common_config": "",
            "agents": agents,
            "writable": writable
        }

    def save_all(self, data, force=False):
        valid, err_msg = validate_schema(data)
        if not valid:
            return {"success": False, "message": f"数据校验失败: {err_msg}"}

        exe_dir = get_exe_dir()
        config_path = os.path.join(exe_dir, 'config.json')

        if not os.access(exe_dir, os.W_OK) and not os.access(config_path, os.W_OK):
            return {"success": False, "message": f"可执行文件目录不可写: {exe_dir}"}

        common_config = data.get("common_config", "")
        agents = data.get("agents", [])

        conflicts = []
        if not force:
            for agent in agents:
                path = agent.get("path")
                if not path:
                    continue
                norm_path = os.path.normcase(os.path.abspath(path))

                if norm_path in self._file_hashes and os.path.exists(path):
                    current_disk_hash = compute_sha256(path, is_file=True)
                    last_hash = self._file_hashes[norm_path]
                    if current_disk_hash != last_hash:
                        conflicts.append({
                            "name": agent.get("name"),
                            "path": path
                        })

        if conflicts:
            return {
                "success": False,
                "conflict": True,
                "conflicts": conflicts,
                "message": "检测到部分 Agent 配置文件在外部被修改"
            }

        target_contents = {}

        for agent in agents:
            path = agent.get("path")
            if not path:
                continue

            sync_enabled = agent.get("sync_enabled", False)
            specific_config = agent.get("specific_config", "")

            if sync_enabled:
                if common_config and specific_config:
                    common_join = common_config if common_config.endswith('\n') else common_config + '\n'
                    full_content = common_join + '\n' + specific_config
                elif common_config:
                    full_content = common_config
                else:
                    full_content = specific_config
            else:
                full_content = specific_config

            norm_path = os.path.normcase(os.path.abspath(path))
            target_contents[norm_path] = (path, full_content)

        failed_writes = []
        new_hashes = {}

        for norm_path, (path, content) in target_contents.items():
            try:
                safe_atomic_write(path, content)
                new_hashes[norm_path] = compute_sha256(content, is_file=False)
            except Exception as e:
                failed_writes.append(f"{path} ({str(e)})")

        if failed_writes:
            return {
                "success": False,
                "message": f"以下文件保存失败:\n" + "\n".join(failed_writes)
            }

        self._file_hashes.update(new_hashes)

        try:
            config_json_content = json.dumps(data, ensure_ascii=False, indent=2)
            safe_atomic_write(config_path, config_json_content)
        except Exception as e:
            return {"success": False, "message": f"保存 config.json 失败: {str(e)}"}

        return {"success": True, "message": "保存成功！"}

    def pick_file(self):
        if not self._window:
            return None
        result = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=('Markdown Files (*.md;*.markdown)', 'All Files (*.*)')
        )
        if result and len(result) > 0:
            return result[0]
        return None

    def read_file(self, file_path):
        try:
            if not os.path.isabs(file_path):
                file_path = os.path.abspath(file_path)

            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    return {"success": True, "content": f.read()}
            return {"success": False, "message": f"文件不存在: {file_path}"}
        except UnicodeDecodeError:
            return {"success": False, "message": f"文件无法以 UTF-8 解码，可能为二进制文件: {file_path}"}
        except Exception as e:
            return {"success": False, "message": f"读取失败: {str(e)}"}

def main():
    api = Api()
    bundle_dir = get_bundle_dir()
    html_path = os.path.join(bundle_dir, 'web', 'index.html')

    is_debug = os.environ.get("AGENTS_MD_DEBUG", "0") == "1"

    window = webview.create_window(
        title='AGENTS.md Editor',
        url=html_path,
        js_api=api,
        width=1100,
        height=720,
        min_size=(800, 500)
    )
    api.set_window(window)
    webview.start(debug=is_debug)

if __name__ == '__main__':
    main()
