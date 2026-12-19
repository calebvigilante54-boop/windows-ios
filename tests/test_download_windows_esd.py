import hashlib
import tempfile
import unittest
from http.cookiejar import Cookie
from pathlib import Path
from unittest.mock import patch

import scripts.download_windows_esd as downloader


class Response:
    def __init__(self, body: bytes, url: str):
        self.body = body
        self.url = url

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            size = len(self.body)
        result, self.body = self.body[:size], self.body[size:]
        return result

    def geturl(self) -> str:
        return self.url

    def close(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()


class Opener:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.urls = []

    def open(self, request, timeout):
        self.urls.append(request.full_url)
        return next(self.responses)


class DownloadWindowsESDTests(unittest.TestCase):
    def test_follows_google_drive_confirmation_cookie(self):
        source_url = "https://drive.usercontent.google.com/download?id=file-id&export=download"
        token = "confirm-token"
        wim = downloader.WIM_MAGIC + b"test ESD payload"
        opener = Opener(
            [
                Response(b"<html>confirmation needed</html>", source_url),
                Response(wim, source_url),
            ]
        )
        cookie = Cookie(
            version=0,
            name="download_warning_file-id",
            value=token,
            port=None,
            port_specified=False,
            domain="drive.usercontent.google.com",
            domain_specified=True,
            domain_initial_dot=False,
            path="/",
            path_specified=True,
            secure=True,
            expires=None,
            discard=True,
            comment=None,
            comment_url=None,
            rest={},
            rfc2109=False,
        )

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "windows.esd"
            with patch.object(downloader, "build_opener", return_value=opener), patch.object(
                downloader.http.cookiejar, "CookieJar", return_value=[cookie]
            ):
                downloader.download_esd(source_url, output)

            self.assertEqual(output.read_bytes(), wim)
            self.assertIn("confirm=confirm-token", opener.urls[1])

    def test_rejects_non_esd_page(self):
        source_url = "https://example.test/download"
        opener = Opener([Response(b"<html>not an ESD</html>", source_url)])

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "windows.esd"
            with patch.object(downloader, "build_opener", return_value=opener), patch.object(
                downloader.http.cookiejar, "CookieJar", return_value=[]
            ):
                with self.assertRaises(downloader.DownloadError):
                    downloader.download_esd(source_url, output)
            self.assertFalse(output.exists())

    def test_http_download_requires_sha256(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "windows.esd"
            with self.assertRaisesRegex(downloader.DownloadError, "require WINDOWS_ESD_SHA256"):
                downloader.download_esd("http://example.test/windows.esd", output)

    def test_http_download_requires_matching_sha256(self):
        source_url = "http://example.test/windows.esd"
        wim = downloader.WIM_MAGIC + b"test ESD payload"
        opener_bad = Opener([Response(wim, source_url)])
        opener_good = Opener([Response(wim, source_url)])

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "windows.esd"
            with patch.object(downloader, "build_opener", side_effect=[opener_bad, opener_good]), patch.object(
                downloader.http.cookiejar, "CookieJar", return_value=[]
            ):
                with self.assertRaisesRegex(downloader.DownloadError, "SHA-256 does not match"):
                    downloader.download_esd(source_url, output, "0" * 64)
                self.assertFalse(output.exists())

                downloader.download_esd(source_url, output, hashlib.sha256(wim).hexdigest())
                self.assertEqual(output.read_bytes(), wim)


if __name__ == "__main__":
    unittest.main()
