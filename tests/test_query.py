# -*- coding: utf-8 -*-
"""纯函数单测：规则解析、条件校验、过滤。不依赖网络。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from jobhunt import query  # noqa: E402


class TestParseLocal(unittest.TestCase):
    def test_city_and_type(self):
        c = query.parse_local("深圳实习")
        self.assertEqual(c["city"], "深圳")
        self.assertEqual(c["job_type"], "实习")

    def test_track_ai(self):
        c = query.parse_local("广州大模型开发实习")
        self.assertEqual(c["track"], "AI应用")
        self.assertEqual(c["city"], "广州")

    def test_track_java(self):
        c = query.parse_local("东莞Java后端实习")
        self.assertEqual(c["track"], "Java")
        self.assertEqual(c["city"], "东莞")

    def test_tier(self):
        self.assertEqual(query.parse_local("深圳国企AI开发")["tier"], "央国企")
        self.assertEqual(query.parse_local("广州中小厂后端")["tier"], "中小厂")
        self.assertEqual(query.parse_local("深圳大厂AI开发")["tier"], "大厂")

    def test_degree_and_salary(self):
        c = query.parse_local("深圳AI开发实习 本科可投 200/天以上")
        self.assertEqual(c["degree"], "本科")
        self.assertEqual(c["salary_min"], 200)

    def test_keyword(self):
        c = query.parse_local("深圳Agent开发实习")
        self.assertEqual(c["keyword"], "Agent")

    def test_empty(self):
        c = query.parse_local("")
        self.assertEqual(c["city"], "")
        self.assertEqual(c["track"], "")

    def test_soft_tag_keyword(self):
        c = query.parse_local("深圳 AI 开发实习，可转正")
        self.assertEqual(c["keyword"], "可转正")

    def test_exclude_phrase(self):
        c = query.parse_local("深圳 AI 开发，不要外包")
        self.assertEqual(c["exclude"], ["外包"])

    def test_industry_keyword(self):
        c = query.parse_local("深圳 会计 实习")
        self.assertEqual(c["keyword"], "会计")
        self.assertEqual(c["track"], "")
        self.assertEqual(c["city"], "深圳")

    def test_industry_keyword_newmedia(self):
        c = query.parse_local("广州 新媒体运营 校招")
        self.assertEqual(c["keyword"], "新媒体运营")
        self.assertEqual(c["job_type"], "校招")

    def test_industry_leftover(self):
        c = query.parse_local("我想找深圳的兽医岗位")
        self.assertEqual(c["keyword"], "兽医")
        self.assertEqual(c["city"], "深圳")


class TestNormalize(unittest.TestCase):
    def test_whitelist(self):
        c = query.normalize({"track": "乱写", "tier": "未知", "salary_min": "abc",
                             "job_type": "实习", "exclude": "外包, 驻场"})
        self.assertEqual(c["track"], "")
        self.assertEqual(c["tier"], "")
        self.assertEqual(c["salary_min"], 0)
        self.assertEqual(c["job_type"], "实习")
        self.assertEqual(c["exclude"], ["外包", "驻场"])

    def test_non_dict(self):
        c = query.normalize(None)
        self.assertEqual(c, query.empty())


class TestFilter(unittest.TestCase):
    def setUp(self):
        self.jobs = [
            {"title": "AI应用开发实习生", "company": "A", "city": "深圳", "track": "AI应用",
             "tier": "中小厂", "job_type": "实习", "degree": "本科", "salary": "200-300/天",
             "tags": [], "url": "u1"},
            {"title": "Java后端开发", "company": "B", "city": "广州", "track": "Java",
             "tier": "央国企", "job_type": "校招", "degree": "硕士", "salary": "面议",
             "tags": [], "url": "u2"},
            {"title": "Agent平台开发", "company": "C", "city": "深圳", "track": "AI应用",
             "tier": "大厂", "job_type": "实习", "degree": "不限", "salary": "120/天",
             "tags": ["大模型"], "url": "u3"},
        ]

    def test_empty_returns_all(self):
        self.assertEqual(len(query.run_filter(self.jobs, {})), 3)

    def test_track(self):
        r = query.run_filter(self.jobs, {"track": "Java"})
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["company"], "B")

    def test_city(self):
        r = query.run_filter(self.jobs, {"city": "深圳"})
        self.assertEqual(len(r), 2)

    def test_degree_excludes_master(self):
        r = query.run_filter(self.jobs, {"degree": "本科"})
        self.assertEqual([x["company"] for x in r], ["A", "C"])

    def test_salary_min(self):
        r = query.run_filter(self.jobs, {"salary_min": 150})
        self.assertEqual([x["company"] for x in r], ["A"])

    def test_keyword(self):
        r = query.run_filter(self.jobs, {"keyword": "Agent"})
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["company"], "C")

    def test_tier(self):
        r = query.run_filter(self.jobs, {"tier": "央国企"})
        self.assertEqual([x["company"] for x in r], ["B"])

    def test_exclude(self):
        r = query.run_filter(self.jobs, {"exclude": ["Agent"]})
        self.assertEqual([x["company"] for x in r], ["A", "B"])


class TestSalaryFloor(unittest.TestCase):
    def test_ranges(self):
        self.assertEqual(query.salary_floor("180-250/天"), 180)
        self.assertEqual(query.salary_floor("350/天"), 350)
        self.assertIsNone(query.salary_floor("面议"))
        self.assertEqual(query.salary_floor("8800-11000/月"), 400)


class TestDescribe(unittest.TestCase):
    def test_describe(self):
        s = query.describe({"city": "深圳", "tier": "中小厂", "job_type": "实习",
                            "track": "AI应用", "degree": "本科", "salary_min": 200})
        self.assertIn("深圳", s)
        self.assertIn("中小厂", s)
        self.assertIn("AI 开发", s)
        self.assertIn("本科可投", s)


if __name__ == "__main__":
    unittest.main()
