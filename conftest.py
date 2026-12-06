# Lets pytest import the flat modules in src/ (rule, interpreter, ...) from any test file.
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
