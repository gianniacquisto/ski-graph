"""One plain page per ski area and language, for people who search for a piste map: docs/en/<area>/, docs/fr/<area>/ and so on in every language
of the app, a list of all of them in docs/en/, and ski touring pages where there are enough routes to fill one.

The English and French texts are here, as t(English, French). The others are in app/lang/pages/<language>.json, by English text, with their values by
name ({x}) and plurals as {n|lift|lifts}, in the order of CATEGORIES in langs.py. `python -m skigraph.langs` lists what is missing.

Everything on them comes from the same data as the map. They need no script, link to the map, and hold nothing the map contradicts.
"""
import html, json, math, re, shutil, unicodedata
from . import langs

TOURS = 5  # an area needs this many touring routes for a page about them, so that no page is nearly empty
FOLD = 60  # with more runs than this, each colour is folded away until it is tapped
NEAR = 6  # neighbours linked at the foot of each page
APART_M = 400  # pieces of one name farther apart than this are two pistes
SHORT_M = 60  # a named scrap shorter than this is not listed
LANGS = ("en", "fr", *langs.have())
# The parts of the addresses that change with the language, in this order: touring, rankings, and one for each of RANKS. Changing one breaks the links to it
WORDS = {"en": "touring rankings largest-ski-areas highest-ski-areas steepest-ski-runs longest-ski-runs biggest-vertical-drop best-ski-areas-for-beginners".split(),
         "fr": "ski-de-rando classements plus-grands-domaines-skiables stations-les-plus-hautes pistes-les-plus-raides plus-longues-descentes plus-grands-deniveles meilleures-stations-debutants".split(),
         **{l: langs.page_texts(l)["addresses"].split() for l in langs.have()}}
TOURING, RANKING, *AT = ({l: w[i] for l, w in WORDS.items()} for i in range(8))
PRIVACY = {"en": "privacy", "fr": "confidentialite"}  # the address of the privacy note, which the template links to as well. The other languages link to the English one
TOP = 20  # rows in each of them
LARGE = 50  # km of runs an area needs to be ranked for easy skiing: a tiny one can be all green
JUMP = 2.4  # a run whose steepest 100 m is more than this many times its average was most likely mapped across a cliff
# Each ranking: its address, its name, and what an area is ranked by (None leaves it out). The steepest pistes rank runs, not areas
RANKS = {
    "largest": (AT[0], ("Largest ski areas", "Plus grands domaines skiables"), lambda d: d["total"]),
    "highest": (AT[1], ("Highest ski areas", "Stations les plus hautes"), lambda d: d["high"]),
    "steepest": (AT[2], ("Steepest pistes", "Pistes les plus raides"), None),
    "longest": (AT[3], ("Longest descents", "Plus longues descentes"), lambda d: d["stats"]["long"]),
    "vertical": (AT[4], ("Biggest vertical drop", "Plus grands dénivelés"), lambda d: d["stats"]["span"]),
    "easy": (AT[5], ("Most easy skiing", "Ski facile et débutants"), lambda d: (d["stats"]["by"][1] + d["stats"]["by"][2]) / d["stats"]["km"] if d["total"] >= LARGE else None)}
CONTACT = "https://github.com/gianniacquisto/la-piste-du-dahu/issues"  # where the privacy note sends questions. The page is public, and the note says so
# Counts visits on every page, without cookies. count.js never sends the part of an address after "#", which is where a sent position is. What it collects is in privacy()
COUNTER = '<script data-goatcounter="https://lapistedudahu.goatcounter.com/count" id="gc" async src="https://gc.zgo.at/count.js"></script>'
REVISED = ("2 January 2027", "2 janvier 2027")  # of the privacy note: change it with the text
COLOURS = [("Other runs and snow parks", "Autres pistes et snowparks"), ("Green", "Vertes"), ("Blue", "Bleues"), ("Red", "Rouges"), ("Black", "Noires")]  # of several runs
ONE = [("ungraded", "non classée"), ("green", "verte"), ("blue", "bleue"), ("red", "rouge"), ("black", "noire")]  # of one
GRADES = [("beginner", "débutant"), ("easy", "facile"), ("intermediate", "intermédiaire"), ("advanced", "difficile"), ("expert", "expert"), ("freeride", "freeride"), ("extreme", "extrême")]
KIND = {"chair lift": "télésiège", "rope tow": "fil neige", "drag lift": "téléski", "platter": "téléski", "magic carpet": "tapis", "gondola": "télécabine",
        "funicular": "funiculaire", "lower": "inférieur", "upper": "supérieur"}
# How numbers are written: the decimal mark, the mark between thousands, and the number of digits from which it is used. As in the app, where the browser does it
COMMA = {"en": (".", ",", 4), "fr": (",", "\u202f", 4), **{l: (",", ".", 4) for l in "ca da de el hr nl pt ro".split()}, **{l: (",", ".", 5) for l in "es it sl".split()},
         **{l: (",", "\u00a0", 4) for l in "cs fi lt no sk sv".split()}, **{l: (",", "\u00a0", 5) for l in "bg et hu lv pl".split()}}
LOCALE = {"en": "en_GB", "ca": "ca_ES", "cs": "cs_CZ", "da": "da_DK", "el": "el_GR", "et": "et_EE", "no": "nb_NO", "sl": "sl_SI", "sv": "sv_SE"}  # where it is not the language twice
esc = lambda s: html.escape(str(s))


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s)) if not unicodedata.combining(c)).lower()


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", fold(name)).strip("-")


def say(l):
    """Text in language l, with its {values} filled in. One without a translation is in English."""
    if l in ("en", "fr"):
        return lambda en, fr, **v: (fr if l == "fr" else en).format(**v)
    T, form = langs.page_texts(l), lambda m, v: m[2].split("|")[langs.plural(l, v[m[1]])]
    return lambda en, fr, **v: re.sub(r"\{(\w+)\|([^}]*)\}", lambda m: form(m, v), T.get(en, en)).format(**v)


def num(v, l, digits=0):
    point, mark, least = COMMA[l]
    whole, _, rest = f"{v:,.{digits}f}".partition(".")
    return whole.replace(",", mark if len(whole.replace(",", "").strip("-")) >= least else "") + (point + rest if rest else "")


