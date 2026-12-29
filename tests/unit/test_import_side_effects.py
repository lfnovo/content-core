"""Importing content_core must not change the host application's process.

Runs in a new interpreter: here, another test may have imported it already.
"""

import subprocess
import sys

IMPORT_AND_CHECK = """
import ssl

import content_core
import content_core.processors.url.youtube

# The context urllib uses when the caller gives none.
context = ssl._create_default_https_context()
assert context.verify_mode == ssl.CERT_REQUIRED, context.verify_mode
assert context.check_hostname
"""


def test_import_keeps_https_verification():
    proc = subprocess.run(
        [sys.executable, "-c", IMPORT_AND_CHECK],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
