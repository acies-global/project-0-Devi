import pytest

from app.chunker import (
    chunk_heading_sentence,
    chunk_markdown,
    chunk_plain_text,
)

# Plain text chunkin


def test_plain_text_single_chunk():
    result = chunk_plain_text("This is a simple document.", size=20)

    assert result == ["This is a simple document."]


def test_plain_text_multiple_chunks():
    text = (
        "First sentence has several words. "
        "Second sentence has several words. "
        "Third sentence has several words."
    )

    result = chunk_plain_text(text, size=7)

    assert len(result) > 1
    assert all(chunk.strip() for chunk in result)


def test_plain_text_empty():
    assert chunk_plain_text("", size=10) == []


def test_plain_text_whitespace_only():
    assert chunk_plain_text("   \n  ", size=10) == []


def test_plain_text_preserves_paragraphs():
    text = """First paragraph contains information.

Second paragraph contains more information."""

    result = chunk_plain_text(text, size=100)

    assert len(result) == 1
    assert "First paragraph" in result[0]
    assert "Second paragraph" in result[0]


def test_plain_text_long_sentence_is_split():
    text = "one two three four five six seven eight nine ten"

    result = chunk_plain_text(text, size=4)

    assert result == [
        "one two three four",
        "five six seven eight",
        "nine ten",
    ]


# Markdown heading chunkin


def test_markdown_heading_chunking():
    text = """# Authentication

Authentication verifies user identity.

# Authorization

Authorization determines user permissions."""

    result = chunk_markdown(text, size=100, min_size=0)

    assert len(result) == 2
    assert result[0].startswith("Authentication")
    assert result[1].startswith("Authorization")


def test_multiple_heading_levels():
    text = """# Main Heading

Main content.

## Sub Heading

Subheading content.

### Third Level Heading

Third-level content."""

    result = chunk_markdown(text, size=100, min_size=0)

    assert len(result) == 3
    assert result[0].startswith("Main Heading")
    assert result[1].startswith("Main Heading > Sub Heading")
    assert result[2].startswith("Main Heading > Sub Heading > Third Level Heading")


def test_text_before_first_heading():
    text = """Introduction paragraph.

# Main Heading

Main heading content."""

    result = chunk_markdown(text, size=100, min_size=0)

    assert len(result) == 2
    assert result[0] == "Introduction paragraph."
    assert result[1].startswith("Main Heading")


def test_heading_preserved_across_chunks():
    text = """# Authentication

First sentence has several words.
Second sentence has several words.
Third sentence has several words."""

    result = chunk_markdown(text, size=9, overlap=0, min_size=0)

    assert len(result) > 1
    assert all(chunk.startswith("Authentication") for chunk in result)


def test_nested_heading_path():
    text = """# Security

## Authentication

Authentication verifies identity."""

    result = chunk_markdown(text, size=100, min_size=0)

    assert len(result) == 1
    assert result[0].startswith("Security > Authentication")


def test_heading_only_document():
    text = "# Authentication"

    result = chunk_markdown(text, size=100)

    # Headings without body content are not emitted as chunks.
    assert result == []


def test_empty_heading_chunking():
    assert chunk_markdown("", size=100) == []


def test_heading_document_without_content():
    text = """# Authentication

## Authorization

### Security"""

    result = chunk_markdown(text, size=100)

    assert result == []


# Heading mergin


def test_small_related_sections_are_merged():
    text = """# Authentication

Authentication verifies identity.

## Authorization

Authorization controls permissions."""

    result = chunk_markdown(text, size=100, min_size=20)

    assert len(result) == 1
    assert "Authentication verifies identity." in result[0]
    assert "Authorization controls permissions." in result[0]


def test_small_section_merging_can_be_disabled():
    text = """# Authentication

Authentication verifies identity.

## Authorization

Authorization controls permissions."""

    result = chunk_markdown(text, size=100, min_size=0)

    assert len(result) == 2


# Sentence-aware chunkin


def test_sentence_aware_chunking():
    text = (
        "First sentence is complete. Second sentence is also complete. Third sentence is complete."
    )

    result = chunk_plain_text(text, size=7)

    assert len(result) > 1
    assert all(chunk.strip() for chunk in result)


def test_exclamation_and_question_boundaries():
    text = "Are you authenticated? Access granted! The session is active."

    result = chunk_plain_text(text, size=5)

    assert len(result) > 1


def test_abbreviation_handling():
    text = "Dr. Smith works here. He is a doctor."

    result = chunk_plain_text(text, size=100)

    assert len(result) == 1
    assert "Dr. Smith" in result[0]


# Overla


