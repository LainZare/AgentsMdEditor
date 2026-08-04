import os
import sys
import json
import shutil
import tempfile
import unittest
from main import Api, compute_sha256, safe_atomic_write, validate_schema

class TestBackendDataSafety(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="agents_md_test_")
        self.orig_cwd = os.getcwd()
        os.chdir(self.test_dir)
        os.environ["AGENTS_MD_CONFIG_DIR"] = self.test_dir

    def tearDown(self):
        if "AGENTS_MD_CONFIG_DIR" in os.environ:
            del os.environ["AGENTS_MD_CONFIG_DIR"]
        os.chdir(self.orig_cwd)
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_corrupted_config_does_not_overwrite(self):
        """测试 1: 损坏的 config.json 必须报错并保护，绝对不能静默重置覆盖"""
        config_path = os.path.join(self.test_dir, "config.json")
        bad_content = "{ corrupted json content ... "
        with open(config_path, "w", encoding="utf-8") as f:
            f.write(bad_content)

        api = Api()
        res = api.load_config()

        self.assertFalse(res["success"])
        self.assertTrue(res["corrupted"])
        
        # 验证原损坏文件未被覆盖
        with open(config_path, "r", encoding="utf-8") as f:
            self.assertEqual(f.read(), bad_content)

    def test_schema_validation(self):
        """测试 2: validate_schema 边界类型校验"""
        self.assertFalse(validate_schema(None)[0])
        self.assertFalse(validate_schema({"common_config": 123, "agents": []})[0])
        self.assertFalse(validate_schema({"common_config": "", "agents": "not a list"})[0])
        
        # 重复路径检测
        duplicate_data = {
            "common_config": "",
            "agents": [
                {"name": "A1", "path": os.path.join(self.test_dir, "a.md"), "sync_enabled": True, "specific_config": ""},
                {"name": "A2", "path": os.path.join(self.test_dir, "a.md"), "sync_enabled": True, "specific_config": ""}
            ]
        }
        valid, msg = validate_schema(duplicate_data)
        self.assertFalse(valid)
        self.assertIn("重复", msg)

    def test_safe_atomic_write(self):
        """测试 3: 原子写入机制"""
        target_file = os.path.join(self.test_dir, "sub", "test.md")
        content = "Hello World\nLine 2\n"
        safe_atomic_write(target_file, content)

        self.assertTrue(os.path.exists(target_file))
        with open(target_file, "r", encoding="utf-8") as f:
            self.assertEqual(f.read(), content)

    def test_external_conflict_detection(self):
        """测试 4: 外部修改哈希冲突检测"""
        agent_file = os.path.join(self.test_dir, "agent.md")
        initial_content = "Initial agent content"
        safe_atomic_write(agent_file, initial_content)

        api = Api()
        data = {
            "common_config": "Common",
            "agents": [{
                "name": "Agent 1",
                "path": agent_file,
                "sync_enabled": True,
                "specific_config": initial_content
            }]
        }

        # 首次保存，建立内部哈希记录
        save_res = api.save_all(data)
        self.assertTrue(save_res["success"])

        # 模拟第三方编辑器外部修改了文件
        safe_atomic_write(agent_file, "Externally modified content")

        # 再次尝试保存，应当触发 conflict 警告
        save_res2 = api.save_all(data)
        self.assertFalse(save_res2["success"])
        self.assertTrue(save_res2.get("conflict"))
        self.assertEqual(len(save_res2.get("conflicts", [])), 1)

        # 带 force=True 强制保存，应当覆盖成功
        save_res3 = api.save_all(data, force=True)
        self.assertTrue(save_res3["success"])

    def test_no_unwanted_strip(self):
        """测试 5: 无意 strip() 检查，格式与缩进保真"""
        agent_file = os.path.join(self.test_dir, "code.md")
        specific_content = "  def foo():\n      return 42\n  \n"
        common_content = "# Header\n"

        api = Api()
        data = {
            "common_config": common_content,
            "agents": [{
                "name": "Code Agent",
                "path": agent_file,
                "sync_enabled": True,
                "specific_config": specific_content
            }]
        }

        save_res = api.save_all(data)
        self.assertTrue(save_res["success"])

        with open(agent_file, "r", encoding="utf-8") as f:
            written_content = f.read()

        self.assertIn(specific_content, written_content)
        self.assertTrue(written_content.startswith(common_content))

    def test_read_file_binary_handling(self):
        """测试 6: 非 UTF-8 文件读取处理"""
        bin_file = os.path.join(self.test_dir, "image.png")
        with open(bin_file, "wb") as f:
            f.write(bytes([0xFF, 0xFE, 0xFD, 0x80, 0x81]))

        api = Api()
        res = api.read_file(bin_file)
        self.assertFalse(res["success"])
        self.assertIn("无法以 UTF-8 解码", res["message"])

if __name__ == "__main__":
    unittest.main()
