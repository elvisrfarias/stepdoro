import json
import unittest

from stepdoro.ai import AIError, clean


class CleanTest(unittest.TestCase):
    def test_clean(self):
        good = {"titulo": " Pagar  a conta ", "prioridade": "A", "passos": ["Abrir", "abrir", " ", "Pagar"]}
        self.assertEqual(clean(json.dumps(good)),
                         {"title": "Pagar a conta", "priority": "A", "steps": ["abrir", "Pagar"]})
        for bad in ("", "{", "[]", "null", json.dumps({**good, "prioridade": "Z"}),
                    json.dumps({**good, "passos": []}), json.dumps({**good, "titulo": 3})):
            with self.assertRaises(AIError):
                clean(bad)


if __name__ == "__main__":
    unittest.main()
