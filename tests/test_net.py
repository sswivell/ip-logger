import unittest
from iplog.net.lookup import is_priv
class TestNet(unittest.TestCase):
    def test_priv(self):
        self.assertTrue(is_priv("127.0.0.1"))
        self.assertTrue(is_priv("192.168.1.1"))
        self.assertFalse(is_priv("1.1.1.1"))
if __name__ == "__main__": unittest.main()
