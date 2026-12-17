"""pytest 路径配置：让测试可以直接导入 agents / tools / knowledge_base。"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
