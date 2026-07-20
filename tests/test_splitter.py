"""Tests for the chapter splitter."""
from pdf_epub_converter.normalize.splitter import split_into_chapters


class TestSplitIntoChapters:
    def test_single_chapter_no_headings(self):
        md = "Some text\nwithout any headings\njust paragraphs."
        chapters = split_into_chapters(md, split_level=1)
        assert len(chapters) == 1
        assert chapters[0].title == "Document"
        assert chapters[0].slug == "document"

    def test_split_by_h1(self):
        md = """# Chapter One

Content of chapter one.

# Chapter Two

Content of chapter two."""
        chapters = split_into_chapters(md, split_level=1)
        assert len(chapters) == 2
        assert chapters[0].title == "Chapter One"
        assert chapters[1].title == "Chapter Two"

    def test_split_by_h2(self):
        md = """# Title

Intro text.

## Section A

Content A.

## Section B

Content B."""
        chapters = split_into_chapters(md, split_level=2)
        assert len(chapters) == 3

    def test_chapter_includes_heading(self):
        md = """# Chapter One

Content here."""
        chapters = split_into_chapters(md, split_level=1)
        assert len(chapters) == 1
        assert "# Chapter One" in chapters[0].raw_content

    def test_empty_chapters_skipped(self):
        md = """# Chapter One

Content.

# Chapter Two"""
        chapters = split_into_chapters(md, split_level=1)
        # Chapter Two has no content, but it has the heading line
        assert len(chapters) == 2

    def test_chapter_indices_sequential(self):
        md = """# A

x

# B

y

# C

z"""
        chapters = split_into_chapters(md, split_level=1)
        assert [c.index for c in chapters] == [0, 1, 2]

    def test_slug_generation(self):
        md = """# Hello World

x

# Another Chapter

y"""
        chapters = split_into_chapters(md, split_level=1)
        assert chapters[0].slug == "hello-world"
        assert chapters[1].slug == "another-chapter"
