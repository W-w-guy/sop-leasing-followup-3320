"""生成 3320 的三份交付物。"""
import os
import sys
_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)
from pkg.render import main as render_main
sys.exit(render_main())
