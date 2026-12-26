import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from secret_scan import find_in_line, find_in_text

V = "Zq8vT2" + "mLp9RwX4k"  # split so that other scanners do not flag this file


class SecretScanTest(unittest.TestCase):
    def test_blocks(self):
        for line in (
            f"password = {V}",
            f"DB_PASSWORD={V}",
            f"OPENAI_API_KEY={V}",
            f"ACCESS_TOKEN: {V}",
            f"client_secret={V}",
            f"token: {V}",
            f"密码：{V}",
            f"password：{V}",
            f"密码是 {V}",
            "密码：abc12345",
            f"password = <your-password>, then password = {V}",
            f"postgres://app:{V}@db/main",
            "gh" + "p_" + "a1" * 15,
            "glpat" + "-" + "a1" * 12,
            "server 9.9.9.9",
            "desktop is 192.168.1.20",
            "tailnet 100.64.0.9:8080",
            "tailnet fd7a:115c:a1e0::5",
        ):
            with self.subTest(line=line):
                self.assertIsNotNone(find_in_line(line))

    def test_allows(self):
        for line in (
            "生成或读取密码、密钥、Token 等敏感凭据时，不要打印明文",
            "密码：不要写进仓库，改用直接写入目标配置文件或剪贴板",
            "password: 不要写进仓库里，一定要放进密钥管理工具",
            "DB_PASSWORD=$DB_PASSWORD_FILE",
            "api_key = os.environ['OPENAI_API_KEY']",
            "API_KEY=${OPENAI_API_KEY}",
            "API key: https://console.example.com/settings/keys",
            "token: ~/.config/tool/token",
            "password = <your-password>",
            "postgres://user:password@localhost/db",
            "max_tokens=4096",
            "listen on 127.0.0.1:18000 or 0.0.0.0",
            "block 10.0.0.0/8 and 100.64.0.0/10",
            "docs use 203.0.113.7",
            "Chrome/120.0.0.0",
            "at 16:54:57 on 2026-12-26",
            "std::vector and aa:bb:cc:dd:ee:ff",
        ):
            with self.subTest(line=line):
                self.assertIsNone(find_in_line(line))

    def test_text_reports_line_number(self):
        self.assertEqual(find_in_text(f"ok\npassword = {V}\n"), "line 2 (assigned-secret)")
        self.assertIsNone(find_in_text("ok\n"))


if __name__ == "__main__":
    unittest.main()
