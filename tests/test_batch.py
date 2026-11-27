import unittest
from iplog.net.batch import batch_lookup
class TestBatch(unittest.TestCase):
    def test_local_batch(self):
        r = batch_lookup(["127.0.0.1", "10.0.0.1"])
        self.assertTrue(r["127.0.0.1"]["private"])
        self.assertTrue(r["10.0.0.1"]["private"])
if __name__ == "__main__": unittest.main()
