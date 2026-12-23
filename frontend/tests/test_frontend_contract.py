from html.parser import HTMLParser
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class PageContract(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = False
        self.main = False
        self.h1 = False
        self.links = []
        self.stylesheets = []
        self.text = []
        self.in_title = False
        self.in_h1 = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.in_title = tag == "title"
        self.in_h1 = tag == "h1"
        self.main = self.main or tag == "main"
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])
        if tag == "link" and attrs.get("rel") == "stylesheet":
            self.stylesheets.append(attrs.get("href", ""))

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "h1":
            self.in_h1 = False

    def handle_data(self, data):
        value = data.strip()
        if value:
            self.text.append(value)
            if self.in_title:
                self.title = True
            if self.in_h1:
                self.h1 = True


class FrontendContractTests(unittest.TestCase):
    def inspect(self, filename):
        parser = PageContract()
        parser.feed((ROOT / filename).read_text(encoding="utf-8"))
        return parser

    def test_dashboard_links_to_trading_terminal(self):
        page = self.inspect("index.html")
        self.assertTrue(page.title)
        self.assertTrue(page.main)
        self.assertTrue(page.h1)
        self.assertIn("trading-terminal.html", page.links)

    def test_terminal_is_clearly_non_live_and_has_no_order_execution(self):
        page = self.inspect("trading-terminal.html")
        text = " ".join(page.text).lower()
        self.assertTrue(page.title)
        self.assertTrue(page.main)
        self.assertTrue(page.h1)
        self.assertIn("no live", text)
        self.assertIn("paper orders", text)

    def test_local_stylesheets_exist(self):
        for filename in ("index.html", "trading-terminal.html"):
            page = self.inspect(filename)
            self.assertTrue(page.stylesheets)
            for stylesheet in page.stylesheets:
                self.assertTrue((ROOT / stylesheet.split("?", 1)[0]).is_file(), stylesheet)


if __name__ == "__main__":
    unittest.main()
