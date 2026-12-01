# -*- coding: utf-8 -*-
import importlib.util
for m in ["pandas", "python_calamine", "pyxlsb", "xlrd"]:
    print(m, bool(importlib.util.find_spec(m)))