def test_plain_text_overlap():
    text = (
        "First sentence has four words. "
        "Second sentence has four words. "
        "Third sentence has four words."
    )

    result = chunk_plain_text(text, size=13, overlap=6)

    assert len(result) == 2
    assert "Second sentence has four words." in result[0]
    assert "Second sentence has four words." in result[1]


def test_zero_overlap():
    text = "First sentence has four words. Second sentence has four words."

    result = chunk_plain_text(text, size=4, overlap=0)

    assert len(result) == 4
    assert "First sentence" in result[0]
    assert "Second sentence" in result[2]


# Code block handlin


def test_code_block_is_preserved():
    text = """# Example

```python
def hello():
    print("Hello")
```"""

    result = chunk_markdown(text, size=100, min_size=0)

    assert len(result) == 1
    assert "def hello():" in result[0]
    assert 'print("Hello")' in result[0]
    assert "```python" in result[0]
    assert "```" in result[0]


# Table handlin


def test_markdown_table_is_preserved():
    text = """# Employees

| Name | Role |
| --- | --- |
| John | Developer |
| Jane | Tester |"""

    result = chunk_markdown(text, size=100, min_size=0)

    assert len(result) == 1
    assert "| Name | Role |" in result[0]
    assert "| John | Developer |" in result[0]
    assert "| Jane | Tester |" in result[0]


# List handlin


def test_list_items_are_preserved():
    text = """# Tasks

- Read document
- Clean document
- Generate chunks"""

    result = chunk_markdown(text, size=100, min_size=0)

    assert len(result) == 1
    assert "- Read document" in result[0]
    assert "- Clean document" in result[0]
    assert "- Generate chunks" in result[0]


# Front matter and normalizatio


def test_markdown_front_matter_is_removed():
    text = """---
title: Sample Document
author: Devi
---

# Introduction

This is the document content."""

    result = chunk_markdown(text, size=100, min_size=0)

    assert len(result) == 1
    assert "title: Sample Document" not in result[0]
    assert "Introduction" in result[0]


def test_plain_text_front_matter_is_not_removed():
    text = """---
title: Sample Document
---

This is plain text."""

    result = chunk_plain_text(text, size=100)

    assert len(result) == 1
    assert "title: Sample Document" in result[0]


def test_windows_line_endings():
    text = "First paragraph.\r\n\r\nSecond paragraph."

    result = chunk_plain_text(text, size=100)

    assert len(result) == 1
    assert "\r" not in result[0]


# Pipeline adapte


def test_adapter_routes_txt_to_plain_text():
    text = "This is a plain text document."

    result = chunk_heading_sentence(
        text,
        size=100,
        overlap=0,
        file_type="txt",
    )

    assert result == ["This is a plain text document."]


def test_adapter_defaults_to_markdown():
    text = """# Introduction

This is Markdown content."""

    result = chunk_heading_sentence(text, size=100, overlap=0)

    assert len(result) == 1
    assert result[0].startswith("Introduction")


# Title handlin


def test_document_title_is_added():
    text = """# Authentication

Authentication verifies identity."""

    result = chunk_markdown(
        text,
        size=100,
        min_size=0,
        title="Security Guide",
    )

    assert len(result) == 1
    assert result[0].startswith("Security Guide > Authentication")


def test_title_is_not_duplicated():
    text = """# Security Guide

This is the content."""

    result = chunk_markdown(
        text,
        size=100,
        min_size=0,
        title="Security Guide",
    )

    assert result[0].startswith("Security Guide")
    assert result[0].count("Security Guide") == 1


# Invalid chunk setting


@pytest.mark.parametrize(
    ("size", "overlap"),
    [
        (0, 0),
        (-1, 0),
        (4, 4),
        (4, 5),
        (4, -1),
    ],
)
def test_invalid_plain_text_settings(size, overlap):
    with pytest.raises(ValueError):
        chunk_plain_text("Some text.", size=size, overlap=overlap)


@pytest.mark.parametrize(
    ("size", "overlap"),
    [
        (0, 0),
        (-1, 0),
        (10, 10),
        (10, 11),
        (10, -1),
    ],
)
def test_invalid_markdown_settings(size, overlap):
    with pytest.raises(ValueError):
        chunk_markdown("Some text.", size=size, overlap=overlap)


@pytest.mark.parametrize(
    ("size", "overlap"),
    [
        (0, 0),
        (-1, 0),
        (10, 10),
        (10, 11),
        (10, -1),
    ],
)
def test_invalid_adapter_settings(size, overlap):
    with pytest.raises(ValueError):
        chunk_heading_sentence(
            "Some text.",
            size=size,
            overlap=overlap,
        )
