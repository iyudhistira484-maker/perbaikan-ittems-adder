#!/usr/bin/env python3
"""Read-only Pterodactyl Client API access to a finished ItemsAdder generated.zip.

Only three API GETs (list, signed download link, list) and one anonymous Wings
GET are used. Never send the panel API credential to Wings, follow redirects,
print signed links, disable TLS verification, or accept a path from a workflow
request. This module does not execute console/power/file-write operations.
"""
from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import json
import os
from pathlib import Path, PurePosixPath
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

from hotfix_client_shaders import MAX_ZIP, sha_file

MAX_JSON = 2 * 1024 * 1024
DOWNLOAD_SECONDS = 240
DEFAULT_PACK_PATH = "/plugins/ItemsAdder/output/generated.zip"


class PanelError(ValueError):
    """Safe for public logs: messages never contain URLs, credentials or bodies."""


def origin(value):
    if not isinstance(value, str) or any(character.isspace() for character in value):
        raise PanelError("Invalid HTTPS origin configuration")
    try:
        parsed = urllib.parse.urlsplit(value)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or parsed.query or parsed.fragment
                or parsed.path not in ("", "/")):
            raise ValueError()
        port = parsed.port or 443
        if not 1 <= port <= 65535:
            raise ValueError()
        host = parsed.hostname.encode("idna").decode("ascii").lower()
        if any(character in host for character in ("%", "\\", "\x00")):
            raise ValueError()
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            if not re.fullmatch(r"[a-z0-9.-]+", host) or host.endswith("."):
                raise ValueError()
        else:
            if not address.is_global:
                raise ValueError()
        if ":" in host:
            host = f"[{host}]"
        return f"https://{host}" + (f":{port}" if port != 443 else "")
    except (ValueError, UnicodeError):
        raise PanelError("Expected a public HTTPS origin without credentials, path, query or fragment") from None


@dataclass(frozen=True)
class PanelConfig:
    panel: str
    api_key: str
    server_id: str
    node_origins: tuple[str, ...]
    pack_path: str = DEFAULT_PACK_PATH

    @classmethod
    def from_environ(cls, environ=None):
        environ = os.environ if environ is None else environ
        required = ("PTERODACTYL_PANEL_URL", "PTERODACTYL_CLIENT_API_KEY",
                    "PTERODACTYL_SERVER_ID", "PTERODACTYL_NODE_ORIGINS")
        missing = [name for name in required if not environ.get(name)]
        if missing:
            raise PanelError("Missing environment secrets: " + ", ".join(missing))
        key = environ["PTERODACTYL_CLIENT_API_KEY"]
        if not key.startswith("ptlc_") or any(not 33 <= ord(character) <= 126 for character in key):
            raise PanelError("Use a Client API key from the dedicated account, not an Application/admin API key")
        server = environ["PTERODACTYL_SERVER_ID"]
        if not re.fullmatch(r"(?:[a-fA-F0-9]{8}|[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12})", server):
            raise PanelError("Server identifier must be the short ID or full UUID, not a panel URL")
        try:
            nodes = json.loads(environ["PTERODACTYL_NODE_ORIGINS"])
        except (ValueError, TypeError):
            raise PanelError("PTERODACTYL_NODE_ORIGINS must be a JSON array of HTTPS origins") from None
        if not isinstance(nodes, list) or not 1 <= len(nodes) <= 4:
            raise PanelError("Configure one to four explicit Wings HTTPS origins")
        nodes = tuple(origin(node) for node in nodes)
        path = environ.get("PTERODACTYL_PACK_PATH") or DEFAULT_PACK_PATH
        # Do not turn this integration into an arbitrary server-file reader.
        if (not re.fullmatch(r"/plugins/ItemsAdder/[A-Za-z0-9_./-]+/generated\.zip", path)
                or any(part in ("", ".", "..") for part in path[1:].split("/"))):
            raise PanelError("Pack path must be a generated.zip below /plugins/ItemsAdder/, without traversal")
        return cls(origin(environ["PTERODACTYL_PANEL_URL"]), key, server.lower(), nodes, path)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


class Transport:
    def __init__(self):
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()),
        )

    def open(self, url, headers):
        parsed = urllib.parse.urlsplit(url)
        # Block localhost, private networks and cloud metadata endpoints. An
        # explicit HTTPS origin allowlist is still required for signed URLs.
        try:
            addresses = socket.getaddrinfo(parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM)
            if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
                raise PanelError("Endpoint must resolve only to publicly routable addresses")
            request = urllib.request.Request(url, headers=headers, method="GET")
            return self.opener.open(request, timeout=30)
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            raise PanelError(f"Read-only HTTP request failed with status {code}; check access/TLS/origin settings") from None
        except (urllib.error.URLError, OSError, ValueError) as exc:
            if isinstance(exc, PanelError):
                raise
            raise PanelError("Read-only network/TLS request failed; no response body or signed URL is logged") from None


