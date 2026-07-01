from bot.handlers.idea import _URL_RE, _extract_url


def test_extract_url_from_text_with_url():
    text = "RICE for dinner https://reddit.com/r/productmanagement/comments/abc"
    url, clean = _extract_url(text)
    assert url == "https://reddit.com/r/productmanagement/comments/abc"
    assert "https://" not in clean
    assert "RICE" in clean


def test_extract_url_strips_trailing_punctuation():
    text = "Funny post https://reddit.com/r/humor/comments/xyz. Really good."
    url, clean = _extract_url(text)
    assert url == "https://reddit.com/r/humor/comments/xyz"


def test_extract_url_returns_none_when_no_url():
    text = "No URL here at all"
    url, clean = _extract_url(text)
    assert url is None
    assert clean == text