def km(m, l):
    return f"{num(m / 1000, l, 1)}\u00a0km" if m >= 995 else f"{num(round(m, -1), l)}\u00a0m"


def metres(m, l):
    return f"{num(m, l)}\u00a0m"


def percent(v, l):
    return num(v, l) + ("%" if l == "en" else langs.load(l)["%"].replace(" ", "\u00a0") if l != "fr" else "\u00a0%")


def clock(s, l):
    q = round(s / 300) * 5
    h, m = divmod(q, 60)
    if l != "en":
        return f"{h}\u00a0h\u00a0{m:02d}" if h and m else f"{h}\u00a0h" if h else f"{m}\u00a0min"
    return f"{h}\u00a0h\u00a0{m}\u00a0min" if h and m else f"{h}\u00a0h" if h else f"{m}\u00a0min"


def lift_name(s, l):
    if l == "en":
        return s
    if l == "fr":
        words = {**KIND, "Magic carpet": "Tapis roulant", "Rope tow": "Fil neige", "Drag lift": "Téléski"}
    else:
        words = langs.load(l)
    s = re.sub(r"^(Magic carpet|Rope tow|Drag lift)", lambda m: words.get(m[1]) or words.get(m[1].lower(), m[1]), s)
    return re.sub(r"\(([a-z ]+)\)", lambda m: f"({words.get(m[1], m[1])})", s)


def region(area, l):
    """What a group of areas is called. area: its English and French name."""
    return area[l == "fr"] if l in ("en", "fr") else langs.area(l, area[0])


def own(l):
    """What a language calls itself."""
    return {"en": "English", "fr": "Français"}.get(l) or langs.name(l)


def pieces(data, kind):
    """Edges of one name, put together where they touch or nearly do: [(name, edges)]. A name used in two villages is two rows."""
    E, N, by = data["edges"], data["nodes"], {}
    for e in E:
        if e["t"] == kind and e["n"]:
            by.setdefault(fold(e["n"]), []).append(e)
    out = []
    for es in by.values():
        groups = []
        for e in es:
            at = [N[e["u"]][:2], N[e["v"]][:2]]
            near = [g for g in groups if any(math.dist(a, b) <= APART_M for a in at for b in g[1])]
            new = ([e], at)
            for g in near:
                new = (new[0] + g[0], new[1] + g[1])
                groups.remove(g)
            groups.append(new)
        for g, _ in groups:
            names = {}
            for e in g:
                names[e["n"]] = names.get(e["n"], 0) + e["len"]
            out.append((max(names, key=lambda n: (names[n], n)), g))
    return out


def pistes(data):
    """Named runs as dicts: name, colour (the one most of it has), length with its variants, and height from top to bottom."""
    N, out = data["nodes"], []
    for name, es in pieces(data, "run"):
        rank = {}
        for e in es:
            rank[e["r"]] = rank.get(e["r"], 0) + e["len"]
        z = [N[e[k]][2] for e in es for k in "uv"]
        length = sum(e["len"] for e in es)
        if length >= SHORT_M:
            out.append(dict(name=name, level=max(rank, key=rank.get), len=length, top=max(z), fall=max(z) - min(z)))
    return sorted(out, key=lambda r: (r["level"], fold(r["name"]), -r["len"]))


def lifts(data):
    """Lifts by name: their length and climb, one way."""
    N, out = data["nodes"], []
    for name, es in pieces(data, "lift"):
        up = {frozenset((e["u"], e["v"])): e for e in sorted(es, key=lambda e: -e["drop"])}  # a cable car ridden both ways counts once, uphill
        z = [N[e[k]][2] for e in up.values() for k in "uv"]
        climb = max(z) - min(z)
        staged = sum(abs(e["drop"]) for e in up.values()) <= climb * 1.15  # stages in a row add up to the climb; lifts side by side add up to more
        out.append(dict(name=name, len=(sum if staged else max)(e["len"] for e in up.values()), low=min(z), top=max(z), up=climb))
    return sorted((r for r in out if r["len"]), key=lambda r: (-r["up"], fold(r["name"])))  # a few are mapped as a single point


def page(site, l, paths, title, about, body, picture, crumbs):
    """The frame around every page. paths: its address in each language, from the root of the site."""
    url, up = site + paths[l], "../" * paths[l].count("/")
    trail = {"@context": "https://schema.org", "@type": "BreadcrumbList",
             "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": site + p} for i, (n, p) in enumerate(crumbs)]}
    js = json.dumps(trail, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    alt = "".join(f'<link rel="alternate" hreflang="{x}" href="{site}{paths[x]}">' for x in paths) + f'<link rel="alternate" hreflang="x-default" href="{site}{paths["en"]}">'
    others = "".join(f'<a href="{up}{paths[x]}" hreflang="{x}" lang="{x}">{own(x)}</a>' for x in sorted(paths, key=lambda x: fold(own(x))) if x != l)
    note = f"{l}/{PRIVACY[l]}/" if l in PRIVACY else f"en/{PRIVACY['en']}/"
    foot = "" if paths[l] == note else f'<p class="note foot"><a href="{up}{note}">{say(l)("Privacy", "Confidentialité")}</a></p>\n'
    links = " › ".join(f'<a href="{up}{p}">{esc(n)}</a>' if i < len(crumbs) - 1 else f"<span>{esc(n)}</span>" for i, (n, p) in enumerate(crumbs))
    return f"""<!DOCTYPE html>
<html lang="{l}"><head><meta charset="utf-8">
<title>{esc(title)}</title>
<meta name="description" content="{esc(about)}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="canonical" href="{url}">{alt}
<meta property="og:type" content="website"><meta property="og:site_name" content="{esc(crumbs[0][0])}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(about)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{site}{picture}"><meta property="og:locale" content="{LOCALE.get(l, f"{l}_{l.upper()}")}">
<meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#ffd200">
<link rel="icon" href="{up}icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="{up}icon-180.png">
<link rel="stylesheet" href="{up}page.css">
<script src="{up}night.js"></script>
<script type="application/ld+json">{js}</script>
{COUNTER}</head>
<body><header><a class="name" href="{up}">{esc(crumbs[0][0])}</a><details class="lang"><summary>{own(l)}</summary><nav aria-label="Language">{others}</nav></details></header>
<main><nav class="crumbs">{links}</nav>
{body}
{foot}</main></body></html>
"""


def credits(l, camp=False):
    t, a = say(l), lambda url, name: f'<a href="{url}">{name}</a>'
    osm = a("https://www.openstreetmap.org/copyright", t("OpenStreetMap contributors", "les contributeurs d’OpenStreetMap"))
    out = t("Map data © {a}. Terrain: {b}.", "Données de carte © {a}. Relief : {b}.", a=osm, b=a("https://registry.opendata.aws/terrain-tiles/", "Terrain Tiles"))
    if camp:
        out += " " + t("Routes linked to Camptocamp: © {a}, {b}, simplified.", "Itinéraires liés à Camptocamp : © {a}, {b}, simplifiés.",
                       a=a("https://www.camptocamp.org", t("its contributors", "ses contributeurs")), b=a("https://creativecommons.org/licenses/by-sa/3.0/", "CC BY-SA 3.0"))
    return f'<p class="note">{out}</p>'


def table(heads, rows, name):
    th = "".join(f'<th scope="col">{h}</th>' for h in heads)
    return f'<div class="wide"><table aria-label="{esc(name)}"><thead><tr>{th}</tr></thead><tbody>' + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table></div>"


def facts(rows):
    return "<dl>" + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in rows) + "</dl>"


