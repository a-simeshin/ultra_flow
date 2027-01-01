import unittest

from calculator import add


class Addition(unittest.TestCase):
    def test_signed_sum(self):
        self.assertEqual(add(7, -3), 4)
