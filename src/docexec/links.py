"""Check repository links without changing command-block execution semantics."""

from __future__ import annotations

import html
import ipaddress
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from markdown_it import MarkdownIt

from docexec.models import IgnoredPath

LinkStatus = Literal["ok", "fail", "skip"]
LinkKind = Literal["local", "remote", "other"]

_RST_TARGET = re.compile(r"^[ \t]*\.\.[ \t]+_[^:]+:[ \t]+(\S+)[ \t]*$")
_RST_DIRECTIVE_TARGET = re.compile(r"^[ \t]*\.\.[ \t]+(?:image|figure)::[ \t]+(\S+)")
_RST_EMBEDDED = re.compile(r"`[^`\n]*<([^>]+)>`_{1,2}")
_RST_CODE = re.compile(r"^(?P<indent>[ \t]*)\.\.\s+(?:code|code-block)::")
_WINDOWS_ABSOLUTE = re.compile(r"^[A-Za-z]:[\\/]")
_MD_ESCAPE = re.compile(r"\\([!\"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~])")


@dataclass(frozen=True, slots=True)
class LinkCandidate:
    """A link occurrence extracted from a document."""

    file: str
    line: int
    target: str


@dataclass(frozen=True, slots=True)
class LinkResult:
    """The checked outcome for one link occurrence."""

    file: str
    line: int
    target: str
    kind: LinkKind
    status: LinkStatus
    message: str = ""
    status_code: int | None = None


class LinkSecurityError(ValueError):
    """A remote link targets an address blocked by the link checker."""


