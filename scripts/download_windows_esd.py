#!/usr/bin/env python3
"""Download a Windows ESD, following Google Drive's large-file confirmation."""

import http.cookiejar
import os
import re
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener

WIM_MAGIC = b"MSWIM\x00\x00\x00"
DOWNLOAD_WARNING = re.compile(rb"[?&]confirm=([A-Za-z0-9_-]+)")
FORM_CONFIRM = re.compile(
    rb"""name=["']confirm["'][^>]*value=["']([^"']+)["']""",
    re.IGNORECASE,
)


class DownloadError(Exception):
    pass


def _confirmation_token(body: bytes, cookies) -> str | None:
    for cookie in cookies:
        if cookie.name.startswith("download_warning"):
            return cookie.value

    match = DOWNLOAD_WARNING.search(body) or FORM_CONFIRM.search(body)
    if match:
        return match.group(1).decode("ascii")
    return None


def _confirmed_url(url: str, token: str) -> str:
    parts = urlsplit(url)
    query = [(key, value) for key, value in parse_qsl(parts.query) if key != "confirm"]
    query.append(("confirm", token))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def _request(opener, url: str):
    response = opener.open(
        Request(url, headers={"User-Agent": "Mozilla/5.0"}),
        timeout=120,
    )
    if urlsplit(response.geturl()).scheme != "https":
        response.close()
        raise DownloadError("The download redirected to a non-HTTPS URL.")
    return response


def download_esd(url: str, output: Path) -> None:
    if urlsplit(url).scheme != "https":
        raise DownloadError("WINDOWS_ESD_URL must use HTTPS.")

    cookies = http.cookiejar.CookieJar()
    opener = build_opener(HTTPCookieProcessor(cookies))
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{output.name}.",
        suffix=".part",
        dir=output.parent,
    )
    os.close(fd)
    temporary_path = Path(temporary_name)

    try:
        try:
            response = _request(opener, url)
        except HTTPError as error:
            raise DownloadError(f"Download server returned HTTP {error.code}.") from None
        except URLError as error:
            raise DownloadError(f"Could not reach the download server: {error.reason}") from None

        with response:
            prefix = response.read(len(WIM_MAGIC))
            if prefix != WIM_MAGIC:
                body = prefix + response.read(2 * 1024 * 1024)
                confirm = _confirmation_token(body, cookies)
                confirmed_url = response.geturl()
            else:
                body = b""
                confirm = None
                confirmed_url = ""

            if confirm is not None:
                try:
                    response = _request(opener, _confirmed_url(confirmed_url, confirm))
                except HTTPError as error:
                    raise DownloadError(
                        f"Google Drive confirmation returned HTTP {error.code}."
                    ) from None
                except URLError as error:
                    raise DownloadError(
                        f"Could not reach Google Drive after confirmation: {error.reason}"
                    ) from None
                with response:
                    prefix = response.read(len(WIM_MAGIC))
                    if prefix != WIM_MAGIC:
                        raise DownloadError(
                            "Google Drive did not return an ESD after its confirmation page. "
                            "Check that the file is shared for download."
                        )
                    with temporary_path.open("wb") as destination:
                        destination.write(prefix)
                        while chunk := response.read(8 * 1024 * 1024):
                            destination.write(chunk)
            elif prefix == WIM_MAGIC:
                with temporary_path.open("wb") as destination:
                    destination.write(prefix)
                    while chunk := response.read(8 * 1024 * 1024):
                        destination.write(chunk)
            else:
                raise DownloadError(
                    "The URL returned a page instead of a Windows ESD. "
                    "Check that the file is shared for download."
                )

        os.replace(temporary_path, output)
    finally:
        temporary_path.unlink(missing_ok=True)


def main() -> None:
    url = os.environ.get("WINDOWS_ESD_URL", "")
    output = Path(
        os.environ.get(
            "WINDOWS_ESD_OUTPUT",
            "WindowsiOS/work/downloads/Win11_24H2_ARM64_en-us.esd",
        )
    )
    try:
        download_esd(url, output)
    except DownloadError as error:
        raise SystemExit(str(error)) from None

    if output.stat().st_size < 1_000_000_000:
        output.unlink()
        raise SystemExit("The downloaded file is too small to be the expected Windows 11 ARM64 ESD.")
    print(f"Downloaded and verified Windows ESD: {output.stat().st_size} bytes")


if __name__ == "__main__":
    main()
