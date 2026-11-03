"""Bounded plain-text publisher excerpts; never scrape full articles."""
from html.parser import HTMLParser


class _Excerpt(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden-1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def publisher_summary(value, limit=420):
    if not isinstance(value, str):
        return ''
    parser = _Excerpt()
    parser.feed(value[:20_000])
    text = ' '.join(' '.join(parser.parts).split())
    return text[:limit-1].rstrip()+'…' if len(text) > limit else text
