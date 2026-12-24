from html.parser import HTMLParser
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
PAGES = (
    "index.html",
    "repositories.html",
    "workers.html",
    "squid.html",
    "model-dashboard.html",
    "trading-terminal.html",
)


class RouteParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.title = False
        self.h1 = False
        self.main = False
        self.capture_title = False
        self.capture_h1 = False
        self.text = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.capture_title = tag == "title"
        self.capture_h1 = tag == "h1"
        self.main = self.main or tag == "main"
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "title":
            self.capture_title = False
        if tag == "h1":
            self.capture_h1 = False

    def handle_data(self, data):
        text = data.strip()
        if text:
            self.text.append(text)
            self.title = self.title or self.capture_title
            self.h1 = self.h1 or self.capture_h1


class FrontendRouteTests(unittest.TestCase):
    def parse(self, filename):
        parser = RouteParser()
        parser.feed((ROOT / filename).read_text(encoding="utf-8"))
        return parser

    def test_frontend_files_respect_the_repository_line_limit(self):
        project = ROOT.parent
        skills_root = project / "trading-brain" / "skills"
        for path in project.rglob("*"):
            if not path.is_file() or {".git", ".venv", "venv", "node_modules", "__pycache__"} & set(path.parts):
                continue
            # The third-party claude-trading-skills bundle is imported verbatim per the
            # user's request; the repo's own files below remain subject to the 300-line cap.
            if skills_root in path.parents:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            with self.subTest(file=path.relative_to(project)):
                self.assertLessEqual(len(text.splitlines()), 300)

    def test_dashboard_has_a_goal_oriented_first_run_sequence(self):
        page = self.parse("index.html")
        text = " ".join(page.text).lower()
        self.assertIn("recommended setup", text)
        self.assertIn("choose approved repository roots", text)
        self.assertIn("connect cloudflare read-only", text)
        self.assertIn("inspect squid status", text)
        self.assertIn("repositories.html", page.links)
        self.assertIn("workers.html", page.links)
        self.assertIn("squid.html", page.links)

    def test_every_core_module_has_a_page(self):
        for filename in PAGES:
            with self.subTest(page=filename):
                self.assertTrue((ROOT / filename).is_file())
                page = self.parse(filename)
                self.assertTrue(page.title)
                self.assertTrue(page.h1)
                self.assertTrue(page.main)

    def test_trading_terminal_removes_demo_identity_and_adds_chat_loading(self):
        html = (ROOT / "trading-terminal.html").read_text(encoding="utf-8")
        chat = (ROOT / "assets/js/hooks/hermes-chat.mjs").read_text(encoding="utf-8")
        terminal_api = (ROOT / "assets/js/api/terminal.mjs").read_text(encoding="utf-8")
        css = (ROOT / "assets/css/quant-chat.css").read_text(encoding="utf-8")
        for marker in ("Jason", "15 Jun 2025", "Welcome back", "PAPER SESSION", "operator-card"):
            self.assertNotIn(marker, html)
        self.assertNotIn("Hermes is researching. The reply streams", chat)
        self.assertIn("chat-message--loading", chat)
        self.assertIn("loading-spinner", chat)
        self.assertIn("loading-spinner", css)
        self.assertIn("chat-message--loading", css)
        self.assertIn("chatStart", chat)
        self.assertIn("sessionId", chat)
        self.assertIn("getSessionId", chat)
        self.assertIn("session_id", terminal_api)

    def test_top_header_rail_and_account_are_aligned(self):
        html = (ROOT / "trading-terminal.html").read_text(encoding="utf-8")
        css = (ROOT / "assets/css/quant-layout.css").read_text(encoding="utf-8")
        console = (ROOT / "assets/js/hooks/trading-console.mjs").read_text(encoding="utf-8")
        self.assertIn(".quant-page .workspace", css)
        self.assertIn("margin-left: 0", css)
        self.assertIn(".quant-page .rail", css)
        self.assertIn("width: 100%", css)
        self.assertIn("flex: 1 1 auto", css)
        self.assertIn('class="sr-only">Account', html)
        self.assertNotIn("<span>ACCOUNT</span>", html)
        self.assertIn("hermes-chat.mjs?v=12", console)

    def test_frontend_ui_has_no_api_or_hook_indications(self):
        html = " ".join((ROOT / name).read_text(encoding="utf-8").lower() for name in PAGES)
        hook_names = (
            "repositories.mjs",
            "workers.mjs",
            "squid.mjs",
            "desk-console.mjs",
            "hermes-chat.mjs",
            "model-dashboard.mjs",
        )
        js = " ".join(
            (ROOT / "assets/js/hooks" / name).read_text(encoding="utf-8").lower()
            for name in hook_names
        )
        markers = (
            "github api",
            "local backend",
            "project hooks",
            "analytics request",
            "no request has been made",
            "server-side",
            "the endpoint is read",
            "callable endpoint",
            "local endpoint",
            "background · ultra",
            "the worker runs in the background",
            "worker idle",
            "background worker",
            "broker and exchange apis",
            "invalid request",
            "research job",
            "the decision endpoint",
            "status request failed",
            "the request could not be completed",
        )
        for label, text in (("page", html), ("hook", js)):
            for marker in markers:
                self.assertNotIn(marker, text, msg=f"{label} still shows {marker!r}")
        self.assertIn("ultra reasoning", html)
        self.assertIn("idle · solar-mini-4-5 · ultra", js)
        self.assertIn("broker and exchange references", html)

    def test_sidebar_routes_to_each_module(self):
        for filename in PAGES:
            with self.subTest(route=filename):
                page = self.parse("index.html")
                self.assertIn(filename, page.links)

    def test_repository_cloudflare_and_squid_pages_show_inactive_states(self):
        expected = {
            "repositories.html": "no repository roots configured",
            "workers.html": "not connected",
            "squid.html": "inspection pending",
        }
        for filename, phrase in expected.items():
            with self.subTest(page=filename):
                text = " ".join(self.parse(filename).text).lower()
                self.assertIn(phrase, text)

    def test_github_lookup_and_oauth_login_are_present_without_backend_labels(self):
        repositories = (ROOT / "repositories.html").read_text(encoding="utf-8").lower()
        workers = (ROOT / "workers.html").read_text(encoding="utf-8").lower()
        self.assertIn("github-form", repositories)
        self.assertIn("owner / repository", repositories)
        self.assertIn("oauth/cloudflare/start", workers)
        self.assertNotIn("data-api-index", repositories)
        self.assertNotIn("data-api-index", workers)

    def test_trading_page_exposes_quant_lab_and_read_only_boundaries(self):
        raw = (ROOT / "trading-terminal.html").read_text(encoding="utf-8").lower()
        self.assertNotIn("data-api-index", raw)
        self.assertNotIn("load sample", raw)
        self.assertNotIn("quant-load", raw)
        self.assertIn("stock pair uses alpaca 1d candles", raw)
        self.assertIn("quant lab", raw)
        self.assertIn("run quant lab", raw)
        self.assertIn("broker and exchange references", raw)
        self.assertIn("trading.conf", raw)
        self.assertIn("no live data", raw)

    def test_trading_paper_order_controls_are_present(self):
        raw = (ROOT / "trading-terminal.html").read_text(encoding="utf-8").lower()
        desk = (ROOT / "assets/js/hooks/desk-console.mjs").read_text(encoding="utf-8").lower()
        paper_ticket = (ROOT / "assets/js/hooks/paper-ticket.mjs").read_text(encoding="utf-8").lower()
        asset_list = (ROOT / "assets/js/hooks/asset-list.mjs").read_text(encoding="utf-8").lower()
        paper_ticket = f"{paper_ticket} {asset_list}"
        terminal = (ROOT / "assets/js/api/terminal.mjs").read_text(encoding="utf-8").lower()
        for marker in (
            "paper trading",
            "paper orders",
            "orderable stock",
            "ticket-asset",
            "ticket-order-type",
            "ticket-side-buy",
            "ticket-limit-price",
            "ticket-qty",
            "place-order",
            "ticket-order-status",
        ):
            self.assertIn(marker, raw)
        for marker in ("alpacaassets", "placeorder", "ticketasset", "ticketorderstatus", "loadcandles", "candlescanvas"):
            self.assertIn(marker, paper_ticket)
        self.assertIn("alpaca_assets: 5007", terminal)
        self.assertIn("place_order: 5008", terminal)
        self.assertIn("alpaca_candles: 5009", terminal)
        self.assertNotIn("execution disabled", raw)
        self.assertNotIn("simulation", raw)
        self.assertNotIn("no orders", raw)

    def test_hermes_recommendation_routes_and_ui_are_wired(self):
        raw = (ROOT / "trading-terminal.html").read_text(encoding="utf-8").lower()
        terminal = (ROOT / "assets/js/api/terminal.mjs").read_text(encoding="utf-8").lower()
        paper_ticket = (ROOT / "assets/js/hooks/paper-ticket.mjs").read_text(encoding="utf-8").lower()
        self.assertIn("hermes_recommend: 5010", terminal)
        self.assertIn("hermes_recommend_status: 5011", terminal)
        for marker in ("recommend-order", "recommend-apply", "recommendation-body", "recommend-status"):
            self.assertIn(marker, raw)
        for marker in ("order-recommendation.mjs", "asset-list.mjs", "mountrecommendation", "mountassetlist"):
            self.assertIn(marker, paper_ticket)
        self.assertIn("applyrecommendation", paper_ticket)
        self.assertIn("recommendation applied", paper_ticket)

    def test_model_console_page_and_hook_are_wired(self):
        page = self.parse("model-dashboard.html")
        text = " ".join(page.text).lower()
        hook = (ROOT / "assets/js/hooks/model-dashboard.mjs").read_text(
            encoding="utf-8"
        ).lower()
        api = (ROOT / "assets/js/api/model.mjs").read_text(encoding="utf-8").lower()
        self.assertIn("model console", text)
        self.assertIn("solar-mini-4-5", text)
        self.assertIn("ultra reasoning", text)
        self.assertIn("python scripts/model_chat.py", text)
        self.assertIn("mountchat", hook)
        self.assertIn("model_routes", api)
        self.assertIn("6002", api)
        self.assertIn("6003", api)

    def test_trading_console_resolves_hash_prefixed_ids(self):
        source = (ROOT / "assets/js/hooks/trading-console.mjs").read_text(encoding="utf-8").lower()
        self.assertIn('id.replace(/^#/, "")', source)
        for marker in ("decisionbutton", "ticketasset", "depthbars", "researchoutput"):
            self.assertIn(marker, source)

    def test_trading_hook_does_not_restore_demo_data(self):
        for filename in ("trading-console.mjs", "desk-console.mjs", "desk-view.mjs", "research-console.mjs"):
            hook = (ROOT / "assets/js/hooks" / filename).read_text(encoding="utf-8").lower()
            self.assertNotIn("quant-load", hook)
            self.assertNotIn("data.sample", hook)
            self.assertNotIn("load sample", hook)

    def test_squid_page_exposes_operator_controls_and_log_without_backend_labels(self):
        raw = (ROOT / "squid.html").read_text(encoding="utf-8").lower()
        self.assertNotIn("data-api-", raw)
        self.assertNotIn("module-status", raw)
        self.assertIn("service action phrase", raw)
        self.assertIn("apply phrase", raw)
        self.assertIn("outbound request log", raw)
        self.assertIn("blocked destination domains", raw)


if __name__ == "__main__":
    unittest.main()
