#!/usr/bin/env python3
"""Offline regression tests for the fork release boundary."""
from pathlib import Path
import runpy
import unittest

check = runpy.run_path(str(Path(__file__).with_name('local-package.py')))['check_release_version']


class ReleaseVersionTest(unittest.TestCase):
    def test_same_base(self):
        tags = ['v0.8.0', 'v0.8.1-quic', 'v0.8.2-quic', 'install/v0.8.2-quic', 'v0.9.0-rc.1']
        for version in ('v0.8.0-quic', 'v0.8.0-quic.2', 'v0.8.0-quic.11'):
            check(version, tags)
        for version in ('v0.8.0', 'v0.8.1-quic', 'v0.8.2-quic', 'v0.8.0-quic.0', 'v0.8.0-quic.01'):
            with self.subTest(version=version), self.assertRaises(ValueError):
                check(version, tags)

    def test_numeric_order(self):
        tags = ['v0.10.0', 'v0.9.0']
        check('v0.10.0-quic', tags)
        with self.assertRaises(ValueError):
            check('v0.9.0-quic.3', tags)

    def test_missing_upstream_base(self):
        with self.assertRaises(ValueError):
            check('v0.8.0-quic.2', ['v0.8.0-quic'])


if __name__ == '__main__':
    unittest.main()
