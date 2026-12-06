"""单元测试：验证每种坏法都能被正确识别。"""

import unittest  # 标准库测试框架
from pathlib import Path  # 路径对象
from tempfile import TemporaryDirectory  # 临时目录，测试完自动清理

from weight_doctor.doctor import diagnose, sniff  # 导入待测函数
from weight_doctor.models import Health  # 导入健康状态枚举


class TestSniff(unittest.TestCase):  # 测试类，继承 unittest.TestCase
    def test_html(self):  # HTML 错误页识别
        self.assertIn("HTML", sniff(b"<html><body>403 Forbidden</body>"))  # assertIn：断言包含

    def test_lfs_pointer(self):  # LFS 指针识别
        self.assertIn("LFS", sniff(b"version https://git-lfs.github.com/spec/v1\n"))

    def test_zip(self):  # ZIP 识别
        self.assertIn("ZIP", sniff(b"PK\x03\x04 binary"))

    def test_json(self):  # JSON 识别
        self.assertIn("JSON", sniff(b'{"key": "value"}'))

    def test_binary(self):  # 正常二进制
        self.assertEqual(sniff(b"\x80\x04\x95abc"), "二进制文件")  # assertEqual：断言相等


class TestDiagnose(unittest.TestCase):  # 完整诊断测试
    def setUp(self):  # 每个测试前运行：建临时目录
        self.tmp = TemporaryDirectory()  # 创建临时目录对象
        self.root = Path(self.tmp.name)  # 转成 Path

    def tearDown(self):  # 每个测试后运行：清理临时目录
        self.tmp.cleanup()

    def write(self, name: str, content: bytes) -> Path:  # 辅助函数：写一个测试文件
        p = self.root / name  # 拼接路径
        p.write_bytes(content)  # 写二进制内容
        return p

    def test_empty_file(self):  # 空文件
        d = diagnose(self.write("empty.pth", b""))  # 诊断空文件
        self.assertFalse(d.ok)  # 断言是损坏的
        self.assertEqual(d.identity, "空文件")

    def test_html_error_page(self):  # HTML 错误页
        d = diagnose(self.write("bad.pth", b"<html>403 Forbidden</html>"))
        self.assertFalse(d.ok)
        self.assertIn("HTML", d.identity)
        self.assertIn("invalid load key", d.symptom)  # 报错说明里应有关键报错

    def test_lfs_pointer(self):  # LFS 指针
        d = diagnose(self.write("pointer.pth", b"version https://git-lfs.github.com/spec/v1\noid sha256:abc\n"))
        self.assertFalse(d.ok)
        self.assertIn("LFS", d.identity)

    def test_tiny_binary(self):  # 过小的二进制
        d = diagnose(self.write("tiny.bin", b"\x80\x04\x95abc"))
        self.assertFalse(d.ok)
        self.assertIn("截断", d.identity)

    def test_healthy_binary(self):  # 正常二进制
        d = diagnose(self.write("good.pth", b"\x80\x04\x95" + b"x" * 2000))
        self.assertTrue(d.ok)  # 断言是健康的
        self.assertEqual(d.health, Health.HEALTHY)


if __name__ == "__main__":  # 直接运行时执行测试
    unittest.main()