def _relative_name(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _unescape_markdown(value: str) -> str:
    return _MD_ESCAPE.sub(r"\1", value)


def _search_terms(target: str, *, label: str = "") -> tuple[str, ...]:
    terms: set[str] = set()
    for value in (target, urllib.parse.unquote(target)):
        for candidate in (value, html.unescape(value)):
            if candidate:
                terms.add(candidate)
                terms.add(_unescape_markdown(candidate))
    if label:
        bracketed = f"[{label}]"
        terms.add(bracketed)
        terms.add(_unescape_markdown(bracketed))
    return tuple(terms)


def _line_matches(line: str, terms: tuple[str, ...]) -> bool:
    variants = {
        line,
        html.unescape(line),
        _unescape_markdown(line),
        _unescape_markdown(html.unescape(line)),
    }
    return any(term in variant for term in terms for variant in variants)


def _markdown_line(
    lines: list[str], start: int, end: int, cursor: int, terms: tuple[str, ...]
) -> int:
    for index in range(cursor, min(end, len(lines))):
        if _line_matches(lines[index], terms):
            return index + 1
    return start + 1


def _extract_markdown_links(text: str, file: str) -> list[LinkCandidate]:
    tokens = MarkdownIt("commonmark").parse(text)
    lines = text.splitlines()
    results: list[LinkCandidate] = []
    for token in tokens:
        if token.type != "inline" or token.map is None or not token.children:
            continue
        start, end = token.map
        cursor = start
        children = token.children
        index = 0
        while index < len(children):
            child = children[index]
            label_parts: list[str] = []
            if child.type == "link_open":
                target = child.attrGet("href")
                probe = index + 1
                while probe < len(children) and children[probe].type != "link_close":
                    if children[probe].content:
                        label_parts.append(children[probe].content)
                    probe += 1
                index = probe + 1
            elif child.type == "image":
                target = child.attrGet("src")
                for grandchild in child.children or []:
                    if grandchild.content:
                        label_parts.append(grandchild.content)
                index += 1
            else:
                index += 1
                continue
            if not isinstance(target, str) or not target:
                continue
            terms = _search_terms(target, label="".join(label_parts))
            line = _markdown_line(lines, start, end, cursor, terms)
            cursor = max(start, line - 1)
            results.append(LinkCandidate(file=file, line=line, target=target))
    return results


def _indent_width(line: str) -> int:
    expanded = line.expandtabs(8)
    return len(expanded) - len(expanded.lstrip(" "))


def _extract_rst_links(text: str, file: str) -> list[LinkCandidate]:
    lines = text.splitlines()
    results: list[LinkCandidate] = []
    seen: set[tuple[int, str]] = set()
    code_indent: int | None = None

    for index, line in enumerate(lines):
        stripped = line.strip()
        if code_indent is not None:
            if stripped and _indent_width(line) <= code_indent:
                code_indent = None
            else:
                continue
        code = _RST_CODE.match(line)
        if code is not None:
            code_indent = _indent_width(code.group("indent"))
            continue

        targets: list[str] = []
        target = _RST_TARGET.match(line)
        if target is not None:
            targets.append(target.group(1))
        directive = _RST_DIRECTIVE_TARGET.match(line)
        if directive is not None:
            targets.append(directive.group(1))
        targets.extend(match.group(1) for match in _RST_EMBEDDED.finditer(line))
        for raw_target in targets:
            key = (index + 1, raw_target)
            if key in seen:
                continue
            seen.add(key)
            results.append(LinkCandidate(file=file, line=index + 1, target=raw_target))
    return results


def extract_links(path: Path, *, root: Path) -> list[LinkCandidate]:
    """Extract links from a Markdown, MDX, or RST document."""
    text = path.read_text(encoding="utf-8")
    file = _relative_name(path, root)
    if path.suffix.lower() == ".rst":
        return _extract_rst_links(text, file)
    return _extract_markdown_links(text, file)


def _local_result(
    candidate: LinkCandidate,
    *,
    document: Path,
    root: Path,
) -> LinkResult:
    target = candidate.target.strip()
    without_fragment = target.split("#", 1)[0].split("?", 1)[0]
    if not without_fragment:
        return LinkResult(
            file=candidate.file,
            line=candidate.line,
            target=target,
            kind="local",
            status="skip",
            message="fragment-only links are not verified",
        )

    resolved_root = root.resolve()
    raw_path = urllib.parse.unquote(without_fragment).replace("\\", "/")
    if raw_path.startswith("/"):
        destination = (resolved_root / raw_path.lstrip("/")).resolve()
    else:
        destination = (document.resolve().parent / raw_path).resolve()

    if not destination.is_relative_to(resolved_root):
        return LinkResult(
            file=candidate.file,
            line=candidate.line,
            target=target,
            kind="local",
            status="fail",
            message="target escapes the repository root",
        )
    if not destination.exists():
        return LinkResult(
            file=candidate.file,
            line=candidate.line,
            target=target,
            kind="local",
            status="fail",
            message="target does not exist",
        )
    return LinkResult(
        file=candidate.file,
        line=candidate.line,
        target=target,
        kind="local",
        status="ok",
    )


def _is_forbidden_address(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    candidates: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = [address]
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        candidates.append(address.ipv4_mapped)
    for item in candidates:
        if (
            not item.is_global
            or item.is_private
            or item.is_loopback
            or item.is_link_local
            or item.is_multicast
            or item.is_reserved
            or item.is_unspecified
        ):
            return True
    return False


def _validate_remote_url(url: str, *, allow_private_network: bool) -> None:
    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError as exc:
        raise LinkSecurityError(f"invalid URL: {exc}") from exc
    if parsed.scheme.lower() not in {"http", "https"}:
        raise LinkSecurityError("only http and https links can be checked online")
    if parsed.username is not None or parsed.password is not None:
        raise LinkSecurityError("credentials in URLs are not allowed")
    hostname = parsed.hostname
    if not hostname:
        raise LinkSecurityError("URL has no hostname")
    try:
        port = parsed.port
    except ValueError as exc:
        raise LinkSecurityError(f"invalid port: {exc}") from exc
    if port is None:
        port = 443 if parsed.scheme.lower() == "https" else 80

    if allow_private_network:
        return
    addresses = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    if not addresses:
        raise LinkSecurityError(f"hostname did not resolve: {hostname}")
    for info in addresses:
        raw_address = str(info[4][0]).split("%", 1)[0]
        address = ipaddress.ip_address(raw_address)
        if _is_forbidden_address(address):
            raise LinkSecurityError(
                f"refuses non-public address {address} for host {hostname}; "
                "pass --allow-private-network to override"
            )


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, *, allow_private_network: bool) -> None:
        super().__init__()
        self.allow_private_network = allow_private_network

    def redirect_request(
        self,
        req: Any,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        try:
            _validate_remote_url(newurl, allow_private_network=self.allow_private_network)
        except (LinkSecurityError, OSError) as exc:
            raise urllib.error.URLError(str(exc)) from exc
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check_remote_url(
    url: str,
    *,
    timeout_s: float = 10.0,
    allow_private_network: bool = False,
) -> tuple[bool, int | None, str]:
    """Check one remote URL with guarded redirects and a HEAD-first request."""
    try:
        _validate_remote_url(url, allow_private_network=allow_private_network)
    except LinkSecurityError as exc:
        return False, None, str(exc)
    except OSError as exc:
        return False, None, f"DNS resolution failed: {exc}"

    opener = urllib.request.build_opener(
        _SafeRedirectHandler(allow_private_network=allow_private_network)
    )
    for method in ("HEAD", "GET"):
        try:
            request = urllib.request.Request(
                url,
                method=method,
                headers={"User-Agent": "docexec-link-check", "Accept": "*/*"},
            )
        except ValueError as exc:
            return False, None, f"invalid URL: {exc}"
        try:
            with opener.open(request, timeout=timeout_s) as response:
                status = int(response.status)
                return True, status, f"HTTP {status}"
        except urllib.error.HTTPError as exc:
            if method == "HEAD" and exc.code in {403, 405, 501}:
                continue
            ok = 200 <= exc.code < 400
            return ok, exc.code, f"HTTP {exc.code}"
        except urllib.error.URLError as exc:
            return False, None, f"request failed: {exc.reason}"
        except (TimeoutError, OSError) as exc:
            return False, None, f"request failed: {exc}"
    return False, None, "request failed"


def _remote_result(
    candidate: LinkCandidate,
    outcome: tuple[bool, int | None, str],
) -> LinkResult:
    ok, status_code, message = outcome
    return LinkResult(
        file=candidate.file,
        line=candidate.line,
        target=candidate.target,
        kind="remote",
        status="ok" if ok else "fail",
        message=message,
        status_code=status_code,
    )


def check_documents(
    documents: list[Path],
    *,
    root: Path,
    online: bool = False,
    timeout_s: float = 10.0,
    allow_private_network: bool = False,
    jobs: int = 4,
) -> tuple[list[LinkResult], int]:
    """Check extracted links from the supplied documents."""
    started = time.perf_counter()
    candidates: list[tuple[LinkCandidate, Path]] = []
    for document in documents:
        for candidate in extract_links(document, root=root):
            candidates.append((candidate, document))

    results: list[LinkResult | None] = [None] * len(candidates)
    remote_groups: dict[str, list[int]] = {}
    for index, (candidate, document) in enumerate(candidates):
        target = candidate.target.strip()
        try:
            parsed = urllib.parse.urlsplit(target)
        except ValueError as exc:
            remote_target = target.lower().startswith(("http://", "https://", "//"))
            results[index] = LinkResult(
                file=candidate.file,
                line=candidate.line,
                target=target,
                kind="remote" if remote_target else "local",
                status="skip" if remote_target and not online else "fail",
                message=(
                    "online checks disabled; pass --online"
                    if remote_target and not online
                    else f"invalid URL: {exc}"
                ),
            )
            continue
        scheme = parsed.scheme.lower()
        remote_url = f"https:{target}" if target.startswith("//") else target
        remote_url = remote_url.split("#", 1)[0]

        if not target or target.startswith("#"):
            results[index] = LinkResult(
                file=candidate.file,
                line=candidate.line,
                target=target,
                kind="local",
                status="skip",
                message="fragment-only links are not verified",
            )
        elif scheme in {"http", "https"} or target.startswith("//"):
            if not online:
                results[index] = LinkResult(
                    file=candidate.file,
                    line=candidate.line,
                    target=target,
                    kind="remote",
                    status="skip",
                    message="online checks disabled; pass --online",
                )
            else:
                remote_groups.setdefault(remote_url, []).append(index)
        elif _WINDOWS_ABSOLUTE.match(target):
            results[index] = LinkResult(
                file=candidate.file,
                line=candidate.line,
                target=target,
                kind="local",
                status="fail",
                message="absolute drive paths are not supported",
            )
        elif scheme == "file":
            results[index] = LinkResult(
                file=candidate.file,
                line=candidate.line,
                target=target,
                kind="local",
                status="fail",
                message="file: URLs are not supported",
            )
        elif scheme:
            results[index] = LinkResult(
                file=candidate.file,
                line=candidate.line,
                target=target,
                kind="other",
                status="skip",
                message=f"scheme '{scheme}' is not checked",
            )
        else:
            results[index] = _local_result(candidate, document=document, root=root)

    if remote_groups:
        urls = list(remote_groups)
        workers = max(1, min(jobs, len(urls)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            outcomes = list(
                pool.map(
                    lambda url: check_remote_url(
                        url,
                        timeout_s=timeout_s,
                        allow_private_network=allow_private_network,
                    ),
                    urls,
                )
            )
        outcome_by_url = dict(zip(urls, outcomes, strict=True))
        for url, indices in remote_groups.items():
            for index in indices:
                results[index] = _remote_result(candidates[index][0], outcome_by_url[url])

    duration_ms = int((time.perf_counter() - started) * 1000)
    return [result for result in results if result is not None], duration_ms


def render_links_json(
    results: list[LinkResult],
    *,
    duration_ms: int,
    ignored_paths: list[IgnoredPath],
) -> str:
    """Serialize link-check results as a stable JSON object."""
    counts = {"ok": 0, "fail": 0, "skip": 0}
    for result in results:
        counts[result.status] += 1
    payload = {
        "schema_version": 1,
        "summary": {
            **counts,
            "ignored_paths": len(ignored_paths),
            "duration_ms": duration_ms,
        },
        "ignored_paths": [
            {"path": ignored.path, "kind": ignored.kind, "pattern": ignored.pattern}
            for ignored in ignored_paths
        ],
        "links": [
            {
                "file": result.file,
                "line": result.line,
                "target": result.target,
                "kind": result.kind,
                "status": result.status,
                "status_code": result.status_code,
                "message": result.message,
            }
            for result in results
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)
