import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/student-permissions/scripts"))
import permissions as p


class PermissionsTests(unittest.TestCase):
    def test_allow_and_revoke(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(p, "CONFIG", Path(tmp)/"policy"):
            initial = p.state()
            self.assertEqual(initial["allowed"], [])
            keys = ["class", "gender", "building_number"]
            p.save(dict(initial, allowed=keys))
            self.assertEqual(p.state()["allowed"], keys)
            self.assertNotIn("phone_number", p.state()["allowed"])
            with self.assertRaises(ValueError):
                p.save(dict(initial, allowed=["unknown"]))
            with self.assertRaises(ValueError):
                p.save(dict(initial, scope="old"))
            self.assertEqual(p.save(initial)["allowed"], [])