def between(k, all_):
    """The other areas, nearest first, without the linked area this one is part of or the resorts inside it."""
    a = all_[k]["at"]
    far = lambda b: math.hypot((b[0] - a[0]) * 111, (b[1] - a[1]) * 111 * math.cos(math.radians(a[0])))
    return sorted((far(d["at"]), x) for x, d in all_.items() if x != k and x != all_[k]["wider"] and d["wider"] != k)[:NEAR]


def neighbours(l, k, all_, end=""):
    t = say(l)
    items = "".join(f'<li><a href="../{slug(all_[x]["name"])}/">{esc(all_[x]["name"])}</a><span>{num(all_[x]["total"], l)}\u00a0km, {t("{x} away in a straight line", "{x} à vol d’oiseau", x=num(d, l) + chr(160) + "km")}</span></li>' for d, x in between(k, all_))
    return f'<h2>{t("Nearest ski areas", "Domaines les plus proches")}</h2><ul class="areas">{items}</ul><p><a href="../">{t("All ski maps", "Tous les plans des pistes")}</a></p>{end}'


def ranked(l, k, all_):
    """The rankings this area is in, with its place, or a link to all of them."""
    t, rows = say(l), []
    for at, name, by in RANKS.values():
        if by and not all_[k]["wider"] and by(all_[k]) is not None:
            place = 1 + sum(1 for d in all_.values() if not d["wider"] and (by(d) or 0) > by(all_[k]))
            if place <= TOP:
                rows.append(f'<li><a href="../{RANKING[l]}/{at[l]}/">{t(*name)}</a><span>{t("No. {n} in Europe on this map", "N° {n} en Europe sur cette carte", n=place)}</span></li>')
    every = f'<p><a href="../{RANKING[l]}/">{t("Ski area rankings", "Classements des stations")}</a></p>'
    return f'<h2>{t("In the rankings", "Dans les classements")}</h2><ul class="areas">{"".join(rows)}</ul>{every}' if rows else every


def picture(k, l, name, app):
    t = say(l)
    alt = t("3D ski map of {a} with its green, blue, red and black runs and its lifts", "Plan des pistes en 3D : {a}, pistes vertes, bleues, rouges et noires et remontées mécaniques", a=name)
    return (f'<a class="map" href="{app}"><img src="../../img/{k}.jpg" width="1200" height="630" alt="{esc(alt)}"></a>'
            f'<p><a class="go" href="{app}">{t("Open the interactive 3D map", "Ouvrir la carte 3D interactive")}</a></p>')


def listed(l, P, L):
    """Every named run by colour, then every lift."""
    t, n, out = say(l), len(P), []
    out.append(f"<h2>{t('All {n} named runs', 'Les {n} pistes nommées', n=n)}</h2>")
    for r in (1, 2, 3, 4, 0):
        rows = [x for x in P if x["level"] == r]
        if rows:
            head = f'<h3><i class="dot c{r}"></i>{t("{c}: {n}", "{c} : {n}", c=t(*COLOURS[r]), n=len(rows))}</h3>'
            body = table([t("Run", "Piste"), t("Length", "Longueur"), t("Drop", "Dénivelé"), t("Top", "Sommet")],
                         [[esc(x["name"]), km(x["len"], l), metres(x["fall"], l), metres(x["top"], l)] for x in rows], t(*COLOURS[r]))
            out.append(head + body if n <= FOLD else f"<details><summary>{head}</summary>{body}</details>")
    out.append(f'<p class="note">{t("Lengths include the variants of a run. Links without a name are on the map but not in this list.", "Les longueurs comprennent les variantes d’une piste. Les liaisons sans nom sont sur la carte mais pas dans cette liste.")}</p>')
    out.append(f"<h2>{t('Lifts', 'Remontées mécaniques')}</h2>" + table(
        [t("Lift", "Remontée"), t("Climb", "Dénivelé"), t("Length", "Longueur"), t("Top", "Sommet")],
        [[esc(lift_name(x["name"], l)), metres(x["up"], l), km(x["len"], l), metres(x["top"], l)] for x in L], t("Lifts", "Remontées mécaniques")))
    return out


