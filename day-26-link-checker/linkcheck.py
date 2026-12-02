#!/usr/bin/env python3
"""Link Checker.

Checks a list of URLs and reports which ones are alive, which
redirect, and which are broken. Built for the two jobs where broken
links actually cost you something: keeping a docs site or README
honest, and auditing a sitemap before a release.

    python3 linkcheck.py https://example.com https://example.com/missing
    python3 linkcheck.py --file urls.txt --workers 20 --json report.json

How a URL is checked:
  * HEAD first, so no page body is downloaded. Some servers refuse
    HEAD (405/501), so those fall back to a GET that reads at most
    1 KiB and then closes the connection.
  * Redirects are followed manually, one hop at a time, so the full
    chain is recorded and loops / chains longer than --max-redirects
    are reported instead of silently ending somewhere unexpected.
  * Transient failures (timeouts, connection errors, 5xx) are
    retried with exponential backoff; 4xx responses are final,
    because retrying a 404 never makes it a 200.
  * Checks run concurrently in a thread pool; results are printed
    in the same order the URLs were given.

A URL is "broken" when it ends in a 4xx or 5xx response, or when
the request itself fails (DNS, TLS, timeout, too many redirects).
The exit code is 1 when any URL is broken, 0 otherwise, so the
tool slots straight into CI. Stdlib only.
"""

import argparse
import concurrent.futures
import json
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field

# Author: Mashhood Ali

DEFAULT_TIMEOUT = 10.0
DEFAULT_WORKERS = 10
DEFAULT_RETRIES = 1
DEFAULT_MAX_REDIRECTS = 5
MAX_BODY_READ = 1024
BACKOFF_BASE = 0.5

REDIRECT_CODES = {301, 302, 303, 307, 308}


@dataclass
class CheckResult:
    """One URL's verdict, plus everything needed to explain it."""

    url: str
    category: str  # ok | redirect | client-error | server-error | error
    status: int | None = None
    final_url: str | None = None
    elapsed_ms: float = 0.0
    attempts: int = 0
    redirects: list[str] = field(default_factory=list)
    error: str | None = None

    @property
    def broken(self) -> bool:
        return self.category in ("client-error", "server-error", "error")

    def to_dict(self) -> dict:
        return asdict(self)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Stop urllib following redirects so the caller can walk the chain."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _classify(status: int) -> str:
    if 200 <= status < 300:
        return "ok"
    if 300 <= status < 400:
        return "redirect"
    if 400 <= status < 500:
        return "client-error"
    return "server-error"


def _build_opener(insecure: bool, user_agent: str) -> urllib.request.OpenerDirector:
    handlers: list = [_NoRedirect()]
    if insecure:
        ctx = ssl._create_unverified_context()
        handlers.append(urllib.request.HTTPSHandler(context=ctx))
    opener = urllib.request.build_opener(*handlers)
    opener.addheaders = [("User-Agent", user_agent)]
    return opener


def _single_request(opener, url: str, method: str, timeout: float):
    """One request, returning (status, headers, body-bytes-read)."""
    request = urllib.request.Request(url, method=method)
    with opener.open(request, timeout=timeout) as response:
        body = response.read(MAX_BODY_READ) if method == "GET" else b""
        return response.status, response.headers, body


