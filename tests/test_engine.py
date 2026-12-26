import unittest
from engine import phones
class PhoneTests(unittest.TestCase):
    def test_usb(self):
        self.assertEqual(phones("List of devices attached\nabc device usb:1-2 product:x\nemulator-5554 device usb:2\nxyz unauthorized usb:3\n1.2.3.4:5555 device product:x"),["abc"])
    def test_empty(self):
        self.assertEqual(phones("List of devices attached"),[])
