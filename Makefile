.PHONY: test test-fast web demo

# all tests (browser and Node tests are skipped if their tools are missing)
test:
	python -W default -m unittest

# quick run without the browser tests
test-fast:
	python -m unittest test_dedupe test_import test_store test_api test_cli test_parity test_powerbi test_powerbi_extended test_diagrams

# rebuild the matching word lists and threshold in oddup.html from dedupe.py
web:
	python build_web.py

# run the CLI on the bundled sample
demo:
	python dedupe.py cleaned.csv -o /tmp/oddup_demo.csv --report /tmp/oddup_demo.md --review /tmp/oddup_review.csv --html /tmp/oddup_demo.html