def ski(k, l, d, all_, site, brand):
    from .parts import PARTS  # which itself needs this file
    t = say(l)
    name, E, S = d["name"], d["edges"], all_[k]["stats"]
    app = lambda q="winter": f"../../#{'-'.join(x for x in (k, q, l) if x)}"  # a page about pistes opens them in summer too
    P, L = pistes(d), lifts(d)
    n, total = len(P), d["total"]
    by = S["by"]
    places = [p[2] for p in d["places"] if fold(p[2]) not in fold(name)]
    title = t("{a} ski map in 3D: {n} pistes, {m} lifts", "Plan des pistes {a} en 3D : {n} pistes, {m} remontées", a=name, n=n, m=d["nlifts"])
    if len(title) > 65:  # search engines cut long titles
        title = title.rsplit(",", 1)[0]
    about = t("Ski map of {a} in 3D, with every piste and lift: {x} km of runs, {m} lifts, {lo} to {hi} m. Colour, length and drop of each run, the steepest ones, and the way from A to B.",
              "Plan des pistes {a}, interactif et en 3D : {x} km, {m} remontées, de {lo} à {hi} m. Chaque piste avec sa couleur, sa longueur et son dénivelé, les plus raides et l’itinéraire de A à B.",
              a=name, x=num(total, l), m=d["nlifts"], lo=num(d["low"], l), hi=num(d["high"], l))
    out = [f"<h1>{t('{a} ski map', 'Plan des pistes {a}', a=esc(name))}</h1>"]
    lead = t("The {a} piste map in 3D: turn it, zoom in on any run or lift, and ask it for directions.", "{a} : toutes les pistes et remontées sur une carte 3D à tourner et à zoomer, qui donne aussi l’itinéraire d’un point à un autre.", a=esc(name))
    if places:
        last = f" {t('and', 'et')} " if len(places) > 1 else ""
        lead += " " + t("On the map: {x}.", "Sur la carte : {x}.", x=esc(", ".join(places[:-1])) + last + esc(places[-1]))
    out.append(f"<p>{lead}</p>")
    link = lambda x: f'<a href="../{slug(x)}/">{esc(x)}</a>'
    if d["wider"]:
        out.append(f'<p>{t("Part of the linked area {x}.", "Fait partie du domaine relié {x}.", x=link(all_[d["wider"]]["name"]))}</p>')
    for o in all_.values():
        if o["wider"] == k:
            out.append(f'<p>{t("One of its resorts also has a map of its own: {x}.", "Une de ses stations a aussi son propre plan : {x}.", x=link(o["name"]))}</p>')
    if k in PARTS:
        out.append(f'<p>{t("Maps of its resorts: {x}.", "Les plans de ses stations : {x}.", x=", ".join(link(x) for x in PARTS[k]))}</p>')
    out.append(picture(k, l, name, app()))
    out.append(facts([(t("of runs", "de pistes"), f"{num(total, l, 1)}\u00a0km"), (t("lifts", "remontées"), d["nlifts"]),
                      (t("highest point", "point culminant"), metres(d["high"], l)), (t("lowest point", "point le plus bas"), metres(d["low"], l))]))
    out.append(f'<p class="note">{t("Measured on OpenStreetMap, where some runs are missing, so these can differ from the official figures. For what is open today, see the resort’s own site.", "Mesuré sur OpenStreetMap, où il manque des pistes : ces chiffres peuvent différer des chiffres officiels. Pour les ouvertures du jour, voyez le site de la station.")}</p>')
    out.append(f'<p class="note">{t("Something missing or wrong? The map comes from OpenStreetMap, where anyone can correct it. Corrections appear here after our next map update.", "Une erreur ou un manque ? La carte vient d’OpenStreetMap, que chacun peut corriger. Les corrections apparaissent ici après notre prochaine mise à jour de la carte.")} '
               f'<a href="https://www.openstreetmap.org/note/new#map=15/{d["at"][0]:.5f}/{d["at"][1]:.5f}">{t("Tell OpenStreetMap", "Signaler à OpenStreetMap")}</a></p>')

    # What sets this area apart, all worked out from its own runs
    names = [E[i]["n"] for i in d["longest"] if E[i]["n"]]
    easy = by[1] + by[2]
    gentle = sum(1 for r in d["easiest"] if r["level"] and r["level"] <= 2)
    peak, lap = d["peak"][0] if d["peak"] else None, d["laps"][0]
    known = [(t("Easy skiing", "Ski facile"),
              t("{x} of green and blue runs, {y} of the total. From {n} of the {m} lifts you can ski back down without leaving green and blue.",
                "{x} de pistes vertes et bleues, soit {y} du total. On redescend de {n} remontées sur {m} sans quitter les vertes et les bleues.",
                x=km(easy, l), y=percent(100 * easy / S["km"], l), n=gentle, m=d["nlifts"]), app())]
    if names:
        way = dict(x=km(S["long"], l), y=metres(S["fall"], l), a=esc(names[0]), b=esc(names[-1]))
        known.append((t("Longest descent without a lift", "Plus longue descente sans remontée"),
                      t("{x} and {y} of drop, from {a} to {b}.", "{x} et {y} de dénivelé, de « {a} » à « {b} ».", **way) if fold(names[0]) != fold(names[-1]) else
                      t("{x} and {y} of drop, starting and finishing on {a}.", "{x} et {y} de dénivelé, au départ et à l’arrivée sur « {a} ».", **way), app("longest")))
    if peak:
        known.append((t("Steepest piste", "Piste la plus raide"),
                      t("{a} ({c}), with about {x} over its steepest 100 m.", "{a} ({c}), environ {x} sur ses 100 m les plus raides.", a=esc(peak["run"]), c=t(*ONE[peak["level"]]), x=percent(peak["most"], l)), app("steep-peak0")))
    known.append((t("Most vertical", "Le plus de dénivelé"),
                  t("The {a} lift: {x} of climb and about {y} skied per hour without queues.", "La remontée {a} : {x} de montée et environ {y} skiés par heure sans file d’attente.",
                    a=esc(lift_name(lap["lift"], l)), x=metres(lap["vertical"], l), y=metres(lap["per_hour"], l)), app()))
    known.append((t("Skiing every run", "Skier toutes les pistes"), t("About {n} hours, lifts included.", "Environ {n} heures, remontées comprises.", n=num(S["tour"] / 3600, l)), app("tour")))
    out.append(f"<h2>{t('What the map shows', 'Ce que montre la carte')}</h2><ul class=\"known\">" + "".join(f'<li><a href="{q}">{a}</a><span>{b}</span></li>' for a, b, q in known) + "</ul>")

    if d["picks"]:
        p = d["picks"]
        out.append(f"<h2>{t('Runs that guides recommend', 'Les pistes conseillées par les guides')}</h2><ol>" + "".join(f"<li><strong>{esc(lift_name(s[0], l))}</strong><span>{esc(s[2 if l == "fr" else 1])}</span></li>" for s in p["stops"]) + "</ol>"
                   + f"<p>{esc(p['tip'][l == "fr"])}</p><p class=\"note\">{t('Sources: ', 'Sources : ')}" + ", ".join(f'<a href="{esc(u)}">{esc(s)}</a>' for s, u in p["sources"]) + f'. <a href="{app("best")}">{t("See this day on the map", "Voir cette journée sur la carte")}</a>.</p>')

    out += listed(l, P, L)

    more = []
    if len(d["tours"]) >= TOURS:
        more.append(f'<li><a href="{TOURING[l]}/">{t("Ski touring", "Ski de rando")}, {esc(name)}</a><span>{t("{n} routes with length, climb and time", "{n} itinéraires avec longueur, dénivelé et temps", n=len(d["tours"]))}</span></li>')
    s = all_[k]["summer"]
    if s:
        more.append(f'<li><a href="{app("summer")}">{t("Hiking map", "Carte de randonnée")}, {esc(name)}</a><span>{t("{x} of paths", "{x} de sentiers", x=num(s["km"], l) + chr(160) + "km")}</span></li>')
    if more:
        out.append(f"<h2>{t('Beyond the pistes', 'Au-delà des pistes')}</h2><ul class=\"areas\">{''.join(more)}</ul>")
    if d["note"]:
        out.append(f"<h2>{t('About this map', 'À propos de ce plan')}</h2><p{'' if l in ('en', 'fr') else ' lang="en"'}>{esc(d['note'][l == 'fr'])}</p>")
    out.append(ranked(l, k, all_))
    out.append(neighbours(l, k, all_, credits(l)))
    crumbs = [(brand, ""), (t("Ski maps", "Plans des pistes"), f"{l}/"), (name, f"{l}/{slug(name)}/")]
    return page(site, l, {x: f"{x}/{slug(name)}/" for x in LANGS}, title, about, "\n".join(out), f"img/{k}.jpg", crumbs)


