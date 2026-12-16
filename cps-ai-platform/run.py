#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cps-ai-platform 启动入口。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai_platform import service

if __name__ == "__main__":
    service.main()
