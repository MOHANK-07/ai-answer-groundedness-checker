"""Explicitly opt in. This sends only a fictional one-line policy."""

import os

import pytest

from grounded import OpenRouter, Request, check


@pytest.mark.skipif(
    os.getenv("RUN_LIVE") != "1", reason="Live OpenRouter test disabled"
)
def test_openrouter():
    line = "Custom mugs cannot be returned."
    report = check(Request(reference=line, answer=line), OpenRouter.configured())
    assert report.groundedness == 1
    assert report.claims[0].evidence == line