def check_url(url: str, *, opener, timeout: float, retries: int,
              max_redirects: int) -> CheckResult:
    """Check one URL end to end, following its redirect chain."""
    result = CheckResult(url=url, category="error")
    current = url
    chain: list[str] = []

    for hop in range(max_redirects + 1):
        method = "HEAD"
        last_error: str | None = None
        status: int | None = None
        headers = None

        # Retry loop for this hop only: a timeout on hop 2 should not
        # restart the whole chain from hop 1.
        for attempt in range(retries + 1):
            result.attempts += 1
            started = time.monotonic()
            try:
                status, headers, _ = _single_request(
                    opener, current, method, timeout)
                result.elapsed_ms = (time.monotonic() - started) * 1000
                break
            except urllib.error.HTTPError as exc:
                result.elapsed_ms = (time.monotonic() - started) * 1000
                if method == "HEAD" and exc.code in (405, 501):
                    # Server refuses HEAD; retry this URL as a GET.
                    method = "GET"
                    continue
                status, headers = exc.code, exc.headers
                break
            except urllib.error.URLError as exc:
                result.elapsed_ms = (time.monotonic() - started) * 1000
                last_error = _describe_url_error(exc)
                if attempt < retries:
                    time.sleep(BACKOFF_BASE * (2 ** attempt))
                    continue
                result.error = last_error
                return result
            except (TimeoutError, OSError) as exc:
                result.elapsed_ms = (time.monotonic() - started) * 1000
                last_error = f"{type(exc).__name__}: {exc}"
                if attempt < retries:
                    time.sleep(BACKOFF_BASE * (2 ** attempt))
                    continue
                result.error = last_error
                return result

        if status is None:  # pragma: no cover - defensive
            result.error = last_error or "unknown error"
            return result

        if status in REDIRECT_CODES:
            location = headers.get("Location") if headers is not None else None
            if not location:
                result.status = status
                result.category = "redirect"
                result.final_url = current
                result.redirects = chain
                result.error = "redirect with no Location header"
                return result
            if hop == max_redirects:
                result.status = status
                result.category = "error"
                result.final_url = current
                result.redirects = chain
                result.error = (
                    f"too many redirects (over {max_redirects} hops)")
                return result
            nxt = urllib.parse.urljoin(current, location)
            chain.append(nxt)
            current = nxt
            continue

        # Final response for this URL.
        result.status = status
        result.category = _classify(status)
        result.final_url = current
        result.redirects = chain
        if status >= 500 and retries:
            # A 5xx may be a blip, so one retry of the final URL is
            # worth it before calling it broken. A retry that itself
            # redirects is not followed here; the 5xx stands.
            time.sleep(BACKOFF_BASE)
            retry = check_url_once(opener, current, timeout)
            if retry is not None and retry[0] not in REDIRECT_CODES:
                result.status = retry[0]
                result.category = _classify(retry[0])
                result.attempts += 1
        return result

    result.error = f"too many redirects (over {max_redirects} hops)"
    return result


def check_url_once(opener, url: str, timeout: float):
    """One HEAD (GET on 405/501), no redirect following, no retries.

    Returns (status, headers) or None when the request itself fails.
    Used only for a single 5xx retry inside check_url.
    """
    for method in ("HEAD", "GET"):
        try:
            status, headers, _ = _single_request(opener, url, method, timeout)
            return status, headers
        except urllib.error.HTTPError as exc:
            if method == "HEAD" and exc.code in (405, 501):
                continue
            return exc.code, exc.headers
        except (urllib.error.URLError, TimeoutError, OSError):
            return None
    return None


def _describe_url_error(exc: urllib.error.URLError) -> str:
    reason = exc.reason
    if isinstance(reason, ssl.SSLCertVerificationError):
        return f"TLS certificate error: {reason}"
    if isinstance(reason, ssl.SSLError):
        return f"TLS error: {reason}"
    if isinstance(reason, TimeoutError):
        return "timed out"
    if isinstance(reason, OSError):
        return f"{type(reason).__name__}: {reason}"
    return str(reason)


def collect_urls(args: list[str], file: str | None) -> list[str]:
    """URLs from the command line and/or a file, deduped in order."""
    seen: set[str] = set()
    urls: list[str] = []

    def add(raw: str) -> None:
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            return
        if "://" not in raw:
            raw = "https://" + raw
        if raw not in seen:
            seen.add(raw)
            urls.append(raw)

    for value in args:
        add(value)
    if file:
        with open(file, encoding="utf-8") as handle:
            for line in handle:
                add(line)
    return urls


def format_result(result: CheckResult) -> str:
    status = str(result.status) if result.status is not None else "----"
    label = {
        "ok": "OK   ",
        "redirect": "REDIR",
        "client-error": "FAIL ",
        "server-error": "FAIL ",
        "error": "ERROR",
    }[result.category]
    line = f"{label} {status:>4} {result.elapsed_ms:7.0f}ms  {result.url}"
    if result.redirects:
        line += f"  ->  {' -> '.join(result.redirects)}"
    if result.error:
        line += f"  ({result.error})"
    return line