class PanelClient:
    def __init__(self, config, transport=None):
        self.config = config
        self.transport = Transport() if transport is None else transport

    def api(self, operation, query):
        if operation not in ("list", "download"):
            raise PanelError("Only read-only file list/download operations are allowed")
        url = (self.config.panel + "/api/client/servers/" + self.config.server_id
               + "/files/" + operation + "?" + urllib.parse.urlencode(query))
        headers = {"Authorization": "Bearer " + self.config.api_key,
                   "Accept": "application/json", "User-Agent": "ItemsAdder-readonly-pack-recovery/1"}
        with self.transport.open(url, headers) as response:
            body = response.read(MAX_JSON + 1)
        if len(body) > MAX_JSON:
            raise PanelError("Panel JSON response exceeds the safety limit")
        try:
            document = json.loads(body)
        except (ValueError, UnicodeError):
            raise PanelError("Panel did not return valid JSON; check Client API access") from None
        if not isinstance(document, dict):
            raise PanelError("Panel returned an unexpected JSON structure")
        return document

    def snapshot(self):
        path = PurePosixPath(self.config.pack_path)
        document = self.api("list", {"directory": str(path.parent)})
        rows = document.get("data")
        if not isinstance(rows, list):
            raise PanelError("File listing has no data array")
        matches = [row.get("attributes") for row in rows if isinstance(row, dict)
                   and isinstance(row.get("attributes"), dict)
                   and row["attributes"].get("name") == path.name]
        if len(matches) != 1:
            raise PanelError("The configured generated.zip was not found uniquely; finish /iazip first")
        entry = matches[0]
        size, modified = entry.get("size"), entry.get("modified_at")
        if (entry.get("is_file") is not True or entry.get("is_symlink", False) is not False
                or type(size) is not int or not 0 < size <= MAX_ZIP
                or not isinstance(modified, str) or not modified):
            raise PanelError("generated.zip is not a regular bounded file with a modification timestamp")
        return {"bytes": size, "modified_at": modified}

    def signed_download(self):
        document = self.api("download", {"file": self.config.pack_path})
        attributes = document.get("attributes")
        url = attributes.get("url") if isinstance(attributes, dict) else None
        if document.get("object") != "signed_url" or not isinstance(url, str) or len(url) > 16384:
            raise PanelError("Panel did not return the expected signed download response")
        try:
            parsed = urllib.parse.urlsplit(url)
            if (parsed.username is not None or parsed.password is not None or parsed.fragment
                    or parsed.path != "/download/file" or any(character.isspace() for character in url)):
                raise ValueError()
            download_origin = origin(urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", "")))
            query = urllib.parse.parse_qs(parsed.query, strict_parsing=True)
            if set(query) != {"token"} or len(query["token"]) != 1 or not query["token"][0]:
                raise ValueError()
        except (ValueError, UnicodeError):
            raise PanelError("Invalid signed Wings download URL; details withheld from public logs") from None
        if download_origin not in self.config.node_origins:
            raise PanelError("Signed download origin is not allowlisted; configure the actual Wings HTTPS origin")
        return url

    def download(self, destination):
        destination = Path(destination)
        if destination.exists() or destination.is_symlink():
            raise PanelError("Download destination already exists; refusing to overwrite")
        before = self.snapshot()
        url = self.signed_download()
        created = False
        try:
            # IMPORTANT: no Authorization header or cookie jar on the Wings GET.
            with self.transport.open(url, {"Accept": "application/zip", "Accept-Encoding": "identity"}) as response:
                length = response.headers.get("Content-Length")
                if length is not None and (not length.isdigit() or int(length) != before["bytes"]):
                    raise PanelError("Download length differs from the listed pack; wait for /iazip to finish")
                if response.headers.get("Content-Encoding", "identity") != "identity":
                    raise PanelError("Unexpected content encoding for ZIP download")
                destination.parent.mkdir(parents=True, exist_ok=True)
                received = 0
                deadline = time.monotonic() + DOWNLOAD_SECONDS
                with destination.open("xb") as output:
                    created = True
                    while chunk := response.read(1024 * 1024):
                        if not received and not chunk.startswith(b"PK\x03\x04"):
                            raise PanelError("Downloaded response is not a standard resource-pack ZIP")
                        received += len(chunk)
                        if received > before["bytes"] or received > MAX_ZIP or time.monotonic() > deadline:
                            raise PanelError("Download exceeded its expected size or time limit")
                        output.write(chunk)
                if received != before["bytes"]:
                    raise PanelError("ZIP download is incomplete")
            if self.snapshot() != before:
                raise PanelError("generated.zip changed during download; wait for /iazip to finish and retry")
        except BaseException:
            if created:
                destination.unlink(missing_ok=True)
            raise
        return {"source": "pterodactyl_client_api_readonly", "bytes": before["bytes"],
                "modified_at": before["modified_at"], **sha_file(destination),
                "server_files_modified": False, "hosting_updated": False}
