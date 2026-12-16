#!/usr/bin/env python3
"""Audit stopoverthinkingandstartdoing.com dist/ and worker against the domain-for-sale cleanup standard. Run after npm run build."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DIST = os.path.join(ROOT, "dist")
MAILTO = "mailto:sales@desertrich.com?subject=Offer%3A%20stopoverthinkingandstartdoing.com"
FAIL = []


def fail(msg):
    FAIL.append(msg)


def rd(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


pages = sorted(
    os.path.relpath(os.path.join(r, f), DIST)
    for r, _, fs in os.walk(DIST)
    for f in fs
    if f.endswith(".html")
)

REQUIRED = [
    "Serious offers considered",
    "illustrative concept preview",
    "not an operating business",
    "offers no services",
    "unaffiliated with",
    "domain-only sale",
    "an escrow provider chosen by buyer and seller",
    "© 2026 stopoverthinkingandstartdoing.com. All rights reserved.",
]

BANNED = [
    (
        r"\$\s?\d|\bUSD\b|asking (price|\$)|24,997|24997|100,000|100000|13\.2b|\bprice[ds]?\b|\bpricing\b|budget|multi-billion",
        "price/valuation language",
    ),
    (r"escrow\.com", "Escrow.com"),
    (
        r"most valuable|five[- ]star|certified|award[- ]winning|#1\b|top[- ]rated|best in|\bultimate\b|unmatched|insanely high|investment opportunity",
        "banned superlative or investment phrasing",
    ),
    (
        r"desertrich\.properties|desert rich|gutierrez|\beric\b|lena voss|marcus hale|priya chen|flowstate labs",
        "personal/fake/brand name",
    ),
    (r"\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b", "phone"),
    (
        r"\bnotion\b|\btedx\b|atomic habits|\bgoogle\b(?!-site-verification)",
        "third-party trademark or brand",
    ),
    (
        r"testimonial|aggregateRating|\"review\"|FAQPage|inquiry form|support included",
        "fake proof/banned schema/false promise",
    ),
    (
        r"imagedelivery\.net|cdnjs\.cloudflare\.com|fonts\.googleapis\.com|font-awesome",
        "external CDN/image dependency",
    ),
    (r'name="keywords"', "meta keywords"),
    (r"\{\{|TODO|lorem ipsum|example\.com", "placeholder"),
]

PRICE_KEYS = {
    "price",
    "pricespecification",
    "pricecurrency",
    "pricevaliduntil",
    "lowprice",
    "highprice",
    "shippingdetails",
    "aggregaterating",
    "review",
}


def walk(obj, hits):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in PRICE_KEYS:
                hits.append(k)
            walk(v, hits)
    elif isinstance(obj, list):
        for v in obj:
            walk(v, hits)


want = ["index.html", "404.html", "legal/index.html"]
for w in want:
    if w not in pages:
        fail(f"missing {w}")

for rel in pages:
    h = rd(os.path.join(DIST, rel))
    flat = re.sub(r"\s+", " ", h)
    for need in REQUIRED:
        if need.lower() not in flat.lower():
            fail(f"{rel}: missing {need!r}")
    for pat, label in BANNED:
        m = re.search(pat, flat, re.I)
        if m:
            fail(f"{rel}: {label} -> {m.group(0)!r}")
    mt = {x.replace("&amp;", "&") for x in re.findall(r'mailto:[^"\'\s>]*', h)}
    if mt != {MAILTO}:
        fail(f"{rel}: mailto set {mt}")
    if re.search(r"<(form|input|select|textarea)\b", h, re.I):
        fail(f"{rel}: form control")
    for tag in re.findall(r"<script\b[^>]*>", h, re.I):
        if "application/ld+json" not in tag and "src=" not in tag:
            fail(f"{rel}: inline script {tag}")
        m = re.search(r'src="([^"]+)"', tag)
        if m and not m.group(1).startswith("/"):
            fail(f"{rel}: external script {m.group(1)}")
    if re.search(r"<link[^>]+stylesheet[^>]+https?://", h):
        fail(f"{rel}: external stylesheet")
    ok = False
    for b in re.findall(r'<script type="application/ld\+json">(.*?)<\/script>', h, re.S):
        d = json.loads(b)
        hits = []
        walk(d, hits)
        if hits:
            fail(f"{rel}: JSON-LD keys {hits}")
        if d.get("@type") == "Product" and d.get("offers", {}).get("@type") == "Offer":
            ok = True
    if not ok:
        fail(f"{rel}: Product/Offer JSON-LD missing")
    if 'property="og:image"' not in h:
        fail(f"{rel}: og:image missing")
    if 'href="/favicon.svg"' not in h:
        fail(f"{rel}: favicon link missing")
    if 'name="google-site-verification"' not in h:
        fail(f"{rel}: google-site-verification missing")

home = rd(os.path.join(DIST, "index.html"))
if "/logo-stopoverthinkingandstartdoing.svg" not in home:
    fail("home: logo image missing")
if "momentum-vector" not in home:
    fail("home: animated momentum band missing")
if "/media/hero-bg.webp" not in home:
    fail("home: preserved hero-bg.webp missing")

astro_dir = os.path.join(DIST, "_astro")
css_all = "".join(
    rd(os.path.join(astro_dir, f))
    for f in os.listdir(astro_dir)
    if f.endswith(".css")
) if os.path.isdir(astro_dir) else ""
for asset in ["/media/hero-bg.webp", "/media/action-bg.webp", "/fonts/space-grotesk-latin.woff2", "/fonts/inter-latin.woff2"]:
    if asset not in css_all:
        fail(f"css: missing self-hosted asset {asset}")
if "imagedelivery.net" in css_all or "fonts.googleapis.com" in css_all:
    fail("css: external CDN reference found")

llms = rd(os.path.join(DIST, "llms.txt"))
for pat, label in BANNED[:7]:
    if re.search(pat, llms, re.I):
        fail(f"llms.txt: {label}")
if "Serious offers considered" not in llms:
    fail("llms.txt: offer line missing")

manifest = rd(os.path.join(DIST, "manifest.webmanifest"))
for pat, label in BANNED[:2]:
    if re.search(pat, manifest, re.I):
        fail(f"manifest.webmanifest: {label}")

if "Sitemap:" not in rd(os.path.join(DIST, "robots.txt")):
    fail("robots.txt: Sitemap missing")
for f in [
    "sitemap-index.xml",
    "og-image.png",
    "apple-touch-icon.png",
    "logo-stopoverthinkingandstartdoing.svg",
    "media/hero-bg.webp",
    "media/action-bg.webp",
    "fonts/inter-latin.woff2",
    "fonts/space-grotesk-latin.woff2",
    "js/site.js",
]:
    if not os.path.exists(os.path.join(DIST, f)):
        fail(f"missing dist/{f}")

wk = rd(os.path.join(ROOT, "src", "worker.ts"))
for s in [
    "'X-Frame-Options': 'DENY'",
    "'X-Content-Type-Options': 'nosniff'",
    "'Referrer-Policy': 'strict-origin-when-cross-origin'",
    "max-age=31536000; includeSubDomains",
    "default-src 'self'",
    "frame-ancestors 'none'",
    "form-action 'none'",
    "object-src 'none'",
]:
    if s not in wk:
        fail(f"worker missing {s}")
if "preload" in wk.replace('rel="preload"', ""):
    fail("worker: HSTS preload present")
for p in ["/privacy", "/terms", "/glossary", "/about", "/contact"]:
    if f"'{p}'" not in wk:
        fail(f"worker: redirect {p} missing")

hdrs = rd(os.path.join(DIST, "_headers"))
if "preload" in hdrs:
    fail("_headers: HSTS preload present")

print(f"Audited {len(pages)} pages")
for f in FAIL:
    print("FAIL:", f)
print(f"{len(FAIL)} failures")
sys.exit(1 if FAIL else 0)