def touring(k, l, d, all_, site, brand):
    t = say(l)
    name, T, s = d["name"], d["tours"], slug(d["name"])
    app = f"../../../#{k}-touring-{l}"
    n = len(T)
    ups = [max(x["up"], x["down"]) for x in T]
    title = t("{a} ski touring: {n} routes on a 3D map, with GPX", "Ski de rando {a} : {n} itinéraires sur carte 3D, avec GPX", a=name, n=n)
    about = t("{n} ski touring routes around {a}, with length, climb, time up and the stretches at 30° or more. 3D map, height profile and GPX file for each.",
              "{n} itinéraires de ski de randonnée autour du domaine {a} : longueur, dénivelé, temps de montée et passages à 30° ou plus. Carte 3D, profil et trace GPX pour chacun.", n=n, a=name)

    def called(x):
        if x["place"] == 3:
            return t("Climb to {a}", "Montée : {a}", a=x["name"])
        return t("Route to {a}", "Itinéraire : {a}", a=x["name"]) if x["place"] == 1 else t("Route near {a}", "Itinéraire près de : {a}", a=x["name"]) if x["place"] else x["name"]

    def row(x):
        down = not x["trip"] and x["down"] > x["up"] * 1.2
        sub = [t("beside {x}", "le long de : {x}", x=", ".join(x["beside"])) if x.get("beside") else "", t("waymarked", "balisé") if x["marked"] else "", t("side branch", "variante") if x["fork"] else "", t("mapped downhill", "tracé à la descente") if down else "", t("there and back", "aller-retour") if x["trip"] else "",
               t("ski rating {x}", "cotation ski {x}", x=x["rating"]) if x["rating"] else "", t(*GRADES[x["grade"] - 1]) if x["grade"] else ""]
        label = esc(called(x))
        if x["camp"] and x["web"]:
            label = f'<a href="{esc(x["web"])}">{label}</a>'
        else:
            label = f"<strong>{label}</strong>"
        size = [t("{x} down", "{x} de descente", x=metres(x["down"], l)) if down else t("{x} up", "{x} de montée", x=metres(x["up"], l)), km(x["len"], l)]
        if not down:
            size.append(t("about {x} to climb", "environ {x} pour monter", x=clock(x["time"], l)))
        if x["steep"]:
            size.append(t("{x} at 30° or more", "{x} à 30° ou plus", x=km(x["steep"], l)))
        sub = ", ".join(v for v in sub if v)
        return f"<li>{label}<span>{', '.join(size)}</span>" + (f"<small>{esc(sub)}</small>" if sub else "") + "</li>"

    out = [f"<h1>{t('Ski touring, {a}', 'Ski de rando {a}', a=esc(name))}</h1>",
           f"<p>{t('{n} ski touring routes around the ski area, with climbs or descents of {x} to {y}. Each opens on the 3D map with its height profile, its steep stretches in red and a GPX file.', '{n} itinéraires de ski de randonnée autour du domaine, de {x} à {y} de dénivelé. Chacun s’ouvre sur la carte 3D avec son profil, ses passages raides en rouge et une trace GPX.', n=n, x=metres(min(ups), l), y=metres(max(ups), l))}</p>",
           picture(k, l, name, app).replace("../../img", "../../../img"),
           f'<div class="warn"><strong>{t("This is not a safety check", "Ceci n’évalue pas le danger")}</strong><p>{t("This page does not know today’s snow or avalanche risk, or whether the resort allows climbing on skis. Steepness comes from terrain data that misses short steep pitches, and slopes above a route are not looked at. Climbs beside the pistes are worked out from the piste map: many resorts only allow climbing on marked routes or at set hours, and some forbid it, so ask first. Read the avalanche bulletin first, and carry a transceiver, shovel and probe.", "Cette page ne connaît ni la neige ni le risque d’avalanche du jour, ni les règles de la station pour la montée à ski. La pente vient d’un relief qui ignore les passages raides courts, et les versants au-dessus de l’itinéraire ne sont pas examinés. Les montées le long des pistes sont calculées d’après le plan des pistes : beaucoup de stations n’autorisent la montée que sur des itinéraires balisés ou à certaines heures, et certaines l’interdisent. Renseignez-vous avant. Lisez d’abord le bulletin d’avalanche et emportez DVA, pelle et sonde.")}</p><a href="https://www.avalanches.org/">{t("Find today’s avalanche bulletin", "Trouver le bulletin d’avalanche du jour")}</a></div>',
           f"<h2>{t('The routes', 'Les itinéraires')}</h2>",
           f"<ul>{''.join(row(x) for x in T)}</ul>",
           f'<p class="note">{t("Time up follows Munter’s rule at an ordinary pace, without breaks.", "Le temps de montée suit la règle de Munter, à allure moyenne et sans les pauses.")}</p>',
           f'<p><a href="../">{t("{a} ski map", "Plan des pistes {a}", a=esc(name))}</a></p>']
    near = [(m, x) for m, x in sorted((math.hypot((o["at"][0] - d["at"][0]) * 111, (o["at"][1] - d["at"][1]) * 111 * math.cos(math.radians(d["at"][0]))), x) for x, o in all_.items() if x != k and o["ntours"] >= TOURS)][:NEAR]
    out.append(f"<h2>{t('Ski touring nearby', 'Ski de rando à proximité')}</h2><ul class=\"areas\">" + "".join(f'<li><a href="../../{slug(all_[x]["name"])}/{TOURING[l]}/">{esc(all_[x]["name"])}</a><span>{t("{n} routes", "{n} itinéraires", n=all_[x]["ntours"])}, {t("{x} away in a straight line", "{x} à vol d’oiseau", x=num(m, l) + chr(160) + "km")}</span></li>' for m, x in near) + "</ul>")
    out.append(credits(l, any(x["camp"] for x in T)))
    crumbs = [(brand, ""), (t("Ski maps", "Plans des pistes"), f"{l}/"), (name, f"{l}/{s}/"), (t("Ski touring", "Ski de rando"), f"{l}/{s}/{TOURING[l]}/")]
    return page(site, l, {x: f"{x}/{s}/{TOURING[x]}/" for x in LANGS}, title, about, "\n".join(out), f"img/{k}.jpg", crumbs)


