#!/usr/bin/env python3
"""Generate the HexaHessman static content pages from content.py into the site root.

Usage: python3 build.py [site_root]   (default /Users/poopiepie/Hexahessman)
Does not touch /index.html or anything in /assets/.
"""
import urllib.parse
import json
import html as _html
import os
import re
import sys
import time

import content as C

ROOT = sys.argv[1] if len(sys.argv) > 1 else "/Users/poopiepie/Hexahessman"
WRITTEN = []

# ------------------------------------------------------------------ text helpers
_CONFIRM = re.compile(r"\s*\[(?:confirm|Add |if applicable|range|e\.g\.|and pastilles)[^\]]*\]")
_ANYBRACKET = re.compile(r"\s*\[[^\]]*\]")


def is_placeholder(s):
    """True when the text is nothing but a bracketed note (or empty after stripping notes)."""
    if s is None:
        return True
    t = _ANYBRACKET.sub("", s).strip(" ·/—-")
    return t == ""


def clean(s):
    """Drop bracketed editorial notes from copy that is otherwise real."""
    s = _CONFIRM.sub("", s)
    s = _ANYBRACKET.sub("", s)
    s = re.sub(r"\s+·\s*$", "", s)          # trailing "· lumps" separators left behind
    s = re.sub(r"\s*/\s*$", "", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def esc(s):
    return _html.escape(clean(s), quote=False)


def esc_attr(s):
    return _html.escape(clean(s), quote=True)


def meta_desc(text, n=158):
    t = clean(text)
    if len(t) <= n:
        return t
    cut = t[:n].rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:—-") + "…"


# ------------------------------------------------------------------ url helpers
import product_pages as PP
PP.enrich(C.PRODUCTS)   # more from the client's PDF and website (2026-11-11)
PRODUCT_BY_SLUG = {p["slug"]: p for p in C.PRODUCTS}
# products the client has asked to hide for now (2026-11-12): off the menu (site-header.js), the Commodities page
# (cscroll.js HIDE) and the Related products picks. Since 2026-12-06 their pages are not built either (user: remove the
# pages nothing links to); their old addresses lead to their group on the Commodities page (vercel.json). The product's
# words stay in content.py, so taking its slug out of this set brings the page back.
HIDDEN_PRODUCTS = {"base-oil"}
# principals hidden the same way (client, 2026-11-12: "to hide in the codes"): off the menu (site-header.js), the main
# Engineering page (logo strip and its section) and the Contact form's list. The principal's own page is still built.
HIDDEN_PRINCIPALS = set()   # Raythink was hidden here until its page became Engineering Components (client, 2026-12-14)
GROUP_BY_SLUG = {g["slug"]: g for g in C.GROUPS}
PRODUCT_NAME_TO_SLUG = {}
for g in C.GROUPS:
    for slug, name, _ in g["products"]:
        PRODUCT_NAME_TO_SLUG[name] = slug
for p in C.PRODUCTS:
    PRODUCT_NAME_TO_SLUG.setdefault(p["title"], p["slug"])
PRODUCT_NAME_TO_SLUG.update(C.RELATED_ALIASES)


def product_url(pslug):
    return f"/commodities/{PRODUCT_BY_SLUG[pslug]['group']}/{pslug}/"


def short_name(pslug):
    g = GROUP_BY_SLUG[PRODUCT_BY_SLUG[pslug]["group"]]
    for s, name, _ in g["products"]:
        if s == pslug:
            return name
    return PRODUCT_BY_SLUG[pslug]["title"]


def descriptor(pslug):
    g = GROUP_BY_SLUG[PRODUCT_BY_SLUG[pslug]["group"]]
    for s, _, d in g["products"]:
        if s == pslug:
            return d
    return ""


# ------------------------------------------------------------------ html components
def buttons(labels, first_solid=True):
    out = []
    for i, label in enumerate(labels):
        href = C.BUTTONS[label]
        cls = "pill solid" if (i == 0 and first_solid) else "pill"
        extra = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
        out.append(f'<a class="{cls}" href="{href}"{extra}>{esc(label)}</a>')
    return '<div class="btn-row">' + "".join(out) + "</div>"


# every closing call-to-action, on every page (client, 2026-11-10): a heading, one line under it and ONE contact button —
# WhatsApp on the Commodities side, email on the Engineering side (and for the general pages).
WA_URL = "https://wa.me/6580619119"
MAIL_URL = "mailto:inquiry@hexahessman.com"
def cta(h, p, side):
    href, label = (WA_URL, "WhatsApp us") if side == "commodities" else (MAIL_URL, "Email us")
    extra = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
    return section(f'<div class="cta-band"><h2>{esc(h)}</h2><p class="lead">{esc(p)}</p>'
                   f'<div class="btn-row"><a class="pill solid" href="{href}"{extra}>{label}</a></div></div>', id_="cta")

ENG_CTA_H = "Engineered for excellence, supported for life."
ENG_CTA_P = "A face-to-face response within 48 hours for servicing and maintenance enquiries."


def crumbs(items):
    """items: list of (label, href or None for current)."""
    parts = []
    for i, (label, href) in enumerate(items):
        inner = f'<a href="{href}">{esc(label)}</a>' if href else esc(label)
        parts.append(inner if i == 0 else f"<span>{inner}</span>")
    return ""   # no breadcrumbs anywhere on the site (user, 2026-11-06); kept as a function so the pages need no other change


def hero_plain(crumb_items, eyebrow, h1, paras, btns=None, extra=""):
    lead = f'<p class="lead">{esc(paras[0])}</p>' if paras else ""
    rest = "".join(f'<p class="lead">{esc(p)}</p>' for p in paras[1:])
    b = buttons(btns) if btns else ""
    return f"""<section class="hero plain"><div class="wrap">
  {crumbs(crumb_items) if crumb_items else ""}
  <p class="eyebrow">{esc(eyebrow)}</p>
  <h1>{esc(h1)}</h1>
  {lead}{rest}{extra}{b}
</div></section>"""


def hero_image(img, eyebrow, h1, lead, btns):
    return f"""<section class="hero">
  <div class="media"><img src="{img}" alt=""></div>
  <div class="wrap">
    <p class="eyebrow">{esc(eyebrow)}</p>
    <h1>{esc(h1)}</h1>
    <p class="lead">{esc(lead)}</p>
    {buttons(btns)}
  </div>
</section>"""


def section(body, title=None, eyebrow=None, lead=None, id_=None, cls="section"):
    head = ""
    if title or eyebrow or lead:
        head = '<div class="section-head">'
        if eyebrow:
            head += f'<p class="eyebrow">{esc(eyebrow)}</p>'
        if title:
            head += f"<h2>{esc(title)}</h2>"
        if lead:
            head += f'<p class="lead">{esc(lead)}</p>'
        head += "</div>"
    idattr = f' id="{id_}"' if id_ else ""
    return f'<section class="{cls}"{idattr}><div class="wrap">{head}{body}</div></section>\n'


def ul_list(items):
    items = [i for i in items if not is_placeholder(i)]
    if not items:
        return ""
    return '<ul class="list">' + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"


def spec_table(block):
    rows = []
    for r in block["rows"]:
        cells = list(r)
        # drop a row whose value cells are all placeholders
        if all(is_placeholder(c) or c in ("—", "") for c in cells[1:]):
            continue
        tds = [f"<td>{esc(cells[0])}</td>"]
        for c in cells[1:]:
            tds.append("<td>—</td>" if is_placeholder(c) else f"<td>{esc(c)}</td>")
        rows.append("<tr>" + "".join(tds) + "</tr>")
    if not rows:
        return ""
    # every table reads as a chart with a header row (user, 2026-11-06); two-column tables without headers get the plain pair
    heads = block.get("headers") or (["Parameter", "Specification"] if all(len(r) == 2 for r in block["rows"]) else None)
    thead = ""
    if heads:
        thead = "<thead><tr>" + "".join(f"<th>{esc(h)}</th>" for h in heads) + "</tr></thead>"
    title = f'<h3 class="spec-title">{esc(block["title"])}</h3>' if block.get("title") else ""
    wide = " wide" if heads and len(heads) >= 4 else ""   # four or more columns get more room
    return f'{title}<div class="spec-scroll{wide}"><table class="spec">{thead}<tbody>{"".join(rows)}</tbody></table></div>'


def defs_table(defs):
    rows = [(t, d) for t, d in defs if not is_placeholder(d)]
    if not rows:
        return ""
    return '<div class="spec-scroll"><table class="spec"><tbody>' + "".join(f"<tr><td>{esc(t)}</td><td>{esc(d)}</td></tr>" for t, d in rows) + "</tbody></table></div>"


def card(h, p, href=None, more=None, extra=""):
    tag = "a" if href else "div"
    hrefattr = f' href="{href}"' if href else ""
    m = f'<span class="more">{esc(more)}</span>' if more else ""
    return f'<{tag} class="card"{hrefattr}><h3>{esc(h)}</h3>{"<p>" + esc(p) + "</p>" if p else ""}{extra}{m}</{tag}>'


def grid(cards_html, cols="c3"):
    return f'<div class="grid {cols}">{"".join(cards_html)}</div>'


def render_section(s, h_level=2):
    """Generic renderer for a content section dict (see content.py)."""
    body = []
    if s.get("paras"):
        body.append("".join(f"<p>{esc(p)}</p>" for p in s["paras"] if not is_placeholder(p)))
    if s.get("items"):
        body.append(ul_list(s["items"]))
    if s.get("defs"):
        body.append(defs_table(s["defs"]))
    if s.get("lists"):   # (heading, items): "Characteristics", "Applications"…
        body.append("".join(f'<h3 class="zig-sub">{esc(h)}</h3>{ul_list(items)}' for h, items in s["lists"]))
    if s.get("sublists"):
        cards = []
        for head, items in s["sublists"]:
            cards.append(f'<div class="card"><h3>{esc(head)}</h3>{ul_list(items)}</div>')
        body.append(grid(cards, "c2"))
    if s.get("cards"):
        cards = []
        for name, desc, apps in s["cards"]:
            extra = f'<p class="apps">{esc(apps)}</p>' if apps else ""
            cards.append(card(name, desc, extra=extra))
        body.append(grid(cards, "c3"))
    if s.get("links"):
        cards = []
        for label, href in s["links"]:
            cards.append(f'<a class="card" href="{href}" target="_blank" rel="noopener"><h3>{esc(label)}</h3><span class="more">Learn more →</span></a>')
        body.append(grid(cards, "c4"))
    if s.get("fuels"):   # (label, id, blurb, link): four photo tiles in one line that rise / drop in alternately, each with a drop-down (assets/spin-row.js)
        tiles = "".join(
            f'<button type="button" class="fuel-tile" style="--i:{i}" aria-expanded="false" aria-controls="fuel-{cid}">'
            f'<img src="{s.get("tile_dir", "/assets/engineering/fuel-")}{cid}.jpg" alt="" loading="lazy" decoding="async" width="900" height="675"><span class="fuel-veil"></span>'
            f'<span class="fuel-label">{esc(label)}</span><span class="fuel-more">Learn more</span></button>' for i, (label, cid, _, _) in enumerate(s["fuels"]))
        panels = "".join(
            f'<div class="spin-panel" id="fuel-{cid}" aria-hidden="true"><div class="spin-panel-in"><div><p>{esc(blurb)}</p>'
            + (f'<div class="btn-row"><a class="pill" href="{href}">Read more about {esc(label)}</a></div>' if href.startswith("#") else   # a section further down this page
               f'<div class="btn-row"><a class="pill" href="{href}" target="_blank" rel="noopener">{esc(label)} at manntek.se</a></div>')
            + '</div></div></div>' for label, cid, blurb, href in s["fuels"])
        body.append(f'<div class="spin-row fuel-row"><div class="fuel-tiles">{tiles}</div><div class="spin-panels">{panels}</div></div>')
    if s.get("diagram"):   # an image with labels that pop out one at a time, each with a leader line drawn to its part (assets/spin-row.js adds .in)
        d = s["diagram"]; W, H = d["w"], d["h"]
        lines = "".join(f'<line x1="{lx}" y1="{ly}" x2="{px}" y2="{py}" pathLength="1" style="--i:{i}"/><circle cx="{px}" cy="{py}" r="7" style="--i:{i}"/>' for i, (_, lx, ly, px, py) in enumerate(d["labels"]))
        tags = "".join(f'<span class="dg-tag" style="left:{lx / W * 100:.2f}%;top:{ly / H * 100:.2f}%;--i:{i}">{esc(lab)}</span>' for i, (lab, lx, ly, _, _) in enumerate(d["labels"]))
        body.append(f'<div class="dg-scroll"><figure class="dg" style="aspect-ratio:{W}/{H}"><img src="{d["img"]}" alt="{esc_attr(s["title"])}" loading="lazy" decoding="async" width="{W}" height="{H}">'
                    f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="none" aria-hidden="true">{lines}</svg>{tags}</figure></div>')
    if s.get("videos"):   # (title, YouTube id): embedded players, two across
        vids = "".join(
            f'<figure class="yt"><div class="yt-frame"><iframe src="https://www.youtube-nocookie.com/embed/{vid}?rel=0" title="{esc_attr(vt)}" loading="lazy" '
            f'allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></div>'
            f'<figcaption>{esc(vt)}</figcaption></figure>' for vt, vid in s["videos"])
        body.append(f'<div class="yt-grid">{vids}</div>')
    if s.get("spec"):
        tables = [spec_table(b) for b in s["spec"]]
        tables = [t for t in tables if t]
        body.append('<div class="spec-stack">' + "".join(tables) + "</div>")
    if s.get("note") and not is_placeholder(s["note"]):
        body.append(f'<p class="note">{esc(s["note"])}</p>')
    content = "".join(b for b in body if b)
    if not content.strip():
        return ""
    if s.get("media"):   # the product's picture on one side, its text on the other
        m = s["media"]
        if m.get("video"):   # a turntable cut into 96 still frames (<clip>/000.webp …); spin-row.js draws the frame that matches the scroll
            media = (f'<figure class="zig-media" data-spin="{m["video"]}/" data-frames="96"><canvas width="760" height="760" role="img" aria-label="{esc_attr(s["title"])}, turning"></canvas>'
                     f'<img class="spin-still" src="{m["video"]}/000.webp" alt="" width="760" height="760"></figure>')
        elif m.get("layers"):   # the photo with its orange panels as separate layers that arrive one by one (ends on the exact photo)
            slug = m["layers"]; base = f"/assets/engineering/shibata/{slug}"
            with open(os.path.join(ROOT, f"assets/engineering/shibata/{slug}-panels.json")) as fh:
                panels = json.load(fh)
            pl = "".join(f'<img class="pl" src="{base}-p{i}.webp" alt="" style="left:{p["l"]}%;top:{p["t"]}%;width:{p["w"]}%;height:{p["h"]}%;--i:{i}">' for i, p in enumerate(panels))
            media = f'<figure class="zig-media zig-layers"><img class="pl-base" src="{base}-base.jpg" alt="{esc_attr(s["title"])}" loading="lazy" decoding="async">{pl}</figure>'
        elif m.get("appear"):   # a clip that plays once each time it comes into view and rests on its last frame (spin-row.js)
            media = (f'<figure class="zig-media zig-photo"><video class="zig-appear" muted playsinline preload="auto" poster="{m["appear"]}.jpg" aria-label="{esc_attr(s["title"])}">'
                     f'<source src="{m["appear"]}.mp4" type="video/mp4"></video></figure>')
        elif m.get("loop"):   # a floating clip that starts and ends on the photo, so it loops seamlessly
            media = (f'<figure class="zig-media zig-photo"><video autoplay muted loop playsinline preload="metadata" poster="{m["loop"]}.jpg" aria-label="{esc_attr(s["title"])}">'
                     f'<source src="{m["loop"]}.mp4" type="video/mp4"></video></figure>')
        else:
            media = f'<figure class="zig-media{" zig-photo" if m["image"].endswith(".jpg") else ""}{" zig-frame" if m.get("frame") else ""}"><img src="{m["image"]}" alt="{esc_attr(s["title"])}" loading="lazy" decoding="async"></figure>'
        # the product's technical drawing, faded like a background behind the words (user, 2026-11-06; drawings from the old site / the 2026 profile)
        dw = f' style="width:{s["drawing_w"]}"' if s.get("drawing_w") else ""   # a squarer drawing can ask for less width
        drw = f'<img class="zig-drawing" src="{s["drawing"]}" alt="" aria-hidden="true" loading="lazy"{dw}>' if s.get("drawing") else ""
        html = section(f'<div class="zig {s.get("side", "left")}">{media}<div class="zig-text{" has-drawing" if drw else ""}">{drw}<h2>{esc(s["title"])}</h2>{content}</div></div>', id_=slugify(s.get("title", "")))
    else:
        html = section(content, title=s.get("title"), id_=slugify(s.get("title", "")), cls="section centered-head" if (s.get("spec") or s.get("defs")) and not s.get("media") else "section")
    if s.get("draw"):   # a technical drawing faint behind the section's words
        html = html.replace('<section class="section"', '<section class="section has-draw"', 1).replace('<div class="wrap">', f'<img class="bg-draw" src="{s["draw"]}" alt="" aria-hidden="true" loading="lazy"><div class="wrap">', 1)
    return html

def slugify(t):
    t = re.sub(r"[^a-z0-9]+", "-", clean(t).lower()).strip("-")
    return t or None


def enquiry_block(extra_id="enquiry"):
    E = C.ENQUIRY
    return section(
        f"""<div class="enquiry" id="{extra_id}">
  <h2>{esc(E["h2"])}</h2>
  <p class="lead">{esc(E["p"])}</p>
  {buttons(E["buttons"])}
  <div class="partner"><h3>{esc(E["partner_h"])}</h3><p>{esc(E["partner_p"])}</p></div>
</div>""")


# ------------------------------------------------------------------ page shell
PAGE_CSS = """
.trio { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: clamp(36px, 5vw, 56px) clamp(24px, 3vw, 48px); align-items: start; }   /* three to a row, no boxes (user, 2026-11-06) */
.trio-col { border-top: 1px solid var(--line); padding-top: 22px; display: grid; gap: 12px; align-content: start; }
.trio-col h3 { font-size: clamp(19px, 1.5vw, 22px); font-weight: 400; letter-spacing: -.015em; }
.trio-col > p { color: var(--ink-soft); font-size: 15.5px; line-height: 1.55; }
.trio-col .list { margin: 0; }
.trio-col .list li { font-size: 15.5px; }
.trio-sub { margin-top: 6px; font-size: 14px; font-weight: 500; color: var(--muted); }
.col-pic { margin: 10px 0 0; }
.col-pic img { display: block; width: 100%; height: auto; }
.col-pic.photo img { aspect-ratio: 4 / 3; object-fit: cover; border-radius: 4px; }
.col-pic.cut img { aspect-ratio: 4 / 3; object-fit: contain; }   /* the profile's cut-outs sit free on the page */
@media (max-width: 900px) { .trio { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 600px) { .trio { grid-template-columns: 1fr; } }
.spec-stack { display: grid; gap: 34px; }
.spec-title { margin-bottom: 14px; text-align: center; }
.centered-head .wrap > p { width: min(880px, 100%); margin: 0 auto 24px; color: var(--ink-soft); }   /* a note above a chart lines up with it */
.card .apps { margin-top: 10px; font-size: 14px; color: var(--ink-soft); }
.card ul.list { margin-top: 6px; }
.who { font-size: clamp(18px, 1.6vw, 24px); letter-spacing: -.01em; max-width: 60ch; }
.cta-band { display: grid; gap: 22px; padding: clamp(12px, 3vh, 36px) 0 clamp(8px, 1.5vh, 16px); justify-items: center; text-align: center; }   /* half the space above and below (client, 2026-11-12) */   /* no box: the user wants no cards anywhere */
.cta-band h2 { max-width: 20ch; font-size: clamp(30px, 3.4vw, 52px); line-height: .95; text-wrap: balance; }
.cta-band .lead { max-width: 46ch; }
.cta-band .btn-row { justify-content: center; margin-top: 10px; }
.related { display: grid; gap: 18px; }
/* 3D mount points (#hero-3d on two group pages, #globe on contact) are empty until the scenes are mounted:
   hide them and keep the plain hero's full top padding so the breadcrumb clears the header bar. */
.hero-3d:empty, .globe:empty { display: none; }
.hero-3d:empty + .hero.plain, .globe:empty + .hero.plain { padding-top: 170px; }
.hero .wrap .coverage { font-size: clamp(15px, 1.15vw, 17px); color: var(--muted); margin-top: 6px; }
/* catalogue-style line drawings, translucent behind the words (Shibata page) */
.has-draw { position: relative; overflow: hidden; }
.has-draw > .wrap { position: relative; z-index: 1; }
.bg-draw { position: absolute; z-index: 0; right: -3%; top: 50%; width: min(1180px, 92vw); height: auto; transform: translateY(-50%); opacity: .1; pointer-events: none; user-select: none; }   /* lighter so the words read clearly (user, 2026-11-06) */
.hero.has-draw .bg-draw { top: auto; bottom: 4%; transform: none; opacity: .09; }
@media (max-width: 720px) { .bg-draw { right: -20%; width: 150vw; opacity: .08; } }
.pr-hero { min-height: 86vh; }
.pr-hero .media img { filter: none; }
.pr-hero .media::after { background: linear-gradient(180deg, rgba(0,0,0,.05) 30%, rgba(0,0,0,.62)); }
.contact-hero .media::after { background: linear-gradient(90deg, rgba(10,22,16,.78), rgba(10,22,16,.35) 55%, rgba(10,22,16,.1)), linear-gradient(180deg, transparent 50%, rgba(0,0,0,.5)); }
.pr-hero .wrap, .pr-hero .crumbs, .pr-hero .crumbs a, .pr-hero .eyebrow { color: #fff; }
.pr-hero .crumbs, .pr-hero .eyebrow { opacity: .85; }
.pr-hero h1 { color: #fff; max-width: 17ch; }   /* the sulphur page's name style, on the bar's left edge */
.pr-hero .lead { color: #fff; font-weight: 600; max-width: 58ch; }
.pr-hero .pr-cov { font-size: 15px; color: rgba(255,255,255,.72); }
.pr-photo .media::after { background: linear-gradient(180deg, rgba(15,42,30,.5) 0%, rgba(15,42,30,.58) 45%, rgba(15,42,30,.86) 100%); }   /* a dark HexaHessman-green veil so the words read on any photo */
.pr-logo { position: absolute; z-index: 2; right: var(--edge); top: clamp(150px, 20vh, 200px); width: auto; height: 54px; max-width: 34vw; object-fit: contain; filter: brightness(0) invert(1); opacity: .92; }   /* in white, so every part reads on the photo */
.pr-logo.mq-shibata { height: 46px; } .pr-logo.mq-manntek { height: 70px; } .pr-logo.mq-straatman { height: 58px; } .pr-logo.mq-raythink { height: 60px; }
@media (max-width: 720px) { .pr-logo { top: 104px; height: 34px; } .pr-logo.mq-manntek { height: 44px; } }
.product-hero { min-height: 74vh; }
.product-hero .media::after { background: linear-gradient(90deg, rgba(10,22,16,.82), rgba(10,22,16,.45) 55%, rgba(10,22,16,.15)), linear-gradient(180deg, transparent 45%, rgba(10,22,16,.55)); }
.product-hero .lead + .lead { margin-top: -6px; }
.pr-intro { display: grid; justify-items: center; text-align: center; gap: 22px; }
.pr-intro .lead { max-width: 58ch; color: var(--ink); }
.pr-intro .coverage { font-size: 15px; color: var(--muted); }
.centered-head .section-head { margin-left: auto; margin-right: auto; text-align: center; justify-items: center; }
.pr-logo { display: block; width: min(340px, 64vw); height: auto; margin: 0 auto 6px; }
.hero.has-logo .wrap { text-align: center; justify-items: center; margin-left: auto; margin-right: auto; }
.hero.has-logo .crumbs { justify-content: center; }
.hero.has-logo .lead, .hero.has-logo .coverage { margin-left: auto; margin-right: auto; }
/* solutions by fuel: four photo tiles in one line; they rise (1st, 3rd) and drop (2nd, 4th) into place when the row scrolls in; a tile opens its drop-down */
.fuel-tiles { display: grid; grid-template-columns: repeat(4, 1fr); gap: clamp(8px, 1vw, 14px); width: min(1500px, 100vw - 2 * var(--gutter)); position: relative; left: 50%; transform: translateX(-50%); }   /* wider than the text column, tiles taller (client, 2026-11-10) */
.fuel-tile { position: relative; aspect-ratio: 3 / 4; overflow: hidden; display: grid; place-items: center; align-content: center; gap: 16px; padding: 0; border: 0; background: #0F2A1E; color: #fff; font: inherit; cursor: pointer;
  opacity: 0; transform: translateY(70px); transition: opacity .8s cubic-bezier(.2,.7,.2,1), transform .8s cubic-bezier(.2,.7,.2,1); transition-delay: calc(var(--i) * .12s); }
.fuel-tile:nth-child(even) { transform: translateY(-70px); }
.fuel-row.in .fuel-tile { opacity: 1; transform: none; }
.fuel-tile img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; filter: grayscale(1) contrast(1.06); transform: scale(1.18); transition: transform .6s cubic-bezier(.2,.7,.2,1); }   /* black and white, closer in (client, 2026-11-10) */
.fuel-tile:hover img { transform: scale(1.24); }
.fuel-veil { position: absolute; inset: 0; background: rgba(0,0,0,.38); transition: background .3s; }
.fuel-tile:hover .fuel-veil, .fuel-tile[aria-expanded="true"] .fuel-veil { background: rgba(15,42,30,.6); }
.fuel-label { position: relative; font-family: var(--display); font-size: clamp(22px, 2.5vw, 38px); font-weight: 700; letter-spacing: 0; line-height: .95; text-transform: uppercase; }
.fuel-more { position: relative; padding: 9px 16px; border: 1px solid rgba(255,255,255,.85); border-radius: 4px; font-size: 13px; font-weight: 500; letter-spacing: .02em; }
.fuel-tile[aria-expanded="true"] .fuel-more { background: #fff; color: #0F2A1E; }
.spin-panel { display: grid; grid-template-rows: 0fr; transition: grid-template-rows .55s cubic-bezier(.2,.7,.2,1); }
.spin-panel.open { grid-template-rows: 1fr; }
.spin-panel-in { overflow: hidden; }
.spin-panel-in > div { display: grid; gap: 18px; max-width: 62ch; margin-top: 26px; padding-top: 24px; border-top: 1px solid var(--line); }
.spin-panel-in p { font-size: clamp(17px, 1.35vw, 20px); color: var(--ink); }
@media (prefers-reduced-motion: reduce) { .fuel-tile { opacity: 1; transform: none; transition: none; } }
@media (max-width: 720px) { .fuel-tiles { grid-template-columns: 1fr 1fr; } .fuel-label { font-size: 18px; } }
/* the labelled system diagram: labels pop out one by one (dot, then the leader line draws, then the tag) */
.dg-scroll { overflow-x: auto; -webkit-overflow-scrolling: touch; }
.dg { position: relative; margin: 0; min-width: 860px; border-radius: 14px; overflow: hidden; }
.dg img { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
.dg svg { position: absolute; inset: 0; width: 100%; height: 100%; }
.dg line { stroke: #fff; stroke-width: 2.2; vector-effect: non-scaling-stroke; stroke-dasharray: 1; stroke-dashoffset: 1; }
.dg circle { fill: #fff; stroke: #0F2A1E; stroke-width: 3; transform-box: fill-box; transform-origin: center; transform: scale(0); }
.dg-tag { position: absolute; transform: translate(-50%, -50%) scale(.85); opacity: 0; padding: 7px 13px; border-radius: 980px; white-space: nowrap;
  background: rgba(255,255,255,.88); -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px); color: #0F2A1E; font-size: clamp(11px, 1.05vw, 15px); font-weight: 500; letter-spacing: -.01em; box-shadow: 0 6px 20px rgba(0,0,0,.18); }
.dg.in circle { transform: scale(1); transition: transform .5s cubic-bezier(.3,1.6,.5,1) calc(var(--i) * .35s); }
.dg.in line { stroke-dashoffset: 0; transition: stroke-dashoffset .6s ease calc(var(--i) * .35s + .15s); }
.dg.in .dg-tag { opacity: 1; transform: translate(-50%, -50%) scale(1); transition: opacity .5s ease calc(var(--i) * .35s + .45s), transform .6s cubic-bezier(.3,1.5,.5,1) calc(var(--i) * .35s + .45s); }
@media (prefers-reduced-motion: reduce) { .dg circle, .dg-tag { transform: translate(0,0); } .dg circle { transform: none; } .dg line { stroke-dashoffset: 0; } .dg-tag { opacity: 1; transform: translate(-50%, -50%); } }
/* photos on the principal pages (Shibata): plain photos, the orange-panel layers, the floating clips */
.zig-photo img, .zig-photo video, .zig-layers { border-radius: 4px; }
.zig-photo video { display: block; width: 100%; height: auto; aspect-ratio: 3 / 4; object-fit: cover; mix-blend-mode: normal; }
/* a white plate with a light that runs round its edge (Engineering Components photos; user, 2026-12-14).
   The light is one big square with a cone of colour, turned behind a white plate that leaves 3px showing. */
.zig-frame { position: relative; overflow: hidden; isolation: isolate; padding: 3px; border-radius: 14px; background: #DCE2DE; box-shadow: 0 18px 44px -28px rgba(12,20,16,.35); }
.zig-frame::before { content: ""; position: absolute; z-index: 0; left: 50%; top: 50%; width: 175%; aspect-ratio: 1; margin: -87.5% 0 0 -87.5%;
  background: conic-gradient(from 0deg, rgba(20,85,58,0) 0deg, rgba(20,85,58,0) 250deg, rgba(20,85,58,.55) 300deg, #14553A 335deg, #3FBF86 356deg, rgba(63,191,134,0) 360deg);
  animation: zig-frame-run 7s linear infinite; will-change: transform; }
.zig-frame::after { content: ""; position: absolute; z-index: 1; inset: 3px; border-radius: 11px; background: #fff; }
.zig-frame.zig-photo img { position: relative; z-index: 2; width: 100%; max-height: none; border-radius: 11px; }
@keyframes zig-frame-run { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .zig-frame::before { animation: none; opacity: 0; } }
.zig-layers { position: relative; overflow: hidden; }
.zig-layers .pl-base { display: block; width: 100%; height: auto; max-height: none; margin: 0; }
.zig-layers .pl { position: absolute; display: block; max-height: none; margin: 0; clip-path: inset(100% 0 0 0); }
.zig-layers.in .pl { clip-path: inset(0 0 0 0); transition: clip-path .9s cubic-bezier(.2,.7,.2,1) calc(.3s + var(--i) * .45s); }
@media (prefers-reduced-motion: reduce) { .zig-layers .pl { clip-path: none; } }
.zig-sub { margin: 26px 0 8px; font-size: 16px; font-weight: 600; letter-spacing: 0; }
.zig-text > p + p { margin-top: 14px; }
/* a product with its picture: picture one side, text the other, alternating down the page (as on the principal's own site) */
.zig { display: grid; grid-template-columns: 1fr 1fr; gap: clamp(28px, 5vw, 80px); align-items: center; }
.zig.right .zig-media { order: 2; }
.zig-media { margin: 0; }
.zig-text.has-drawing { position: relative; isolation: isolate; }
.zig-drawing { position: absolute; z-index: -1; left: 50%; top: 50%; width: 130%; max-width: none; height: auto; transform: translate(-50%, -50%); opacity: .1; pointer-events: none; user-select: none; }
@media (max-width: 720px) { .zig-drawing { width: 110%; opacity: .08; } }
.zig-media video, .zig-media img { display: block; width: 100%; height: auto; }
.zig-media[data-spin] { position: relative; aspect-ratio: 1; }
.zig-media canvas, .zig-media .spin-still { position: absolute; inset: 0; width: 100%; height: 100%; mix-blend-mode: multiply; }   /* the frames' off-white studio ground melts into the page */
.zig-media.ready .spin-still { display: none; }
.zig-media img { width: auto; max-width: 100%; max-height: 72vh; margin: 0 auto; }
.zig-text h2 { margin-bottom: 20px; }
.zig-text .spec-stack { margin-top: 18px; }
@media (max-width: 720px) { .zig { grid-template-columns: 1fr; gap: 24px; } .zig.right .zig-media { order: 0; } .zig-media img { max-height: 60vh; } }
.pr-media { margin: clamp(8px, 2vw, 24px) auto 0; }
.pr-media video { display: block; width: 100%; height: auto; aspect-ratio: 16 / 9; border-radius: 12px; background: #fff; object-fit: cover; }
.yt-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: clamp(16px, 2.4vw, 32px); }
@media (max-width: 720px) { .yt-grid { grid-template-columns: 1fr; } }
.yt-frame { position: relative; aspect-ratio: 16 / 9; border-radius: 10px; overflow: hidden; background: rgba(var(--ink-rgb),.06); }
.yt-frame iframe { position: absolute; inset: 0; width: 100%; height: 100%; border: 0; }
.yt figcaption { margin-top: 10px; font-size: 15px; color: var(--muted); }
.steps { display: grid; gap: 18px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr)); }
.steps .card .n { font-family: var(--mono); font-size: 12px; letter-spacing: .15em; color: var(--muted); margin-bottom: 10px; display: block; }
@media (max-width: 640px) { .spec th, .spec td { padding: 10px 8px; font-size: 14px; } .spec td:first-child { width: auto; } }
"""


MAIN_PAGES = ("Commodities Supply", "Engineering Solutions", "About", "Contact")


def page(title, description, body, extra_head="", head_tags="", body_scripts="", body_class="", full_title=None):
    """extra_head: CSS appended to the page <style>; head_tags: raw tags for <head>; body_scripts: raw tags before </body>;
    full_title: the whole Google title as written (the Insights posts bring their own), in place of "<title> · HexaHessman"."""
    title_tag = _html.escape(full_title, quote=False) if full_title else f"{esc(title)} · HexaHessman"
    if title in MAIN_PAGES:   # the main pages get a Back-to-top button; product / principal pages have Back instead (client, 2026-11-10)
        body_scripts += '<script src="/assets/top-btn.js?v=2" defer></script>\n'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title_tag}</title>
<meta name="description" content="{esc_attr(description) if not full_title else _html.escape(description, quote=True)}">
<!--SEO-->
<link rel="icon" href="/assets/favicon-48.png?v=1" type="image/png" sizes="48x48">
<link rel="icon" href="/assets/favicon-192.png?v=1" type="image/png" sizes="192x192">
<link rel="icon" href="/assets/favicon-32.png?v=2" type="image/png" sizes="32x32">
<link rel="icon" href="/assets/favicon.svg?v=2" type="image/svg+xml">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png?v=2">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=League+Spartan:wght@600;700;800&family=Montserrat:ital,wght@0,400;0,500;0,600;0,700;1,400&family=Barlow:ital,wght@0,500;0,600;1,400;1,500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/header.css?v=1126a">
<link rel="stylesheet" href="/assets/site.css?v=1126a">
<style>{PAGE_CSS}{extra_head}</style>
<script>try{{if(sessionStorage.getItem('hx-enter')){{sessionStorage.removeItem('hx-enter');document.documentElement.classList.add('hx-enter')}}}}catch(e){{}}</script>
<style>/* arriving from a homepage door: the page opens on the door clip's last green and fades in (client, 2026-11-08) */
html.hx-enter body::after{{content:"";position:fixed;inset:0;z-index:10000;background:#0F2A1E;pointer-events:none;animation:hxEnter 1s .15s cubic-bezier(.4,0,.2,1) forwards}}
@keyframes hxEnter{{to{{opacity:0;visibility:hidden}}}}
@media (prefers-reduced-motion: reduce){{html.hx-enter body::after{{animation-duration:.01s}}}}</style>
{head_tags}<link rel="stylesheet" href="/assets/cms-fonts.css">
<script src="/assets/cms-media.js"></script>
<script src="/assets/btn-roll.js?v=1" defer></script>
</head>
<body{f' class="{body_class}"' if body_class else ""}>
<div id="site-header"></div>
<main>
{body}
</main>
<div id="site-footer"></div>
<script src="/assets/site-header.js?v=1214a" defer></script>
<script src="/assets/deco-lines.js?v=6" defer></script>
<script src="/assets/words.js?v=3" defer></script>
<script src="/assets/site-footer.js?v=1203a" defer></script>
{body_scripts}</body>
</html>
"""


try:   # the one-line product texts the main Commodities page shows (assets/commodities-data.json)
    HUB_LEADS = {q["slug"]: q.get("lead") for grp in json.load(open(os.path.join(ROOT, "assets/commodities-data.json"), encoding="utf-8")) for q in grp["products"]}
except Exception:
    HUB_LEADS = {}


def back_btn(up, spot=None):
    """the floating Back button on product and principal pages (user, 2026-11-06); `up` is where it goes with no history.
    `spot` (a commodity's slug): Back always returns to the main Commodities page where the visitor left off (client, 2026-11-07)"""
    extra = f' data-spot="{spot}"' if spot else ''
    return f'<script src="/assets/back-btn.js?v=5" data-up="{up}"{extra} defer></script>\n'


def product_contact(up, spot):
    """the floating Back circle and Contact pill on product pages (client's PDF, 2026-11-11); opens the contact card"""
    c = PP.CONTACT
    attrs = "".join(f' data-{k}="{esc_attr(v)}"' for k, v in c.items() if v)
    return f'<script src="/assets/product-contact.js?v=3" data-up="{up}" data-spot="{spot}"{attrs} defer></script>\n<script src="/assets/product-lines.js?v=6" defer></script>\n<script src="/assets/related-folders.js?v=1" defer></script>\n<script src="/assets/pp-bar.js?v=1" defer></script>\n'


# ------------------------------------------------------------------ search engines and sharing
# Every page says which address is its real one (the vercel.app copies point Google at www.hexahessman.com), carries the
# title, description and picture that show when its link is shared, and, where it helps, schema.org data: where the page
# sits in the site (breadcrumbs), who the company is, and for the Insights posts the article itself. tools/cms/cms.py keeps
# the schema's words in step when an editor changes the same words on the page.
SITE = "https://www.hexahessman.com"
SHARE_IMG = "/assets/share.jpg"   # the homepage photo, 1200 x 630: the picture for pages with none of their own
ORG_ID = SITE + "/#organization"
ORG = {"@type": "Organization", "@id": ORG_ID, "name": "HexaHessman Global Group", "alternateName": "HexaHessman",
       "url": SITE + "/", "logo": SITE + "/assets/icon-512.png", "email": "inquiry@hexahessman.com", "telephone": "+65 8061 9119",
       "address": "39 Arab Street, Singapore 199738", "sameAs": ["https://sg.linkedin.com/company/hexahessman"]}
SITEMAP = []   # (address, [its pictures]) for every page search engines are told about (sitemap.xml)


def ld_script(nodes):
    return ('<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@graph": nodes}, ensure_ascii=False).replace("</", "<\\/")
            + "</script>\n")


def crumb_ld(items):
    """items: [(name, address)] from Home down to this page"""
    return {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": SITE + u} for i, (n, u) in enumerate(items, 1)]}


def seo_tags(url, html, seo):
    """seo: image (site path), type ("website" / "article"), crumbs [(name, address)], ld [schema nodes], noindex,
    published / modified (dates, for articles), sitemap (False keeps the page out of sitemap.xml)"""
    if seo.get("noindex"):
        return '<meta name="robots" content="noindex">\n'
    t = re.search(r"<title>(.*?)</title>", html, re.S).group(1).replace('"', "&quot;")
    d = re.search(r'<meta name="description" content="([^"]*)"', html).group(1)
    out = [f'<link rel="canonical" href="{SITE}{url}">',
           '<meta property="og:site_name" content="HexaHessman">',
           f'<meta property="og:type" content="{seo.get("type", "website")}">',
           f'<meta property="og:title" content="{t}">',
           f'<meta property="og:description" content="{d}">',
           f'<meta property="og:url" content="{SITE}{url}">',
           f'<meta property="og:image" content="{SITE}{(seo.get("image") or SHARE_IMG).split("?")[0]}">',
           '<meta name="twitter:card" content="summary_large_image">']
    if seo.get("published"):
        out.append(f'<meta property="article:published_time" content="{seo["published"]}">')
        out.append(f'<meta property="article:modified_time" content="{seo.get("modified") or seo["published"]}">')
    nodes = list(seo.get("ld") or [])
    if seo.get("crumbs"):
        nodes.append(crumb_ld(seo["crumbs"]))
    return "\n".join(out) + "\n" + (ld_script(nodes) if nodes else "")


def write(relpath, html, seo=None):
    seo = dict(seo or {})
    url = relpath[:-len("index.html")] if relpath.endswith("/index.html") else relpath
    if url == "/404.html":
        seo["noindex"] = True
    html = html.replace("<!--SEO-->\n", seo_tags(url, html, seo), 1)
    if not seo.get("noindex") and seo.get("sitemap", True):
        SITEMAP.append((url, seo.get("pictures") or []))
    full = os.path.join(ROOT, relpath.lstrip("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(html)
    WRITTEN.append(full)


# ------------------------------------------------------------------ pages
def build_commodities_hub():
    H = C.COMMODITIES_HUB
    # the long scroll: every product in every group, over the 3D scenes (cscroll.js fills it)
    import json as _json
    intro = _json.dumps({"h2": H["h1"], "p": H["lead"]}, ensure_ascii=False).replace('"', '&quot;')
    # arrival from the entrance zoom: the logo draws on, then the partner logo wall (placeholders until real logos arrive)
    logo = ('<svg class="arrive-mark" viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.2" aria-hidden="true">'
            '<rect x="2.5" y="3" width="13" height="42"/><rect x="5.5" y="6" width="7" height="36" stroke-width=".8"/>'
            '<rect x="32.5" y="3" width="13" height="42"/><rect x="35.5" y="6" width="7" height="36" stroke-width=".8"/>'
            '<path d="M24 9.5 L38.5 24 L24 38.5 L9.5 24 Z"/><path d="M24 14 L34 24 L24 34 L14 24 Z" stroke-width=".8"/></svg>')
    # partner logos in a hairline grid with a cross at each corner (after pestimesh.vercel.app's client grid); placeholders for now
    # the client's twelve logos, in their order (WhatsApp sheet, 2026-11-12), each company's own file in its own colours
    # (user: "go online find their logo ... can be the correct colour"); sources are listed in assets/partners/SOURCES.md.
    # Aidreo's site was unreachable; its logo is the colour picture the client sent, with the sky background cut out.
    PARTNERS = C.PARTNERS   # (picture, company, id): content.py, plus any the website editor added (apply_cms_lists)
    # five across, two rows (client, 2026-11-12): ten show at a time and the other two swap in at random (arrive.js reads data-logos)
    # ten cells at most; fewer logos leave empty cells so the wall stays in full rows of five
    cells = "".join(f'<div class="pcell" data-i="{i}"><i class="x tl"></i><i class="x tr"></i><i class="x bl"></i><i class="x br"></i><img class="plogo plogo-{pid}" src="{src}" alt="{esc_attr(name)}" loading="lazy" decoding="async"></div>' for i, (src, name, pid) in enumerate(PARTNERS[:10]))
    cells += '<div class="pcell pcell-empty" aria-hidden="true"><i class="x tl"></i><i class="x tr"></i><i class="x bl"></i><i class="x br"></i></div>' * ((-min(len(PARTNERS), 10)) % 5)
    all_logos = _html.escape(_json.dumps([{"src": src, "name": name, "id": pid} for src, name, pid in PARTNERS], ensure_ascii=False), quote=True)
    # hero: the bulk port at dusk, edge to edge, with the headline pushed to the left over the sky (user, 2026-11-06)
    body = [f'''<section class="arrive com-arrive" id="partners" aria-label="Partners">
  <div class="com-hero"><video class="com-hero-vid" muted playsinline preload="auto" poster="/assets/commodities/crane-loop.jpg" aria-label="A harbour crane loading jumbo bags onto a ship at dusk"><source media="(max-width: 720px)" src="/assets/commodities/crane-loop-m.mp4" type="video/mp4"><source src="/assets/commodities/crane-loop.mp4" type="video/mp4"></video>
  <div class="arrive-top com-top">
  <p class="eyebrow arrive-eyebrow">Commodities Supply</p>
  <h1 class="arrive-title">Trusted by producers and buyers across nine markets</h1></div></div>
<script>
(() => {{   // 3 s still, the crane swings to its left end, 3 s still there, swings back right, and round again (client, 2026-11-07)
  const v = document.querySelector('.com-hero-vid'); if (!v || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const HOLD = 3000, RATE = 0.75, LEFT = 3.05;   // LEFT: the moment in the clip the crane reaches its left end (it rests there 2.9-3.2 s)
  let timer = 0, held = false;
  const start = () => {{ v.playbackRate = RATE; const p = v.play(); if (p && p.catch) p.catch(() => {{}}); watch(); }};
  const hold = () => {{ clearTimeout(timer); timer = setTimeout(start, HOLD); }};
  const watch = () => {{   // stop on the left end once per round
    if (v.paused) return;
    if (!held && v.currentTime >= LEFT) {{ held = true; v.pause(); hold(); return; }}
    requestAnimationFrame(watch);
  }};
  v.addEventListener('ended', () => {{ v.pause(); v.currentTime = 0; held = false; hold(); }});
  v.addEventListener('ratechange', () => {{ if (v.playbackRate !== RATE) v.playbackRate = RATE; }});
  hold();
}})();
</script>
  <div class="pwall"><div class="pgrid" data-logos="{all_logos}">{cells}</div></div>
</section>''', f'<section id="cscroll" class="cscroll" data-intro="{intro}"></section>', '<section id="markets" class="markets" aria-label="Market prices"></section>']   # market prices (markets.js, client 2026-11-11)

    # (Product groups and How we supply removed, user 2026-11-06)

    body.append(cta(H["cta_h"], H["cta_p"], "commodities"))

    write("/commodities/index.html", page("Commodities Supply", meta_desc(H["lead"]), "\n".join(body),
        # the group screens' type (client, 2026-11-11): League Spartan names, Inter lines, Courier Prime "View product"
        head_tags='<link href="https://fonts.googleapis.com/css2?family=Courier+Prime&display=swap" rel="stylesheet">\n',
        body_scripts='<script src="https://cdn.jsdelivr.net/npm/lenis@1/dist/lenis.min.js"></script>\n<script src="/assets/cscroll.js?v=1117b" defer></script>\n<script src="/assets/cs-marks.js?v=22" defer></script>\n<script src="/assets/arrive.js?v=1203b" defer></script>\n<script src="/assets/markets.js?v=4" defer></script>\n'),
        seo={"image": "/assets/commodities/crane-loop.jpg", "crumbs": [("Home", "/"), ("Commodities Supply", "/commodities/")]})


def col_img(src, alt=""):
    """a picture at the top of a column: cut-outs (png/webp from the profile) sit free on the page, photos fill a frame"""
    if not src:
        return ""
    kind = "cut" if src.split("?")[0].endswith((".png", ".webp")) else "photo"
    return f'<figure class="col-pic {kind}"><img src="{src}" alt="{esc_attr(alt)}" loading="lazy" decoding="async"></figure>'


def product_sections(p):
    """Product pages, shorter (user, 2026-11-06): forms / grades three across, every short list section (features,
    applications, packaging, industries, terms…) side by side three to a row, and the spec charts full width."""
    secs = [x for x in p["sections"] if x.get("title") != "Distribution"]
    first, cols, rest = [], [], []
    for x in secs:
        if x.get("defs") and not x.get("spec") and not x.get("paras"):
            first.append(x)                                   # forms / grades → three across, with pictures
        elif x.get("spec") or x.get("defs") or x.get("cards") or x.get("note"):
            rest.append(x)                                     # charts and anything wide stay full width
        else:
            cols.append(x)                                     # short sections → one row of columns
    out = []
    for x in first:
        imgs = x.get("imgs", {})
        items = "".join(f'<div class="trio-col"><h3>{esc(t)}</h3><p>{esc(d)}</p>{col_img(imgs.get(t), t)}</div>' for t, d in x["defs"] if not is_placeholder(d))   # pictures under the words, so the headings line up
        out.append(section(f'<div class="trio">{items}</div>', title=x.get("title"), id_=slugify(x.get("title", ""))))
    if cols:
        items = []
        for x in cols:
            inner = "".join(f"<p>{esc(t)}</p>" for t in x.get("paras", []) if not is_placeholder(t))
            if x.get("items"):
                inner += ul_list(x["items"])
            for h, its in x.get("sublists", []):
                inner += f'<h4 class="trio-sub">{esc(h)}</h4>{ul_list(its)}'
            if inner.strip():
                items.append(f'<div class="trio-col" id="{slugify(x.get("title", "")) or ""}"><h3>{esc(x.get("title", ""))}</h3>{inner}</div>')   # no pictures under packaging & co (client, 2026-11-10)
        out.append(section(f'<div class="trio">{"".join(items)}</div>', id_="details"))
    for x in rest:
        html = render_section(x)
        if x.get("spec"):   # the spec charts sit on white (client, 2026-11-10)
            html = html.replace('<section class="section', '<section class="section spec-white', 1)
        out.append(html)
    return out


# ------------------------------------------------------------------ product pages in the client's format (2026-11-11)
PRODUCT_FONTS = ""   # the three faces now load on every page (page(), client 2026-11-12)

PRODUCT_CSS = """
/* product pages after the client's own layout (Hafriz's PDF, 2026-11-11): white page, wide photo hero, League Spartan
   capitals for headings, Montserrat words, Barlow charts with a dark green header row, dark green drop-down pills */
.pp { --pp-green: #142B21; --pp-ink: #0C1410; --pp-soft: #5F6964; --pp-line: #56635D; background: #fff; color: var(--pp-ink); font-family: var(--sans); }
.pp-w { width: min(1280px, calc(100% - 2 * var(--gutter))); margin: 0 auto; }
.pp-hero { position: relative; min-height: clamp(430px, 36vw, 600px); padding-top: 150px; box-sizing: border-box; display: flex; align-items: flex-end; overflow: hidden; background: #0B0F0D; color: #fff; }
.pp-hero > :is(img, video) { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: var(--pos, 50% 50%); }
.pp-hero::after { content: ""; position: absolute; inset: 0; background: linear-gradient(90deg, rgba(0,0,0,.72), rgba(0,0,0,.42) 45%, rgba(0,0,0,.1) 78%), linear-gradient(180deg, rgba(0,0,0,.42), transparent 38%, rgba(0,0,0,.4)); }
.pp-hero .pp-w { position: relative; z-index: 1; padding-bottom: clamp(24px, 3vw, 44px); }
/* every product's name at one size, not too big (client, 2026-11-12; short names used to run to 104px) */
.pp-hero h1, .pp-hero h1.long { margin: 0; max-width: 18ch; font-family: var(--display); font-weight: 800; text-transform: uppercase; font-size: clamp(34px, 4.2vw, 64px); line-height: .9; letter-spacing: -.03em; color: #fff; }
.pp-hero p { margin: 16px 0 0; max-width: 52ch; font-weight: 600; font-size: clamp(15px, 1.25vw, 19px); line-height: 1.38; color: #fff; }
.pp-sec { padding: clamp(40px, 5vw, 66px) 0; border-bottom: 1px solid var(--pp-line); }
.pp-sec:last-child { border-bottom: 0; }
.pp-h { margin: 0 0 clamp(22px, 2.8vw, 36px); font-family: var(--display); font-weight: 700; text-transform: uppercase; font-size: clamp(28px, 2.9vw, 42px); line-height: 1; letter-spacing: -.03em; color: #000; }
.pp-over p { max-width: 78ch; font-size: clamp(15px, 1.15vw, 17px); line-height: 1.6; color: #2B332F; margin: 0 0 14px; }
.pp-over p:last-child { margin-bottom: 0; }
/* product types: three photos with rounded corners, the name and a short line under each */
.pp-types { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: clamp(24px, 4.4vw, 68px); align-items: start; }
.pp-types.n2 { grid-template-columns: repeat(2, minmax(0, 400px)); justify-content: center; }
.pp-types.n1 { grid-template-columns: minmax(0, 400px); justify-content: center; }
.pp-type :is(img, video) { display: block; width: 100%; aspect-ratio: 1 / 1; object-fit: cover; border-radius: 26px; background: #EEF0EE; }
.pp-type h3 { margin: 22px 0 0; text-align: center; font-weight: 600; font-size: clamp(16px, 1.4vw, 20px); letter-spacing: 0; }
.pp-type p { margin: 6px auto 0; max-width: 36ch; text-align: center; font-size: 13.5px; line-height: 1.45; color: var(--pp-soft); }
/* the client's layout (mock-ups, 2026-11-12): two photos on the left, their words on the right, grade cards centred below */
.pp-duo { display: grid; grid-template-columns: minmax(0, 1.86fr) minmax(0, 1fr); gap: clamp(24px, 3.4vw, 52px); align-items: start; }
.pp-duo .pp-types, .pp-duo .pp-types.n2 { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: clamp(18px, 3.2vw, 48px); justify-content: stretch; }
.pp-side p { margin: 0 0 1.5em; max-width: none; font-size: clamp(14px, 1.08vw, 16.5px); line-height: 1.62; color: var(--pp-soft); }
.pp-side p:last-child { margin-bottom: 0; }
.pp-side b { font-weight: 700; color: var(--pp-ink); }
.pp-grades { display: flex; flex-wrap: wrap; justify-content: center; gap: 16px; margin-top: clamp(28px, 3.4vw, 46px); }
.pp-grades .pp-type { flex: 0 1 calc((100% - 32px) / 3); box-sizing: border-box; background: #F1F3F1; border-radius: 22px; padding: 24px 20px 22px; }
.pp-grades .pp-type h3 { margin-top: 0; }
/* every grade card the same (user, 2026-11-17): the name on one line, the words on exactly two, so the cards all match in size on every page */
.pp-grades .pp-type, .pp-types.text .pp-type { display: flex; flex-direction: column; justify-content: center; }
.pp-grades .pp-type h3, .pp-types.text .pp-type h3 { font-size: clamp(15px, 1.25vw, 18px); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pp-grades .pp-type p, .pp-types.text .pp-type p { max-width: none; min-height: calc(2em * 1.45); }
@media (min-width: 700px) and (max-width: 1180px) { .pp-grades .pp-type, .pp-types.text .pp-type { padding-left: 14px; padding-right: 14px; } .pp-grades .pp-type p, .pp-types.text .pp-type p { font-size: 13px; } }
@media (min-width: 700px) { .pp-grades .pp-type p, .pp-types.text .pp-type p { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; } }
.pp-types.text { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; justify-content: stretch; }
.pp-types.text.n2 { grid-template-columns: repeat(2, minmax(0, 1fr)); } .pp-types.text.n4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.pp-types.text .pp-type { height: 100%; box-sizing: border-box; background: #F1F3F1; border-radius: 22px; padding: 26px 22px 24px; }
.pp-types.text .pp-type h3 { margin-top: 0; }
.pp-feats { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.pp-feats li { background: #F1F3F1; border-radius: 20px; padding: 20px 22px; font-weight: 500; font-size: 15px; line-height: 1.4; }
/* two glowing lines in our green come in from the sides and run down between the cards to the bottom of the section,
   landing where the closing band's lines start (product-lines.js). The cards sit above them. */
.pp-lined { position: relative; }
.pp-lined > * { position: relative; z-index: 1; }
.pp-lines { position: absolute; z-index: 0; top: 0; left: 0; width: 100%; height: 100%; overflow: visible; pointer-events: none; }   /* product-lines.js stretches it to the full page width */
.pp-lines path { fill: none; vector-effect: non-scaling-stroke; }
.pp-lines .ppl-line { stroke: rgba(15,42,30,.22); stroke-width: 1.3; }
.pp-lines .ppl-run { stroke: #0F2A1E; stroke-width: 2.4; stroke-linecap: round; filter: drop-shadow(0 0 4px rgba(15,42,30,.6)) drop-shadow(0 0 10px rgba(15,42,30,.3)); }
.pp-lined .pp-type :is(img, video) { position: relative; }
@media (max-width: 900px) { .pp-lines .ppl-run { stroke-width: 2; } }   /* phones have their own route for the line (product-lines.js) */
/* charts */
.pp-tt { margin: 26px 0 10px; font-weight: 600; font-size: 15px; letter-spacing: 0; }
.pp-h + .pp-tt { margin-top: 0; }
.pp-tw + .pp-tt, .pp-note + .pp-tt { margin-top: 34px; }
.pp-tw { overflow-x: auto; margin: 0 0 14px; }
.pp-t { width: 100%; min-width: 560px; border-collapse: collapse; font-family: var(--chart); font-size: 14.5px; }
.pp-t thead th { background: var(--pp-green); color: #fff; text-align: left; text-transform: uppercase; font-weight: 600; font-size: 12.5px; letter-spacing: .02em; padding: 9px 12px; }
.pp-t tbody th { text-align: left; font-weight: 600; padding: 11px 12px; vertical-align: top; }
.pp-t td { padding: 11px 12px; font-style: italic; color: #2B332F; vertical-align: top; }
.pp-t tbody tr { border-bottom: 1px solid #C5CCC8; }
.pp-t tbody tr:last-child { border-bottom: 2px solid #7D8A84; }
.pp-t.c2 th:first-child, .pp-t.c3 th:first-child { width: 40%; }
.pp-t.apps th:first-child { width: 27%; } .pp-t.apps td:nth-child(2) { width: 13%; white-space: nowrap; text-align: center; } .pp-t.apps thead th:nth-child(2) { text-align: center; }
.pp-note { margin: 4px 0 18px; font-size: 13.5px; line-height: 1.5; color: var(--pp-soft); max-width: 86ch; }
.pp-apps { margin-top: 30px; }
.pp-apps-h { background: var(--pp-green); color: #fff; font-family: var(--chart); text-transform: uppercase; font-weight: 600; font-size: 12.5px; letter-spacing: .02em; padding: 9px 12px; }
.pp-apps ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: 1fr 1fr; column-gap: 34px; border-bottom: 2px solid #7D8A84; }
.pp-apps li { font-family: var(--chart); font-weight: 600; font-size: 14.5px; padding: 11px 12px; border-bottom: 1px solid #C5CCC8; }
/* product resources: big figures, two pictures, the "where it comes from" bar */
.pp-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 26px; margin-bottom: 30px; }
.pp-stat b { font-family: var(--display); font-weight: 700; font-size: clamp(40px, 4.4vw, 62px); line-height: 1; letter-spacing: .015em; }
.pp-stat sup { position: relative; top: -.2em; margin-left: 8px; vertical-align: baseline; font-weight: 500; font-size: 13px; color: #B98A14; }
.pp-stat span { display: block; margin-top: 10px; max-width: 21ch; font-size: 15px; line-height: 1.45; }
.pp-pics { display: grid; grid-template-columns: 3fr 4fr; gap: 14px; }
.pp-pics.n1 { grid-template-columns: 1fr; }
.pp-pics :is(img, video) { display: block; width: 100%; height: clamp(230px, 26vw, 390px); object-fit: cover; background: #111; }
.pp-pics img[src*='.svg'] { object-fit: contain; background: #161613; }
/* the client's photo beside its trade map (2026-12-01): the map shown whole at 2:1, the photo cut to the same height */
.pp-pics.pm :is(img, video) { height: auto; aspect-ratio: 3 / 2; }
.pp-pics.pm img + img { aspect-ratio: 2 / 1; background: #06121A; }
.pp-region { margin: 0 0 16px; font-size: 17px; line-height: 1.45; font-weight: 500; color: #1D4A3B; }
.pp-mix { display: grid; grid-template-columns: 1fr 1fr; gap: clamp(28px, 6vw, 90px); align-items: center; margin-top: 34px; }
.pp-mix.with-photo { grid-template-columns: 3fr 4fr; gap: 14px; margin-top: 14px; }   /* lines up under the two pictures above it */
.pp-mix.with-photo > img { display: block; width: 100%; height: auto; aspect-ratio: 3 / 2; object-fit: cover; background: #111; }
.pp-mix-side { display: grid; gap: clamp(22px, 2.6vw, 34px); padding-left: clamp(18px, 3vw, 46px); }
.pp-bar-t { margin: 0; text-transform: uppercase; letter-spacing: .22em; font-weight: 500; font-size: 12px; color: #1D4A3B; }
.pp-bar { display: flex; height: 13px; margin: 12px 0 16px; border: 1px solid #56635D; }
.pp-bar span { display: block; height: 100%; }
.pp-legend { display: flex; flex-wrap: wrap; gap: 8px 24px; font-size: 15px; }
.pp-legend i { display: inline-block; width: 10px; height: 10px; margin-right: 8px; }
.pp-legend b { font-weight: 500; margin-left: 6px; }
.pp-total { margin: 14px 0 0; font-size: 15px; }
.pp-call { margin: 0; padding-left: 18px; border-left: 3px solid var(--fc, #E6CF2E); max-width: 38ch; font-size: clamp(15px, 1.25vw, 18px); line-height: 1.5; }
.pp-facts { display: grid; gap: 22px; }
.pp-facts .pp-call { max-width: 46ch; font-size: clamp(15px, 1.15vw, 17px); }
/* drop-downs: dark green pills with a plus in a circle */
.pp-drops { display: grid; grid-template-columns: 1fr 1fr; gap: 26px clamp(22px, 2.6vw, 36px); align-items: start; }
.pp-res .pp-drops { margin-top: 36px; padding-top: 30px; border-top: 1px solid var(--pp-line); }
.pp-res .pp-h + .pp-drops { margin-top: 0; padding-top: 0; border-top: 0; }
.pp-drop summary { list-style: none; cursor: pointer; display: flex; align-items: center; justify-content: space-between; gap: 14px; background: #263C34; color: #F4EFE0; border: 1.5px solid #CFC9AE; border-radius: 999px;
  padding: 9px 12px 9px 24px; text-transform: uppercase; font-weight: 400; font-size: clamp(15px, 1.3vw, 19px); letter-spacing: .02em; box-shadow: 0 2px 7px rgba(0,0,0,.28); transition: background .25s; }
.pp-drop summary::-webkit-details-marker { display: none; }
.pp-drop summary:hover { background: #1C3028; }
.pp-drop summary i { flex: none; position: relative; width: 30px; height: 30px; border: 2px solid #fff; border-radius: 50%; transition: transform .3s; }
.pp-drop summary i::before, .pp-drop summary i::after { content: ""; position: absolute; left: 50%; top: 50%; width: 14px; height: 2px; background: #fff; transform: translate(-50%, -50%); }
.pp-drop summary i::after { transform: translate(-50%, -50%) rotate(90deg); }
.pp-drop[open] summary i { transform: rotate(45deg); }
.pp-drop-b { padding: 22px 14px 4px; font-size: 13.5px; line-height: 1.58; color: #1B221F; }
.pp-drop-b p { margin: 0 0 14px; }
.pp-drop-b h4 { margin: 0 0 8px; font-weight: 700; font-size: 13.5px; letter-spacing: 0; text-transform: none; color: var(--pp-ink); text-align: left; }
.pp-tt, .pp-type h3, .pp-drop-b b { color: var(--pp-ink); }
.pp-drop-b .ph { margin: 18px 0 6px; text-transform: uppercase; }
.pp-drop-b .ph:first-child { margin-top: 0; }
.pp-drop-b ol, .pp-drop-b ul { margin: 0 0 14px; padding-left: 20px; }
.pp-drop-b li { margin: 0 0 3px; }
.pp-drop-b em { color: var(--pp-soft); }
@media (max-width: 900px) {
  .pp-hero { padding-top: 120px; min-height: 400px; }
  .pp-types, .pp-types.text, .pp-types.text.n4 { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 26px 18px; }
  .pp-types.text, .pp-types.text.n4 { gap: 12px; }
  .pp-feats { grid-template-columns: 1fr 1fr; }
  .pp-stats { grid-template-columns: 1fr 1fr; gap: 26px 18px; }
  .pp-pics, .pp-mix, .pp-mix.with-photo, .pp-drops, .pp-duo { grid-template-columns: 1fr; }
  .pp-mix.with-photo { gap: 26px; } .pp-mix-side { padding-left: 0; }
  .pp-grades .pp-type { flex-basis: calc((100% - 16px) / 2); }
  .pp-apps ul { grid-template-columns: 1fr; }
}
/* charts on phones (client, 2026-11-12): two and three column charts fit the screen; wider ones are swiped sideways with
   the row names pinned; the applications chart becomes one block per row */
.pp-swipe { display: none; }
@media (max-width: 700px) {
  .pp-t { min-width: 0; font-size: 13.5px; table-layout: fixed; }
  .pp-t thead th { font-size: 11.5px; padding: 9px 9px; overflow-wrap: anywhere; }
  .pp-t tbody th, .pp-t td { padding: 10px 9px; overflow-wrap: anywhere; }
  .pp-t.c2 th:first-child { width: 46%; } .pp-t.c3 th:first-child { width: 38%; }
  .pp-tw.wide { margin-right: calc(-1 * var(--gutter)); scrollbar-width: thin; -webkit-overflow-scrolling: touch; }   /* runs to the screen edge, so it reads as cut off = there is more */
  .pp-tw.wide .pp-t { table-layout: auto; width: max-content; min-width: 100%; }
  .pp-tw.wide .pp-t th, .pp-tw.wide .pp-t td { min-width: 76px; white-space: nowrap; overflow-wrap: normal; }
  .pp-tw.wide .pp-t th:first-child { position: sticky; left: 0; z-index: 1; width: 138px; min-width: 138px; max-width: 138px; white-space: normal; background: #fff; box-shadow: 1px 0 0 #C5CCC8, 8px 0 10px -8px rgba(0,0,0,.18); }
  .pp-tw.wide .pp-t thead th:first-child { background: var(--pp-green); }
  .pp-swipe { display: block; margin: 0 0 8px; font-size: 12px; font-weight: 500; color: var(--pp-soft); }
  .pp-swipe span { display: inline-block; animation: ppSwipe 1.6s ease-in-out infinite; }
  .pp-t.apps, .pp-t.apps thead, .pp-t.apps tbody, .pp-t.apps tr, .pp-t.apps th, .pp-t.apps td { display: block; width: auto !important; }
  .pp-t.apps thead th { display: none; } .pp-t.apps thead th:first-child { display: block; }
  .pp-t.apps tbody tr { padding: 12px 0 13px; }
  .pp-t.apps tbody th { padding: 0 9px 4px; font-size: 14.5px; }
  .pp-t.apps td { padding: 2px 9px; text-align: left !important; white-space: normal !important; }
  .pp-t.apps td[data-l]:nth-child(2)::before { content: attr(data-l) ": "; font-style: normal; font-weight: 600; color: var(--pp-ink); }
}
@keyframes ppSwipe { 50% { transform: translateX(5px); } }
@media (prefers-reduced-motion: reduce) { .pp-swipe span { animation: none; } }
@media (max-width: 560px) {
  .pp-types, .pp-types.n2, .pp-types.text, .pp-types.text.n2, .pp-types.text.n4 { grid-template-columns: 1fr; }
  .pp-type :is(img, video) { max-width: 340px; margin: 0 auto; }
  .pp-grades .pp-type { flex-basis: 100%; }
  .pp-duo .pp-type h3 { font-size: 14.5px; margin-top: 14px; } .pp-duo .pp-type p { font-size: 12.5px; }
  .pp-feats { grid-template-columns: 1fr; }
}
"""


def pp_table(block, cls=""):
    """a chart with a dark green header row; the first column is the row's name"""
    rows = []
    for r in block["rows"]:
        cells = list(r)
        if all(is_placeholder(c) or c in ("—", "") for c in cells[1:]):
            continue
        rows.append(cells)
    if not rows:
        return ""
    n = max(len(r) for r in block["rows"])
    heads = block.get("headers") or (["Parameter", "Specification"] + [""] * (n - 2))
    # each cell carries its column's name (data-l): on a phone the applications chart stacks into one block per row and
    # shows that name before the value
    body = ""
    for cells in rows:
        tds = [f'<th scope="row">{esc(cells[0])}</th>']
        for k, c in enumerate(cells[1:], 1):
            lab = f' data-l="{esc_attr(heads[k])}"' if k < len(heads) and heads[k] else ""
            tds.append(f"<td{lab}>—</td>" if is_placeholder(c) else f"<td{lab}>{esc(c)}</td>")
        body += "<tr>" + "".join(tds) + "</tr>"
    thead = "<thead><tr>" + "".join(f"<th>{esc(h)}</th>" for h in heads) + "</tr></thead>"
    title = f'<h3 class="pp-tt">{esc(block["title"])}</h3>' if block.get("title") else ""
    # phones: up to three columns fit the screen; four or more keep their columns, with the row names pinned on the left
    # while the rest is swiped sideways (a hint says so); the applications chart stacks
    wide = len(heads) >= 4 and "apps" not in cls
    hint = '<p class="pp-swipe" aria-hidden="true">Swipe sideways for every column <span>→</span></p>' if wide else ""
    return f'{title}{hint}<div class="pp-tw{" wide" if wide else ""}"{" tabindex=" + chr(34) + "0" + chr(34) if wide else ""}><table class="pp-t c{len(heads)} {cls}">{thead}<tbody>{body}</tbody></table></div>'


def phone_srcset(src):
    """srcset for a big photo that has a 1200px "-m" copy beside it (lighter on phones); "" when it has none"""
    path, _, q = src.partition("?"); base, ext = os.path.splitext(path); m = base + "-m" + ext
    if not os.path.exists(os.path.join(ROOT, m.lstrip("/"))):
        return ""
    try:
        from PIL import Image as _Im
        w = _Im.open(os.path.join(ROOT, path.lstrip("/"))).size[0]
    except Exception:
        w = 2400
    q = "?" + q if q else ""
    return f' srcset="{m}{q} 1200w, {path}{q} {w}w" sizes="100vw"'


def pp_exists(src):
    return bool(src) and os.path.exists(os.path.join(ROOT, src.split("?")[0].lstrip("/")))


def pp_drop(title, html):
    return f'<details class="pp-drop"><summary>{esc(title)}<i aria-hidden="true"></i></summary><div class="pp-drop-b">{html}</div></details>'


def pp_section_html(x):
    """a leftover section of the product's content, as the inside of a drop-down"""
    out = "".join(f"<p>{esc(t)}</p>" for t in x.get("paras", []) if not is_placeholder(t))
    items = [i for i in x.get("items", []) if not is_placeholder(i)]
    if items:
        out += "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"
    for h, its in x.get("sublists", []):
        out += f"<h4>{esc(h)}</h4><ul>" + "".join(f"<li>{esc(i)}</li>" for i in its) + "</ul>"
    for t, d in x.get("defs", []):
        if not is_placeholder(d):
            out += f"<p><b>{esc(t)}</b><br>{esc(d)}</p>"
    return out


def product_body(p):
    """the white part of a product page, in the client's order: hero, product types, specifications, resources"""
    P = PP.PAGES.get(p["slug"], {})
    skip = set(P.get("skip", []))
    secs = [x for x in p["sections"] if x.get("title") not in skip]
    # ---- hero: the name in capitals and one bold line; anything longer becomes the overview under it
    paras = [clean(x) for x in p["hero"] if not is_placeholder(x)]
    lead, over = (paras[0], paras[1:]) if paras else ("", [])
    if len(lead) > 250:
        lead, over = (HUB_LEADS.get(p["slug"]) or descriptor(p["slug"]) or lead), paras
    title = P.get("title") or short_name(p["slug"])
    hero_img = f"/assets/products/hero/{p['slug']}.jpg"
    if not pp_exists(hero_img):
        hero_img = f"/assets/products/{p['slug']}.jpg"
    pos = f' style="--pos:{P["hero_pos"]}"' if P.get("hero_pos") else ""
    hero_m = hero_img[:-4] + "-m.jpg"   # a 1200px copy for phones (tools: made with PIL from the 2400px file)
    srcset = f' srcset="{hero_m}?v=3 1200w, {hero_img}?v=3 2400w" sizes="100vw"' if pp_exists(hero_m) else ""
    out = [f'<section class="pp-hero"><img src="{hero_img}?v=3"{srcset} alt="" fetchpriority="high"{pos}><div class="pp-w"><h1{" class=" + chr(34) + "long" + chr(34) if len(title) > 15 else ""}>{esc(title)}</h1><p>{esc(lead)}</p></div></section>']
    blocks = []
    side = P.get("side")   # the client's own words beside the photos (their mock-ups, 2026-11-12): they stand in for the overview
    if over and not side:
        blocks.append('<section class="pp-sec pp-over">' + "".join(f"<p>{esc(t)}</p>" for t in over) + "</section>")
    # ---- product types (photos), or the key features where a product has no separate types
    types = P.get("types")
    forms = next((x for x in secs if x.get("defs") and not x.get("spec") and not x.get("paras")), None)
    if not types and forms:
        imgs = forms.get("imgs", {})
        types = [(t, d, imgs.get(t)) for t, d in forms["defs"] if not is_placeholder(d)]
    feats = next((x for x in secs if x.get("title") == "Key features"), None)
    used = {id(forms)} if forms else set()
    pics = [(src, alt) for src, alt in P.get("pics", []) if pp_exists(src)]
    if side and (pics or (types and all(pp_exists(t[2]) for t in types))):
        # the client's layout: two photos on the left (with their names, or bare where the types are grades), their words on
        # the right, and any grade cards in a centred row underneath
        if pics:
            photos = "".join(f'<article class="pp-type"><img src="{src}?v=3" alt="{esc_attr(alt)}" loading="lazy" decoding="async"></article>' for src, alt in pics)
        else:
            photos = "".join(f'<article class="pp-type"><img src="{t[2]}?v=2" alt="{esc_attr(t[0])}" loading="lazy" decoding="async"><h3>{esc(t[0])}</h3>' + (f"<p>{esc(t[1])}</p>" if t[1] else "") + "</article>" for t in types)
        words = "".join(f"<p><b>{esc(x[0])}</b> {esc(x[1])}</p>" if isinstance(x, tuple) else f"<p>{esc(x)}</p>" for x in side)
        grades = ""
        if pics and types:
            grades = '<div class="pp-grades">' + "".join(f'<article class="pp-type"><h3>{esc(t[0])}</h3><p>{esc(t[1])}</p></article>' for t in types) + "</div>"
        blocks.append(f'<section class="pp-sec" id="types"><h2 class="pp-h">{esc(P.get("types_title", "Product types"))}</h2><div class="pp-duo"><div class="pp-types n2">{photos}</div><div class="pp-side">{words}</div></div>{grades}</section>')
    elif types:
        has_img = all(pp_exists(t[2]) for t in types)
        cards = "".join((f'<article class="pp-type"><img src="{t[2]}?v=3" alt="{esc_attr(t[0])}" loading="lazy" decoding="async">' if has_img else '<article class="pp-type">') + f"<h3>{esc(t[0])}</h3><p>{esc(t[1])}</p></article>" for t in types)
        blocks.append(f'<section class="pp-sec" id="types"><h2 class="pp-h">{esc(P.get("types_title", "Product types"))}</h2><div class="pp-types n{len(types)}{"" if has_img else " text"}">{cards}</div></section>')
    elif feats:
        used.add(id(feats))
        blocks.append('<section class="pp-sec" id="features"><h2 class="pp-h">Key features</h2><ul class="pp-feats">' + "".join(f"<li>{esc(i)}</li>" for i in feats["items"] if not is_placeholder(i)) + "</ul></section>")
    # ---- product specifications: every chart, then the applications chart
    spec_html = ""
    if P.get("specs"):
        spec_html = "".join(pp_table(b) for b in P["specs"])
        used |= {id(x) for x in secs if x.get("spec")}
    else:
        for x in secs:
            if not x.get("spec"):
                continue
            used.add(id(x))
            for b in x["spec"]:
                b = dict(b)
                if not b.get("title") and x.get("title") not in ("Specifications", None):
                    b["title"] = x["title"]
                spec_html += pp_table(b)
            for t in x.get("paras", []) + ([x["note"]] if x.get("note") else []):
                if not is_placeholder(t):
                    spec_html += f'<p class="pp-note">{esc(t)}</p>'
            for t, d in x.get("defs", []):
                if not is_placeholder(d):
                    spec_html += f'<p class="pp-note"><b>{esc(t)}</b>: {esc(d)}</p>'
    if spec_html and P.get("spec_note"):
        spec_html += f'<p class="pp-note">{esc(P["spec_note"])}</p>'
    apps = next((x for x in secs if x.get("title") == "Applications"), None)
    if P.get("apps"):
        spec_html += pp_table(P["apps"], "apps")
    elif apps:
        spec_html += '<div class="pp-apps"><div class="pp-apps-h">Industry / Application</div><ul>' + "".join(f"<li>{esc(i)}</li>" for i in apps["items"] if not is_placeholder(i)) + "</ul></div>"
    if apps:
        used.add(id(apps))
    if spec_html:
        blocks.append(f'<section class="pp-sec" id="specifications"><h2 class="pp-h">Product specifications</h2>{spec_html}</section>')
    # ---- product resources: key figures and pictures (where the client has supplied them), then the drop-downs
    res = ""
    # every product shows the Product Resources block (client, 2026-11-12: "just copy the section, we will amend content").
    # A product without its own figures and pictures shows SULPHUR'S as a stand-in: give it a "resources" entry in
    # product_pages.PAGES to replace them.
    Rs = P.get("resources") or PP.PAGES["sulphur"]["resources"]
    standin = not P.get("resources")
    if Rs:
        if Rs.get("stats"):
            res += '<div class="pp-stats">' + "".join(f'<div class="pp-stat"><b>{esc(a)}</b>{f"<sup>{esc(u)}</sup>" if u else ""}<span>{esc(l)}</span></div>' for a, u, l in Rs["stats"]) + "</div>"
        pics = [(s, a) for s, a in Rs.get("images", []) if pp_exists(s)]
        if Rs.get("region") and not standin:
            res += f'<p class="pp-region">{esc(Rs["region"])}</p>'
        if pics:
            pm = " pm" if len(pics) == 2 and pics[1][0].endswith("-map.jpg") else ""
            res += f'<div class="pp-pics n{len(pics)}{pm}">' + "".join(f'<img src="{s}?v=3" alt="{esc_attr(a)}" loading="lazy" decoding="async">' for s, a in pics) + "</div>"
        bar = Rs.get("bar")
        if bar:
            segs = "".join(f'<span style="width:{v}%;background:{c}"></span>' for _, v, c in bar["parts"])
            legend = "".join(f'<span><i style="background:{c}"></i>{esc(n)}<b>{v}%</b></span>' for n, v, c in bar["parts"])
            call = f'<p class="pp-call">{esc(Rs["note"])}</p>' if Rs.get("note") else ""
            if Rs.get("facts"):   # the two facts beside the bar, each marked in the bar's first colour
                call = f'<div class="pp-facts" style="--fc:{bar["parts"][0][2]}">' + "".join(f'<p class="pp-call">{esc(t)}</p>' for t in Rs["facts"]) + "</div>"
            total = f'<p class="pp-total">{esc(bar["total"])}</p>' if bar.get("total") else ""
            mix = f'<div><p class="pp-bar-t">{esc(bar["title"])}</p><div class="pp-bar" role="img" aria-label="{esc_attr(", ".join(f"{n} {v}%" for n, v, _ in bar["parts"]))}">{segs}</div><div class="pp-legend">{legend}</div>{total}</div>{call}'
            # the client's Sulphur layout (2026-12-03): the product's own photo under the source photo, with the bar and
            # the two facts stacked beside it
            photo = None if standin else Rs.get("photo")
            if photo and pp_exists(photo[0]):
                res += f'<div class="pp-mix with-photo"><img src="{photo[0]}?v=1" alt="{esc_attr(photo[1])}" loading="lazy" decoding="async"><div class="pp-mix-side">{mix}</div></div>'
            else:
                res += f'<div class="pp-mix">{mix}</div>'
    drops = [(0 if t == "Source of origin" else 1, t, h) for t, h in P.get("drops", [])]
    proc = ""
    for ph, steps in PP.PROCEDURES:
        proc += f'<h4 class="ph">{esc(ph)}</h4><ol>' + "".join(f"<li>{esc(a)} · {esc(b.format(loading=P.get('loading', '')))}</li>" for a, b in steps) + "</ol>"
    proc += f"<p><em>{esc(PP.PROCEDURES_NOTE)}</em></p>"
    drops.append((2, "Procedures", proc))
    rename = {"Our production": "Source of origin", **P.get("rename", {})}
    dist = " ".join(clean(t) for x in secs if x.get("title") == "Distribution" for t in x.get("paras", []) if not is_placeholder(t))
    for x in secs:
        if id(x) in used or x.get("title") == "Distribution":
            continue
        html = pp_section_html(x)
        if not html.strip():
            continue
        t = rename.get(x.get("title"), x.get("title") or "More")
        if t == "Packaging" and dist:
            html += f"<p>{esc(dist)}</p>"; dist = ""
        if t == "Source of origin" and any(d[1] == t for d in drops):
            continue
        drops.append((0 if t == "Source of origin" else .5 if t == "How we supply" else 3 if t == "Packaging" else 4, t, html))
    if dist:
        drops.append((3, "Distribution", f"<p>{esc(dist)}</p>"))
    # Source of origin on every product, first in the list (client, 2026-12-03): the main origins from the client's trade
    # map, and where the product has no words of its own about its source, an empty line the editors fill in the website
    # editor. While it still reads "[...]" it stays hidden (the script under the resources block).
    origins = f'<p class="pp-origins"><b>Main origins worldwide:</b> {esc(P["origins"])}</p>' if P.get("origins") else ""
    slot = f'<p class="pp-slot">[Our source for {esc(title)}: the mine, plant or port it comes from. Type it here in the website editor; this line stays hidden until then.]</p>'
    have = next((i for i, d in enumerate(drops) if d[1] == "Source of origin"), None)
    if have is None:
        drops.append((0, "Source of origin", slot + origins))
    else:
        drops[have] = (0, "Source of origin", drops[have][2] + origins)
    drops.sort(key=lambda d: d[0])
    res += '<div class="pp-drops">' + "".join(pp_drop(t, h) for _, t, h in drops) + "</div>"
    # the empty line hides while it still reads "[...]", and its drop-down too when nothing else is in it
    slot_js = ("<script>document.querySelectorAll('.pp-slot').forEach(p => { const f = () => { p.hidden = p.textContent.trim().startsWith('[');"
               " const b = p.parentElement, d = b && b.closest('.pp-drop'); if (d) d.hidden = ![...b.children].some(c => !c.hidden); };"
               " f(); new MutationObserver(f).observe(p, { characterData: true, childList: true, subtree: true }); });</script>")
    blocks.append(f'<section class="pp-sec pp-res" id="resources"{" data-standin=" + chr(34) + "sulphur" + chr(34) if standin else ""}><h2 class="pp-h">Product resources</h2>{res}{slot_js}</section>')
    # the two glowing lines run down the Product types section (or the Key features one) to the points where the lines
    # of the closing band start (client, 2026-11-12; assets/product-lines.js)
    for i, b in enumerate(blocks):
        if 'id="types"' in b[:60] or 'id="features"' in b[:60]:
            blocks[i] = b.replace('<section class="pp-sec"', '<section class="pp-sec pp-lined" data-pp-lines', 1); break
    return '<div class="pp">' + out[0] + '<div class="pp-w">' + "".join(blocks) + "</div></div>"


def build_product(p):
    g = GROUP_BY_SLUG[p["group"]]
    # a photo hero like the old site's product pages: the product's photo (from the 2026 profile where it has one), the
    # name and its intro over it (user, 2026-11-06)
    body = [product_body(p)]
    # related products
    # always three, each with the same plain one-liner as the main Commodities page, not the spec (client, 2026-11-07)
    slugs = []
    for name in p.get("related", []):
        slug = PRODUCT_NAME_TO_SLUG.get(name)
        if slug and slug in PRODUCT_BY_SLUG and slug != p["slug"] and slug not in slugs and slug not in HIDDEN_PRODUCTS:
            slugs.append(slug)
    # fewer than three listed: top up from the same group, then from the groups after it
    gi = next((i for i, x in enumerate(C.GROUPS) if x["slug"] == g["slug"]), 0)
    for grp in C.GROUPS[gi:] + C.GROUPS[:gi]:
        for q in grp.get("products", []):
            qs = q["slug"] if isinstance(q, dict) else (q[0] if isinstance(q, (list, tuple)) else q)
            if len(slugs) >= 3: break
            if qs in PRODUCT_BY_SLUG and qs != p["slug"] and qs not in slugs and qs not in HIDDEN_PRODUCTS: slugs.append(qs)
    rel = [card(short_name(slug), HUB_LEADS.get(slug) or descriptor(slug), href=product_url(slug), more="View product →") for slug in slugs[:3]]
    if rel:
        body.append(section(grid(rel, "c3"), title="Related products", id_="related"))
    body.append(cta(C.ENQUIRY["h2"], C.ENQUIRY["p"], "commodities"))
    write(f"{product_url(p['slug'])}index.html", page(short_name(p["slug"]), meta_desc(p["hero"][-1] if len(p["hero"]) > 1 and len(clean(p["hero"][0])) < 70 else p["hero"][0]), "\n".join(body), extra_head=PRODUCT_CSS, head_tags=PRODUCT_FONTS, body_scripts=product_contact("/commodities/", p["slug"])),
          seo={"image": next((i for i in (f"/assets/products/hero/{p['slug']}.jpg", f"/assets/products/{p['slug']}.jpg") if pp_exists(i)), None),
               "crumbs": [("Home", "/"), ("Commodities Supply", "/commodities/"), (short_name(p["slug"]), product_url(p["slug"]))]})


ARRIVE_LOGO = ('<svg class="arrive-mark" viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.2" aria-hidden="true">'
               '<rect x="2.5" y="3" width="13" height="42"/><rect x="5.5" y="6" width="7" height="36" stroke-width=".8"/>'
               '<rect x="32.5" y="3" width="13" height="42"/><rect x="35.5" y="6" width="7" height="36" stroke-width=".8"/>'
               '<path d="M24 9.5 L38.5 24 L24 38.5 L9.5 24 Z"/><path d="M24 14 L34 24 L24 34 L14 24 Z" stroke-width=".8"/></svg>')


def build_engineering_hub():
    """Terminal-style hub: arrival (logo draws, headline) -> sliding carousel of the principals' logos ->
    a centred statement that lights up word by word and then fades away word by word as you scroll ->
    one stop per principal (logo, brief, key products, photo, Read more) -> components, services, lifecycle, CTA.
    Motion lives in /assets/eng.js; styles in site.css under "engineering hub"."""
    H = C.ENGINEERING_HUB
    PR = {p["slug"]: p for p in C.PRINCIPALS}
    shown = [x for x in H["principals"] if x[0] not in HIDDEN_PRINCIPALS]
    names = {slug: name for slug, name, _ in shown}
    has_logo = lambda slug: bool(PR[slug].get("logo"))   # Engineering Components is our own range, not a principal: no logo, not in the carousel
    # carousel: the four logos repeated so one copy always fills the widest screen; eng.js doesn't need to clone
    one = "".join(f'<li class="mq-cell"><a href="/engineering/{slug}/" tabindex="-1"><img src="/assets/engineering/logo-{slug}.svg?v=3" alt="{esc_attr(names[slug])}" class="mq-logo mq-{slug}"></a></li>'
                  for slug, _, _ in shown if has_logo(slug))
    track = f'<ul class="mq-set">{one * 2}</ul><ul class="mq-set" aria-hidden="true">{one * 2}</ul>'
    # hero: the port photo edge to edge, the headline lower left (as Commodities; user, 2026-11-06), then the line drawing
    body = [f'''<section class="arrive eng-arrive com-arrive" aria-label="Engineering Solutions">
  <div class="com-hero"><video class="eng-hero-vid" muted loop playsinline preload="auto" poster="/assets/engineering/hero-sts-1920.jpg" aria-label="Two ships moored side by side, the sea moving between them and the pneumatic fenders bobbing, cargo hoses crossing the gap"></video>
<script>
(() => {{   // the ship-to-ship loop: only the sea and the fenders move (client, 2026-11-07); a sharper file on big screens, a light one on phones
  const v = document.querySelector('.eng-hero-vid'); if (!v) return;
  const small = matchMedia('(max-width: 720px)').matches, hd = !small && screen.width * (devicePixelRatio || 1) >= 2400;
  if (small) v.poster = '/assets/engineering/hero-sts-m.jpg';
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  v.src = '/assets/engineering/sts-loop' + (small ? '-m' : hd ? '-hd' : '') + '.mp4';
  const go = () => {{ const p = v.play(); if (p && p.catch) p.catch(() => {{}}); }}; go(); v.addEventListener('canplay', go, {{ once: true }});
}})();
</script>
  <div class="arrive-top com-top">
  <p class="eyebrow arrive-eyebrow">Engineering Solutions</p>
  <h1 class="arrive-title">{esc(H["h1"])}</h1></div></div>
  <div class="mq" aria-label="Principals we represent"><p class="mq-label">Principals we represent</p><div class="mq-view"><div class="mq-track">{track}</div></div></div>
</section>''']
    # Services removed (client, 2026-11-10)   # moved up, in place of the long statement (user, 2026-11-05)

    stops = []
    n = len(shown)
    for i, (slug, name, short) in enumerate(shown):
        pr = PR[slug]
        tags = " · ".join(esc(t) for t in H["principal_tags"].get(slug, []))   # a plain line, not chips (user: no circles)
        cov = f'<p class="ep-cov">{esc(pr["coverage"])}</p>' if pr.get("coverage") else ""
        logo = f'<img class="ep-logo mq-{slug}" src="/assets/engineering/logo-{slug}.svg?v=3" alt="{esc_attr(name)}" data-reveal="fade">' if has_logo(slug) else ""
        tagline = f'<p class="ep-tags" data-reveal="fade">{tags}</p>' if tags else ""
        stops.append(f'''<article class="ep {'right' if i % 2 else 'left'}" id="{slug}">
  <a class="ep-photo cs-photo" href="/engineering/{slug}/" data-reveal="photo" tabindex="-1" aria-hidden="true"><img src="/assets/engineering/{slug}.jpg?v=2" alt="" loading="lazy" decoding="async" width="1200" height="900"><svg class="ep-run" aria-hidden="true"><rect pathLength="100"/></svg></a>
  <div class="ep-copy">
    {logo}
    <h2 class="ep-short" data-reveal="fade">{esc(short)}</h2>
    <p class="ep-brief" data-reveal="fade">{esc(pr["hero"][0])}</p>
    {tagline}
    <div class="ep-foot" data-reveal="fade">{cov}<a class="pill solid" href="/engineering/{slug}/" aria-label="Read more about {esc_attr(name)}">Read more</a></div>
  </div>
</article>''')
    body.append(f'<section class="eprin" id="principals" aria-label="Principals we represent">{"".join(stops)}</section>')

    body.append(cta(H["cta_h"], ENG_CTA_P, "engineering"))
    # (the cone fender line drawing under the hero was tried and removed, user 2026-11-06; eng-draw.html is kept, unused)
    scripts = ('<script src="https://cdn.jsdelivr.net/npm/lenis@1/dist/lenis.min.js"></script>\n'
               '<script src="/assets/arrive.js?v=1203b" defer></script>\n<script src="/assets/eng.js?v=2611a" defer></script>\n')
    write("/engineering/index.html", page("Engineering Solutions", meta_desc(H["lead"]), "\n".join(body), body_scripts=scripts, body_class="eng"),
          seo={"crumbs": [("Home", "/"), ("Engineering Solutions", "/engineering/")]})


def build_principal(pr):
    extra = f'<p class="coverage">{esc(pr["coverage"])}</p>' if pr.get("coverage") else ""
    hero = hero_plain([("Home", "/"), ("Engineering Solutions", "/engineering/"), (pr["name"], None)],
                      "Engineering Solutions", pr["h1"], pr["hero"], extra=extra)
    if pr.get("hero_img"):   # a photo hero (title + subheader on the picture), then the logo and the intro under it
        # title and subheader on the photo; the intro and coverage are the subheader (user, 2026-11-06: no breadcrumbs, no logo block)
        cov = f'<p class="pr-cov">{esc(pr["coverage"])}</p>' if pr.get("coverage") else ""
        logo = f'<img class="pr-logo mq-{pr["slug"]}" src="{pr["logo"]}" alt="{esc_attr(pr["name"])}">' if pr.get("logo") else ""   # the principal's logo, top right of its photo (user, 2026-11-06)
        hero = f"""<section class="hero pr-hero pr-photo"><div class="media"><img src="{pr["hero_img"]}"{phone_srcset(pr["hero_img"])} alt="" fetchpriority="high"></div>
<div class="wrap"><h1>{esc(pr["h1"])}</h1><p class="lead">{esc(pr["hero"][0])}</p>{cov}</div>{logo}</section>"""
    if pr.get("hero_draw"):
        hero = hero.replace('<section class="hero plain">', '<section class="hero plain has-draw">', 1).replace('<div class="wrap">', f'<img class="bg-draw" src="{pr["hero_draw"]}" alt="" aria-hidden="true"><div class="wrap">', 1)
    body = [hero]
    if pr.get("hero_video"):   # a silent looping product clip (path without extension: .mp4 + .jpg poster)
        v = pr["hero_video"]
        body.append(f'<div class="wrap pr-media"><video autoplay muted loop playsinline preload="metadata" poster="{v}.jpg" aria-label="{esc_attr(pr["name"])} product, turning"><source src="{v}.mp4" type="video/mp4"></video></div>')
    for s in pr["sections"]:
        body.append(render_section(s))
    body.append(cta(pr.get("cta_h") or ENG_CTA_H, pr.get("cta_p") or ENG_CTA_P, "engineering"))
    scripts = '<script src="/assets/spin-row.js?v=7" defer></script>' if any(s.get("fuels") or s.get("media") or s.get("diagram") for s in pr["sections"]) else ""
    write(f"/engineering/{pr['slug']}/index.html", page(pr["name"], meta_desc(pr["hero"][0]), "\n".join(body), body_scripts=scripts + back_btn("/engineering/"), body_class="eng"),
          seo={"noindex": pr["slug"] in HIDDEN_PRINCIPALS,   # a hidden principal stays out of Google too
               "crumbs": [("Home", "/"), ("Engineering Solutions", "/engineering/"), (pr["name"], f"/engineering/{pr['slug']}/")]})


def avatar_svg(name):
    initials = "".join(w[0] for w in name.split()[:2]).upper()
    return (f'<svg class="avatar" viewBox="0 0 96 96" role="img" aria-label="{esc_attr(name)}">'
            f'<circle cx="48" cy="48" r="46" fill="none" stroke="currentColor" stroke-width="1.2" opacity=".5"/>'
            f'<text x="48" y="56" text-anchor="middle" font-family="Geist, Arial, sans-serif" font-size="26" fill="currentColor">{initials}</text></svg>')


def photo(slug, name):
    return f'<img class="avatar photo" src="/assets/team/{slug}.jpg" alt="{esc_attr(name)}" loading="lazy" width="360" height="360">'


def team_card(name, role, entity, slug=None):
    pic = photo(slug, name) if slug else avatar_svg(name)
    return f'<div class="card team-card">{pic}<h3>{esc(name)}</h3><p>{esc(role)}</p><p class="apps">{esc(entity)}</p></div>'


# a bulk carrier seen from above, bow pointing down the lane, in the same cream line style as the scroll scenes:
# hull and deck edge, accommodation and bridge wings at the stern, five hatch covers with their ribs, deck cranes,
# forecastle with windlasses; the wake (two V lines and foam) trails behind the stern
def _ship_svg():
    hatches = "".join(f'<rect class="s-f" x="30" y="{92 + i * 50}" width="60" height="42" rx="2"/><line x1="60" y1="{92 + i * 50}" x2="60" y2="{134 + i * 50}"/>'
                      + "".join(f'<line class="s-t" x1="30" y1="{92 + i * 50 + k * 10.5}" x2="90" y2="{92 + i * 50 + k * 10.5}"/>' for k in (1, 2, 3)) for i in range(5))
    cranes = "".join(f'<circle class="s-f" cx="{x}" cy="{y}" r="5"/><line x1="{x}" y1="{y}" x2="{x + dx}" y2="{y + 30}"/>' for x, y, dx in ((24, 138, 10), (96, 188, -10), (24, 238, 10), (96, 288, -10)))
    return ('<svg class="vy-svg" viewBox="-60 -170 240 600" aria-hidden="true">'
            '<g class="vy-wake"><path d="M30,14 L-40,-160"/><path d="M90,14 L160,-160"/><path class="w2" d="M44,14 L4,-120"/><path class="w2" d="M76,14 L116,-120"/>'
            '<ellipse cx="60" cy="-10" rx="22" ry="34"/><ellipse class="w2" cx="60" cy="-60" rx="16" ry="40"/></g>'
            '<path class="s-f" d="M20,14 L100,14 Q108,14 108,24 L108,300 Q108,362 60,414 Q12,362 12,300 L12,24 Q12,14 20,14 Z"/>'
            '<path class="s-t" d="M24,22 L96,22 L100,30 L100,300 Q100,352 60,398 Q20,352 20,300 L20,30 Z"/>'
            '<rect class="s-f" x="28" y="24" width="64" height="44" rx="3"/><rect class="s-f" x="8" y="44" width="104" height="10" rx="2"/>'
            '<circle class="s-f" cx="60" cy="34" r="7"/><line x1="40" y1="60" x2="80" y2="60"/>'
            + hatches + cranes +
            '<path class="s-t" d="M24,350 Q60,336 96,350"/><circle class="s-f" cx="46" cy="364" r="5"/><circle class="s-f" cx="74" cy="364" r="5"/>'
            '<line class="s-t" x1="60" y1="372" x2="60" y2="396"/></svg>')
SHIP_SVG = _ship_svg()


SPX_MARK = "M102.2 585.3L280.7 585.3L280.7 621L137.9 621L137.9 1037.5L280.7 1037.5L280.7 1073.2L102.2 1073.2ZM245 586.3L280.7 586.3L280.7 671.85L245 707.55ZM245 736.75L280.7 736.75L280.7 1072.2L245 1072.2ZM569.6 1073.2L391.1 1073.2L391.1 1037.5L533.9 1037.5L533.9 621L391.1 621L391.1 585.3L569.6 585.3ZM391.1 586.3L426.8 586.3L426.8 856.85L391.1 892.55ZM391.1 921.75L426.8 921.75L426.8 1072.2L391.1 1072.2ZM144.7 829.25L335.9 638.05L408.95 711.1L408.95 762.4L335.9 689.35L196 829.25L230.8 864.05L230.8 915.35ZM527.1 829.25L335.9 1020.45L262.85 947.4L262.85 896.1L335.9 969.15L475.8 829.25L441 794.45L441 743.15Z"

ABOUT_CSS = """
/* About hero: the shophouse street drawn in line, stroke by stroke, left to right and street up */
.story-grid { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: clamp(28px, 5vw, 80px); align-items: start; }   /* text straight under the title, no gap (user, 2026-11-06) */
.story-text { display: grid; gap: 14px; }
#story .section-head h2 { font-size: clamp(34px, 3.6vw, 54px); }   /* a little bigger (client, 2026-11-17) */
#story .section-head { margin-bottom: clamp(22px, 2.4vw, 34px); }
.story-tag { margin-top: 10px; padding-top: 18px; border-top: 1px solid rgba(238,227,199,.16); font-size: clamp(17px, 1.4vw, 20px); font-weight: 700; line-height: 1.45; color: inherit; }   /* their tagline closes the story, in the same colour as the story (client, 2026-11-17) */
.story-logo { position: relative; aspect-ratio: 1; width: 100%; max-width: 460px; justify-self: center; margin-top: clamp(-90px, -6vw, -40px); opacity: 0; transition: opacity .8s ease; }
.story-logo.in { opacity: 1; }
.story-logo iframe { position: relative; width: 100%; height: 100%; border: 0; display: block; background: transparent; }
/* the heritage street, very light, behind the whole Our story section; it fades out towards the logo on the right (user, 2026-11-17) */
#story { position: relative; isolation: isolate; overflow: hidden; }
.story-heritage { position: absolute; z-index: -1; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: 30% 60%; opacity: .11; mix-blend-mode: screen; pointer-events: none;
  -webkit-mask-image: linear-gradient(to right, #000 0%, #000 38%, transparent 66%), linear-gradient(to bottom, transparent 0%, #000 14%, #000 86%, transparent 100%); -webkit-mask-composite: source-in;
  mask-image: linear-gradient(to right, #000 0%, #000 38%, transparent 66%), linear-gradient(to bottom, transparent 0%, #000 14%, #000 86%, transparent 100%); mask-composite: intersect; }
@media (max-width: 820px) { .story-heritage { -webkit-mask-image: linear-gradient(to bottom, transparent 0%, #000 10%, #000 55%, transparent 80%); mask-image: linear-gradient(to bottom, transparent 0%, #000 10%, #000 55%, transparent 80%); } }   /* phones: the logo sits under the words, so it fades out downwards */
@media (max-width: 820px) { .story-grid { grid-template-columns: 1fr; } .story-logo { max-width: 360px; } }
.about-hero2 { position: relative; width: 100%; aspect-ratio: 16 / 9; max-height: 100svh; min-height: 560px; overflow: hidden; background: #0F2A1E; }   /* full 16:9, the drawing fills it, words over the top (user, 2026-11-06) */
.about-hero2 .wrap { position: absolute; z-index: 2; left: var(--edge); bottom: clamp(32px, 7%, 80px); width: min(700px, 100% - 2 * var(--gutter)); display: grid; gap: 12px; justify-items: start; text-align: left; }   /* bottom left (user) */
.about-hero2 .crumbs { justify-content: flex-start; }
.about-hero2::before { content: ""; position: absolute; inset: 0; z-index: 1; pointer-events: none; background: radial-gradient(ellipse 72% 64% at 16% 100%, rgba(15,42,30,.97) 36%, rgba(15,42,30,.74) 60%, transparent 82%); }   /* the shade sits under the words, which now start on the bar's edge */
.about-hero2 .lead { color: var(--ink); font-weight: 600; }
.about-street { position: absolute; inset: 0; z-index: 0; display: flex; align-items: flex-end; justify-content: center; }
/* the 3D grab scene fills the hero behind the words (user, 2026-11-17) */
.about-crane { position: absolute; inset: 0; z-index: 0; opacity: 0; transition: opacity 1s ease; }
.about-hero2.go .about-crane { opacity: 1; }
.about-crane iframe { width: 100%; height: 100%; border: 0; display: block; pointer-events: none; }
.shop-draw { position: relative; width: 100%; }   /* the whole street, edge to edge, standing on the bottom of the frame */
.shop-draw img { display: block; width: 100%; height: auto;   /* fades in from left to right behind a wide soft edge, no pen line (user, 2026-11-06) */
  -webkit-mask-image: linear-gradient(90deg, #000 0%, #000 30%, transparent 70%); mask-image: linear-gradient(90deg, #000 0%, #000 30%, transparent 70%);
  -webkit-mask-size: 300% 100%; mask-size: 300% 100%; -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat;
  -webkit-mask-position: 100% 0; mask-position: 100% 0; opacity: 0; }
.about-hero2.go .shop-draw img { animation: shopSweep 2.8s cubic-bezier(.4,.1,.25,1) forwards, shopFade 1.4s ease forwards; }   /* starts once the drawing has loaded */
/* the words come in after the drawing (client, 2026-11-07) */
.about-hero2 .wrap > * { opacity: 0; transform: translateY(18px); transition: opacity .9s ease, transform 1s cubic-bezier(.2,.7,.2,1); }
.about-hero2.words .wrap > * { opacity: 1; transform: none; }
.about-hero2.words .wrap > :nth-child(2) { transition-delay: .1s; } .about-hero2.words .wrap > :nth-child(3) { transition-delay: .2s; } .about-hero2.words .wrap > :nth-child(4) { transition-delay: .35s; }
@keyframes shopSweep { to { -webkit-mask-position: 0 0; mask-position: 0 0; } }
@keyframes shopFade { to { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .shop-draw img { animation: none; opacity: 1; -webkit-mask-image: none; mask-image: none; } }
.shop-svg { display: block; width: 100%; height: auto; }
.shop-svg path { fill: none; stroke: #EEE3C7; stroke-width: 1.3; stroke-linejoin: round; stroke-linecap: round; vector-effect: non-scaling-stroke;
  stroke-dasharray: 1; stroke-dashoffset: 1; animation: shopDraw 1.4s cubic-bezier(.4,.1,.3,1) forwards; animation-delay: var(--d); }
.shop-svg path.t { stroke-width: .8; stroke-opacity: .7; animation-duration: 1s; }
.shop-traced path { fill: #EEE3C7; fill-opacity: 0; stroke-width: .9; animation: shopDraw 1.3s cubic-bezier(.4,.1,.3,1) forwards, shopFill .8s ease forwards; animation-delay: var(--d), calc(var(--d) + .7s); }   /* the client's drawing, traced: outline draws, then the line fills in */
@keyframes shopFill { to { fill-opacity: 1; stroke-opacity: 0; } }
.shop-svg text { fill: #EEE3C7; font: 600 15px var(--sans); letter-spacing: 2px; opacity: 0; animation: shopFade 1s ease forwards; animation-delay: var(--d); }
@keyframes shopDraw { to { stroke-dashoffset: 0; } }
@keyframes shopFade { to { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .shop-svg path { animation: none; stroke-dashoffset: 0; } .shop-traced path { fill-opacity: 1; stroke-opacity: 0; } .shop-svg text { animation: none; opacity: 1; } }
/* phones (client, 2026-11-12: the drawing had shrunk to a small strip half hidden behind the words): the words sit on top
   and the street stands large underneath, about 2.3 screens wide and centred on the HexaHessman shophouse */
@media (max-width: 720px) {
  .about-hero2 { aspect-ratio: auto; height: auto; min-height: 0; max-height: none; padding-top: 118px; display: flex; flex-direction: column; }
  .about-hero2::before { display: none; }
  /* the words sit ON the drawing (client, 2026-11-12): the street slides up under them, and a soft green shade sits
     behind just the words so they read over the lines */
  .about-hero2 .wrap { position: relative; z-index: 2; left: auto; bottom: auto; width: auto; margin: 0 var(--gutter) calc(-1 * var(--lap, 52vw)); isolation: isolate; }
  .about-hero2 .wrap::before { content: ""; position: absolute; z-index: -1; inset: -34px -26px -40px; pointer-events: none;
    background: radial-gradient(ellipse 72% 66% at 42% 52%, rgba(15,42,30,.94) 0%, rgba(15,42,30,.86) 48%, rgba(15,42,30,.5) 74%, rgba(15,42,30,0) 100%); }
  .about-street { position: relative; z-index: 1; inset: auto; overflow: hidden; justify-content: center; }
  .shop-draw { flex: none; width: 250%; }
  .about-hero2 .wrap { margin-bottom: 0; }
  .about-crane { position: relative; inset: auto; width: 100%; aspect-ratio: 4 / 3; margin-top: 8px; }
}
.about-hero { position: relative; height: 210svh; }   /* the hero holds for about a screen while the logo turns */
.about-pin { position: sticky; top: 0; height: 100svh; min-height: 0; align-items: flex-end; padding-top: 140px; }
.about-logo { position: absolute; inset: 0; z-index: 0; pointer-events: none; }
.about-logo iframe { width: 100%; height: 100%; border: 0; display: block; background: transparent; opacity: 0; animation: aboutLogoIn .9s ease .2s forwards; }
@keyframes aboutLogoIn { to { opacity: 1; } }
.about-pin .wrap { max-width: 600px; }
.about-pin h1 { text-shadow: 0 2px 28px rgba(15,42,30,.85); }
.about-cue { position: absolute; right: var(--gutter); bottom: clamp(48px, 7vw, 96px); z-index: 1; display: flex; align-items: center; gap: 12px; font-family: var(--sans); font-size: 14px; letter-spacing: -.01em; text-transform: none; color: var(--muted); }
.about-cue i { width: 1px; height: 44px; background: linear-gradient(var(--ink-soft), transparent); animation: aboutCue 2.2s ease-in-out infinite; transform-origin: top; }
@keyframes aboutCue { 0% { transform: scaleY(0); } 50% { transform: scaleY(1); } 100% { transform: scaleY(1); opacity: 0; } }
@media (max-width: 720px) { .about-pin { padding-bottom: 72px; } .about-cue { display: none; } }
@media (prefers-reduced-motion: reduce) { .about-logo iframe { animation: none; opacity: 1; } .about-cue i { animation: none; } }
/* ---- the voyage timeline: a white section with green words (user, 2026-11-05) ---- */
.vy { overflow-x: clip;   /* the photos wait 50px to the side before they slide in: keep that from widening a phone page */
  --vy-fg: #0F2A1E; --vy-fg-rgb: 15,42,30; background: #FFFFFF; color: var(--vy-fg);   /* pure white, the same as the ship clip's ground */
  --paper: #FFFFFF; --ink: #0F2A1E; --ink-soft: rgba(15,42,30,.78); --muted: rgba(15,42,30,.58); --line: rgba(15,42,30,.14); --line-strong: rgba(15,42,30,.3); }
.vy-head { text-align: center; margin-left: auto; margin-right: auto; justify-items: center; }
.vy-head h2 { font-size: clamp(40px, 5vw, 76px); line-height: .9; }   /* Our voyage bigger, its line smaller (client, 2026-11-10) */
.vy-head .lead { font-size: clamp(15px, 1.1vw, 17px); }
.vy-wrap { position: relative; width: min(var(--max), 100% - 2 * var(--gutter)); margin: 0 auto; padding: 40px 0 120px; }
.vy-lane { position: absolute; left: 50%; top: 0; bottom: 0; width: 240px; transform: translateX(-50%); pointer-events: none; }
.vy-water { position: absolute; inset: 0; overflow: hidden;   /* a drawn river: wobbly banks, ripples that drift past the ship */
  background: url("/assets/about/river-bank.svg") left top / 34px 320px repeat-y, url("/assets/about/river-bank.svg") right top / 34px 320px repeat-y; 
  -webkit-mask-image: linear-gradient(90deg, transparent, #000 30%, #000 70%, transparent); mask-image: linear-gradient(90deg, transparent, #000 30%, #000 70%, transparent); }
.vy-water::before { content: ""; position: absolute; left: 22px; right: 22px; top: 0; height: calc(100% + 320px); background: url("/assets/about/river-ripples.svg") center top / 240px 320px repeat; animation: vyFlow 16s linear infinite; will-change: transform; }
@keyframes vyFlow { to { transform: translate3d(0, -320px, 0); } }   /* GPU only: smooth, no repaint */
.vy-route { display: none; }
.vy-done { position: absolute; left: 50%; top: 0; width: 1.5px; margin-left: -.75px; height: var(--done, 0px); background: linear-gradient(rgba(var(--vy-fg-rgb),.15), rgba(var(--vy-fg-rgb),.85)); }
.vy-lane { z-index: 2; }   /* the ship passes over the year diamonds */
.vy-ship { position: absolute; left: 50%; top: 0; width: 64px; margin-left: -32px; transform: translateY(var(--y, 0px)); }   /* straight down, no lean; smaller (user) */
.vy-hull { position: relative; display: block; width: 100%; height: auto; }
.vy-shipvid { display: block; width: 100%; height: auto; mix-blend-mode: multiply; }   /* the clip's white ground drops out on the white section; only the ink shows */
/* engraved water parting around the hull (bow wave below, wash above): two copies drift back along the hull and
   cross-fade, so the strokes seem to flow past the ship without anything jumping (user's drawing, 2026-11-06) */
.vy-water2 { position: absolute; left: -107.9%; top: -38%; width: 309.7%; height: 152.9%; background: url("/assets/about/ship-water.webp") center / 100% 100% no-repeat;
  opacity: .55; pointer-events: none; transform-origin: 51% 63%; animation: vyWaterA 3.2s ease-in-out infinite; }
.vy-water2.w-b { animation-name: vyWaterB; }
@keyframes vyWaterA { 0% { opacity: .55; transform: translateY(0) scale(1, 1); } 50% { opacity: .2; transform: translateY(-2.2%) scale(1.04, 1.02); } 100% { opacity: .55; transform: translateY(0) scale(1, 1); } }
@keyframes vyWaterB { 0% { opacity: .15; transform: translateY(-2.2%) scale(1.04, 1.02); } 50% { opacity: .5; transform: translateY(0) scale(1, 1); } 100% { opacity: .15; transform: translateY(-2.2%) scale(1.04, 1.02); } }
@media (prefers-reduced-motion: reduce) { .vy-water2 { animation: none; } .vy-water2.w-b { display: none; } }
.vy-wakeline { position: absolute; left: 50%; bottom: 97%; width: 260%; height: 150%; transform: translateX(-50%); overflow: visible; }
.vy-wakeline path { fill: none; stroke: var(--vy-fg); stroke-width: 1.1; stroke-linecap: round; vector-effect: non-scaling-stroke; stroke-opacity: .5; stroke-dasharray: 10 9; animation: vyWake2 1.4s linear infinite; }
.vy-wakeline .w2 { stroke-opacity: .32; stroke-dasharray: 6 10; animation-duration: 1.9s; }
.vy-wakeline .w3 { stroke-opacity: .25; stroke-dasharray: 3 7; animation-duration: 1.1s; }
@keyframes vyWake2 { to { stroke-dashoffset: -38; } }
.vy-svg { display: block; width: 100%; height: auto; overflow: visible; filter: drop-shadow(0 0 10px rgba(var(--vy-fg-rgb),.18)); }
.vy-svg path, .vy-svg rect, .vy-svg circle, .vy-svg line, .vy-svg ellipse { fill: none; stroke: var(--vy-fg); stroke-width: 1.3; stroke-linejoin: round; vector-effect: non-scaling-stroke; }
.vy-svg .s-f { fill: rgba(var(--vy-fg-rgb),.07); }
.vy-svg .s-t { stroke-opacity: .55; stroke-width: .9; }
.vy-wake path, .vy-wake ellipse { stroke-opacity: .35; stroke-dasharray: 6 8; animation: vyWake 1.6s linear infinite; }
.vy-wake .w2 { stroke-opacity: .22; animation-duration: 2.3s; }
@keyframes vyWake { to { stroke-dashoffset: -28; } }
.vy-stop { position: relative; display: grid; grid-template-columns: 1fr 240px 1fr; align-items: center; min-height: 72vh; }
.vy-stop .vy-photo { grid-column: 1; grid-row: 1; justify-self: end; }
.vy-stop .vy-text { grid-column: 3; grid-row: 1; }
.vy-stop.r .vy-photo { grid-column: 3; justify-self: start; }
.vy-stop.r .vy-text { grid-column: 1; text-align: right; justify-self: end; }
.vy-stop.np { min-height: 46vh; }   /* 2018: words only (client, 2026-12-01) */
.vy-photo { position: relative; margin: 0; width: min(420px, 100%); aspect-ratio: 4 / 3; }
.vy-photo img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; border-radius: 6px; filter: saturate(.85); }
.vy-frame { position: absolute; inset: -12px; width: calc(100% + 24px); height: calc(100% + 24px); overflow: visible; pointer-events: none; }
.vy-frame rect { x: 1px; y: 1px; width: calc(100% - 2px); height: calc(100% - 2px); rx: 10px; fill: none; }
.vy-line { stroke: rgba(var(--vy-fg-rgb),.28); stroke-width: 1.2; }
.vy-run { stroke: var(--vy-fg); stroke-width: 2; stroke-linecap: round; stroke-dasharray: 9 91; filter: drop-shadow(0 0 5px rgba(var(--vy-fg-rgb),.9)); animation: vyRun 7s linear infinite; }
.vy-stop:nth-child(even) .vy-run { animation-delay: -3.5s; }
@keyframes vyRun { to { stroke-dashoffset: -100; } }
.vy-gem { position: absolute; right: -18px; bottom: -18px; width: 11px; height: 11px; border: 1.2px solid rgba(var(--vy-fg-rgb),.7); transform: rotate(45deg); background: var(--paper); }
.vy-stop.r .vy-gem { right: auto; left: -18px; }
.vy-text { max-width: 400px; display: grid; gap: 10px; }
.vy-year { font-family: var(--display); font-size: clamp(36px, 4vw, 58px); font-weight: 700; letter-spacing: -.02em; line-height: .9; color: var(--ink); }
.vy-text h3 { font-size: clamp(18px, 1.5vw, 21px); font-weight: 600; }
.vy-text p:last-child { color: var(--ink-soft); font-size: 16px; line-height: 1.55; }
.vy-node { position: absolute; left: 50%; top: 50%; width: 13px; height: 13px; margin: -6.5px 0 0 -6.5px; border: 1.3px solid rgba(var(--vy-fg-rgb),.45); background: var(--paper); transform: rotate(45deg) scale(.8); transition: transform .5s, background .5s, border-color .5s, box-shadow .5s; }
.vy-stop.on .vy-node { background: var(--vy-fg); border-color: var(--vy-fg); transform: rotate(45deg) scale(1); box-shadow: 0 0 14px rgba(var(--vy-fg-rgb),.7); }
/* each side slides in from its own edge, every time the year comes on screen (voyage.js toggles .seen) */
.vy-stop .vy-photo, .vy-stop .vy-text { opacity: 0; transition: opacity .9s cubic-bezier(.2,.7,.2,1), transform 1s cubic-bezier(.2,.7,.2,1); }
.vy-stop.l .vy-photo, .vy-stop.r .vy-text { transform: translateX(-90px); }
.vy-stop.l .vy-text, .vy-stop.r .vy-photo { transform: translateX(90px); }
.vy-stop .vy-text { transition-delay: .12s; }
.vy-stop.seen .vy-photo, .vy-stop.seen .vy-text { opacity: 1; transform: none; }
@media (prefers-reduced-motion: reduce) { .vy-stop .vy-photo, .vy-stop .vy-text { opacity: 1; transform: none; } .vy-water, .vy-run, .vy-wakeline path, .vy-water::before { animation: none; } }
@media (max-width: 820px) {
  .vy-lane { left: 34px; width: 68px; }
  .vy-ship { width: 40px; margin-left: -20px; }
  .vy-stop .vy-photo, .vy-stop .vy-text { transform: translateX(50px) !important; }
  .vy-stop.seen .vy-photo, .vy-stop.seen .vy-text { transform: none !important; }
  .vy-stop, .vy-stop.r { grid-template-columns: 68px 1fr; min-height: 0; padding: 40px 0; gap: 22px 0; }
  .vy-stop .vy-photo, .vy-stop.r .vy-photo { grid-column: 2; grid-row: 1; justify-self: stretch; width: auto; margin: 12px 12px 0 12px; }
  .vy-stop .vy-text, .vy-stop.r .vy-text { grid-column: 2; grid-row: 2; text-align: left; justify-self: start; }
  .vy-stop.np .vy-text { grid-row: 1; }
  .vy-stop.r .vy-gem { left: auto; right: -18px; }
  .vy-node { left: 34px; top: 52px; }
}
.timeline { display: grid; gap: 0; }
.timeline .row { display: grid; grid-template-columns: 120px 1fr; gap: 20px; padding: 18px 0; border-top: 1px solid var(--line); }
.timeline .row:last-child { border-bottom: 1px solid var(--line); }
.timeline .year { font-family: var(--mono); font-size: 20px; letter-spacing: -.02em; }
.markets { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 18px; }
.markets span { font-family: var(--sans); font-size: 14px; letter-spacing: -.01em; text-transform: none; padding: 8px 12px; border: 1px solid var(--line); border-radius: 999px; color: var(--ink-soft); }
/* ---- the team lookbook: one line of people in the middle of the stage, the front one sharp, the rest a step back
   each (smaller, fainter, more blurred); a press walks the line forward. A part of the globe sits at the right edge. ---- */
.tl { padding-bottom: 0; }   /* dark green (tried white 2026-11-06; user wanted it back) */
.tl + section, .tl ~ .section { }
/* the header, set like the Commodities hub's: centred, no eyebrow, a large title over text that lights up word by word (client, 2026-11-07) */
.tl-head { display: grid; gap: clamp(28px, 4vh, 48px); justify-items: center; text-align: center; padding: clamp(20px, 6vh, 80px) var(--g) 0; margin-bottom: clamp(16px, 3vh, 36px); }
.tl-title { max-width: 20ch; font-size: clamp(32px, 3.6vw, 56px); line-height: .95; letter-spacing: -.03em; }
.tl-title em { font-style: normal; color: inherit; }
.tl-fill { max-width: 36ch; font-weight: 500; font-size: clamp(16px, 1.2vw, 19px); line-height: 1.45; letter-spacing: 0; color: var(--ink); }
.tl-title .w, .tl-fill .w { opacity: .16; transition: opacity .25s linear; }
@media (prefers-reduced-motion: reduce) { .tl-title .w, .tl-fill .w { opacity: 1 !important; } }
.tl-wrap { position: relative; }
.tl-stage { position: relative; height: 82svh; min-height: 560px; max-height: 860px; overflow: hidden; --fw: min(50vh, 34vw); }   /* smaller (user, 2026-11-05: people, globe and name too big) */
.tl-stage::after { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 30%; z-index: 2; pointer-events: none; background: linear-gradient(transparent, rgba(15,42,30,.55) 60%, #0F2A1E); }
.tl-queue { position: absolute; inset: 0; z-index: 2; cursor: pointer; touch-action: pan-y; }
.tl-cut { position: absolute; left: 50%; bottom: 0;
  -webkit-mask-image: linear-gradient(to top, transparent 0%, rgba(0,0,0,.6) 16%, #000 36%); mask-image: linear-gradient(to top, transparent 0%, rgba(0,0,0,.6) 16%, #000 36%);   /* each figure dissolves at the bottom, whatever height its row stands at */ width: var(--fw); height: auto; transform-origin: 50% 100%; user-select: none; -webkit-user-drag: none;
  transform: translate3d(calc(-50% + var(--x, 0%)), var(--y, 0%), 0) scale(var(--s, 1));   /* --x/--y/--s/--b/--o: set per figure by team-lookbook.js */
  filter: blur(var(--b, 0px)); opacity: var(--o, 1);
  transition: transform .9s cubic-bezier(.2,.7,.2,1), filter .9s, opacity .9s, visibility 0s; will-change: transform, filter, opacity; }
.tl-cut.far { visibility: hidden; transition: transform .9s cubic-bezier(.2,.7,.2,1), filter .9s, opacity .9s, visibility 0s linear .9s; }
.tl-cut.out { transform: translate3d(-50%, 10%, 0) scale(1.5); filter: blur(16px); opacity: 0; }   /* walks off past the camera */
/* the globe: big and low in the middle, its centre just below the stage, so its upper curve rises behind the
   people's shoulders; the office in focus lands high on the right of the disc, clear of the heads */
.tl-globe { position: absolute; z-index: 1; left: 50%; top: 4%; height: 170%; aspect-ratio: 1; transform: translateX(-50%); pointer-events: none; }
.tl-globe canvas { width: 100%; height: 100%; display: block; }
.tl-globe-label { position: absolute; left: 0; top: 0; margin: -30px 0 0 10px; padding: 4px 8px; border: 1px solid var(--line-strong); border-radius: 4px; background: rgba(15,42,30,.75);
  font: 500 14px/1.3 var(--sans); letter-spacing: -.01em; text-transform: none; color: var(--ink-soft); white-space: nowrap; opacity: 0; transition: opacity .4s; }
.tl-foot { display: contents; }
.tl-info { position: absolute; z-index: 3; left: var(--edge); top: clamp(70px, 12vh, 130px); max-width: min(560px, 48vw); display: grid; gap: 10px; pointer-events: none; }
.tl-count { font: 400 12px/1 var(--mono); letter-spacing: .18em; color: var(--muted); }
.tl-name { font-family: var(--display); text-transform: uppercase; font-size: clamp(30px, 3vw, 46px); font-weight: 700; line-height: .92; letter-spacing: -.025em; text-shadow: 0 2px 28px rgba(15,42,30,.9); }
.tl-role { font-size: clamp(15px, 1.3vw, 19px); font-weight: 600; color: var(--ink); }
.tl-where { font-size: 15px; line-height: 1.5; color: var(--muted); }
/* the profile is the client's own two paragraphs (2026-11-25): a little smaller and wider than the old one-liner, with a
   soft dark cloud behind it so it stays readable where it reaches the blurred people at the back of the line */
.tl-desc { position: relative; margin-top: 6px; max-width: 54ch; font-size: clamp(14px, 1.05vw, 15.5px); line-height: 1.5; color: var(--ink-soft); }
.tl-desc::before { content: ""; position: absolute; z-index: -1; inset: -10px -34px -22px -30px; background: rgba(15,42,30,.78); filter: blur(20px); }
.tl-desc p { margin: 0; } .tl-desc p + p { margin-top: .75em; }
@media (min-width: 901px) and (max-height: 780px) { .tl-info { top: clamp(64px, 10vh, 90px); gap: 7px; } .tl-desc { font-size: 13.5px; line-height: 1.45; max-width: 58ch; } }
.tl-info.swap .tl-name, .tl-info.swap .tl-role, .tl-info.swap .tl-where, .tl-info.swap .tl-desc { animation: tlSwap .7s cubic-bezier(.2,.7,.2,1) both; }
.tl-info.swap .tl-role { animation-delay: .06s; } .tl-info.swap .tl-where { animation-delay: .12s; } .tl-info.swap .tl-desc { animation-delay: .18s; }
@keyframes tlSwap { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }
.tl-ctrl { position: absolute; z-index: 3; right: var(--edge); bottom: clamp(36px, 6vh, 72px); display: flex; gap: 10px; align-items: center; }
.tl-hint { font: 500 14px/1.3 var(--sans); letter-spacing: -.01em; text-transform: none; color: var(--muted); margin-right: 8px; }
.tl-ctrl button { width: 54px; height: 54px; border-radius: 50%; border: 1px solid var(--line-strong); background: rgba(15,42,30,.55); color: var(--ink); cursor: pointer; display: grid; place-items: center;
  -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px); transition: background .25s, color .25s, transform .25s; }
.tl-ctrl button:hover { background: var(--ink); color: var(--paper); }
.tl-ctrl button:active { transform: scale(.94); }
.tl-ctrl svg { width: 20px; height: 20px; }
/* everyone at once, under the line (for people who would rather not step through); a card jumps the line to that person */
.tl-all { padding: clamp(56px, 9vh, 110px) var(--gutter) clamp(56px, 9vh, 110px); }
/* the grid of everyone on white, green words (user, 2026-11-06) */
.tl-all .eyebrow { max-width: 1040px; margin: 0 auto 26px; }
.tl-grid li { opacity: 0; transform: translateY(28px); transition: opacity .7s cubic-bezier(.2,.7,.2,1), transform .7s cubic-bezier(.2,.7,.2,1); transition-delay: calc(var(--c, 0) * .14s); }
.tl-grid li.in { opacity: 1; transform: none; }   /* each row arrives left to right (team-lookbook.js) */
@media (prefers-reduced-motion: reduce) { .tl-grid li { opacity: 1; transform: none; } }
.tl-grid { list-style: none; display: grid; grid-template-columns: repeat(3, 1fr); gap: 32px 24px; max-width: 1040px; margin: 0 auto; }   /* three across, in the order of the customer's team sheet */
.tl-grid button { width: 100%; display: grid; gap: 4px; justify-items: center; text-align: center; background: none; border: 0; color: var(--ink); font: inherit; cursor: pointer; padding: 0; }
.tl-grid-pic { display: block; width: 100%; aspect-ratio: 900 / 781; overflow: hidden; margin-bottom: 12px; border-radius: 8px; background: radial-gradient(ellipse at 50% 100%, rgba(238,227,199,.12), rgba(238,227,199,.03) 70%); transition: background .3s; }
.tl-grid-pic img { width: 100%; height: 100%; object-fit: cover; display: block; filter: saturate(0); transition: transform .5s cubic-bezier(.2,.7,.2,1); }
.tl-grid button:hover .tl-grid-pic { border-color: var(--line-strong); background: radial-gradient(ellipse at 50% 100%, rgba(238,227,199,.2), rgba(238,227,199,.05) 70%); }
.tl-grid button:hover img { transform: scale(1.04); }
.tl-grid b { font-weight: 500; font-size: 16px; letter-spacing: -.01em; }
.tl-grid span:not(.tl-grid-pic) { font-size: 13px; color: var(--ink-soft); }
.tl-grid small { font-size: 13px; line-height: 1.5; color: var(--muted); }
@media (max-width: 900px) {   /* phones: the figure fills the width, the write-up and buttons sit below the stage */
  /* phones (client, 2026-11-12): like the desktop, the globe sits in the MIDDLE behind the people and rises above their
     heads; the section's heading stays on top; the people a little smaller; the two arrows centred */
  .tl-head { padding: 34px 20px 0; gap: 18px; margin-bottom: 4px; }
  .tl-title { font-size: clamp(26px, 7.4vw, 32px); }
  .tl-fill { font-size: 15.5px; }
  .tl-stage { --fw: min(68vw, 44vh); height: calc(var(--fw) * .868 + 16px + min(44vw, 24vh)); min-height: 0; max-height: none; }
  .tl-stage::after { height: 16%; }
  .tl-globe { left: 50%; top: 1%; height: min(152vw, 200%); }
  .tl-foot { display: grid; gap: 20px; padding: 22px 20px 0; }
  .tl-info, .tl-ctrl { position: static; max-width: none; }
  .tl-desc { max-width: none; font-size: 15px; } .tl-desc::before { content: none; }
  .tl-globe-label { margin: 14px 0 0 0; translate: -50% 0; }   /* the label hangs under the pin, clear of the head and the edge */
  .tl-name { font-size: clamp(26px, 7.5vw, 36px); }
  .tl-hint { display: none; } .tl-ctrl button { width: 50px; height: 50px; }
  .tl-ctrl { justify-content: center; padding-bottom: 40px; }   /* (the arrows sat on the section's bottom edge) */
  .tl-all { padding: 48px 20px 0; }
  .tl-grid { gap: 20px 10px; }
  .tl-grid b { font-size: 13px; } .tl-grid span:not(.tl-grid-pic) { font-size: 11px; } .tl-grid small { font-size: 11px; }
}
@media (prefers-reduced-motion: reduce) { .tl-cut, .tl-cut.far { transition: none; } .tl-info.swap * { animation: none; } }
/* the closing call: plain and centred, no card */
.cta-band.plain { border: 0; background: none; border-radius: 0; padding: clamp(24px, 6vh, 72px) 0 clamp(16px, 3vh, 32px); justify-items: center; text-align: center; gap: 22px; }
.cta-band.plain h2 { max-width: 20ch; font-size: clamp(30px, 3.4vw, 52px); line-height: .95; text-wrap: balance; }
.cta-band.plain .lead { max-width: 46ch; }
.cta-band.plain .btn-row { justify-content: center; margin-top: 10px; }

/* Our team, Terminal-style (client, 2026-11-06): white ground, hairline cells with corner crosses, photos fill the cells */
.tg { background: #FCFCFC; --paper: #FCFCFC; --paper-2: #FCFCFC; --paper-rgb: 252,252,252;
  --ink: #0F2A1E; --ink-soft: rgba(15,42,30,.8); --ink-rgb: 15,42,30; --muted: rgba(15,42,30,.58); --line: rgba(15,42,30,.13); --line-strong: rgba(15,42,30,.3);
  --tg-hi: #0F2A1E; color: var(--ink); overflow: hidden; padding-bottom: clamp(64px, 10vh, 120px); }
.tg-head { text-align: center; justify-items: center; margin-left: auto; margin-right: auto; }
.tg-grid { list-style: none; margin: 0 auto; padding: 0; width: min(960px, calc(100% - 2 * var(--gutter))); display: grid; grid-template-columns: repeat(3, 1fr);   /* 3 across, row for row as the client's team sheet (client, 2026-11-07) */
  border-left: 1px solid var(--line); position: relative; }
.tg-grid::before, .tg-grid::after { content: ""; position: absolute; left: -50vw; right: -50vw; height: 1px; top: 0; background: linear-gradient(90deg, transparent, var(--line) 20%, var(--line) 80%, transparent); }
.tg-grid::after { top: auto; bottom: 0; }
.tg-cell { position: relative; border-right: 1px solid var(--line); border-bottom: 1px solid var(--line); transition: box-shadow .35s ease; }
/* (the green glow round the cell on hover was replaced by the black name strip: client, 2026-11-12) */
/* the little crosses at the corners; on hover they flicker and turn green */
.tg-x { position: absolute; width: 13px; height: 13px; z-index: 4; pointer-events: none; }
.tg-x::before, .tg-x::after { content: ""; position: absolute; background: rgba(15,42,30,.45); transition: background .3s; }
.tg-x::before { left: 6px; top: 0; width: 1px; height: 13px; } .tg-x::after { top: 6px; left: 0; height: 1px; width: 13px; }
.tg-x.tl { left: -7px; top: -7px; } .tg-x.tr { right: -7px; top: -7px; } .tg-x.bl { left: -7px; bottom: -7px; } .tg-x.br { right: -7px; bottom: -7px; }

@keyframes tgFlicker { 0% { opacity: 1; } 15% { opacity: .1; } 30% { opacity: 1; } 45% { opacity: .2; } 60%, 100% { opacity: 1; } }
/* the photo: a square that fills the cell, the person standing in it; it slides up into the cell when its row arrives */
.tg-pic { padding: 8px; }
.tg-slide { aspect-ratio: 1 / 1; overflow: hidden; position: relative; border-radius: 2px;
  background: #0F2A1E; }   /* our green behind each person (client, 2026-11-12; was grey) */
.tg-slide img { position: absolute; left: 50%; bottom: calc(var(--b, 0%) * -1); height: calc(var(--s, 1) * 100%); width: auto; max-width: none; translate: calc(-50% + var(--dx, 0%)) 0; display: block;   /* heads level (--s set per person) */
  transform: translateY(101%); filter: saturate(.15) contrast(1.02); transition: transform .9s cubic-bezier(.645,.045,.355,1), filter .5s ease, scale .6s cubic-bezier(.2,.7,.2,1);
  transition-delay: calc(var(--c, 0) * .12s), 0s, 0s; }
.tg-cell.in .tg-slide img { transform: none; }
.tg-cell:hover .tg-slide img { filter: none; scale: 1.04; }
.tg-meta { display: grid; gap: 4px; justify-items: center; text-align: center; padding: 18px 10px 20px; border-top: 1px solid var(--line); position: relative; background: #F6F7F6; transition: background .25s ease, border-color .25s ease; }
.tg-cell:hover .tg-meta { background: #000; border-top-color: #000; }   /* the name strip turns black, its words white */
.tg-meta b { font-weight: 700; font-size: 16px; letter-spacing: 0; color: var(--ink); transition: color .25s; }
.tg-meta span { font-size: 12.5px; font-weight: 500; color: var(--muted); transition: color .25s; }
.tg-meta small { font-size: 12.5px; color: var(--muted); opacity: .8; }
.tg-cell:hover .tg-meta b { color: #fff; }
.tg-cell:hover .tg-meta span { color: rgba(255,255,255,.86); }
@media (max-width: 900px) {
  .tg-grid { width: calc(100% - 24px); }   /* still three to a row on phones (client, 2026-12-03: always rows of three) */
  .tg-pic { padding: 4px; } .tg-meta { padding: 10px 4px 12px; gap: 3px; } .tg-meta b { font-size: 12px; line-height: 1.25; } .tg-meta span { font-size: 10px; line-height: 1.3; } .tg-meta small { font-size: 10px; }
}
@media (prefers-reduced-motion: reduce) { .tg-slide img { transform: none; transition: none; } }

/* What we specialise in: two dark panels running into the HexaHessman mark, a light looping round them (user, 2026-11-17) */
.spx { position: relative; background: #FCFCFC; color: #0F2A1E; padding: clamp(36px, 4vw, 60px) 0; }   /* no heading (client, 2026-11-17): the same space above and below */
.spx-wrap { --mh: clamp(240px, 16.5vw, 255px); --mw: calc(var(--mh) * 0.958); position: relative; width: min(100% - 2 * var(--gutter), 1500px); margin: 0 auto;
  display: grid; grid-template-columns: minmax(0, 1fr) var(--mw) minmax(0, 1fr); height: var(--mh); }
/* the heading on the white, big and in the green (user, 2026-11-17) */
.spx-h { width: min(100% - 2 * var(--gutter), 1500px); margin: 0 auto clamp(26px, 3vw, 44px); text-align: center; white-space: nowrap; font-family: var(--display); font-weight: 700;
  text-transform: uppercase; letter-spacing: .02em; font-size: min(clamp(40px, 5vw, 80px), 6.4vw); line-height: 1.05; color: #0F2A1E; }
.spx-p { position: relative; z-index: 0; display: flex; flex-direction: column; justify-content: flex-start; gap: 18px; background: #0F2A1E; color: #EEE3C7;
  padding: clamp(26px, 3vw, 46px); }
.spx-l { grid-column: 1; margin-right: calc(var(--mw) * -0.2); padding-right: calc(var(--mw) * 0.2 + clamp(24px, 3vw, 46px)); border-radius: 14px 0 0 14px; }
.spx-r { grid-column: 3; margin-left: calc(var(--mw) * -0.2); padding-left: calc(var(--mw) * 0.2 + clamp(24px, 3vw, 46px)); border-radius: 0 14px 14px 0; }
.spx-c { display: grid; gap: 10px; }
.spx-c h3 { margin: 0; font-family: var(--sans); font-weight: 600; font-size: clamp(19px, 1.6vw, 24px); color: #EEE3C7; }
.spx-c p { margin: 0; font-size: 14px; line-height: 1.6; color: rgba(238,227,199,.74); max-width: 46ch; }
.spx-c .more { justify-self: start; margin-top: 6px; font-size: 13px; font-weight: 500; color: #EEE3C7; text-decoration: none; }
.spx-c .more::after { content: ""; position: absolute; inset: 0; }   /* the whole panel is the link */
.spx-p:hover .more { text-decoration: underline; text-underline-offset: 4px; }
.spx-r .spx-c { justify-items: end; text-align: right; }   /* the two sides mirror each other: left on the left edge, right on the right (user, 2026-11-17) */
.spx-r .spx-c .more { justify-self: end; }
.spx-mark { grid-column: 2; position: relative; z-index: 1; }
.spx-mark svg { display: block; width: 100%; height: 100%; overflow: visible; }
.spx-fr { fill: #FCFCFC; }
.spx-ink { fill: #0F2A1E; }
.spx-line { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; pointer-events: none; z-index: 2; }
.spx-line path { fill: none; stroke-linejoin: round; stroke-linecap: round; }
#specialise + .section { border-top: 0; padding-top: clamp(16px, 2.5vw, 40px); }   /* no line between this and Our team, and less space (client, 2026-11-17) */
.spx-base { stroke: none; }   /* only the travelling light shows (user, 2026-11-17) */
.spx-run { stroke: #3DBB78; stroke-width: 2.6; stroke-dasharray: 6 94; filter: drop-shadow(0 0 5px rgba(61,187,120,.95)); opacity: 0; }
.spx.on .spx-run { opacity: 1; animation: spxRun 11s linear infinite; }
.spx.on .spx-run.b { animation-delay: -5.5s; }
@keyframes spxRun { to { stroke-dashoffset: -100; } }
@media (max-width: 760px) {
  .spx-wrap { --mh: 230px; height: auto; grid-template-columns: 1fr; grid-template-rows: auto var(--mh) auto; justify-items: center; }
  .spx-p { width: 100%; margin: 0; padding: 30px 24px; }
  .spx-l { grid-column: 1; grid-row: 1; border-radius: 14px 14px 0 0; padding-right: 24px; }
  .spx-r { grid-column: 1; grid-row: 3; border-radius: 0 0 14px 14px; padding-left: 24px; }
  .spx-r .spx-c { justify-items: start; text-align: left; } .spx-r .spx-c .more { justify-self: start; }
  .spx-mark { grid-column: 1; grid-row: 2; width: var(--mw); height: var(--mh); }
}
@media (prefers-reduced-motion: reduce) { .spx.on .spx-run { animation: none; opacity: 0; } }
"""


def build_about():
    A = C.ABOUT
    # hero: the 3D drawing of the mark (logo.html?embed) draws itself on behind the headline
    # hero: the HexaHessman shophouse on its street, redrawn as line art (tools/drawings/shophouses.py), drawing itself in
    # one image of the client's drawing, fading in from left to right (the traced 861-path SVG drew too slowly)
    shop = '<div class="shop-draw" role="img" aria-label="The HexaHessman shophouse on a Singapore street, in line"><img src="/assets/about-shophouses.jpg" alt="" width="2000" height="826" fetchpriority="high"></div>'
    body = [f"""<section class="about-hero2">
  <div class="wrap">
    {crumbs([("Home", "/"), ("About", None)])}
    <p class="eyebrow">{esc(A["eyebrow"])}</p>
    <h1>{esc(A["h1"])}</h1>
    <p class="lead">{esc(A["lead"])}</p>
  </div>
  <div class="about-crane" aria-hidden="true"><iframe src="/sulphur3d.html?mode=grab&v=1117a" title="" tabindex="-1"></iframe></div>
<script>
(() => {{   // the scene fades in once loaded, then the words follow; scrolling moves the grab across
  const h = document.currentScript.closest('.about-hero2'), f = h.querySelector('.about-crane iframe');
  let done = false;
  const go = () => {{ if (done) return; done = true; h.classList.add('go'); setTimeout(() => h.classList.add('words'), 500); send(true); }};
  const post = m => {{ if (f.contentWindow) f.contentWindow.postMessage(m, '*'); }};
  const send = jump => {{ const p = Math.min(1, Math.max(0, scrollY / Math.max(1, h.offsetHeight * 0.9))); post({{ type: 'hero-progress', p, jump }}); }};
  f.addEventListener('load', () => setTimeout(go, 300), {{ once: true }}); setTimeout(go, 3500);
  addEventListener('scroll', () => send(false), {{ passive: true }});
  new IntersectionObserver(([e]) => post({{ type: 'scene-pause', v: !e.isIntersecting }})).observe(h);
}})();
</script>
</section>"""]
    # Our story, with the 3D drawn HexaHessman mark beside it: it draws itself on when the section comes into view and
    # turns a little as you scroll (logo.html?embed; the src is set on arrival so the drawing starts then)
    story = "".join(f"<p>{esc(p)}</p>" for p in A["story"])

    # the voyage timeline: a sea lane down the middle with a top-view ship that sails it as you scroll (assets/voyage.js),
    # the years alternating either side, each with a framed photo that has a light running round its outline
    stops = "".join(f'''<article class="vy-stop {'r' if i % 2 else 'l'}{'' if img else ' np'}">
  {f'<figure class="vy-photo"><img src="{img}?v=3" alt="" loading="lazy" decoding="async"><svg class="vy-frame" aria-hidden="true"><rect class="vy-line" pathLength="100"/><rect class="vy-run" pathLength="100"/></svg></figure>' if img else ''}
  <div class="vy-text"><p class="vy-year">{esc(y)}</p><h3>{esc(h)}</h3><p>{esc(p)}</p></div>
</article>''' for i, (y, h, p, img) in enumerate(A["timeline"]))
    voyage = (f'''<section class="section vy" id="timeline" aria-label="{esc_attr(A["timeline_h"])}">
  <div class="wrap section-head vy-head"><h2>{esc(A["timeline_h"])}</h2><p class="lead">{esc(A["timeline_lead"])}</p></div>
  <div class="vy-wrap">
    <div class="vy-lane" aria-hidden="true">
      <div class="vy-ship"><video class="vy-shipvid" autoplay muted loop playsinline preload="auto" poster="/assets/about/ship-water.jpg?v=2" aria-hidden="true"><source src="/assets/about/ship-water.mp4?v=2" type="video/mp4"></video></div></div>
    {stops}
  </div>
</section>''')
    # What we specialise in (user, 2026-11-17): the two divisions as dark panels either side of the HexaHessman mark, the
    # panels running into its two frames; one line runs round both panels and through the diamond, a light travelling
    # along it on an endless loop (the path is measured from the boxes, so it fits any width)
    (sh1, sp1, shref1), (sh2, sp2, shref2) = A["specialise"][:2]
    specialise = f'''<section class="spx" id="specialise" aria-label="What we specialise in"><div class="spx-wrap">
  <div class="spx-p spx-l"><div class="spx-c"><h3>{esc(sh1)}</h3><p>{esc(sp1)}</p><a class="more" href="{shref1}">Learn more →</a></div></div>
  <div class="spx-mark" aria-hidden="true"><svg viewBox="102.2 585.3 467.4 487.9" preserveAspectRatio="none"><rect class="spx-fr" x="120" y="603.1" width="142.9" height="452.3"/><rect class="spx-fr" x="408.9" y="603.1" width="142.9" height="452.3"/><path class="spx-ink" d="{SPX_MARK}"/></svg></div>
  <div class="spx-p spx-r"><div class="spx-c"><h3>{esc(sh2)}</h3><p>{esc(sp2)}</p><a class="more" href="{shref2}">Learn more →</a></div></div>
  <svg class="spx-line" aria-hidden="true"><path class="spx-base" pathLength="100"/><path class="spx-run" pathLength="100"/><path class="spx-run b" pathLength="100"/></svg>
</div>
<script>
(() => {{
  // the loop, in the mark's own units (tools/drawings/logo_lockup.py): frames x 102.2-280.7 and 391.1-569.6, y 585.3-1073.2;
  // the diamond's outer edge has its top at (335.9, 638.05), bottom at (335.9, 1020.45) and meets the frames at y 693.25 and 965.25
  const sec = document.currentScript.closest('.spx'), wrap = sec.querySelector('.spx-wrap');
  const mk = sec.querySelector('.spx-mark'), L = sec.querySelector('.spx-l'), R = sec.querySelector('.spx-r');
  const paths = [...sec.querySelectorAll('.spx-line path')];
  const draw = () => {{
    const W = wrap.getBoundingClientRect(), m = mk.getBoundingClientRect(), l = L.getBoundingClientRect(), r = R.getBoundingClientRect();
    const k = m.width / 467.4, ox = m.left - W.left, oy = m.top - W.top;
    const f = (x, y) => `${{(ox + (x - 102.2) * k).toFixed(1)}},${{(oy + (y - 585.3) * (m.height / 487.9)).toFixed(1)}}`;
    const c = 14, P = (x, y) => `${{x.toFixed(1)}},${{y.toFixed(1)}}`;
    let d;
    if (l.top < m.top - 2) {{   // phones: panel above, mark, panel below; the line runs round both and down the mark's sides
      const t1 = l.left - W.left, t2 = l.right - W.left, tt = l.top - W.top, tb = l.bottom - W.top;
      const b1 = r.left - W.left, b2 = r.right - W.left, bt = r.top - W.top, bb = r.bottom - W.top;
      d = `M${{f(102.2, 585.3)}} L${{P(t1, tb)}} L${{P(t1, tt + c)}} Q${{P(t1, tt)}} ${{P(t1 + c, tt)}} L${{P(t2 - c, tt)}} Q${{P(t2, tt)}} ${{P(t2, tt + c)}} L${{P(t2, tb)}} L${{f(569.6, 585.3)}}`
        + ` L${{f(569.6, 1073.2)}} L${{P(b2, bt)}} L${{P(b2, bb - c)}} Q${{P(b2, bb)}} ${{P(b2 - c, bb)}} L${{P(b1 + c, bb)}} Q${{P(b1, bb)}} ${{P(b1, bb - c)}} L${{P(b1, bt)}} L${{f(102.2, 1073.2)}} Z`;
    }} else {{
      const lx = l.left - W.left, rx = r.right - W.left, top = m.top - W.top, bot = m.bottom - W.top;
      d = `M${{f(280.7, 585.3)}} L${{P(lx + c, top)}} Q${{P(lx, top)}} ${{P(lx, top + c)}} L${{P(lx, bot - c)}} Q${{P(lx, bot)}} ${{P(lx + c, bot)}} L${{f(280.7, 1073.2)}}`
        + ` L${{f(280.7, 965.25)}} L${{f(335.9, 1020.45)}} L${{f(391.1, 965.25)}} L${{f(391.1, 1073.2)}}`
        + ` L${{P(rx - c, bot)}} Q${{P(rx, bot)}} ${{P(rx, bot - c)}} L${{P(rx, top + c)}} Q${{P(rx, top)}} ${{P(rx - c, top)}} L${{f(391.1, 585.3)}}`
        + ` L${{f(391.1, 693.25)}} L${{f(335.9, 638.05)}} L${{f(280.7, 693.25)}} Z`;
    }}
    paths.forEach(p => p.setAttribute('d', d));
  }};
  draw();
  new ResizeObserver(draw).observe(wrap);
  if (document.fonts) document.fonts.ready.then(draw);
  // the light only runs while the section is on screen
  new IntersectionObserver(es => es.forEach(e => sec.classList.toggle('on', e.isIntersecting)), {{ rootMargin: '100px' }}).observe(sec);
}})();
</script>
</section>'''

    # the team lookbook: everyone in one line (team-lookbook.js), a part of the globe at the side (team-globe.js)
    people = [dict(name=n, role=r, entity=e, slug=slug, cut=cut_of(slug), office=o, city=A["office_pins"][o][0], country=A["office_pins"][o][1],
                   lat=A["office_pins"][o][2], lon=A["office_pins"][o][3], blurb=b) for n, r, e, slug, o, b in A["team"]]
    arrow = lambda d: f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="{"M4 12h16M13 5l7 7-7 7" if d > 0 else "M20 12H4M11 5l-7 7 7 7"}"/></svg>'
    # name, role and company each in their own tag, so the website editor's Name / Role / Entity boxes change these too
    # (as ": role, company" it was a separate box that only shows with JavaScript off)
    fallback = "".join(f'<li><b>{esc(n)}</b>: <span>{esc(r)}</span>, <span>{esc(e)}</span></li>' for n, r, e, _, _, _ in A["team"])
    team_title = re.sub(r"\[(.+?)\]", r"<em>\1</em>", _html.escape(A["team_h"], quote=False))
    body.append(f'''<section class="section tl" id="team" data-people="{_html.escape(json.dumps(people, ensure_ascii=False), quote=True)}">
  <div class="tl-head"><h2 class="tl-title">{team_title}</h2><p class="tl-fill">{esc(A["team_lead"])}</p></div>
  <div class="tl-wrap">
    <div class="tl-stage">
      <div class="tl-globe" aria-hidden="true"><canvas></canvas><div class="tl-globe-label"></div></div>
      <div class="tl-queue"></div>
    </div>
    <div class="tl-foot">
      <div class="tl-info" aria-live="polite"><h3 class="tl-name"></h3><p class="tl-role"></p><p class="tl-where"></p><div class="tl-desc"></div></div>
      <div class="tl-ctrl"><span class="tl-hint">Next person</span><button class="tl-prev" type="button" aria-label="Previous person">{arrow(-1)}</button><button class="tl-next" type="button" aria-label="Next person">{arrow(1)}</button></div>
    </div>
  </div>
  <noscript><div class="wrap"><ul>{fallback}</ul></div></noscript>
<script>
(() => {{   // the header set like the Commodities one: the title and the text light up word by word as you scroll (client, 2026-11-07)
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const fills = [...document.querySelectorAll('.tl-title, .tl-fill')].map(p => {{
    const words = p.textContent.trim().split(/\\s+/); p.textContent = '';
    const spans = words.map((w, i) => {{ const s = document.createElement('span'); s.className = 'w'; s.textContent = w; p.appendChild(s); if (i < words.length - 1) p.appendChild(document.createTextNode(' ')); return s; }});
    return {{ p, spans, last: -1 }};
  }});
  const tick = () => {{ const vh = innerHeight;
    for (const f of fills) {{ const b = f.p.getBoundingClientRect(); if (b.bottom < -50 || b.top > vh + 50) continue;
      const t = Math.min(1, Math.max(0, (vh * 0.92 - b.top) / (vh * (innerWidth <= 900 ? 0.3 : 0.45) + b.height * 0.5)));
      const n = f.spans.length, soft = 4, lit = t * (n + soft), q = Math.round(lit * 20);
      if (q === f.last) continue; f.last = q;
      f.spans.forEach((s, i) => {{ s.style.opacity = (0.16 + 0.84 * Math.min(1, Math.max(0, (lit - i) / soft))).toFixed(3); }});
    }}
    requestAnimationFrame(tick); }};
  requestAnimationFrame(tick);
}})();
</script>
</section>''')
    story_sec = section(f'''<div class="story-grid"><div class="story-text"><img class="story-heritage" src="/assets/about-shophouses.jpg" alt="" aria-hidden="true" loading="lazy" decoding="async">{story}<p class="story-tag">Navigating with Excellence in Consultancy, Energy and Engineering.</p></div>
  <div class="story-logo" aria-hidden="true"><iframe data-src="/logo.html?embed&story&v=10" title="" tabindex="-1"></iframe></div></div>
<script>
(() => {{
  const box = document.querySelector('.story-logo'), f = box && box.querySelector('iframe'); if (!f) return;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  new IntersectionObserver(([e], io) => {{ if (e.isIntersecting) {{ f.src = f.dataset.src; box.classList.add('in'); io.disconnect(); }} }}, {{ threshold: 0.35 }}).observe(box);
  if (reduce) return;
  const sec = box.closest('section');
  const send = () => {{ const r = sec.getBoundingClientRect(); const p = (innerHeight - r.top) / (innerHeight + r.height); if (f.contentWindow && f.src) f.contentWindow.postMessage({{ type: 'logo-scroll', p: (p - 0.5) * 0.35 }}, '*'); }};
  addEventListener('scroll', send, {{ passive: true }}); f.addEventListener('load', send);
}})();
</script>''', title="Our story", id_="story")
    # Our team: everyone in a white Terminal-style grid (terminal-industries.com/about "Our Leaders"): hairline cells with
    # corner crosses, square photos that slide up into their cells, the cell lights up green on hover (client, 2026-11-06)
    cross = lambda pos: f'<i class="tg-x {pos}" aria-hidden="true"></i>'
    # every head at the same height in its square and a little smaller (client, 2026-11-10): each cutout is scaled from
    # the bottom so the top of the head lands 15% down the square (head_top = where the head starts in that cutout)
    def head_scale(slug):
        try:
            import numpy as _np
            from PIL import Image as _Im
            a = _np.array(_Im.open(os.path.join(ROOT, cut_of(slug).split("?")[0].lstrip("/"))).convert("RGBA"))[..., 3]
            top = _np.where((a > 128).sum(1) > 8)[0][0] / a.shape[0]
        except Exception:
            top = 0.05
        return round(0.85 / (1 - top), 3)
    # per person (client, 2026-11-12): dx moves the cutout sideways (% of its own width), z enlarges it while the head stays
    # at the same height (the extra length runs off the bottom of the square). Azmi stood right of centre; Hafriz looked small.
    TG_FIT = {"azmi-mahmood": {"dx": -6.5}, "hafriz-razif": {"z": 1.17, "dx": 3}}
    def tg_style(slug):
        f = TG_FIT.get(slug, {}); s = head_scale(slug); z = f.get("z", 1)
        out = f"--s:{round(s * z, 3)}"
        if z != 1: out += f";--b:{round(0.85 * (z - 1) * 100, 1)}%"
        if f.get("dx"): out += f";--dx:{f['dx']}%"
        return out
    cells = "".join(f'''<li class="tg-cell">{cross("tl")}{cross("tr")}{cross("bl")}{cross("br")}
  <div class="tg-pic"><div class="tg-slide"><img src="{cut_of(slug)}" alt="{esc_attr(n)}" loading="lazy" decoding="async" width="900" height="781" style="{tg_style(slug)}"></div></div>
  <div class="tg-meta"><b>{esc(n)}</b><span>{esc(r)}</span></div></li>''' for n, r, e, slug, _, _ in A["team"])   # two lines: name and title (client, 2026-11-10)
    our_team = f'''<section class="section tg" id="our-team">
  <div class="wrap section-head tg-head"><p class="eyebrow">Our team</p><h2>Management Team</h2></div>
  <ul class="tg-grid">{cells}{'<li class="tg-cell tg-empty" aria-hidden="true"></li>' * ((-len(A["team"])) % 3)}</ul>
<script>
(() => {{   // each photo slides up into its cell as its row comes on screen, left to right along the row
  const cells = [...document.querySelectorAll('.tg-cell')], g = document.querySelector('.tg-grid');
  const cols = () => getComputedStyle(g).gridTemplateColumns.split(' ').length;
  const io = new IntersectionObserver(es => es.forEach(e => {{ if (!e.isIntersecting) return;
    e.target.style.setProperty('--c', cells.indexOf(e.target) % cols()); e.target.classList.add('in'); io.unobserve(e.target); }}), {{ threshold: 0.25 }});
  cells.forEach(c => io.observe(c));
}})();
</script>
</section>'''
    # order (client, 2026-11-06): Seamless solutions across borders (the lookbook), Our voyage, Our story, What we specialise in, Our team
    body += [voyage, story_sec, specialise, our_team]
    # the closing call: no card, centred, about working with the people above
    body.append(cta(A["cta_h"], A["cta_p"], "general"))
    head_tags = ('<script type="importmap">{ "imports": { "three": "/assets/vendor/three.module.js?v=160", '
                 '"three/addons/": "https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/" } }</script>\n')
    scripts = '<script src="/assets/team-lookbook.js?v=14" defer></script>\n<script src="/assets/voyage.js?v=10" defer></script>\n<script type="module" src="/assets/team-globe.js?v=16"></script>\n'
    write("/about/index.html", page("About", meta_desc(A["story"][0]), "\n".join(body), extra_head=ABOUT_CSS, head_tags=head_tags, body_scripts=scripts),
          seo={"ld": [ORG], "crumbs": [("Home", "/"), ("About", "/about/")]})


CONTACT_CSS = """
/* Drop us a line: white section, the boxes and fields stay green (client, 2026-11-06) */
#quote { background: #FCFCFC; --paper: #FCFCFC; --paper-2: #FCFCFC; --paper-rgb: 252,252,252;
  --ink: #0F2A1E; --ink-soft: rgba(15,42,30,.8); --ink-rgb: 15,42,30; --muted: rgba(15,42,30,.6); --line: rgba(15,42,30,.14); --line-strong: rgba(15,42,30,.3); color: var(--ink); }
#quote .contact-aside {
  --paper: #0F2A1E; --paper-2: #0F2A1E; --paper-rgb: 15,42,30;
  --ink: #eee3c7; --ink-soft: #d2c6aa; --ink-rgb: 238,227,199; --muted: rgba(238,227,199,.62); --line: rgba(238,227,199,.16); --line-strong: rgba(238,227,199,.32); }
#quote .contact-aside { background: #0F2A1E; color: var(--ink); border-color: #0F2A1E; }
/* the fields: light grey fills with green type, so they sit easily on the white (user, 2026-11-06) */
#quote .form input, #quote .form select, #quote .form textarea { background-color: #EEF0EE; color: #0F2A1E; border-color: #E2E5E2; }
#quote .form input::placeholder, #quote .form textarea::placeholder { color: rgba(15,42,30,.45); }
#quote .form input:focus, #quote .form select:focus, #quote .form textarea:focus { background-color: #FCFCFC; border-color: #0F2A1E; box-shadow: 0 0 0 3px rgba(15,42,30,.10); }
#quote .form input:-webkit-autofill { -webkit-text-fill-color: #0F2A1E; -webkit-box-shadow: 0 0 0 40px #EEF0EE inset; }
#quote .form .help.error { color: #b5472a; }
#quote .form input.invalid { border-color: #c8603f; }
/* the enquiry form beside its box: labels above, quiet filled fields, one clear button (user: "like a normal contact us form") */
.contact-grid { display: grid; grid-template-columns: minmax(260px, 360px) 1fr; gap: clamp(28px, 4vw, 64px); align-items: start; }
.contact-aside { position: sticky; top: 110px; display: grid; gap: 22px; padding: clamp(24px, 2.6vw, 34px); border: 1px solid var(--line-strong); border-radius: 16px; background: rgba(var(--ink-rgb), .035); }
.contact-aside .ca-item { display: grid; gap: 6px; padding-top: 18px; border-top: 1px solid var(--line); }
.contact-aside h3 { font-family: var(--display); font-size: 27px; font-weight: 700; line-height: 1; letter-spacing: -.02em; }   /* the two division titles bigger, their lines smaller (client, 2026-11-10) */
.contact-aside p { font-size: 14px; line-height: 1.55; color: var(--ink-soft); }
#quote .section-head h2 { font-size: clamp(38px, 4.4vw, 64px); }   /* Drop us a line bigger */
.contact-aside .ca-mail { display: grid; gap: 14px; padding-top: 20px; border-top: 1px solid var(--line); }
.contact-aside .ca-mail .pill { justify-self: start; font-size: 14.5px; }
.contact-aside .ca-wa { justify-self: start; margin-top: 8px; font-size: 14.5px; }
.form { display: grid; grid-template-columns: minmax(0, 1fr); gap: 20px; }   /* (a long option in a drop-down used to widen the form past a narrow phone screen) */
.form label, .form .two > * { min-width: 0; }
.form .two { display: grid; gap: 20px; grid-template-columns: 1fr 1fr; }
.form .form-hp { position: absolute; left: -9999px; width: 1px; height: 1px; opacity: 0; }   /* a trap for spam robots, never seen */
.form-sent { padding: 26px 28px; border-radius: 14px; background: #EEF3EF; color: #0F2A1E; font-size: 16px; line-height: 1.6; }
.form-sent b { display: block; font-size: 20px; margin-bottom: 4px; }
.form-fail { padding: 18px 22px; margin-bottom: 18px; border-radius: 14px; background: #FBEDE7; color: #5a2414; font-size: 15px; line-height: 1.6; }
.form-fail b { display: block; margin-bottom: 2px; }
.form-fail a { color: inherit; font-weight: 600; text-decoration: underline; }
.form label[hidden] { display: none; }
.form label { display: grid; gap: 8px; font-family: var(--sans); font-size: 13.5px; font-weight: 600; letter-spacing: 0; text-transform: none; color: var(--ink); }
.form input, .form select, .form textarea { width: 100%; height: 50px; padding: 0 16px; border-radius: 10px; border: 1px solid var(--line-strong); background: rgba(var(--ink-rgb), .05); color: var(--ink); font: 500 15px/1.4 var(--sans); transition: border-color .2s, background .2s; -webkit-appearance: none; appearance: none; }
.form select { background-image: linear-gradient(45deg, transparent 50%, currentColor 50%), linear-gradient(135deg, currentColor 50%, transparent 50%); background-position: calc(100% - 22px) 22px, calc(100% - 17px) 22px; background-size: 5px 5px; background-repeat: no-repeat; padding-right: 40px; }
.form input::placeholder, .form textarea::placeholder { color: var(--muted); }
.form input:focus, .form select:focus, .form textarea:focus { outline: none; border-color: var(--ink); background: rgba(var(--ink-rgb), .08); }
.form select option { color: #111; }
.form textarea { height: auto; min-height: 170px; padding: 14px 16px; resize: vertical; }
.form input[type=file] { height: auto; padding: 12px 14px; }
.form .help { font-size: 13px; font-weight: 400; color: var(--muted); text-transform: none; letter-spacing: 0; font-family: var(--sans); }
.form .btn-row .pill { min-width: 200px; }
.form .help-row { margin-top: -10px; }
.form .two { align-items: end; }
.contact-form { min-width: 0; }
.ca-col { display: grid; gap: 26px; align-self: start; position: sticky; top: 110px; }
.ca-col .contact-aside { position: relative; top: auto; }
.ca-glow { position: absolute; inset: -9px; width: calc(100% + 18px); height: calc(100% + 18px); overflow: visible; pointer-events: none; }
.ca-glow rect { x: 1px; y: 1px; width: calc(100% - 2px); height: calc(100% - 2px); rx: 22px; fill: none; }
.ca-gl-line { stroke: rgba(46,158,98,.4); stroke-width: 1.2; }
.ca-gl-run { stroke: #3DBB78; stroke-width: 2.4; stroke-linecap: round; stroke-dasharray: 8 92; filter: drop-shadow(0 0 5px rgba(61,187,120,.95)); animation: caRun 9s linear infinite; }
.ca-map .ca-gl-run { animation-delay: -4.5s; }
@keyframes caRun { to { stroke-dashoffset: -100; } }
.ca-map { margin: 0; display: grid; gap: 12px; }
.ca-map-f { position: relative; }
/* the map: the full width of the page, no frame, no caption (client, 2026-11-17) */
.ca-map-sec { background: #FCFCFC; line-height: 0; }
.ca-map-sec iframe { display: block; width: 100%; height: clamp(320px, 38vw, 560px); border: 0; }

.ca-map figcaption { display: grid; gap: 2px; font-size: 13.5px; line-height: 1.5; padding: 0 4px; }
.ca-map figcaption b { font-weight: 600; }
.ca-map figcaption span { color: var(--ink-soft, #5F6964); }
.ca-map figcaption a { margin-top: 4px; justify-self: start; font-weight: 500; }
@media (prefers-reduced-motion: reduce) { .ca-gl-run { animation: none; opacity: 0; } }
@media (max-width: 900px) { .contact-grid { grid-template-columns: minmax(0, 1fr); } .ca-col { position: static; order: 2; } .contact-aside { position: static; order: 2; } .form .two { grid-template-columns: minmax(0, 1fr); } }
.form .help.error { color: #f0b49a; }
.form input.invalid { border-color: #f0b49a; }
.contact-card h3 { margin-bottom: 6px; }
.contact-person { display: flex; gap: 14px; align-items: center; margin-top: 12px; }
.contact-person .avatar.photo { width: 64px; height: 64px; border-radius: 50%; object-fit: cover; flex: none; background: #fff; border: 1px solid var(--line); }
.contact-card .role { color: var(--muted); font-size: 14px; }
.contact-card a { display: inline-block; margin-top: 12px; text-decoration: none; font-family: var(--mono); font-size: 13px; }
.office .country { font-family: var(--sans); font-size: 14px; letter-spacing: -.01em; text-transform: none; color: var(--muted); margin-bottom: 10px; display: block; }
.hours .row { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; padding: 16px 0; border-top: 1px solid var(--line); }
.hours .row:last-child { border-bottom: 1px solid var(--line); }
"""

CONTACT_JS = """
<script>
(() => {
  // Deep links from product/principal pages (#quote, #datasheet, #sample, #service) pre-select the enquiry type.
  const h = location.hash.replace('#', '');
  const sel = document.getElementById('enquiring');
  if (!sel) return;
  if (h === 'service') sel.value = 'Engineering Solutions';
  else if (h === 'datasheet' || h === 'sample') sel.value = 'Commodities Supply';
  const msg = document.getElementById('message');
  const hints = { datasheet: 'Please send the technical datasheet / SDS for: ', sample: 'Please arrange a sample of: ', service: 'Servicing / maintenance request for: ' };
  if (msg && hints[h] && !msg.value) msg.value = hints[h];
})();
(() => {
  // A product group opens a second list with that group's products; a principal needs none.
  const grp = document.getElementById('product-group'), row = document.getElementById('product-item-row'), item = document.getElementById('product-item');
  if (!grp || !row || !item) return;
  let map = {}; try { map = JSON.parse(grp.dataset.products || '{}'); } catch (e) {}
  function fill() {
    const list = map[grp.value];
    item.innerHTML = '';
    if (!list || !list.length) { row.hidden = true; item.disabled = true; return; }
    const opts = [['', 'Select…']].concat(list.map(n => [n, n]), [['Several products / not sure yet', 'Several products / not sure yet']]);
    opts.forEach(([v, t]) => { const o = document.createElement('option'); o.value = v; o.textContent = t; item.appendChild(o); });
    item.disabled = false; row.hidden = false;
  }
  grp.addEventListener('change', fill); fill();
})();
(() => {
  // Company email only: reject free / personal mailbox providers (any country domain, e.g. yahoo.co.id, hotmail.co.uk).
  const form = document.querySelector('form.form'), email = document.getElementById('email'), help = document.getElementById('email-help');
  if (!form || !email) return;
  const FREE = 'gmail|googlemail|yahoo|ymail|rocketmail|hotmail|outlook|live|msn|windowslive|icloud|me|mac|aol|aim|proton|protonmail|pm|tutanota|tuta|gmx|mail|email|inbox|yandex|zohomail|fastmail|hey|web|libero|seznam|qq|163|126|yeah|sina|sohu|aliyun|foxmail|naver|daum|hanmail|nate|rediffmail|mailinator|guerrillamail|temp-mail|10minutemail';
  const TLD = 'com|net|org|co|me|de|fr|it|es|nl|be|ch|at|se|no|dk|fi|pl|cz|ru|ua|cn|jp|kr|in|id|sg|my|th|ph|vn|hk|tw|tr|uk|us|ca|au|nz|br|mx|ar|za|ie|ae|sa|pk|bd|lk|eg|ng';
  const freeRe = new RegExp('^(' + FREE + ')(\\\\.(' + TLD + '))+$', 'i');
  const tip = help.textContent;
  function check() {
    const v = email.value.trim(), domain = v.includes('@') ? v.split('@').pop().toLowerCase() : '';
    let err = '';
    if (!v) err = 'Please enter your company email.';
    else if (!/^[^\\s@]+@[^\\s@]+\\.[^\\s@]{2,}$/.test(v)) err = 'Please enter a valid email address.';
    else if (freeRe.test(domain)) err = 'Please use your company email address. ' + domain + ' is a personal email provider.';
    email.setCustomValidity(err);
    email.classList.toggle('invalid', !!err && v !== '');
    help.textContent = err && v ? err : tip; help.classList.toggle('error', !!err && v !== '');
    return !err;
  }
  email.addEventListener('blur', check);
  email.addEventListener('input', () => { if (email.classList.contains('invalid')) check(); });
  // The form goes to /api/enquiry (the site's own sender, through the HexaHessman mailbox). If it cannot be sent,
  // the visitor gets an email link with everything they typed, so no enquiry is lost.
  const sent = document.getElementById('form-sent'), fail = document.getElementById('form-fail');
  const btn = form.querySelector('[type=submit]'), label = btn ? btn.textContent : '';
  const INBOX = 'inquiry@hexahessman.com', MAX = 3 * 1024 * 1024;
  const fileB64 = f => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1] || ''); r.onerror = no; r.readAsDataURL(f); });
  function showFail(text, data) {
    let link = '';
    if (data) {
      const lines = ['name', 'company', 'email', 'phone', 'country', 'enquiring', 'product', 'item', 'quantity', 'message'].filter(k => data[k]).map(k => data[k]);
      link = 'mailto:' + INBOX + '?subject=' + encodeURIComponent('Enquiry from ' + (data.company || data.name || 'the website')) + '&body=' + encodeURIComponent(lines.join('\\n\\n').slice(0, 1800));
    }
    fail.innerHTML = '';
    const b = document.createElement('b'); b.textContent = text; fail.appendChild(b);
    fail.appendChild(document.createTextNode(' Please email us at '));
    const a = document.createElement('a'); a.href = link || 'mailto:' + INBOX; a.textContent = INBOX; fail.appendChild(a);
    fail.appendChild(document.createTextNode(link ? ' (the link opens an email with your enquiry filled in).' : '.'));
    fail.hidden = false; fail.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const ok = check();
    if (!ok || !form.checkValidity()) { if (!ok) { email.focus(); help.classList.add('error'); } else form.reportValidity(); return; }
    fail.hidden = true;
    const data = {}; new FormData(form).forEach((v, k) => { if (typeof v === 'string') data[k] = v; });
    const fileIn = form.querySelector('[type=file]'), file = fileIn && fileIn.files[0];
    if (file && file.size > MAX) { showFail('The attachment is larger than 3 MB.', null); return; }
    if (btn) { btn.disabled = true; btn.textContent = 'Sending…'; }
    try {
      if (file) data.attachment = { name: file.name, type: file.type, data: await fileB64(file) };
      const r = await fetch(form.action, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
      if (r.status === 503) {
        // the mailbox password is not on Vercel yet: send through FormSubmit as before
        const fd = new FormData(form);
        fd.append('_subject', 'New enquiry from the HexaHessman website'); fd.append('_template', 'table'); fd.append('_captcha', 'false');
        const r2 = await fetch('https://formsubmit.co/ajax/' + INBOX, { method: 'POST', headers: { Accept: 'application/json' }, body: fd });
        const j = await r2.json().catch(() => ({}));
        if (!r2.ok || String(j.success) !== 'true') throw new Error('formsubmit');
      } else if (!r.ok) throw new Error(r.status);
      sent.hidden = false; form.hidden = true; sent.scrollIntoView({ block: 'center', behavior: 'smooth' });
    } catch (err) {
      showFail('Sorry, your enquiry could not be sent just now.', data);
    } finally { if (btn) { btn.disabled = false; btn.textContent = label; } }
  });
  if (/[?&]sent=1/.test(location.search)) { sent.hidden = false; form.hidden = true; }
  if (/[?&]failed=1/.test(location.search)) showFail('Sorry, your enquiry could not be sent just now.', null);
})();
</script>"""


def build_contact():
    K = C.CONTACT_PAGE
    body = []
    body.append(f"""<section class="hero pr-hero contact-hero"><div class="media"><img src="/assets/contact-office.jpg?v=2"{phone_srcset("/assets/contact-office.jpg?v=2")} alt="The HexaHessman office" fetchpriority="high"></div>
<div class="wrap">{crumbs([("Home", "/"), ("Contact", None)])}<p class="eyebrow">{esc(K["eyebrow"])}</p><h1>{esc(K["h1"])}</h1><p class="lead">{esc(K["lead"])}</p></div></section>""")   # their office photo (from hexahessman.com's about page)
    team = [{"name": n, "role": r, "slug": s, "cut": cut_of(s), "office": o} for n, r, e, s, o, _ in C.ABOUT["team"]]   # everyone in each office, Singapore included (user, 2026-11-06)
    team += [{"name": n, "role": r, "slug": s, "office": o, "nophoto": True} for n, r, s, o in K.get("people_only_here", [])]   # listed in their office's card, no cutout
    # data-arrange: each office's list order, who stands in the photo line and who in front (content.CONTACT_ARRANGE, or the website editor's)
    body.append(f'<section id="globe" class="globe" data-people="{_html.escape(json.dumps(team, ensure_ascii=False), quote=True)}" data-arrange="{_html.escape(json.dumps(C.CONTACT_ARRANGE), quote=True)}"></section>')   # the office globe, under the photo hero

    groups_opts = "".join(f'<option>{esc(g["name"])}</option>' for g in C.GROUPS)
    # picking a product group opens a second list with that group's products (client, 2026-12-08)
    group_products = {g["name"]: [name for slug, name, _ in g["products"] if slug not in HIDDEN_PRODUCTS] for g in C.GROUPS}
    principal_opts = "".join(f'<option>{esc(p["name"])}</option>' for p in C.PRINCIPALS if p["slug"] not in HIDDEN_PRINCIPALS)
    enq_opts = "".join(f'<option>{esc(o)}</option>' for o in K["enquiring"])
    countries = ["Singapore", "Malaysia", "Thailand", "Indonesia", "Vietnam", "India", "South Korea", "Türkiye", "United Kingdom", "United States", "Other"]
    country_opts = '<option value="">Select…</option>' + "".join(f"<option>{esc(c)}</option>" for c in countries)
    form = f"""
<span id="datasheet"></span><span id="sample"></span><span id="service"></span>
<p class="form-sent" id="form-sent" hidden role="status"><b>Thank you, your enquiry has been sent.</b> Our team will reply to the email address you gave.</p>
<p class="form-fail" id="form-fail" hidden role="alert"></p>
<form class="form" action="/api/enquiry/" method="post" novalidate>
  <input type="text" name="_honey" class="form-hp" tabindex="-1" autocomplete="off" aria-hidden="true">
  <div class="two">
    <label>Full name *<input type="text" name="name" required autocomplete="name"></label>
    <label>Company *<input type="text" name="company" required autocomplete="organization"></label>
  </div>
  <div class="two">
    <label>Company email *<input type="email" name="email" id="email" required autocomplete="email" placeholder="name@yourcompany.com" aria-describedby="email-help"></label>
    <label>Phone<input type="text" name="phone" autocomplete="tel"></label>
  </div>
  <span class="help help-row" id="email-help">Please use your company email. Personal addresses (Gmail, Yahoo, Outlook, etc.) are not accepted.</span>
  <label>Country<select name="country">{country_opts}</select></label>
  <label>I’m enquiring about *<select id="enquiring" name="enquiring" required>{enq_opts}</select></label>
  <label>Product group / product or principal<select name="product" id="product-group" data-products="{_html.escape(json.dumps(group_products, ensure_ascii=False), quote=True)}">
    <option value="">Select…</option>
    <optgroup label="Commodities Supply">{groups_opts}</optgroup>
    <optgroup label="Engineering Solutions">{principal_opts}</optgroup>
  </select></label>
  <label id="product-item-row" hidden>Product<select name="item" id="product-item"></select></label>
  <label>Quantity, destination port &amp; Incoterm<input type="text" name="quantity"><span class="help">For Commodities Supply enquiries.</span></label>
  <label>Message *<textarea id="message" name="message" required></textarea></label>
  <label>Attachment<input type="file" name="attachment"><span class="help">Specification / tender document (optional).</span></label>
  <div class="btn-row"><button class="pill solid" type="submit">Send enquiry</button></div>
</form>"""
    # the form with a box beside it: response commitments and the enquiries email (user, 2026-11-06)
    # Commodities Supply gets a WhatsApp button to Adam Yeoh (user, 2026-11-06). The number is the site's existing
    # WhatsApp line (+65 8061 9119) until a direct number for Adam is supplied.
    WA = {"Commodities Supply": ('https://wa.me/6580619119?text=Hi%2C%20I%27d%20like%20to%20ask%20about%20commodities%20supply.', "WhatsApp us")}
    # Engineering enquiries go by email: its button sits under its own text, like Commodities' WhatsApp (client, 2026-11-07)
    WA["Engineering Solutions"] = ("mailto:inquiry@hexahessman.com", "inquiry@hexahessman.com")
    commits = "".join(f'<div class="ca-item"><h3>{esc(h)}</h3><p>{esc(p)}</p>'
                      + (f'<a class="pill ca-wa" href="{WA[h][0]}"{"" if WA[h][0].startswith("mailto:") else ' target="_blank" rel="noopener"'}>{esc(WA[h][1])}</a>' if h in WA else '')
                      + '</div>' for h, p in K["commitments"])
    # a light runs round the box and round the map below it, like the lines elsewhere on the site; the map is the
    # Singapore headquarters on Google Maps (user, 2026-11-17)
    glow = '<svg class="ca-glow" aria-hidden="true"><rect class="ca-gl-line" pathLength="100"/><rect class="ca-gl-run" pathLength="100"/></svg>'
    hq = "HexaHessman Pte. Ltd., 39 Arab Street, Singapore 199738"
    aside = f'''<div class="ca-col"><aside class="contact-aside" id="response">
  <p class="eyebrow">Response commitments</p>{commits}{glow}
</aside>
</div>'''
    body.append(section(f'<div class="contact-grid">{aside}<div class="contact-form">{form}</div></div>', title=K["form_h"], id_="quote"))
    # the map gets the full width, below the whole form (client, 2026-11-17)
    body.append(f'''<section class="ca-map-sec" aria-label="Our Singapore headquarters"><iframe src="https://www.google.com/maps?q={urllib.parse.quote(hq)}&amp;z=17&amp;output=embed" title="HexaHessman headquarters in Singapore on Google Maps" loading="lazy" referrerpolicy="no-referrer-when-downgrade" allowfullscreen></iframe></section>''')

    # (the "Direct contacts" block was removed at the user's request, 2026-11-05)

    offices = []
    for country, entity, addr in K["offices"]:
        offices.append(f'<div class="card office" data-country="{esc_attr(country)}"><span class="country">{esc(country)}</span><h3>{esc(entity)}</h3><p>{esc(addr)}</p></div>')
    # The #globe scene (globe.js) renders the office list itself; this grid is the plain fallback.
    # ("All offices" removed, user 2026-11-06: the globe already lists every office)

    hours = "".join(f'<div class="row"><div>{esc(d)}</div><div class="muted">{esc(t)}</div></div>' for d, t in K["hours"])
    # ("Operating hours" removed, user 2026-11-06)
    body.append(CONTACT_JS)
    head_tags = ('<script type="importmap">{ "imports": { "three": "/assets/vendor/three.module.js?v=160", '
                 '"three/addons/": "https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/" } }</script>\n')
    body_scripts = '<script type="module" src="/assets/globe.js?v=28"></script>\n'
    write("/contact/index.html", page("Contact", meta_desc(K["lead"]), "\n".join(body), extra_head=CONTACT_CSS,
                                      head_tags=head_tags, body_scripts=body_scripts),
          seo={"image": "/assets/contact-office.jpg", "ld": [ORG], "crumbs": [("Home", "/"), ("Contact", "/contact/")]})


def build_legal():
    for slug, title in C.LEGAL:
        body = hero_plain([("Home", "/"), (title, None)], "Legal", title,
                          [f"The {title} text for hexahessman.com will follow. For any questions in the meantime, contact inquiry@hexahessman.com."])
        write(f"/{slug}/index.html", page(title, f"{title} for hexahessman.com.", body), seo={"sitemap": False})   # no text yet: not offered to Google


def build_404():
    body = hero_plain([("Home", "/")], "404", "Page not found",
                      ["The page you are looking for has moved or does not exist."],
                      btns=None) + section(buttons(["View all commodities", "Request a quote"]), id_="links")
    write("/404.html", page("Page not found", "The page you are looking for has moved or does not exist.", body))


# ------------------------------------------------------------------ Insights (the blog)
import insights as INS

INSIGHTS_CSS = """
/* Insights (client's blog posts, 2026-12-03): a white reading page like the product pages: Montserrat words, League Spartan
   headings, Barlow charts with a dark green header row. Colours (client, 2026-12-14): the list page has a green heading, a
   white list and the black closing band; a post is white from the top, heading included. */
.ins-hero { padding: 170px 0 clamp(20px, 2.6vw, 34px); background: #fff; color: #0C1410;
  --ink: #0C1410; --ink-soft: #3A443F; --ink-rgb: 12,20,16; --muted: #5F6964; --line: rgba(12,20,16,.14); }
.ins-hero h1 { color: #000; }
.ins-hero .eyebrow, .ins-hero .eyebrow a { color: #14553A; }
.ins-hero .eyebrow a { text-decoration: none; }
.ins-hero .eyebrow a:hover { text-decoration: underline; text-underline-offset: 3px; }
.ins-hero h1 { max-width: 24ch; margin-top: 14px; font-size: clamp(30px, 3.6vw, 54px); line-height: .96; }
.ins-dek { margin-top: 20px; max-width: 64ch; font-size: clamp(16px, 1.3vw, 20px); line-height: 1.45; color: #3A443F; }
.ins-date { margin-top: 18px; font-size: 14px; color: #5F6964; }
.ins { --ins-green: #142B21; --ins-soft: #5F6964; background: #fff; color: #0C1410; }
.ins-w { width: min(1280px, calc(100% - 2 * var(--gutter))); margin: 0 auto; padding: clamp(26px, 3.6vw, 52px) 0 clamp(48px, 6vw, 88px);
  display: grid; grid-template-columns: minmax(0, 820px) minmax(0, 1fr); column-gap: clamp(32px, 5vw, 88px); align-items: start; }
.ins-main { min-width: 0; }
.ins-main p, .ins-main li { max-width: none; font-size: clamp(16px, 1.15vw, 17.5px); line-height: 1.7; color: #26302B; }
.ins-main > p { margin: 0 0 1.15em; }
.ins-main h2 { margin: clamp(34px, 4vw, 52px) 0 16px; font-size: clamp(23px, 2.1vw, 31px); line-height: 1.04; color: #000; scroll-margin-top: 110px; }
.ins-main ul, .ins-main ol { margin: 0 0 1.2em; padding-left: 1.4em; }
.ins-main li { margin-bottom: .55em; padding-left: .2em; }
.ins-main li::marker { color: var(--ins-soft); font-weight: 600; }
.ins-main strong { font-weight: 700; color: #0C1410; }
.ins-main a { color: #14553A; text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 3px; }
.ins-main a:hover { color: #000; }
.ins-fig { margin: clamp(24px, 3vw, 36px) 0; }
.ins-fig.top { margin-top: 0; }
.ins-fig img { display: block; width: 100%; height: auto; aspect-ratio: var(--ar, 16 / 9); object-fit: cover; border-radius: 14px; background: #EEF0EE; }
.ins-fig figcaption { margin-top: 10px; font-size: 13.5px; line-height: 1.5; color: var(--ins-soft); }
.ins-tw { overflow-x: auto; margin: 0 0 1.3em; }
.ins-t { width: 100%; border-collapse: collapse; font-family: var(--chart); font-size: 15px; line-height: 1.45; }
.ins-t.wide { min-width: 660px; }
.ins-t thead th { background: var(--ins-green); color: #fff; text-align: left; vertical-align: bottom; text-transform: uppercase; font-weight: 600; font-size: 12.5px; letter-spacing: .02em; padding: 10px 12px; }
.ins-t tbody th { text-align: left; font-weight: 600; padding: 12px; vertical-align: top; color: #0C1410; }
.ins-t td { padding: 12px; vertical-align: top; color: #2B332F; }
.ins-t tbody tr { border-bottom: 1px solid #C5CCC8; }
.ins-t tbody tr:last-child { border-bottom: 2px solid #7D8A84; }
.ins-t.c2 tbody th { width: 34%; }
.ins-swipe { display: none; }
.ins-end { margin-top: clamp(30px, 4vw, 46px); padding-top: 22px; border-top: 1px solid #C5CCC8; }
.ins-main .ins-end p { margin: 0 0 12px; font-size: 15px; line-height: 1.65; }
.ins-toc { position: sticky; top: 112px; padding-top: 4px; }
.ins-toc p { margin: 0 0 12px; font-size: 12.5px; font-weight: 600; text-transform: uppercase; letter-spacing: .06em; color: var(--ins-soft); }
.ins-toc a { display: block; padding: 7px 0 7px 14px; border-left: 2px solid #DDE2DF; font-size: 14px; line-height: 1.35; color: #3A443F; text-decoration: none; transition: border-color .2s, color .2s; }
.ins-toc a:hover { border-color: var(--ins-green); color: #000; }
@media (max-width: 1020px) { .ins-w { grid-template-columns: minmax(0, 1fr); } .ins-toc { display: none; } }
@media (max-width: 700px) { .ins-hero { padding-top: 132px; } .ins-main .ins-swipe { display: block; margin: 0 0 8px; font-size: 12.5px; line-height: 1.4; color: var(--ins-soft); }
  .ins-t { font-size: 14px; } .ins-t thead th, .ins-t tbody th, .ins-t td { padding: 9px 9px; } .ins-fig img { border-radius: 10px; } }
/* the list of posts: the newest across the top, the rest three to a row; a photo, the heading and its line, no boxes */
.ins-list { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: clamp(34px, 4vw, 60px) clamp(20px, 2.6vw, 36px); }
.ins-card { display: block; text-decoration: none; }
.ins-card img { display: block; width: 100%; height: auto; aspect-ratio: 16 / 10; object-fit: cover; border-radius: 14px; background: var(--paper-3); }
.ins-card h2 { margin-top: 18px; font-family: var(--sans); font-weight: 600; text-transform: none; font-size: clamp(18px, 1.5vw, 22px); letter-spacing: -.005em; line-height: 1.25; transition: color .35s ease; }
.ins-card p { margin-top: 10px; font-size: 15px; line-height: 1.5; color: var(--muted); }
.ins-card .more { display: inline-block; margin-top: 14px; font-size: 14px; font-weight: 500; }
.ins-card:hover h2, .ins-card:focus-visible h2 { color: var(--accent); }
.ins-card.first { grid-column: 1 / -1; display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: clamp(24px, 3.6vw, 60px); align-items: center; }
.ins-card.first h2 { margin-top: 0; font-family: var(--display); font-weight: 700; text-transform: uppercase; font-size: clamp(24px, 2.5vw, 38px); letter-spacing: -.03em; line-height: 1; }
.ins-card.first p { font-size: clamp(15px, 1.15vw, 17px); }
#posts { padding: clamp(40px, 5vw, 76px) 0 clamp(56px, 7vw, 104px); background: #fff; color: #0C1410; border-top: 0;
  --ink: #0C1410; --ink-soft: #3A443F; --ink-rgb: 12,20,16; --muted: #5F6964; --line: rgba(12,20,16,.14); --accent: #14553A; --paper-3: #EEF0EE; }
#posts .ins-card h2 { color: #000; }
#posts .ins-card .more { color: #14553A; }
.ins-none { max-width: 60ch; font-size: 17px; color: #3A443F; }
@media (max-width: 900px) { .ins-list { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 620px) { .ins-list { grid-template-columns: minmax(0, 1fr); } .ins-card.first { grid-template-columns: minmax(0, 1fr); gap: 0; } .ins-card.first h2 { margin-top: 18px; } }
"""
INS_V = "1"   # bump when a post's photo file changes


def ins_inline(t):
    """the client's words with **bold** and [linked words](address) turned into HTML; nothing else is touched"""
    out = _html.escape(t, quote=False)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)

    def link(m):
        href = m.group(2).replace('"', "%22")
        if not re.match(r"(https?://|/|#|mailto:|tel:)", href):   # a post written in the website editor: ordinary addresses only
            return m.group(1)
        ext = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
        return f'<a href="{href}"{ext}>{m.group(1)}</a>'
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, out)


def ins_date(d):
    y, m, day = d.split("-")
    return f"{int(day)} {['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][int(m) - 1]} {y}"


def ins_img(file, alt, sizes, first=False):
    """a post photo: the 800px copy for phones and cards, the full file for wide screens"""
    src = INS.IMG + file
    try:
        from PIL import Image as _Im
        w, h = _Im.open(os.path.join(ROOT, src.lstrip("/"))).size
    except Exception:
        w, h = 1600, 900
    m = src[:-4] + "-m.jpg"
    srcset = f' srcset="{m}?v={INS_V} 800w, {src}?v={INS_V} {w}w" sizes="{sizes}"' if pp_exists(m) and w > 800 else ""
    load = ' fetchpriority="high"' if first else ' loading="lazy" decoding="async"'
    return f'<img src="{src}?v={INS_V}"{srcset} alt="{_html.escape(alt, quote=True)}" width="{w}" height="{h}"{load}>', w, h


def ins_fig(file, alt, cap, credit, first=False):
    img, w, h = ins_img(file, alt, "(max-width: 1020px) 100vw, 820px", first)
    ar = f' style="--ar:{w} / {h}"' if w / h > 16 / 9 else ""   # shown 16:9 as in the client's document; a wider picture keeps its own shape
    credit = f' <em>{_html.escape(credit, quote=False)}</em>' if credit else ""
    figcap = f'<figcaption>{_html.escape(cap, quote=False)}{credit}</figcaption>' if cap or credit else ""   # a photo added in the editor may have no caption
    return f'<figure class="ins-fig{" top" if first else ""}"{ar}>{img}{figcap}</figure>'


def ins_table(heads, rows):
    wide = len(heads) >= 4
    thead = "".join(f'<th scope="col">{_html.escape(h, quote=False)}</th>' for h in heads)
    body = "".join("<tr>" + f'<th scope="row">{_html.escape(r[0], quote=False)}</th>' + "".join(f"<td>{_html.escape(c, quote=False)}</td>" for c in r[1:]) + "</tr>" for r in rows)
    hint = '<p class="ins-swipe" aria-hidden="true">Swipe sideways for every column <span>→</span></p>' if wide else ""
    focus = ' tabindex="0"' if wide else ""
    return f'{hint}<div class="ins-tw"{focus}><table class="ins-t c{len(heads)}{" wide" if wide else ""}"><thead><tr>{thead}</tr></thead><tbody>{body}</tbody></table></div>'


def ins_url(slug):
    return f"/insights/{slug}/"


def ins_photo(src):
    """a photo uploaded for a post in the website editor, kept beside the other post photos as a JPG no wider than 1600px
    with an 800px copy for phones. Returns its file name, or None when the picture cannot be read."""
    try:
        import hashlib
        from PIL import Image as _Im, ImageOps as _Ops
        f = cms_file(src)
        if f is None:
            return None
        name = "post-" + hashlib.sha1(str(src).encode()).hexdigest()[:10]
        big = os.path.join(ROOT, INS.IMG.lstrip("/"), name + ".jpg")
        if not os.path.exists(big) or not os.path.exists(big[:-4] + "-m.jpg"):
            im = _Ops.exif_transpose(_Im.open(f))
            if im.mode in ("RGBA", "LA", "P"):   # a see-through picture sits on white
                im = im.convert("RGBA"); bg = _Im.new("RGB", im.size, "#fff"); bg.paste(im, mask=im.getchannel("A")); im = bg
            im = im.convert("RGB")
            for path, width in ((big, 1600), (big[:-4] + "-m.jpg", 800)):
                c = im if im.width <= width else im.resize((width, round(im.height * width / im.width)), _Im.LANCZOS)
                c.save(path, "JPEG", quality=84, optimize=True, progressive=True)
        return name + ".jpg"
    except Exception as e:
        print("cms: a post photo could not be used:", e)
        return None


def ins_posts():
    """the posts to build: the site's own (insights.py) without the ones an editor took off, then the posts written in the
    website editor (data/cms.json, scope "@insights": o "add:<address>" with the post as JSON in t, o "remove:<address>").
    An editor's post: title, dek (summary), date, photo (+ alt, cap), draft, body [{k: h2 | p | ul | ol | img, t, photo, cap}]."""
    L = cms_list_edits().get("@insights", [])
    gone = {e["o"][7:] for e in L if e["o"].startswith("remove:")}
    posts = [P for P in INS.POSTS if P["slug"] not in gone]
    taken = {P["slug"] for P in INS.POSTS}
    words = lambda v: re.sub(r"[ \t]+", " ", str(v or "")).strip()
    for e in L:
        if not e["o"].startswith("add:"):
            continue
        try:
            v = json.loads(e["t"])
        except Exception:
            continue
        slug = re.sub(r"[^a-z0-9-]", "", e["o"][4:].lower()).strip("-")
        title, dek = words(v.get("title")), words(v.get("dek"))
        if not slug or slug in taken or slug in gone or v.get("draft") or not title:
            continue
        hero = ins_photo(v.get("photo"))
        if not hero:
            print("cms: the post", slug, "has no usable cover photo, so it is left out")
            continue
        date = v.get("date") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v.get("date") or "")) else time.strftime("%Y-%m-%d")
        body = []
        for b in v.get("body") or []:
            k, t = b.get("k"), str(b.get("t") or "")
            if k == "h2" and words(t):
                body.append(("h2", words(t)))
            elif k == "p":   # an empty line starts a new paragraph
                body += [("p", words(x)) for x in re.split(r"\n\s*\n", t) if words(x)]
            elif k in ("ul", "ol"):   # one point per line
                items = [words(re.sub(r"^\s*(?:[-*\u2022\u2013]|\d+[.)])\s+", "", x)) for x in t.split("\n")]
                if any(items):
                    body.append((k, [x for x in items if x]))
            elif k == "img":
                f = ins_photo(b.get("photo"))
                if f:
                    body.append(("fig", f, words(b.get("cap")) or title, words(b.get("cap")), ""))
        taken.add(slug)
        posts.append({"slug": slug, "title": title + " | HexaHessman", "keyword": "", "desc": meta_desc(dek or title), "h1": title, "dek": dek,
                      "date": date, "hero": (hero, words(v.get("alt")) or title, words(v.get("cap")), ""), "products": [],
                      "body": body, "related": [], "sources": [], "editor": True})
    return posts


def build_insights():
    posts = ins_posts()
    by_slug = {p["slug"]: p for p in posts}
    # a post that was taken off or renamed leaves no page behind (only folders inside /insights/ that hold a built page)
    import shutil
    ins_dir = os.path.join(ROOT, "insights")
    for d in (os.listdir(ins_dir) if os.path.isdir(ins_dir) else []):
        if d not in by_slug and os.path.isfile(os.path.join(ins_dir, d, "index.html")):
            shutil.rmtree(os.path.join(ins_dir, d))
    blog_id = SITE + "/insights/#blog"
    stamp = lambda d: d + "T08:00:00+08:00"
    e = lambda t: _html.escape(t, quote=False)
    # ---- each post
    for P in posts:
        url = ins_url(P["slug"])
        hero_file, hero_alt, hero_cap, hero_credit = P["hero"]
        main, toc, used = [ins_fig(hero_file, hero_alt, hero_cap, hero_credit, first=True)], [], set()
        for b in P["body"]:
            k = b[0]
            if k == "h2":
                hid = slugify(b[1]) or "part"
                while hid in used:
                    hid += "-2"
                used.add(hid)
                toc.append((hid, b[1]))
                main.append(f'<h2 id="{hid}">{e(b[1])}</h2>')
            elif k == "p":
                main.append(f"<p>{ins_inline(b[1])}</p>")
            elif k in ("ul", "ol"):
                main.append(f"<{k}>" + "".join(f"<li>{ins_inline(i)}</li>" for i in b[1]) + f"</{k}>")
            elif k == "table":
                main.append(ins_table(b[1], b[2]))
            elif k == "fig":
                main.append(ins_fig(*b[1:]))
        rel = " · ".join(f'<a href="{ins_url(s)}">{e(t)}</a>' for t, s in P["related"] if s in by_slug)
        src = " · ".join(f'<a href="{u}" target="_blank" rel="noopener">{e(t)}</a>' for t, u in P["sources"])
        end = (f"<p><strong>Related reading:</strong> {rel}</p>" if rel else "") + (f"<p><strong>Sources:</strong> {src}</p>" if src else "")
        if end:
            main.append(f'<div class="ins-end">{end}</div>')
        aside = ('<aside class="ins-toc" aria-label="On this page"><p>On this page</p>' + "".join(f'<a href="#{i}">{e(t)}</a>' for i, t in toc) + "</aside>") if toc else ""
        body = ['<article>\n<header class="ins-hero"><div class="wrap">\n'
                '  <p class="eyebrow"><a href="/insights/">Insights</a></p>\n'
                f'  <h1>{e(P["h1"])}</h1>\n'
                + (f'  <p class="ins-dek">{e(P["dek"])}</p>\n' if P["dek"] else "") +
                f'  <p class="ins-date"><time datetime="{P["date"]}">{ins_date(P["date"])}</time></p>\n'
                '</div></header>\n<div class="ins"><div class="ins-w"><div class="ins-main">\n'
                + "\n".join(main) + f"\n</div>\n{aside}</div></div>\n</article>"]
        prods = [q for q in P.get("products", []) if q in PRODUCT_BY_SLUG and q not in HIDDEN_PRODUCTS][:3]
        if prods:
            cards = [card(short_name(q), HUB_LEADS.get(q) or descriptor(q), href=product_url(q), more="View product →") for q in prods]
            body.append(section(grid(cards, "c3"), title="Related products", id_="related", cls="section flush"))
        body.append(cta(C.ENQUIRY["h2"], C.ENQUIRY["p"], "commodities"))
        when, changed = stamp(P["date"]), stamp(P.get("updated") or P["date"])
        article = {"@type": "BlogPosting", "@id": SITE + url + "#article", "mainEntityOfPage": SITE + url, "url": SITE + url,
                   "headline": P["h1"], "description": P["desc"], "image": [SITE + INS.IMG + hero_file],
                   "datePublished": when, "dateModified": changed,
                   "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID}, **({"keywords": P["keyword"]} if P["keyword"] else {}), "inLanguage": "en",
                   "isPartOf": {"@type": "Blog", "@id": blog_id, "name": "HexaHessman Insights", "url": SITE + "/insights/"}}
        write(f"{url}index.html", page(P["h1"], P["desc"], "\n".join(body), extra_head=INSIGHTS_CSS, full_title=P["title"],
                                        body_scripts=back_btn("/insights/")),
              seo={"type": "article", "image": INS.IMG + hero_file, "published": when, "modified": changed,
                   "pictures": [INS.IMG + hero_file] + [INS.IMG + x[1] for x in P["body"] if x[0] == "fig"],
                   "ld": [article, ORG], "crumbs": [("Home", "/"), ("Insights", "/insights/"), (P["h1"], url)]})
    # ---- the list of posts, newest first (posts of the same day keep the order of insights.POSTS)
    order = sorted(posts, key=lambda p: p["date"], reverse=True)
    cards = []
    for i, P in enumerate(order):
        sizes = "(max-width: 620px) 100vw, (max-width: 900px) 50vw, " + ("60vw" if i == 0 else "33vw")
        img, _, _ = ins_img(P["hero"][0], P["hero"][1], sizes, first=i == 0)
        cards.append(f'<a class="ins-card{" first" if i == 0 else ""}" href="{ins_url(P["slug"])}">{img}<div><h2>{e(P["h1"])}</h2>'
                     + (f'<p>{e(P["dek"])}</p>' if P["dek"] else "") + '<span class="more">Read article →</span></div></a>')
    lead = "Market notes and buyer’s guides from our Commodity Supply desk."
    body = [f'<section class="hero plain"><div class="wrap"><h1>Insights</h1><p class="lead">{lead}</p></div></section>',
            section(f'<div class="ins-list">{"".join(cards)}</div>' if cards else '<p class="ins-none">New articles are on the way.</p>', id_="posts", cls="section flush"),
            cta(C.ENQUIRY["h2"], C.ENQUIRY["p"], "commodities")]
    blog = {"@type": "Blog", "@id": blog_id, "name": "HexaHessman Insights", "url": SITE + "/insights/", "publisher": {"@id": ORG_ID}, "inLanguage": "en",
            "blogPost": [{"@type": "BlogPosting", "headline": P["h1"], "url": SITE + ins_url(P["slug"]), "datePublished": stamp(P["date"]),
                          "image": SITE + INS.IMG + P["hero"][0]} for P in order]}
    write("/insights/index.html", page("Insights", "Market notes and buyer’s guides from the HexaHessman Commodity Supply desk: sulphur, phosphate fertilizers, urea, semi-coke and bitumen.",
                                       "\n".join(body), extra_head=INSIGHTS_CSS, full_title="Insights: Commodity Market Notes and Buyer’s Guides · HexaHessman"),
          seo={**({"image": INS.IMG + order[0]["hero"][0]} if order else {}), "ld": [blog, ORG], "crumbs": [("Home", "/"), ("Insights", "/insights/")]})


TEAM_CUT = {}   # person -> their cut-out photo, when the website editor gave them a new one


def cut_of(slug):
    """a team member's cut-out photo (the same file for the About grid, the About line and the Contact globe)"""
    return TEAM_CUT.get(slug) or f"/assets/team/cut/{slug}.webp?v=3"


def cms_list_edits():
    """people and partner logos added or taken off in the website editor: data/cms.json edits with scope @team / @partners
    (o = "add:<id>" with the details as JSON in t, or "remove:<id>"), oldest first"""
    try:
        with open(os.path.join(ROOT, "data", "cms.json"), encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {}
    out = {}
    for e in d.get("edits") or []:
        if e.get("scope") in ("@team", "@partners", "@insights") and isinstance(e.get("o"), str):
            out.setdefault(e["scope"], []).append(e)
    return out


def cms_file(src):
    """an uploaded photo as a local file: a site path (pulled into assets/cms/ by tools/cms/pull.py) or a draft-mode data link"""
    import base64, io
    m = re.match(r"data:image/[\w+.-]+;base64,(.*)", src or "", re.S)
    if m:
        return io.BytesIO(base64.b64decode(m.group(1)))
    p = os.path.join(ROOT, (src or "").split("?")[0].lstrip("/"))
    return p if src and src.startswith("/") and os.path.isfile(p) else None


def make_cut(slug, src):
    """a new team member's cut-out photo, framed like the others: 900 x 781, the figure standing on the bottom edge, centred
    (the grid then lines every head up by itself, head_scale in build_about). Returns False when there is no usable photo."""
    try:
        from PIL import Image as _Im
        f = cms_file(src)
        if f is None:
            return False
        im = _Im.open(f).convert("RGBA")
        box = im.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox()
        if not box:
            return False
        im = im.crop(box)
        W, H = 900, 781
        s = min(860 / im.width, 745 / im.height)
        im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), _Im.LANCZOS)
        out = _Im.new("RGBA", (W, H), (0, 0, 0, 0))
        out.paste(im, ((W - im.width) // 2, H - im.height), im)
        os.makedirs(os.path.join(ROOT, "assets/team/cut"), exist_ok=True)
        out.save(os.path.join(ROOT, f"assets/team/cut/{slug}.webp"), "WEBP", quality=88, method=6)
        return True
    except Exception as e:
        print("cms: team photo for", slug, "could not be used:", e)
        return False


def apply_cms_lists():
    """put the editors' added and removed people (About team, Contact globe) and partner logos into the content"""
    L = cms_list_edits()
    pins = C.ABOUT["office_pins"]
    # the team: the editor saves the whole list as one change (o "team"): every person in order, with name, job title,
    # company, office, description, a new photo if one was chosen, and whether they are hidden; plus the Contact globe
    # arrangement. Without it the site's own list stands (content.py), hidden people left out.
    st = next((e for e in reversed(L.get("@team", [])) if e["o"] == "team"), None)
    try:
        st = json.loads(st["t"]) if st else None
    except Exception:
        st = None
    if st and isinstance(st.get("people"), list):
        team = []
        for v in st["people"]:
            pid = re.sub(r"[^a-z0-9-]", "", str(v.get("id", "")).lower())
            if not pid or v.get("hidden") or not str(v.get("name", "")).strip():
                continue
            if v.get("photo"):   # a new photo: its own file name, so no browser keeps showing the old one
                import hashlib
                name = pid + "-" + hashlib.sha1(str(v["photo"]).encode()).hexdigest()[:8]
                if make_cut(name, v["photo"]):
                    TEAM_CUT[pid] = f"/assets/team/cut/{name}.webp"
            if not os.path.isfile(os.path.join(ROOT, cut_of(pid).split("?")[0].lstrip("/"))):
                continue   # no photo for this person: they cannot stand in the line or the grid
            blurb = v.get("blurb") or []
            blurb = [t.strip() for t in (blurb.split("\n") if isinstance(blurb, str) else blurb) if str(t).strip()]
            team.append((v["name"].strip(), str(v.get("role") or "").strip(), str(v.get("entity") or "").strip(), pid,
                         v.get("office") if v.get("office") in pins else "sg", blurb))
        C.ABOUT["team"] = team
        if isinstance(st.get("contact"), dict):
            C.CONTACT_ARRANGE = {k: v for k, v in st["contact"].items() if k in pins and isinstance(v, dict)}
    gone = {e["o"][7:] for e in L.get("@partners", []) if e["o"].startswith("remove:")}
    logos = [x for x in C.PARTNERS if x[2] not in gone]
    for e in L.get("@partners", []):
        if not e["o"].startswith("add:") or e["o"][4:] in gone:
            continue
        try:
            v = json.loads(e.get("t") or "{}")
        except Exception:
            continue
        src = v.get("logo") or ""
        if src.startswith("data:"):   # draft mode: keep the picture as a file
            import hashlib, base64
            m = re.match(r"data:image/([\w+.-]+);base64,(.*)", src, re.S)
            if not m:
                continue
            raw = base64.b64decode(m.group(2)); ext = {"jpeg": "jpg", "svg+xml": "svg"}.get(m.group(1), m.group(1))
            src = f"/assets/cms/{hashlib.sha1(raw).hexdigest()[:12]}.{ext}"
            os.makedirs(os.path.join(ROOT, "assets/cms"), exist_ok=True)
            with open(os.path.join(ROOT, src.lstrip("/")), "wb") as f:
                f.write(raw)
        if src.startswith("/") and os.path.isfile(os.path.join(ROOT, src.split("?")[0].lstrip("/"))) and v.get("name"):
            logos.append((src, v["name"].strip(), e["o"][4:]))
    C.PARTNERS = logos


def build_seo_files():
    """robots.txt and sitemap.xml for search engines, after the editors' changes are in the pages.
    sitemap.xml lists every page offered to Google (not the hidden products, the empty legal pages or the 404 page) with
    the day it last changed. data/sitemap.json remembers each page's fingerprint and that day, so a page's date moves
    only when the page itself changes."""
    import hashlib, datetime
    store_path = os.path.join(ROOT, "data", "sitemap.json")
    try:
        with open(store_path, encoding="utf-8") as f:
            store = json.load(f)
    except Exception:
        store = {}
    today = datetime.date.today().isoformat()
    new, rows = {}, []
    for url, images in [("/", [])] + SITEMAP:
        rel = url.lstrip("/") + ("index.html" if url.endswith("/") else "")
        try:
            with open(os.path.join(ROOT, rel), "rb") as f:
                h = hashlib.sha1(f.read()).hexdigest()[:16]
        except OSError:
            continue
        old = store.get(url) or {}
        day = old["d"] if old.get("h") == h and old.get("d") else today
        new[url] = {"h": h, "d": day}
        pics = "".join(f"<image:image><image:loc>{SITE}{i}</image:loc></image:image>" for i in images)
        rows.append(f"  <url><loc>{SITE}{url}</loc><lastmod>{day}</lastmod>{pics}</url>")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
                + "\n".join(rows) + "\n</urlset>\n")
    os.makedirs(os.path.dirname(store_path), exist_ok=True)
    with open(store_path, "w", encoding="utf-8") as f:
        json.dump(new, f, indent=1, sort_keys=True)
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("# hexahessman.com: every page is open to search engines.\n"
                "# The website editor (/admin/) is kept out of search results by a noindex header (vercel.json), not here,\n"
                "# so that search engines can read that header.\n"
                "User-agent: *\nAllow: /\nDisallow: /api/\n\n"
                f"Sitemap: {SITE}/sitemap.xml\n")
    print(f"seo: sitemap.xml with {len(rows)} pages, robots.txt")


def main():
    apply_cms_lists()
    build_commodities_hub()
    # no page per product group any more (2026-12-06): a group is its part of the Commodities page, /commodities/#<group>,
    # which is where the menu's group names and the groups' old addresses (vercel.json) lead
    for p in C.PRODUCTS:
        if p["slug"] not in HIDDEN_PRODUCTS:
            build_product(p)
    build_engineering_hub()
    for pr in C.PRINCIPALS:
        build_principal(pr)
    build_about()
    build_contact()
    build_insights()
    build_legal()
    build_404()
    for w in WRITTEN:
        print(w)
    print(f"{len(WRITTEN)} files written")
    # the CMS: put the editors' changes (data/cms.json) into the pages, and refresh what the admin lists (admin/seed.json)
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cms"))
    import cms
    cms.run()
    build_seo_files()


if __name__ == "__main__":
    main()
