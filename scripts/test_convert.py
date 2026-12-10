"""convert.py 的单元测试"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import convert  # noqa: E402


class ParseEntryTest(unittest.TestCase):
    def test_domain_and_suffix(self):
        self.assertEqual(convert.parse_entry("DOMAIN,Spotify.com", "t", 2),
                         ("field", ("domain", "spotify.com")))
        self.assertEqual(convert.parse_entry("DOMAIN-SUFFIX,google.com", "t", 2),
                         ("field", ("domain_suffix", "google.com")))
        self.assertEqual(convert.parse_entry("DOMAIN-SUFFIX,android", "t", 2),
                         ("field", ("domain_suffix", "android")))

    def test_keyword_and_cidr(self):
        self.assertEqual(convert.parse_entry("DOMAIN-KEYWORD,spotify", "t", 2),
                         ("field", ("domain_keyword", "spotify")))
        self.assertEqual(convert.parse_entry("IP-CIDR,10.0.0.0/8", "t", 2),
                         ("field", ("ip_cidr", "10.0.0.0/8")))
        self.assertEqual(convert.parse_entry("IP-CIDR,2403:300::/32", "t", 2),
                         ("field", ("ip_cidr", "2403:300::/32")))
        self.assertEqual(
            convert.parse_entry("IP-CIDR,1.2.3.0/24,no-resolve", "t", 2),
            ("field", ("ip_cidr", "1.2.3.0/24")))

    def test_quoted_value(self):
        self.assertEqual(convert.parse_entry("'DOMAIN,x.example'", "t", 2),
                         ("field", ("domain", "x.example")))

    def test_invalid_entries(self):
        for bad in ("DOMAIN,exa mple.com", "IP-CIDR,10.0.0.0/33", "GEOIP,CN"):
            with self.assertRaises(ValueError):
                convert.parse_entry(bad, "t", 2)

    def test_and_rule(self):
        kind, payload = convert.parse_entry(
            "AND,((PROCESS-NAME,com.a.b),(DOMAIN-SUFFIX,pstatp.com))", "t", 2)
        self.assertEqual(kind, "logical")
        self.assertEqual(payload["mode"], "and")
        self.assertEqual(payload["rules"][0]["type"], "logical")  # 进程双写
        self.assertEqual(payload["rules"][1], {"domain_suffix": ["pstatp.com"]})


class ConvertFileTest(unittest.TestCase):
    def write(self, tmp, text):
        p = Path(tmp) / "Demo_Domain.yaml"
        p.write_text(text, encoding="utf-8")
        return p

    def test_merge_and_count(self, ):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = self.write(tmp, "# 共 3 条\npayload:\n"
                           "  - DOMAIN,a.example\n"
                           "  - DOMAIN-SUFFIX,b.example\n"
                           "  - IP-CIDR,10.0.0.0/8\n")
            data, count = convert.convert_file(p)
            self.assertEqual(count, 3)
            self.assertEqual(data["version"], 2)
            self.assertEqual(data["rules"], [{
                "domain": ["a.example"],
                "domain_suffix": ["b.example"],
                "ip_cidr": ["10.0.0.0/8"],
            }])

    def test_process_dual_write(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = self.write(tmp, "# 共 2 条\npayload:\n"
                           "  - PROCESS-NAME,com.a.b\n"
                           "  - PROCESS-NAME,App.exe\n")
            data, _ = convert.convert_file(p)
            self.assertEqual(data["rules"][0],
                             {"process_name": ["com.a.b", "App.exe"]})
            self.assertEqual(data["rules"][1],
                             {"package_name": ["com.a.b", "App.exe"]})

    def test_header_count_mismatch(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = self.write(tmp, "# 共 9 条\npayload:\n  - DOMAIN,a.example\n")
            with self.assertRaises(ValueError):
                convert.convert_file(p)


class StemTest(unittest.TestCase):
    def test_stem_mapping(self):
        self.assertEqual(convert.file_stem("Google", "Google_Domain.yaml"),
                         "google-domain")
        self.assertEqual(convert.file_stem("Google", "YouTube_Process.yaml"),
                         "youtube-process")
        self.assertEqual(convert.file_stem("Meta", "WhatsApp_Domain.yaml"),
                         "whatsapp-domain")
        self.assertEqual(convert.file_stem("Domestic-Direct",
                                           "Domestic-Direct_IP.yaml"),
                         "domestic-direct-ip")


if __name__ == "__main__":
    unittest.main()