def index(l, all_, site, brand):
    from .parts import PARTS
    t, n = say(l), len(all_)
    title = t("Ski maps in 3D: {n} resorts in Europe", "Plans des pistes en 3D : {n} stations en Europe", n=n)
    about = t("3D piste maps of {n} ski resorts and areas in the Alps, the Pyrenees and the rest of Europe, with every run and lift: length, drop, colours, steepest pistes and ski touring routes.",
              "Les plans des pistes en 3D de {n} stations et domaines des Alpes, des Pyrénées et du reste de l’Europe, avec chaque piste et remontée : longueur, dénivelé, couleurs, pistes les plus raides et itinéraires de ski de rando.", n=n)
    regions = {}
    for k, d in all_.items():
        regions.setdefault(region(d["area"], l), []).append(k)
    out = [f"<h1>{t('Ski maps in 3D', 'Plans des pistes en 3D')}</h1>", f"<p>{about}</p>", f'<p><a class="go" href="../#map-{l}">{t("See them all on one map", "Les voir sur une seule carte")}</a></p>',
           f'<p><a href="{RANKING[l]}/">{t("Rankings: largest, highest, steepest and more", "Classements : les plus grands, les plus hauts, les plus raides")}</a></p>']
    for r, ks in regions.items():
        items = ""
        for k in sorted(ks, key=lambda k: -all_[k]["total"]):
            d, s = all_[k], slug(all_[k]["name"])
            tour = f', <a href="{s}/{TOURING[l]}/">{t("ski touring", "ski de rando")}</a>' if d["ntours"] >= TOURS else ""
            inside = "<span>" + ", ".join(f'<a href="{slug(x)}/">{esc(x)}</a>' for x in PARTS[k]) + "</span>" if k in PARTS else ""
            items += f'<li><a href="{s}/">{esc(d["name"])}</a><span>{num(d["total"], l)}\u00a0km, {t("{n} lifts, {lo} to {hi}", "{n} remontées, {lo} à {hi}", n=d["stats"]["lifts"], lo=num(d["low"], l), hi=metres(d["high"], l))}{tour}</span>{inside}</li>'
        out.append(f'<h2>{esc(r)}</h2><ul class="areas">{items}</ul>')
    out.append(f'<p class="note">{t("Lengths are measured on OpenStreetMap, where some runs are missing, so they can be below the official figures.", "Les longueurs sont mesurées sur OpenStreetMap, où il manque des pistes : elles peuvent être inférieures aux chiffres officiels.")}</p>' + credits(l))
    return page(site, l, {x: f"{x}/" for x in LANGS}, title, about, "\n".join(out), "share.jpg", [(brand, ""), (t("Ski maps", "Plans des pistes"), f"{l}/")])