def summarize(results: list[CheckResult]) -> dict:
    counts = {"ok": 0, "redirect": 0, "client-error": 0,
              "server-error": 0, "error": 0}
    for result in results:
        counts[result.category] += 1
    broken = sum(1 for r in results if r.broken)
    total_ms = sum(r.elapsed_ms for r in results)
    slowest = max(results, key=lambda r: r.elapsed_ms, default=None)
    return {
        "checked": len(results),
        "ok": counts["ok"],
        "redirect": counts["redirect"],
        "client_error": counts["client-error"],
        "server_error": counts["server-error"],
        "errors": counts["error"],
        "broken": broken,
        "total_ms": round(total_ms),
        "slowest_url": slowest.url if slowest else None,
        "slowest_ms": round(slowest.elapsed_ms) if slowest else None,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check a list of URLs and report which ones are broken.")
    parser.add_argument("urls", nargs="*", help="URLs to check")
    parser.add_argument("--file", "-f", metavar="FILE",
                        help="file with one URL per line (# comments allowed)")
    parser.add_argument("--workers", "-w", type=int, default=DEFAULT_WORKERS,
                        help=f"concurrent checks (default {DEFAULT_WORKERS})")
    parser.add_argument("--timeout", "-t", type=float, default=DEFAULT_TIMEOUT,
                        help=f"seconds per request (default {DEFAULT_TIMEOUT})")
    parser.add_argument("--retries", "-r", type=int, default=DEFAULT_RETRIES,
                        help=f"retries on transient failures "
                             f"(default {DEFAULT_RETRIES})")
    parser.add_argument("--max-redirects", type=int,
                        default=DEFAULT_MAX_REDIRECTS,
                        help=f"max redirects to follow "
                             f"(default {DEFAULT_MAX_REDIRECTS})")
    parser.add_argument("--user-agent", default="linkcheck/1.0",
                        help="User-Agent header to send")
    parser.add_argument("--insecure", action="store_true",
                        help="skip TLS certificate verification")
    parser.add_argument("--json", metavar="FILE",
                        help="also write results and summary as JSON")
    parser.add_argument("--quiet", "-q", action="store_true",
                        help="print only the summary")
    args = parser.parse_args(argv)

    try:
        urls = collect_urls(args.urls, args.file)
    except OSError as exc:
        print(f"linkcheck: cannot read URL file: {exc}", file=sys.stderr)
        return 2
    if not urls:
        parser.error("no URLs given (pass URLs or --file)")

    opener = _build_opener(args.insecure, args.user_agent)
    started = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(
            max_workers=max(1, args.workers)) as pool:
        results = list(pool.map(
            lambda u: check_url(u, opener=opener, timeout=args.timeout,
                                retries=args.retries,
                                max_redirects=args.max_redirects),
            urls))
    wall_ms = (time.monotonic() - started) * 1000

    if not args.quiet:
        for result in results:
            print(format_result(result))
        print()

    summary = summarize(results)
    summary["wall_ms"] = round(wall_ms)
    parts = [f'{summary["checked"]} checked in {wall_ms / 1000:.1f}s',
             f'{summary["ok"]} OK']
    if summary["redirect"]:
        parts.append(f'{summary["redirect"]} redirect')
    if summary["client_error"]:
        parts.append(f'{summary["client_error"]} client error')
    if summary["server_error"]:
        parts.append(f'{summary["server_error"]} server error')
    if summary["errors"]:
        parts.append(f'{summary["errors"]} request error')
    print("Summary: " + ", ".join(parts) + ".")
    if summary["broken"]:
        print(f'Broken: {summary["broken"]} URL(s):')
        for result in results:
            if result.broken:
                detail = (f"HTTP {result.status}" if result.status
                          else result.error or "request failed")
                print(f"  - {result.url} ({detail})")
    if summary["slowest_url"]:
        print(f'Slowest: {summary["slowest_url"]} '
              f'({summary["slowest_ms"]}ms)')

    if args.json:
        payload = {"summary": summary,
                   "results": [r.to_dict() for r in results]}
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
        print(f"JSON report written to {args.json}")

    return 1 if summary["broken"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
