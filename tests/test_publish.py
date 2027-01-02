"""Checks on what search engines, link previews and home screens read."""
import json, re
from pathlib import Path
from urllib.parse import urlsplit
from skigraph.copernicus import AREAS as COPERNICUS
from skigraph.export import APP, COFFEE, SITE, read, read_back, version
from skigraph.pages import COUNTER, FOLD, JUMP, LANGS, PRIVACY, RANKING, RANKS, TOP, TOURING, TOURS, lifts, pistes, say, slug
from skigraph.parts import PARTS, journeys, split
from skigraph.ranks import gathered, topics
from skigraph.resorts import RESORTS

DOCS = Path(__file__).resolve().parent.parent / "docs"
PAGE = (DOCS / "index.html").read_text()
START = PAGE[:PAGE.index("const ALL=")]


def test_the_start_of_the_page_stands_on_its_own():
    assert len(START.encode()) < 200_000  # Google stops at 2 MB, and previews much sooner
    assert "<!--" not in START
    for k in RESORTS:
        assert f'href="en/{slug(RESORTS[k]["name"])}/"' in START and f'href="fr/{slug(RESORTS[k]["name"])}/"' in START
    for credit in ("openstreetmap.org/copyright", "camptocamp.org", "by-sa/3.0"):
        assert credit in START


def test_posters_credit_the_map_and_name_the_site():
    poster = PAGE[PAGE.index("function print("):PAGE.index("let SHOWN")]
    assert urlsplit(SITE).hostname in poster and "{{" not in poster
    for credit in ("openstreetmap.org/copyright", "CC BY-SA 3.0", "Copernicus DEM GLO-30", "all rights reserved"):
        assert credit in poster
    assert {k for k in RESORTS if read_back(k).get("cop")} == set(COPERNICUS)


def test_every_address_is_the_public_one_and_every_file_exists():
    assert f'<link rel="canonical" href="{SITE}">' in START
    image = re.search(r'og:image" content="([^"]+)', START)[1]
    assert image.startswith(SITE) and (DOCS / image[len(SITE):]).stat().st_size < 600_000
    for f in re.findall(r'<link rel="(?:icon|apple-touch-icon|manifest)" href="([^"]+)', START):
        assert (DOCS / f).exists()
    for i in json.loads((DOCS / "site.webmanifest").read_text())["icons"]:
        assert (DOCS / i["src"]).exists()
    assert SITE in (DOCS / "sitemap.xml").read_text() and SITE in (DOCS / "robots.txt").read_text()
    host = urlsplit(SITE).hostname
    assert (DOCS / "CNAME").exists() != host.endswith(".github.io")


def test_the_coffee_button_has_a_safe_address_or_is_left_out():
    assert "{{COFFEE}}" not in PAGE and f"const coffee=()=>'{COFFEE}'&&" in PAGE
    assert not COFFEE or re.fullmatch(r"https://[\w./-]+", COFFEE)


PAGES = {p.relative_to(DOCS).as_posix()[:-len("index.html")]: p.read_text() for l in LANGS for p in (DOCS / l).rglob("index.html")}
one = lambda pattern, text: re.findall(pattern, text)[0]


def test_every_area_has_a_page_in_every_language_and_the_sitemap_lists_them_all():
    ends = {slug(c["name"]) for c in RESORTS.values()}
    assert len(ends) == len(RESORTS)
    for l in LANGS:
        assert {f"{l}/{s}/" for s in ends} <= PAGES.keys()
    listed = re.findall(r"<loc>([^<]+)</loc>", (DOCS / "sitemap.xml").read_text())
    assert sorted(listed) == sorted([SITE, *(SITE + p for p in PAGES)])


