"""Safe HTTPS access: allow-listed hosts, retries, resume.

Publisher metadata is untrusted: every URL, including redirects, is checked.
Certificate verification uses the Python default and is never relaxed.
"""

import http.client
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlencode, urlsplit

USER_AGENT = "HydroPulse-research/1.0"
OFFICIAL_HOSTS = frozenset({
    "nwdp.nwic.gov.in", "nwdp.nwic.in", "imdpune.gov.in", "www.imdpune.gov.in",
    "data.gov.in", "www.data.gov.in", "tgdps.telangana.gov.in",
    "www.tgdps.telangana.gov.in", "data.telangana.gov.in",
})
CHUNK = 1 << 20
RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


class FetchError(RuntimeError):
    """A request failed or was refused."""


class UrlPolicy:
    def __init__(self, hosts=OFFICIAL_HOSTS, schemes=("https",)):
        self.hosts, self.schemes = frozenset(hosts), tuple(schemes)

    def check(self, url: str) -> str:
        parts = urlsplit(url)
        if parts.scheme not in self.schemes or parts.hostname not in self.hosts:
            raise FetchError(f"URL not allowed: {parts.scheme}://{parts.hostname}")
        if parts.username or parts.password:
            raise FetchError("URL must not contain credentials")
        return url


class _CheckedRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, policy: UrlPolicy):
        self.policy = policy

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.policy.check(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Fetcher:
    def __init__(self, policy: UrlPolicy | None = None, attempts: int = 5,
                 timeout: float = 60.0, backoff: float = 5.0, sleep=time.sleep,
                 min_interval: float = 1.0):
        self.min_interval, self._last_request = min_interval, None
        self.policy = policy or UrlPolicy()
        self.attempts, self.timeout, self.backoff, self.sleep = attempts, timeout, backoff, sleep
        self.opener = urllib.request.build_opener(_CheckedRedirect(self.policy))

    def _open(self, url: str, headers: dict | None = None, form: dict | None = None):
        request = urllib.request.Request(
            self.policy.check(url), headers={"User-Agent": USER_AGENT, **(headers or {})},
            data=None if form is None else urlencode(form).encode("ascii"))
        if self._last_request is not None:  # don't hammer the publisher
            wait = self.min_interval - (time.monotonic() - self._last_request)
            if wait > 0:
                self.sleep(wait)
        self._last_request = time.monotonic()
        return self.opener.open(request, timeout=self.timeout)

    def _retry(self, action, what: str):
        last = None
        for attempt in range(self.attempts):
            asked = 0  # seconds the server asked us to wait
            try:
                return action()
            except urllib.error.HTTPError as error:
                if error.code not in RETRYABLE_STATUS:
                    raise FetchError(f"{what}: HTTP {error.code}") from error
                last = f"HTTP {error.code}"
                header = (error.headers.get("Retry-After") or "").strip()
                asked = int(header) if header.isdecimal() else 0
            except (urllib.error.URLError, TimeoutError, ConnectionError, ssl.SSLError,
                    http.client.HTTPException) as error:
                if isinstance(getattr(error, "reason", error), ssl.SSLCertVerificationError):
                    raise FetchError(f"{what}: certificate verification failed") from error
                last = str(getattr(error, "reason", error))
            if attempt + 1 < self.attempts:
                self.sleep(min(max(self.backoff * 2 ** attempt, asked), 120))
        raise FetchError(f"{what}: failed after {self.attempts} attempts ({last})")

    def get_bytes(self, url: str, limit: int = 20_000_000) -> bytes:
        def action():
            with self._open(url) as response:
                body = response.read(limit + 1)
            if len(body) > limit:
                raise FetchError(f"response larger than {limit} bytes")
            return body
        return self._retry(action, "request")

    def download(self, url: str, part: Path, max_bytes: int,
                 form: dict | None = None) -> None:
        """Download into ``part``, resuming an earlier partial file when the server allows.

        Raises unless the whole body announced by the server has arrived. A form
        download (POST) can't be resumed, so it always starts again.
        """
        def action():
            if form is not None:
                part.unlink(missing_ok=True)
            have = part.stat().st_size if part.exists() else 0
            headers = {"Range": f"bytes={have}-"} if have else {}
            try:
                response = self._open(url, headers, form)
            except urllib.error.HTTPError as error:
                if error.code == 416 and have:  # the partial file doesn't match this resource
                    part.unlink()
                    raise ConnectionError("stale partial file removed") from error
                raise
            with response:
                resumed = have and response.status == 206
                if resumed:
                    content_range = response.headers.get("Content-Range", "")
                    if not content_range.startswith(f"bytes {have}-"):
                        part.unlink()
                        raise ConnectionError("server resumed at the wrong position")
                total = have if resumed else 0
                length = response.headers.get("Content-Length")
                expected = total + int(length) if length is not None else None
                with open(part, "ab" if resumed else "wb") as handle:
                    while chunk := response.read(CHUNK):
                        total += len(chunk)
                        if total > max_bytes:
                            break
                        handle.write(chunk)
                if total > max_bytes:
                    part.unlink()  # resuming it could never succeed
                    raise FetchError(f"download larger than {max_bytes} bytes")
                if expected is not None and total != expected:
                    raise ConnectionError(f"truncated: {total} of {expected} bytes")
        self._retry(action, "download")
