"""Check a disposable installation over HTTP with its temporary administrator."""
import http.cookiejar
import io
import json
import secrets
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def check(port, initial_password):
    base = f"http://127.0.0.1:{int(port)}"
    browser = build_opener(NoRedirect(), HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def request(path, expected, form=None):
        body = urlencode(form).encode() if form is not None else None
        try:
            response = browser.open(Request(base + path, data=body), timeout=10)
        except HTTPError as error:
            response = error
        with response:
            assert response.code == expected, (path, response.code, expected)
            return response.headers, response.read()

    assert json.loads(request("/healthz", 200)[1])["ready"]
    headers, _ = request("/login", 303, {"username": "admin", "password": initial_password})
    assert headers["Location"] == "/change-password"
    assert "请设置新密码" in request(headers["Location"], 200)[1].decode()
    request("/api/state", 403)
    password = "Ci!" + secrets.token_urlsafe(24)
    fields = {"current": initial_password, "password": password, "confirmation": password}
    headers, _ = request("/change-password", 303, fields)
    assert headers["Location"] == "/login"
    request("/api/state", 401)
    request("/login", 401, {"username": "admin", "password": initial_password})
    headers, _ = request("/login", 303, {"username": "admin", "password": password})
    assert headers["Location"] == "/"
    home_html = request("/", 200)[1].decode()
    assert 'id="app"' in home_html or "academyServer" in home_html
    assert "academyServer" in request("/legacy", 200)[1].decode()
    assert json.loads(request("/api/state", 200)[1])["user"]["id"] == "admin"
    report = request("/api/report.xlsx?" + urlencode({"tab": "课程明细", "from": "2026-01-01"}), 200)[1]
    with ZipFile(io.BytesIO(report)) as book:
        assert "已开始人数" in book.read("xl/worksheets/sheet1.xml").decode()
    print("HTTP smoke passed")


if __name__ == "__main__":
    check(sys.argv[1], Path(sys.argv[2]).read_text().strip())
