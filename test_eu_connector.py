import unittest
from scud import EUHandler
from DTO import ApplicationInfoDTO
import logging

logging.basicConfig(level=logging.DEBUG)


class TestEUHandler(unittest.TestCase):
    first_pass_number: str | None = None

    def setUp(self):
        self.connector = EUHandler()

    def test_authenticate(self):
        self.assertTrue(self.connector.is_authorized)

    def check_find_by_number(self, number: str):
        self.assertTrue(number)
        pass_info = self.connector.find_request_by_number(number)
        self.assertTrue(isinstance(pass_info, ApplicationInfoDTO))

    def test_getlist(self):
        self.assertTrue(isinstance(i, ApplicationFromTableDTO) for i in self.connector.get_requests_list())

    def test_passes_info(self):
        all_passes = self.connector.get_requests_list()
        for i in all_passes:
            with self.subTest("Ошибка по получению информации о заявке", pass_number=i.number):
                self.check_find_by_number(i.number)


if __name__ == "__main__":
    unittest.main()
