import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/timus-app-data/scripts"))
import student_query as sq


class RemoteTests(unittest.TestCase):
    def test_binding(self):
        with patch.object(sq.permissions, "load_pack", wraps=sq.permissions.load_pack) as load:
            q = sq.query([])
            load.assert_called_once()
        self.assertEqual(q["return_fields"], ["S.学生"])
        self.assertEqual(q["query_fields"][0]["operator"], "eq")

    def test_permission_change(self):
        policy = sq.permissions.state()
        with patch.object(sq.permissions, "state", return_value=policy):
            policy["allowed"] = ["gender"]
            self.assertEqual(sq.query(["gender"])["return_fields"], ["S.学生", "S.性别"])
            policy["allowed"] = []
            with self.assertRaises(ValueError):
                sq.query(["gender"])
