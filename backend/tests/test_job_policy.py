from unittest import TestCase
from app.job_policy import retry_delay

class Jobs(TestCase):
    def test_retry(self):
        for code in (502,503,504):
            self.assertEqual(retry_delay(1,code),10)
            self.assertEqual(retry_delay(2,code),20)
    def test_limit(self):
        self.assertIsNone(retry_delay(3,504))
    def test_permanent(self):
        for code in (400,404,None):
            self.assertIsNone(retry_delay(1,code))
