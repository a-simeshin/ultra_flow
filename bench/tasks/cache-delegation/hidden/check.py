import unittest
from unittest.mock import patch

from cachetools import keys


class Delegation(unittest.TestCase):
    def test_method_keys(self):
        for method, function in [(keys.methodkey, 'hashkey'), (keys.typedmethodkey, 'typedkey')]:
            for args, kwargs in [((), {}), ((1, 'a'), {'z': False, 'self': 2.0})]:
                expected = getattr(keys, function)(*args, **kwargs)
                self.assertEqual(method([], *args, **kwargs), expected)
                with patch.object(keys, function) as delegate:
                    self.assertIs(method([], *args, **kwargs), delegate.return_value)
                    delegate.assert_called_once_with(*args, **kwargs)
        self.assertNotEqual(keys.typedmethodkey(None, 1), keys.typedmethodkey(None, True))