def test_pages_name_themselves_and_their_translations():
    for p, t in PAGES.items():
        assert one(r'rel="canonical" href="([^"]+)', t) == SITE + p
        alt = dict(re.findall(r'hreflang="([^"]+)" href="([^"]+)', t))
        assert alt[p[:2]] == SITE + p and alt["x-default"] == alt["en"]
        kept = PRIVACY if p == f"{p[:2]}/{PRIVACY.get(p[:2])}/" else LANGS  # the privacy note is in English and French only
        assert alt.keys() == {*kept, "x-default"}
        for l in kept:  # each points back, or search engines ignore both
            assert f'hreflang="{p[:2]}" href="{SITE + p}"' in PAGES[alt[l][len(SITE):]]
        assert f'<html lang="{p[:2]}">' in t and t.count("<h1>") == 1
        json.loads(one(r'ld\+json">(.+?)</script>', t))
    for what in (r"<title>([^<]+)", r'name="description" content="([^"]+)'):
        assert len({one(what, t) for t in PAGES.values()}) == len(PAGES)


def test_no_link_or_picture_on_the_pages_is_broken():
    for p, t in PAGES.items():
        for f in re.findall(r'(?:href|src)="([^":#]*)[#"]', t):
            at = (DOCS / p / f).resolve()
            assert (at / "index.html" if at.is_dir() else at).exists(), (p, f)
        for f in re.findall(r'og:image" content="([^"]+)', t):
            assert (DOCS / f[len(SITE):]).exists()


def test_nothing_is_loaded_from_a_font_service_and_every_font_is_here():
    for f in (DOCS / "page.css", DOCS / "fonts" / "fonts.css", *(DOCS / p / "index.html" for p in ("", *PAGES))):
        assert not re.search(r"https?://fonts\.g", f.read_text())
    assert '<link rel="stylesheet" href="fonts/fonts.css">' in START and '@import url("fonts/fonts.css")' in (DOCS / "page.css").read_text()
    fonts = re.findall(r"url\(([^)]+)\)", (DOCS / "fonts" / "fonts.css").read_text())
    assert len(fonts) == 10 and {*fonts, "fonts.css", "OFL.txt"} == {f.name for f in (DOCS / "fonts").iterdir()}


def test_the_privacy_note_is_linked_and_names_every_service_the_app_asks():
    for p, t in PAGES.items():
        assert f"{PRIVACY.get(p[:2], 'en/' + PRIVACY['en'])}/" in t or p == f"{p[:2]}/{PRIVACY.get(p[:2])}/", p
    for l in PRIVACY:
        at = f"{l}/{PRIVACY[l]}/"
        assert at in PAGES and f"'{at}'" in PAGE
        asked = {urlsplit(u).hostname for u in re.findall(r"(?:fetch\(|askSky=.*?=>)'(https://[^']+)'", PAGE)}
        assert asked == {"liftradar.eu", "api.open-meteo.com"}  # another one belongs in the note too
        assert "https://liftradar.eu/" in PAGES[at] and "https://open-meteo.com/" in PAGES[at] and "https://www.goatcounter.com/" in PAGES[at]
    assert all(COUNTER in t for t in (PAGE, *PAGES.values()))


FEW = {"pamporovo": 11, "spindl": 9, "poiana": 7}  # areas with fewer named pistes than any other


def test_pages_hold_enough_and_agree_with_the_map():
    for k in RESORTS:
        d, s = read(k), slug(RESORTS[k]["name"])
        P, L = pistes(d), lifts(d)
        named = {e["n"] for e in d["edges"] if e["t"] == "run" and e["n"]}
        assert {x["name"] for x in P} <= named and len(P) >= FEW.get(k, 12)
        assert all(0 <= x["fall"] <= d["high"] - d["low"] and x["len"] > 0 for x in P + [dict(l, fall=l["up"]) for l in L])
        assert sum(x["len"] for x in P) <= sum(e["len"] for e in d["edges"] if e["t"] == "run")
        for l in LANGS:
            t = PAGES[f"{l}/{s}/"]
            assert t.count("<tr>") >= len(P) + len(L) and f'#{k}-winter-{l}"' in t
            assert ("<details>" in t) == (len(P) > FOLD)
            assert (f"{l}/{s}/{TOURING[l]}/" in PAGES) == (len(d["tours"]) >= TOURS)


