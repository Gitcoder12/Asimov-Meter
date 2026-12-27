PYTHON ?= python3

.PHONY: test check

test:
	$(PYTHON) -m unittest discover -s tests -v

check:
	$(PYTHON) -m py_compile asimov_meter.py visualizations.py tools/render_company_mindmap.py tests/test_asimov_meter.py tests/test_visualizations.py
	$(PYTHON) -m unittest discover -s tests -v
	$(PYTHON) asimov_meter.py --help > /dev/null
	$(PYTHON) tools/render_company_mindmap.py > /dev/null
