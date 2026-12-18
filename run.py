# -*- coding: utf-8 -*-
"""一键运行：python run.py

跑完会在 report/ 下生成 HTML 报告（双击即可打开）。
"""
import sys

from jobhunt.cli import main

if __name__ == "__main__":
    sys.exit(main())
