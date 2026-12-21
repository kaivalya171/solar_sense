"""Property 6: Tariff_Book round trip. Validates: Requirements 3.4, 4.2"""

from hypothesis import given

from app.core.data.tariff_book import dump_tariff_book, parse_tariff_book
from tests.property.strategies import tariff_books


@given(tariff_books())
def test_load_of_dump_is_identity(book):
    assert parse_tariff_book(dump_tariff_book(book)) == book
