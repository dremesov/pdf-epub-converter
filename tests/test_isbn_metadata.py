"""Tests for ISBN extraction and metadata enrichment."""
from pdf_epub_converter.config import BookMetadata
from pdf_epub_converter.extract.isbn_metadata import extract_isbn, enrich_metadata


class TestExtractIsbn:
    def test_isbn13_with_hyphens(self):
        text = "ISBN: 979-8-341-60056-0"
        assert extract_isbn(text) == "9798341600560"

    def test_isbn13_without_hyphens(self):
        text = "ISBN 9798341600560"
        assert extract_isbn(text) == "9798341600560"

    def test_isbn13_no_prefix(self):
        text = "978-3-16-148410-0"
        assert extract_isbn(text) == "9783161484100"

    def test_isbn10_with_hyphens(self):
        text = "ISBN 0-596-52068-9"
        assert extract_isbn(text) == "0596520689"

    def test_isbn10_no_prefix(self):
        text = "ISBN 0596520689"
        assert extract_isbn(text) == "0596520689"

    def test_isbn10_ends_with_x(self):
        text = "ISBN 0-596-52068-X"
        assert extract_isbn(text) == "059652068X"

    def test_prefers_isbn13_over_isbn10(self):
        text = "ISBN: 978-0-596-52068-7 (also available as 0-596-52068-9)"
        assert extract_isbn(text) == "9780596520687"

    def test_no_isbn(self):
        assert extract_isbn("This text has no ISBN numbers") is None

    def test_in_isbn_prefix(self):
        text = "ISBN: 978-1-449-37280-6"
        assert extract_isbn(text) == "9781449372806"


class TestEnrichMetadata:
    def test_skipped_when_author_and_title_ok(self):
        md = BookMetadata(title="Known Title", author="Known Author", language="en")
        result = enrich_metadata(md, "ISBN: 978-0-596-52068-7")
        assert result.author == "Known Author"

    def test_skipped_when_no_isbn(self):
        md = BookMetadata(title="", author="Unknown", language="en")
        result = enrich_metadata(md, "no isbn here")
        assert result.author == "Unknown"

    def test_enriches_author_when_unknown(self):
        md = BookMetadata(title="", author="Unknown", language="en")
        text = "ISBN: 978-1-492-05220-3"
        result = enrich_metadata(md, text)
        assert result.author != "Unknown"

    def test_enriches_title_when_empty(self):
        md = BookMetadata(title="", author="Unknown", language="en")
        text = "ISBN: 978-1-492-05220-3"
        result = enrich_metadata(md, text)
        assert result.title != ""

    def test_does_not_override_existing_title(self):
        md = BookMetadata(title="Existing Title", author="Unknown", language="en")
        text = "ISBN: 978-1-492-05220-3"
        result = enrich_metadata(md, text)
        assert result.title == "Existing Title"
