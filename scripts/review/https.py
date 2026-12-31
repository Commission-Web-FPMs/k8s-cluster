#!/usr/bin/env python3
"""Exercise public and restricted routes. No stateful business operation or credential logging."""
import argparse
import base64
import http.cookiejar
import json
from pathlib import Path
import subprocess as sp
import sys
import urllib.error
import urllib.parse
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def require(result, message):
    if not result:
        raise ValueError(message)


def verify(site, env, args):
    host = f"{site}-{env}.web.magellan.fpms.ac.be"
    origin = "https://" + host
    oidc = "https://auth.fede.fpms.ac.be"
    client = f"site-{site}-{env}"
    cap = site == "cap"
    catalogue = "/api/pins/" if cap else "/api/pcs"
    admin = "/api/admin/users" if cap else "/api/admin/pcs/stats"
    login = "/api/auth/oidc/login"
    callback = "/api/auth/oidc/callback"
    browser = urllib.request.build_opener(NoRedirect, urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    headers = {"User-Agent": "ComWeb-acceptance/1.0"}

    def get(path, status):
        require(path.startswith("/") and not path.startswith("//"), "Invalid route")
        request = urllib.request.Request(origin + path, headers=headers)
        try:
            response = browser.open(request, timeout=30)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            require(response.status == status, f"{path} expected {status}, received {response.status}")
            return response.headers, response.read(2_000_000)

    if env == "main":
        for path in ["/", "/login/", "/api/health", catalogue, admin, login, callback] + (
            ["/uploads/unknown.png", "/verify/"] if cap else []
        ):
            get(path, 401)
        if not args.credentials:
            print(host, "unauthenticated requests denied. Protected checks skipped.")
            return
        encrypted = args.credentials / f"site-{site}-main.age"
        proc = sp.run(["age", "-d", "-i", args.identity, encrypted], capture_output=True)
        require(not proc.returncode and proc.stdout.startswith(b"recette:"), "Missing preview credentials")
        headers["Authorization"] = "Basic " + base64.b64encode(proc.stdout.strip()).decode("ascii")

    for path in ["/", "/login/", "/api/ready", "/api/health"]:
        get(path, 200)
    get(admin, 401)
    get("/api/me", 401)
    meta, body = get(catalogue, 200)
    require("no-store" in meta.get("Cache-Control", ""), "Missing data cache policy")
    payload = json.loads(body)
    if cap:
        get("/pins/", 200)
        categories = json.loads(get("/api/categories/", 200)[1])
        require(len(payload) == args.articles and len(categories) == args.categories, "Catalogue totals changed")
        allowed = {"title", "id", "category", "stock", "price", "description", "imageUrl"}
        require(all(set(item) <= allowed for item in payload), "Unexpected catalogue attributes")
        images = {item["imageUrl"] for item in payload if item.get("imageUrl")}
        require(images and all(path.startswith("/uploads/") and path.count("/") == 2 and
                               "?" not in path and "#" not in path for path in images), "Invalid image path")
        for path in sorted(images) if args.images else sorted(images)[:1]:
            info, content = get(urllib.parse.quote(path, safe="/%"), 200)
            require(info.get_content_type().startswith("image/") and content, "Invalid product image")
        counts = f"{len(payload)} articles, {len(categories)} categories, {len(images)} references"
    else:
        require(payload.get("live") is True and payload.get("pcs"), "No live availability")
        rows = payload["pcs"]
        require(all(set(row) == {"id", "statut", "lastSeen", "user"} and row["user"] == "---"
                    for row in rows), "Unexpected workstation fields or unmasked name")
        counts = f"{len(rows)} public workstations, no user displayed"

    redirect, _ = get(login, 302)
    uri = urllib.parse.urlsplit(redirect["Location"])
    query = urllib.parse.parse_qs(uri.query)
    require((uri.scheme, uri.netloc, uri.path) == ("https", "auth.fede.fpms.ac.be", "/application/o/authorize/"),
            "Unexpected identity provider")
    require(query.get("client_id") == [client] and query.get("redirect_uri") == [origin + callback]
            and query.get("response_type") == ["code"] and query.get("code_challenge_method") == ["S256"]
            and all(query.get(k) for k in ("nonce", "state", "code_challenge")), "Incorrect authorization request")
    cookie = redirect.get("Set-Cookie", "").lower()
    require(cookie.startswith("__host-") and all(k in cookie for k in ("secure", "httponly", "samesite=lax")),
            "Unexpected session cookie")
    location, _ = get(callback, 303)
    require(location.get("Location", "").startswith("/login/?"), "Unexpected empty callback response")
    get("/api/me", 401)
    issuer = f"{oidc}/application/o/{client}/"
    # Separate request. The preview Authorization header must never follow the redirect.
    with urllib.request.build_opener(NoRedirect).open(issuer + ".well-known/openid-configuration", timeout=30) as reply:
        require(json.load(reply).get("issuer") == issuer, "Wrong issuer")
    print(host, counts, "HTTPS, access controls and OIDC initiation OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--identity", type=Path)
    parser.add_argument("--credentials", type=Path)
    parser.add_argument("--articles", type=int, default=203)
    parser.add_argument("--categories", type=int, default=14)
    parser.add_argument("--images", action="store_true", help="Read all public product images sequentially")
    args = parser.parse_args()
    if bool(args.identity) != bool(args.credentials):
        parser.error("Provide both --identity and --credentials to test restricted content")
    failed = False
    for site in ("cap", "actif"):
        for env in ("dev", "main"):
            try:
                verify(site, env, args)
            except Exception as error:
                failed = True
                reason = str(error) if type(error) is ValueError else type(error).__name__
                print(site, env, reason, file=sys.stderr)
    sys.exit(1 if failed else 0)
