"""What `levare setup` does when the line falls."""

import hashlib
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from levare import sounds

WHOLE = bytes(range(256)) * 40


@pytest.fixture
def shaky(monkeypatch):
    """A server that cuts its first answer in the middle, and says what it was asked."""
    asked = []

    class Shaky(BaseHTTPRequestHandler):
        def do_GET(self):
            said = self.headers["Range"]
            asked.append((self.path, said))
            if self.path == "/none" or (self.path == "/busy" and len(asked) == 1):
                self.send_error(404 if self.path == "/none" else 503)
                return
            start = int(said[6:-1]) if said and self.path != "/deaf" else 0
            self.send_response(206 if start else 200)
            self.send_header("Content-Length", str(len(WHOLE) - start))
            self.end_headers()
            self.wfile.write(WHOLE[start : 4000 if len(asked) == 1 else None])

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Shaky)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(sounds, "WAITS", (0, 0))
    yield f"http://127.0.0.1:{server.server_port}", asked
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize(
    ("path", "ranges"),
    [("/file", [None, "bytes=4000-"]), ("/deaf", [None, "bytes=4000-"]), ("/busy", [None, None])],
)
def test_a_download_that_is_cut_goes_on(shaky, tmp_path, path, ranges):
    address, asked = shaky
    said = []
    found = sounds.download(address + path, tmp_path / "file", said.append)
    assert (tmp_path / "file").read_bytes() == WHOLE
    assert found == hashlib.sha256(WHOLE).hexdigest()
    assert [one for _, one in asked] == ranges
    assert "Again in 0 s" in said[0]


def test_what_is_not_there_is_not_asked_for_again(shaky, tmp_path):
    address, asked = shaky
    with pytest.raises(OSError, match="404"):
        sounds.download(f"{address}/none", tmp_path / "file", print)
    assert len(asked) == 1


def test_who_never_answers_is_left_after_some_times(monkeypatch, tmp_path):
    monkeypatch.setattr(sounds, "WAITS", (0, 0))
    said = []
    with pytest.raises(OSError, match="refused"):
        sounds.download("http://127.0.0.1:9/file", tmp_path / "file", said.append)
    assert len(said) == 2
