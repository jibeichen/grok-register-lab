#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""学生风格邮箱 local-part 生成测试。"""

from __future__ import annotations

import re
import unittest

from grok_register.student_mail import (
    describe_student_local_part,
    generate_student_local_part,
)


class TestStudentMail(unittest.TestCase):
    def test_format_pattern(self):
        pat = re.compile(
            r"^[a-z]+_[a-z]+_[a-z]+_g\d{2}_\d{6}$"
        )
        samples = [generate_student_local_part({"email_student_id_start": 250100}) for _ in range(30)]
        for s in samples:
            self.assertRegex(s, pat, msg=s)
            self.assertLessEqual(len(s), 48)

    def test_diverse_regions_in_batch(self):
        # 生成足够多样本时，名字不应全部相同
        samples = {generate_student_local_part({"email_student_id_start": 251000}) for _ in range(40)}
        self.assertGreaterEqual(len(samples), 30)

    def test_describe(self):
        text = describe_student_local_part("james_wilson_cs_g26_250011")
        self.assertIn("James Wilson", text)
        self.assertIn("cs", text)
        self.assertIn("g26", text)

    def test_majors_override(self):
        s = generate_student_local_part(
            {
                "email_student_id_start": 252000,
                "email_student_majors": "ai,robotics",
                "email_student_grades": "g26",
            }
        )
        self.assertTrue("_g26_" in s)
        self.assertTrue(("_ai_" in s) or ("_robotics_" in s))


if __name__ == "__main__":
    unittest.main()