def privacy(l, site, brand):
    """What the app keeps on the device and which other sites it contacts. It has to match app/template.html: whoever changes either there changes this."""
    tell = say(l)  # not t, as this is not translated any further
    a = lambda url, name: f'<a href="{url}">{name}</a>'
    rows = lambda *r: '<ul class="plain">' + "".join(f"<li><strong>{h}</strong><span>{b}</span></li>" for h, b in r) + "</ul>"
    title = tell("Privacy: what {a} keeps and who it contacts", "Confidentialité : ce que {a} garde et qui il contacte", a=brand)
    about = tell("No account, no cookies and no adverts. How visits are counted, what the app keeps on your device, how it uses your location and which services it contacts.",
              "Ni compte, ni cookies, ni publicité. Comment les visites sont comptées, ce que l’application garde sur votre appareil, l’usage de votre position et les services contactés.")
    out = [f"<h1>{tell('Privacy', 'Confidentialité')}</h1>",
           f"<p>{tell('There is no account, no cookie and no advert here. Visits are counted, without following anyone. Your settings stay on your device, and your location only leaves it in a link you choose to send. We have no server of our own and see only totals.', 'Ici, ni compte, ni cookie, ni publicité. Les visites sont comptées, sans suivre personne. Vos réglages restent sur votre appareil, et votre position n’en sort que dans un lien que vous choisissez d’envoyer. Nous n’avons pas de serveur et ne voyons que des totaux.')}</p>",
           f"<h2>{tell('Kept on your device', 'Gardé sur votre appareil')}</h2>",
           rows((tell("Your choices", "Vos choix"), tell("Language, text size, piste colours, whether simulated skiers are shown, whether closed pistes are avoided, the colours you ski, whether you ski or snowboard and avoid drag lifts, your level, units, your favourite ski areas and routes, whether your location is shown, that you have been here before and which hints you have seen.", "Langue, taille du texte, couleurs des pistes, affichage ou non des skieurs simulés, pistes fermées évitées ou non, niveaux que vous skiez, ski ou snowboard, téléskis à éviter ou non, votre niveau, unités, vos domaines et itinéraires favoris, affichage ou non de votre position, le fait que vous êtes déjà venu et les conseils déjà vus.")),
                (tell("The daily dahu", "Le dahu du jour"), tell("Your choices in the puzzle of the day, your last score and how many days in a row you solved it.", "Vos choix dans l’énigme du jour, votre dernier score et le nombre de jours de suite où vous l’avez résolue.")),
                (tell("Your way home", "Votre retour"), tell("For each ski area where you set it: the place you sleep, when the lifts close and the day of the countdown. Also whether steps are read aloud.", "Pour chaque domaine où vous l’indiquez : le lieu où vous dormez, l’heure de fermeture des remontées et le jour du compte à rebours. Et si les étapes sont lues à voix haute.")),
                (tell("The last weather forecasts", "Les dernières prévisions météo"), tell("For up to six areas you opened, so there is something to read without signal.", "Pour six domaines ouverts au plus, afin d’avoir de quoi lire sans réseau.")),
                (tell("Areas you save for offline", "Les domaines enregistrés hors connexion"), tell("The maps, the page and its fonts, only if you ask for it. “Remove” in the area deletes them.", "Les cartes, la page et ses polices, seulement si vous le demandez. « Supprimer » dans le domaine les efface."))),
           f"<p>{tell('None of this is sent to us or anyone else. Clearing this site’s data in your browser deletes all of it.', 'Rien de tout cela n’est envoyé, ni à nous ni à d’autres. Effacer les données de ce site dans votre navigateur supprime tout.')}</p>",
           f"<h2>{tell('Your location', 'Votre position')}</h2>",
           f"<p>{tell('It is used only if you ask for it and your browser allows it: to show you on the map, start a route from where you are or find what is closest. The position is worked with on your device, also to tell day from night, and is neither stored nor sent by the app. Your choice is remembered for the next visit; the location button on the map turns it off when you tap it again.', 'Elle ne sert que si vous le demandez et que votre navigateur l’autorise : vous montrer sur la carte, partir de là où vous êtes ou trouver le plus proche. L’application la traite sur votre appareil, aussi pour distinguer le jour de la nuit, sans la conserver ni l’envoyer. Votre choix est retenu pour la visite suivante ; touchez à nouveau le bouton de position sur la carte pour la désactiver.')}</p>",
           f"<p>{tell('“Send my position”, under Meet friends, is the one exception, and only when you tap it. It makes a link with your position to about 10 metres, the time, the hardest colour you ski, your level and whether you snowboard. You choose the app and the person it goes to, and that app’s own rules apply. The link never reaches us: browsers do not send that part of an address to websites. Your friend’s phone does the rest. Steps are read aloud only by voices that are on your device.', '« Envoyer ma position », sous Se retrouver, est la seule exception, et seulement quand vous la touchez. Elle crée un lien avec votre position à 10 mètres près environ, l’heure, la couleur la plus difficile que vous skiez, votre niveau et si vous êtes en snowboard. Vous choisissez l’application et la personne, et les règles de cette application s’appliquent. Ce lien ne nous parvient jamais : les navigateurs n’envoient pas cette partie d’une adresse aux sites. Le téléphone de votre ami fait le reste. Les étapes ne sont lues que par des voix présentes sur votre appareil.')}</p>",
           f"<h2>{tell('Counting visits', 'Le comptage des visites')}</h2>",
           f"<p>{tell('Every page here tells {g} that it was opened, and the map also which ski area you open. It receives the page or area, the site you came from, the width of your screen, and your internet (IP) address and browser details as with any request. It never receives the part of an address after “#”, or your location. It keeps totals: how often each page was visited, from which sites, browsers, systems, languages, screen widths and places such as your country. It says it does not store IP addresses and sets no cookie; to count a visit once, it holds your address and browser in memory for up to 8 hours. It is run from Ireland, with its data in Germany and Finland.', 'Chaque page signale à {g} qu’elle a été ouverte, et la carte aussi le domaine que vous ouvrez. Il reçoit la page ou le domaine, le site d’où vous venez, la largeur de votre écran, ainsi que votre adresse internet (IP) et des détails sur votre navigateur comme pour toute demande. Il ne reçoit jamais la partie d’une adresse après « # », ni votre position. Il conserve des totaux : le nombre de visites de chaque page, les sites d’origine, navigateurs, systèmes, langues, largeurs d’écran et lieux comme votre pays. Il indique ne pas enregistrer les adresses IP et ne dépose aucun cookie ; pour ne compter une visite qu’une fois, il garde votre adresse et votre navigateur en mémoire pendant 8 heures au plus. Il est géré depuis l’Irlande, avec ses données en Allemagne et en Finlande.', g=a('https://www.goatcounter.com/help/privacy', 'GoatCounter'))}</p>",
           f"<p>{tell('To not be counted on this device, add {x} to the end of this page’s address and reload it. Doing it again turns counting back on. The choice is kept on your device. Blockers of trackers stop it too.', 'Pour ne pas être compté sur cet appareil, ajoutez {x} à la fin de l’adresse de cette page et rechargez-la. Recommencer réactive le comptage. Ce choix est gardé sur votre appareil. Les bloqueurs de traceurs l’empêchent aussi.', x='<code>#toggle-goatcounter</code>')}</p>",
           f"<h2>{tell('Services the app contacts', 'Les services contactés')}</h2>",
           f"<p>{tell('To answer, each of them receives your internet (IP) address, some details of your browser and the address of this site, as with any web page.', 'Pour répondre, chacun reçoit votre adresse internet (IP), quelques détails sur votre navigateur et l’adresse de ce site, comme pour toute page web.')}</p>",
           rows((a("https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement", "GitHub Pages"), tell("Hosts this site, so it receives every request for a page, map or font. GitHub, a company in the United States, says it logs visitors’ IP addresses for security. We cannot see those logs.", "Héberge ce site et reçoit donc chaque demande de page, de carte ou de police. GitHub, société américaine, indique enregistrer l’adresse IP des visiteurs pour des raisons de sécurité. Nous n’avons pas accès à ces journaux.")),
                (a("https://liftradar.eu/privacy", "LiftRadar"), tell("Tells which lifts and pistes are open today, asked when you open an area. It can see which area.", "Indique les remontées et pistes ouvertes du jour, à l’ouverture d’un domaine. Il peut voir lequel.")),
                (a("https://open-meteo.com/en/terms", "Open-Meteo"), tell("Gives the weather, asked when you open an area. It receives the position of the area, never yours, and says it deletes its logs after 90 days.", "Donne la météo, à l’ouverture d’un domaine. Il reçoit la position du domaine, jamais la vôtre, et indique effacer ses journaux après 90 jours."))),
           f"<p>{tell('The snow forecast on the map of all areas is one file, the same for everybody, kept at GitHub (raw.githubusercontent.com), so Open-Meteo learns nothing about you from it. These plain pages contact GitHub Pages and GoatCounter only.', 'La neige prévue sur la carte de tous les domaines est un seul fichier, le même pour tous, conservé chez GitHub (raw.githubusercontent.com) : Open-Meteo n’en apprend rien sur vous. Les pages simples comme celle-ci ne contactent que GitHub Pages et GoatCounter.')}</p>",
           f"<h2>{tell('Links to other sites', 'Les liens vers d’autres sites')}</h2>",
           f"<p>{tell('Google Maps, Buy Me a Coffee, restaurants, resorts and others are plain links: nothing is loaded from them until you tap. Their own rules then apply. A Google Maps link holds the place you picked, not where you are.', 'Google Maps, Buy Me a Coffee, restaurants, stations et autres sont de simples liens : rien n’est chargé depuis ces sites avant que vous ne touchiez le lien. Leurs propres règles s’appliquent alors. Un lien Google Maps contient le lieu choisi, pas celui où vous êtes.')}</p>",
           f"<h2>{tell('Your rights', 'Vos droits')}</h2>",
           f"<p>{tell('The requests above are needed to show you the site and the information you open, and visits are counted to see what is used; the legal basis is our legitimate interest in providing and improving it (Article 6(1)(f) GDPR). As we hold no data about you, we have nothing to show, correct or delete, but you can ask, and you can turn to the services above for what they log. You can also complain to your data protection authority, in France the {x}.', 'Les demandes ci-dessus sont nécessaires pour afficher le site et les informations que vous ouvrez, et les visites sont comptées pour voir ce qui sert ; la base légale est notre intérêt légitime à fournir et améliorer le site (article 6, paragraphe 1, point f du RGPD). Comme nous ne détenons aucune donnée sur vous, nous n’avons rien à montrer, corriger ou effacer, mais vous pouvez nous interroger, et vous adresser à ces services pour ce qu’ils enregistrent. Vous pouvez aussi saisir votre autorité de protection des données, en France la {x}.', x=a('https://www.cnil.fr/', 'CNIL'))}</p>",
           f"<h2>{tell('Contact', 'Contact')}</h2>",
           f"<p>{tell('This app is made by one person, gianniacquisto on GitHub. Questions are welcome on {x}.', 'Cette application est l’œuvre d’une seule personne, gianniacquisto sur GitHub. Posez vos questions sur {x}.', x=a(CONTACT, tell('its GitHub page', 'sa page GitHub')))} {tell('Messages there are public, so leave out anything private.', 'Les messages y sont publics : n’y mettez rien de privé.')}</p>",
           f'<p class="note">{tell("Last changed on {x}.", "Dernière modification : {x}.", x=tell(*REVISED))}</p>']
    crumbs = [(brand, ""), (tell("Privacy", "Confidentialité"), f"{l}/{PRIVACY[l]}/")]
    return page(site, l, {x: f"{x}/{PRIVACY[x]}/" for x in PRIVACY}, title, about, "\n".join(out), "share.jpg", crumbs)


def write(docs, site, brand, summaries, read):
    """Every page, made again from the areas' files. read(key) gives the full data of one. Returns the addresses for the sitemap."""
    for l in LANGS:
        shutil.rmtree(docs / l, ignore_errors=True)
    urls = ["", *(f"{l}/" for l in LANGS)]
    for k in summaries:
        d = read(k)
        s = slug(d["name"])
        for l in LANGS:
            home = docs / l / s
            home.mkdir(parents=True)
            (home / "index.html").write_text(ski(k, l, d, summaries, site, brand))
            urls.append(f"{l}/{s}/")
            if len(d["tours"]) >= TOURS:
                (home / TOURING[l]).mkdir()
                (home / TOURING[l] / "index.html").write_text(touring(k, l, d, summaries, site, brand))
                urls.append(f"{l}/{s}/{TOURING[l]}/")
    for l in LANGS:
        (docs / l / "index.html").write_text(index(l, summaries, site, brand))
    for l in PRIVACY:
        (docs / l / PRIVACY[l]).mkdir()
        (docs / l / PRIVACY[l] / "index.html").write_text(privacy(l, site, brand))
        urls.append(f"{l}/{PRIVACY[l]}/")
    return urls