def test_what_is_needed_to_save_an_area_offline():
    data = json.loads(PAGE[PAGE.index("const ALL=") + 10:PAGE.index(";\nconst $=")])["resorts"]
    for k, d in data.items():
        files = [DOCS / "winter" / f"{k}.js"] + ([DOCS / "summer" / f"{k}.js"] if d["summer"] else [])
        assert d["size"] == sum(f.stat().st_size for f in files)
        for f, v in zip(files, (d["v"], (d["summer"] or {}).get("v"))):
            assert version(f.read_text()) == v and f'"v":"{v}"' in PAGE  # how the page checks that it matches the saved data
    assert (DOCS / "sw.js").exists()


def test_every_question_asked_has_an_answer():
    """A button that asks a question missing from Q leaves the visitor on an error, as the weather once did."""
    src = (APP / "template.html").read_text()
    answers = set(re.findall(r"^(\w+):\{t:\(\)=>", src, re.M))
    asked = set(re.findall(r'data-ask="(\w+)"', src)) | set(re.findall(r"^const NAV=\['(\w+)','(\w+)','(\w+)'\]", src, re.M)[0])
    assert "weather" in asked and asked <= answers


def test_resorts_inside_a_linked_area_have_pages_that_do_not_repeat_each_other():
    ends = [slug(n) for towns in PARTS.values() for n in towns]
    assert len({*ends, *(slug(c["name"]) for c in RESORTS.values())}) == len(ends) + len(RESORTS)
    for k, towns in PARTS.items():
        d = read(k)
        made, area = split(k, d), slug(RESORTS[k]["name"])
        ids = [id(e) for p in made.values() for e in p["edges"]]
        assert len(ids) == len(set(ids))  # no run or lift is on two pages
        for name, p in made.items():
            assert len(pistes(p)) >= 15 and len(lifts(p)) >= 5, name
            assert (DOCS / "img" / f"{k}-{slug(name)}.jpg").exists()
            for l in LANGS:
                assert f'href="../{area}/"' in PAGES[f"{l}/{slug(name)}/"] and f'href="../{slug(name)}/"' in PAGES[f"{l}/{area}/"]


def test_ski_times_between_resorts_add_up():
    d = read("troisvallees")
    trips = journeys(d, split("troisvallees", d))
    assert set(trips["Val Thorens"]) == {"Courchevel", "Méribel", "Les Menuires – Saint-Martin"}
    for to in trips.values():
        for seconds, n, colour in to.values():
            assert 600 < seconds < 7200 and n >= 1 and colour in (1, 2, 3, 4)


def test_rankings_are_in_order_and_leave_out_what_would_count_twice():
    all_ = {k: read_back(k) for k in RESORTS}
    found = gathered(all_, read)
    assert "avoriaz" not in found[0] and all(r["most"] <= JUMP * r["percent"] for r in found[1])
    assert len(RANKS) == 6
    for r in found[1]:  # the link of a piste names its place in the area's own list
        p = read(r["key"])["peak"][r["nth"]]
        assert (p["run"], p["most"]) == (r["run"], r["most"])
    for l in LANGS:
        for x in topics(l, *found):
            t = PAGES[f"{l}/{RANKING[l]}/{x['at'][l]}/"]
            assert len(x["rows"]) >= TOP and t.count("<table") >= 5
            assert f'../../{slug(all_[x["first"]]["name"])}/' in t
        for name, by in ((v[1], v[2]) for v in RANKS.values() if v[2]):
            rows = next(x["rows"] for x in topics(l, *found) if x["name"] == say(l)(*name))
            assert [by(all_[k]) for k in rows] == sorted((by(all_[k]) for k in rows), reverse=True)
