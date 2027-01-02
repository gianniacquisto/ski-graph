"""Build every resort, run the analyses and write docs/index.html, plus one file of pistes per resort in docs/winter/ and one of footpaths in docs/summer/.

    python -m skigraph.export [resort ...]     # with names, only those are built again; the others are read back from docs/
"""
import hashlib, html, json, math, shutil, sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt
from .analyze import *
from .build import DRAG, build
from .copernicus import AREAS as COPERNICUS
from .fetch import AROUND_ZOOM, DATA, REGION, REGION_ZOOM, around, extent
from .resorts import RESORTS
from .terrain import Terrain
from . import amenities, fixes, ground, langs, live, pages, parts, peaks, places, prints, ranks, snow, tours, trails, trails_fetch, villages

NAME = "La Piste du Dahu"
SITE = "https://lapistedudahu.eu/"  # the public address, with a slash at the end. Change it here only, then export
COFFEE = "https://buymeacoffee.com/gianniacquisto"  # the whole https address of the author's Buy Me a Coffee page. Empty: the app shows no button

APP = Path(__file__).resolve().parent.parent / "app"
DOCS = APP.parent / "docs"
CELLS = 24000  # terrain samples per map: more looks sharper but turns slower
FAR_CELLS = 9000  # the same for the mountains around it, which only fill the background
REGION_STEP = 8500  # metres between terrain samples on the map of all areas
CONE, MIDDLE = (42, 62), (50, 12)  # its projection: the latitudes shown at true scale, and the middle
FADE = 180000  # metres past the countries over which it fades out
SUMMER = True  # True puts the summer maps in the page; without them no area has a Hike tab
PICKS = False  # True puts the days that guides recommend (`picks` in resorts.py) in the page and in the pages for search engines
CITIES = {"Toulouse": (43.60, 1.44), "Bordeaux": (44.84, -.58), "Lyon": (45.76, 4.84), "Marseille": (43.30, 5.37),
          "Grenoble": (45.19, 5.72), "Genève": (46.20, 6.14), "Torino": (45.07, 7.69), "Montpellier": (43.61, 3.88),
          "Milano": (45.46, 9.19), "Zürich": (47.37, 8.54), "Bern": (46.95, 7.45), "Innsbruck": (47.27, 11.39), "Salzburg": (47.80, 13.04), "Venezia": (45.44, 12.33),
          "London": (51.51, -.13), "Edinburgh": (55.95, -3.19), "Berlin": (52.52, 13.40), "München": (48.14, 11.58), "Hamburg": (53.55, 9.99), "Praha": (50.08, 14.43),
          "Warszawa": (52.23, 21.01), "Kraków": (50.06, 19.94), "Budapest": (47.50, 19.04), "Ljubljana": (46.06, 14.51), "Beograd": (44.79, 20.45), "Sarajevo": (43.86, 18.41),
          "Sofia": (42.70, 23.32), "București": (44.43, 26.10), "Athina": (37.98, 23.73), "Oslo": (59.91, 10.75), "Stockholm": (59.33, 18.07), "Helsinki": (60.17, 24.94), "København": (55.68, 12.57),
          "Paris": (48.86, 2.35), "Wien": (48.21, 16.37), "Madrid": (40.42, -3.70), "Barcelona": (41.39, 2.17), "Roma": (41.90, 12.50), "Napoli": (40.85, 14.27)}


def grid(z, bbox, lat0, lon0, kx, ky, least, smooth=0, cells=CELLS):
    """Heights on a regular metric grid covering bbox, small enough to redraw while turning."""
    s, w, n, e = bbox
    x0, y0, x1, y1 = (w - lon0) * kx, (s - lat0) * ky, (e - lon0) * kx, (n - lat0) * ky
    step = max(least, math.ceil(math.sqrt((x1 - x0) * (y1 - y0) / cells)))
    nx_, ny_ = int((x1 - x0) // step), int((y1 - y0) // step)
    at = lambda i, j: z(lat0 + (y0 + j * step) / ky, lon0 + (x0 + i * step) / kx)
    around = [(a * smooth, b * smooth) for a in (-1, 0, 1) for b in (-1, 0, 1)] if smooth else [(0, 0)]
    cap = lambda v, m: min(max(v, .5), m - 1.5)
    val = lambda i, j: round(max(0, sum(at(cap(i + a, nx_), cap(j + b, ny_)) for a, b in around) / len(around)))
    if not smooth:
        val = lambda i, j: round(at(i, j))
    return dict(x=round(x0), y=round(y0), step=step, w=nx_, h=ny_, z=[val(i, j) for j in range(ny_) for i in range(nx_)])


def far(key, lat0, lon0, kx, ky):
    b = around(key)
    return grid(Terrain([v + d for v, d in zip(b, (-.01, -.01, .01, .01))], AROUND_ZOOM), b, lat0, lon0, kx, ky, 100, smooth=.3, cells=FAR_CELLS)


def payload(key):
    G = build(key)
    cfg = RESORTS[key]
    base = base_of(G)
    lat0, lon0 = G.nodes[base]["lat"], G.nodes[base]["lon"]
    kx, ky = 111195 * math.cos(math.radians(lat0)), 111195
    xy = lambda lat, lon: [round((lon - lon0) * kx), round((lat - lat0) * ky)]
    ids = {n: i for i, n in enumerate(G)}
    E = list(G.edges(keys=True))
    ei = {x: i for i, x in enumerate(E)}
    lst = lambda es: [ei[x] for x in es]
    edges = []
    z = Terrain(extent(key))
    flat_ = flats(G, z)
    for x in E:
        d = G.edges[x]
        edges.append(dict(u=ids[x[0]], v=ids[x[1]], t=d["type"], r=d["rank"], n=d.get("label") or d["name"],
                          len=round(d["length"]), drop=d["drop"], s=round(d["time"], 1), p=[xy(*p) for p in d["pts"]],
                          **({"f": flat_[x]} if x in flat_ else {}), **({"g": 1} if d["kind"] in DRAG else {})))
    P = [p for x in E for p in G.edges[x]["pts"]]
    s, w, n, e = extent(key)
    box = (max(s, min(p[0] for p in P) - .008), max(w, min(p[1] for p in P) - .009), min(n, max(p[0] for p in P) + .005), min(e, max(p[1] for p in P) + .009))
    B = betweenness(G)
    station = lambda label: next(ids[n] for n, d in G.nodes(data=True) if label in d["stations"])
    pk, picks = cfg.get("picks") if PICKS else None, None
    if pk:
        day, starts = recommended_day(G, base, [s[0] for s in pk["stops"]], pk["level"])
        picks = dict(path=lst(day), stops=[[*s, i] for s, i in zip(pk["stops"], starts)], ordered=pk["ordered"], tip=pk["tip"], sources=pk["sources"])
    ele = [d["ele"] for _, d in G.nodes(data=True)]
    steep = [{**r, "at": xy(*r["at"]), "edges": lst(r["edges"])} for r in steepness(G, z)]
    places = [[*xy(*p), n] for n, p in cfg.get("places", {}).items()]
    nodes = [[*xy(d["lat"], d["lon"]), d["ele"], d["label"], int(bool(d["stations"]))] for _, d in G.nodes(data=True)]
    nerd = lab(G, base)
    of = {n: i for i, (_, c) in enumerate(nerd["sectors"]) for n in c}
    towns = villages.payload(key, xy, places, nodes)
    data = dict(
        name=cfg["name"], area=cfg["area"], note=cfg["note"], view=cfg["view"], at=[lat0, lon0], base=ids[base], demo=[station(x) for x in cfg["demo"]],
        low=min(ele), high=max(ele), nlifts=len(lift_groups(G)),
        nodes=nodes,
        edges=edges, terrain=grid(z, box, lat0, lon0, kx, ky, 25), around=far(key, lat0, lon0, kx, ky),
        between=[round(B[x], 4) for x in E], longest=lst(longest_descent(G)), tour=lst(grand_tour(G, base)),
        laps=[{**l, "edges": lst(l["edges"])} for l in laps(G)][:10], critical=lift_criticality(G, base),
        easiest=[{**r, "edges": lst(r["edges"])} for r in easiest_down(G)],
        meet=[{**m, "node": ids[m["node"]]} for m in meeting_points(G, base)], far=lst(farthest_pair(G, base)),
        picks=picks,
        steep=steepest(steep), peak=steepest(steep, "most"),
        lab=dict(sect=[x for x, _ in nerd["sectors"]], of=[of.get(n, -1) for n in G], q=round(nerd["q"], 2), stray=[round(nerd["walk"].get(x, 0), 4) for x in E],
                 near=lst(nerd["near"]), **{k: round(nerd[k]) for k in ("lost", "best", "apart", "back")}, oneway=round(nerd["oneway"], 2), hops=round(nerd["hops"], 1), n=nerd["n"], ways=nerd["ways"]),
        wider=cfg.get("wider"), places=places, joined=G.graph["joined"],
        tours=tours.payload(key, xy, G, [(lat0 + y / ky, lon0 + x / kx) for x, y, *_ in places + [v for v in towns if v[3]]]), peaks=peaks.payload(key, xy), villages=towns,
        amenities=amenities.payload(key, xy, [e["p"] for e in edges if e["t"] == "run"], [q for q in nodes if q[4]]),
        total=round(km(G, runs(G)), 1), loop=round(km(G, loop_runs(G, base)), 1))
    return G, data


def summer(key, data):
    """The footpaths, placed on the same coordinates as the winter payload `data`, with wider terrain."""
    lat0, lon0 = data["at"]
    kx, ky, box = 111195 * math.cos(math.radians(lat0)), 111195, trails_fetch.area(key)
    z = Terrain([v + d for v, d in zip(box, (-.001, -.001, .001, .001))])
    t = grid(z, box, lat0, lon0, kx, ky, 25, cells=3 * CELLS)  # wider than the winter map, so more samples. A whole number of steps, so paths are cut where it ends
    box = (lat0 + t["y"] / ky, lon0 + t["x"] / kx, lat0 + (t["y"] + (t["h"] - 1) * t["step"]) / ky, lon0 + (t["x"] + (t["w"] - 1) * t["step"]) / kx)
    G, d = trails.payload(key, box, z, lambda lat, lon: [round((lon - lon0) * kx), round((lat - lat0) * ky)])
    return G, dict(d, terrain=t)


LEVELS = [chr(c) for c in range(35, 127) if chr(c) not in "<\\"]  # 90 levels as one character each, for grids too large to write as numbers. levels() in the template reads them


def outside(t, shapes):
    """Metres from each point of the grid t to the nearest of the shapes, negative inside them."""
    img = Image.new("1", (t["w"], t["h"]))
    for r in shapes:
        ImageDraw.Draw(img).polygon([((x - t["x"]) / t["step"], (y - t["y"]) / t["step"]) for x, y in r], fill=1)
    a = np.asarray(img)
    return (distance_transform_edt(~a) - distance_transform_edt(a)) * t["step"]


def cone():
    """Lambert's conic projection, true to scale at two latitudes: a flat grid of degrees would draw the far north twice as wide as it is."""
    a, b = (math.radians(v) for v in CONE)
    k = lambda v: math.tan(math.pi / 4 + v / 2)
    n = math.log(math.cos(a) / math.cos(b)) / math.log(k(b) / k(a))
    f = 6371000 * math.cos(a) * k(a) ** n / n
    top = f / k(math.radians(MIDDLE[0])) ** n

    def flat(lat, lon):
        r, t = f / k(math.radians(lat)) ** n, n * math.radians(lon - MIDDLE[1])
        return [round(r * math.sin(t)), round(top - r * math.cos(t))]

    def unflat(x, y):
        r = math.hypot(x, top - y)
        return math.degrees(2 * math.atan((f / r) ** (1 / n)) - math.pi / 2), MIDDLE[1] + math.degrees(math.atan2(x, top - y) / n)
    return flat, unflat, round(top)


flat, unflat, TOP = cone()  # TOP: how far north of the middle the meridians meet, which tells which way north is anywhere on the map


def region():
    """The map of all areas: whole countries. Heights are written as half the square of their level, so low ground keeps the finest steps, and level 0 is sea.
    off: how far each point is from the countries, in steps of 2.5 km from 40 km inside."""
    shapes = [[flat(*p) for p in r] for c in json.loads((DATA / "raw" / "countries.json").read_text()).values() for r in c]
    X, Y = zip(*(p for r in shapes for p in r))
    ground, step = Terrain(REGION, REGION_ZOOM), REGION_STEP
    x0, y0 = min(X) - FADE, min(Y) - FADE
    nx_, ny_ = int((max(X) + FADE - x0) // step) + 1, int((max(Y) + FADE - y0) // step) + 1
    near = [(a * .35, b * .35) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    at = lambda i, j: round(max(0, sum(ground(*unflat(x0 + (i + a) * step, y0 + (j + b) * step)) for a, b in near) / 9))
    t = dict(x=round(x0), y=round(y0), step=step, w=nx_, h=ny_, z=[0] * (nx_ * ny_))
    off = outside(t, shapes)
    seen = off < FADE + step  # further out nothing is drawn
    t["z"] = [at(i, j) if seen[j, i] else 0 for j in range(ny_) for i in range(nx_)]
    sea = lambda z, d: z <= 1 and d > -t["step"]  # low ground well inside a country, as in the Po delta, is not sea
    every = 4
    return dict(terrain=dict(t, z="".join(LEVELS[0 if sea(z, d) else min(max(round(math.sqrt(2 * z)), 2), 89)] for z, d in zip(t["z"], off.flat))),
                off=dict(x=t["x"], y=t["y"], step=t["step"] * every, w=len(off[0, ::every]), h=len(off[::every]),
                         z="".join(LEVELS[round(min(max(d / 2500 + 16, 0), 89))] for d in off[::every, ::every].flat)),
                frame=[min(X), min(Y), max(X), max(Y)], top=TOP,
                borders=[[flat(*p) for p in l] for l in json.loads((DATA / "raw" / "borders.json").read_text())],
                cities=[[*flat(*p), c] for c, p in CITIES.items()])


def write_ground(args):
    """One tile of finer ground and the small ones in it. Two characters for each height, from 25 m below the sea."""
    (i, j), tiles, coarse, off, inside, places = args
    n = len(LEVELS)
    save = lambda id, z: (DOCS / "ground" / f"{id}.js").write_text(f"skiGround({pack(id)},{pack(''.join(LEVELS[v // n] + LEVELS[v % n] for v in (z + 25).flat))})\n")
    z = ground.tile(i, j, tiles, coarse, off, unflat)
    save(f"{i}_{j}", z)
    for a, b in inside:
        save(f"n{a}_{b}", ground.small(a, b, z.astype(float), places, unflat))


def write_grounds(pool, world):
    """docs/ground/, and what the page has to know of it. The coarse heights are read the way the page reads them, so that both meet."""
    levels = lambda t: np.array([LEVELS.index(c) for c in t["z"]], float).reshape(t["h"], t["w"])
    z = levels(world["terrain"])
    coarse, off = dict(world["terrain"], grid=np.where(z > 0, z * z / 2, -25)), dict(world["off"], grid=(levels(world["off"]) - 16) * 2500)
    tiles, places = ground.cover(ground.middles(flat)), ground.spots(flat)
    small, near = ground.close(places), ground.SIZE + ground.CLOSE
    shutil.rmtree(DOCS / "ground", ignore_errors=True)
    (DOCS / "ground").mkdir()
    list(pool.map(write_ground, [(t, set(tiles), coarse, off, [q for q in small if (q[0] // ground.PARTS, q[1] // ground.PARTS) == t],
                                  [p for p in places if all(-near < v - k * ground.SIZE < near + ground.SIZE for v, k in zip(p, t))]) for t in tiles], chunksize=2))
    names = [f"{i}_{j}" for i, j in tiles], [f"n{i}_{j}" for i, j in small if (i // ground.PARTS, j // ground.PARTS) in set(tiles)]
    return dict(size=ground.SIZE, n=ground.CELLS + 3, parts=ground.PARTS, at=names[0], close=names[1], v=version("".join((DOCS / "ground" / f"{k}.js").read_text() for l in names for k in l)))


def share(names):
    """What search engines, link previews and home screens read, all before the map data, as Google only reads the first 2 MB of a page."""
    title = f"{NAME} : plan des pistes, ski de rando et randonnée"  # in French, as most visitors search; docs/en/ is the start in English
    about = f"Le plan des pistes en 3D de {len(names)} domaines des Alpes, des Pyrénées et du reste de l’Europe. Itinéraires sur les pistes, journées à votre niveau, ski de rando et randonnée. Also in English."
    app = {"@context": "https://schema.org", "@type": "WebApplication", "name": NAME, "url": SITE, "description": about, "image": SITE + "share.jpg",
           "applicationCategory": "SportsApplication", "operatingSystem": "Any", "inLanguage": [*pages.LANGS], "isAccessibleForFree": True}
    og = {"type": "website", "site_name": NAME, "title": title, "description": about, "url": SITE, "image": SITE + "share.jpg",
          "image:width": 1200, "image:height": 630, "image:alt": "Plan des pistes en 3D, avec des pistes vertes, bleues, rouges et noires", "locale": "fr_FR", "locale:alternate": "en_GB"}
    return "\n".join([f'<meta name="description" content="{html.escape(about)}">', f'<link rel="canonical" href="{SITE}">',
                      *(f'<meta property="og:{k}" content="{html.escape(str(v))}">' for k, v in og.items()),
                      '<meta name="twitter:card" content="summary_large_image">',
                      '<link rel="icon" href="icon.svg" type="image/svg+xml">', '<link rel="icon" href="icon-192.png" sizes="192x192">',
                      '<link rel="apple-touch-icon" href="icon-180.png">', '<link rel="manifest" href="site.webmanifest">',
                      f'<meta name="apple-mobile-web-app-title" content="{NAME}">',
                      f'<script type="application/ld+json">{pack(app)}</script>'])


def areas(data):
    """The areas as plain links. The page replaces them once its script runs; until then, and for search engines, they are the page."""
    row = lambda k, d: f'<li><a href="fr/{d["slug"]}/">Plan des pistes {html.escape(d["name"])}</a> (<a href="en/{d["slug"]}/" lang="en">ski map</a>), {html.escape(d["area"][1])} : {d["total"]:.0f} km, {d["stats"]["lifts"]} remontées, de {d["low"]} à {d["high"]} m</li>'
    return ('<div class="a"><p>Le plan des pistes en 3D des domaines skiables des Alpes, des Pyrénées et du reste de l’Europe : trouvez votre chemin par les pistes et les remontées, voyez ce que vous pouvez skier à votre niveau, préparez une sortie de ski de rando et tracez vos randonnées en été.</p>'
            '<p lang="en">3D ski maps of areas in the Alps, the Pyrenees and the rest of Europe: find the way by piste and lift, see what you can ski at your level, and plan ski touring and summer hikes.</p>'
            '<ul>' + "".join(row(k, d) for k, d in data.items()) + '</ul>'
            '<p>Données © <a href="https://www.openstreetmap.org/copyright">les contributeurs d’OpenStreetMap</a>. Certains itinéraires de ski de rando © <a href="https://www.camptocamp.org">les contributeurs de Camptocamp</a>, <a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>.</p></div>')


def publish(urls):
    """The files beside the page. urls: every address to tell search engines about, from the root of the site. A domain of its own also needs CNAME, which GitHub Pages reads."""
    shutil.rmtree(DOCS / "fonts", ignore_errors=True)
    shutil.copytree(APP / "static", DOCS, dirs_exist_ok=True)
    icon = lambda n, **more: dict(src=f"icon-{n}.png", sizes=f"{n}x{n}", type="image/png", **more)
    (DOCS / "site.webmanifest").write_text(json.dumps(dict(
        name=NAME, short_name=NAME, id="./", start_url="./", scope="./", display="standalone", background_color="#ffffff", theme_color="#ffd200",
        icons=[icon(192), icon(512), icon(512, purpose="maskable")]), indent=1) + "\n")
    (DOCS / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n")
    (DOCS / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{SITE}{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    host = urlsplit(SITE).hostname
    (DOCS / "CNAME").unlink(missing_ok=True)
    if not host.endswith(".github.io"):
        (DOCS / "CNAME").write_text(host + "\n")


def pack(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def skyline(data):
    """The highest ground in each of 65 columns as the pistes face the viewer, as heights in a 32 px strip."""
    t, a = data["terrain"], math.radians(data["view"])
    c, n = math.cos(a), math.sin(a)
    xs = [x * c - y * n for x, y, *_ in data["nodes"]]
    lo = min(xs)
    w = (max(xs) - lo) / 64
    top = [0] * 65
    for at, z in enumerate(t["z"]):
        j, i = divmod(at, t["w"])
        q = round(((t["x"] + i * t["step"]) * c - (t["y"] + j * t["step"]) * n - lo) / w)
        if 0 <= q < 65:
            top[q] = max(top[q], z)
    for i, v in enumerate(top):
        top[i] = v or (top[i - 1] if i else data["high"])
    z = [(top[max(i - 1, 0)] + 2 * v + top[min(i + 1, 64)]) / 4 for i, v in enumerate(top)]
    span = max(max(z) - min(z), 1)
    return [round(3 + (max(z) - v) * 26 / span, 1) for v in z]


def hub(data):
    """The place most of the fastest routes go through, and their share: each route that reaches a place comes in by one of its edges."""
    t = Counter()
    for e, b in zip(data["edges"], data["between"]):
        if e["u"] != e["v"]:
            t[e["v"]] += b
    n = max(t, key=t.get)
    return data["nodes"][n][3], round(t[n], 3)


def common_names(all_, top=8):
    """The names that the most areas give a piste, with how many areas do. Numbers do not count, nor does a resort inside a linked area."""
    seen, said = defaultdict(set), defaultdict(Counter)
    for key, data in all_:
        for e in data["edges"]:
            if e["t"] == "run" and e["n"] and sum(c.isalpha() for c in e["n"]) > 2 and not data["wider"]:
                seen[e["n"].casefold()].add(key)
                said[e["n"].casefold()][e["n"]] += 1  # the usual spelling is shown
    return [[said[n].most_common(1)[0][0], len(k)] for n, k in sorted(seen.items(), key=lambda x: (-len(x[1]), x[0]))[:top]]


def laws(all_):
    """Across all areas: the share of junctions with 1, 2, 3... ways to neighbours (the last counts that many or more), and of piste sections whose length in metres starts with 1 to 9."""
    ways, first = Counter(), Counter()
    for data in all_:
        if not data["wider"]:
            for d, n in data["lab"]["ways"]:
                ways[min(d, 8)] += n
            first.update(int(str(e["len"])[0]) for e in data["edges"] if e["t"] == "run" and e["len"] > 0)
    share = lambda c, top: [round(c[i] / c.total(), 3) for i in range(1, top + 1)]
    return dict(ways=share(ways, 8), first=share(first, 9))


def stats(data):
    """What the page compares areas by. Lengths in metres, times in seconds."""
    E = data["edges"]
    add = lambda path, k: round(sum(E[i][k] for i in path))
    by = [0] * 5
    for e in E:
        if e["t"] == "run":
            by[e["r"]] += e["len"]
    peak, steep, lap = data["peak"][0], data["steep"][0], data["laps"][0]
    on, share = hub(data)
    L = data["lab"]
    return dict({k: L[k] for k in ("lost", "best", "apart", "oneway", "hops", "n")}, near=round(sum(E[i]["s"] for i in L["near"]), 1), hub=share, hubOn=on, nodes=len(data["nodes"]), edges=len(E), by=by, km=data["total"] * 1000, lifts=data["nlifts"], high=data["high"], span=data["high"] - data["low"],
                long=add(data["longest"], "len"), fall=add(data["longest"], "drop"), most=peak["most"], mostOn=peak["run"],
                mean=steep["percent"], meanOn=steep["run"], lap=lap["per_hour"], lapOn=lap["lift"], tour=add(data["tour"], "s"))


def write(key):
    """Write one resort's own files."""
    data = payload(key)[1]
    if SUMMER and trails.found(key):
        paths = summer(key, data)[1]
        js = f"skiTrails({pack(key)},{pack(paths)})\n"
        (DOCS / "summer" / f"{key}.js").write_text(js)
        data["summer"] = dict(km=paths["km"], routes=len(paths["routes"]), v=version(js))
    (DOCS / "winter" / f"{key}.js").write_text(f"skiWinter({pack(key)},{pack(data)})\n")


def write_live(key):
    """Which lift and piste of LiftRadar is which here. Written for every area each time, from the finished map, so new names need no full export."""
    f, found = DOCS / "live" / f"{key}.js", live.payload(read(key))
    f.unlink(missing_ok=True)
    if found:
        f.write_text(f"skiLive({pack(key)},{pack(found)})\n")


def version(text):
    return hashlib.md5(text.encode()).hexdigest()[:8]


def summary(data, key):
    today = DOCS / "live" / f"{key}.js"
    return dict({k: data[k] for k in ("name", "area", "wider", "at", "low", "high", "total")}, summer=data.get("summer"), slug=pages.slug(data["name"]), ntours=len(data["tours"]), lands=places.lands(key), ranges=places.ranges(key), stats=stats(data), crest=skyline(data),
                **(dict(live=version(today.read_text())) if today.exists() else {}),
                **(dict(cop=1) if key in COPERNICUS else {}),  # its terrain has a credit of its own, which a poster has to show
                size=sum((DOCS / kind / f"{key}.js").stat().st_size for kind in ("winter", "summer")[:1 + bool(data.get("summer"))]),  # bytes, for saving it offline
                v=version((DOCS / "winter" / f"{key}.js").read_text()))


def read(key):
    return json.loads((DOCS / "winter" / f"{key}.js").read_text()[len(f"skiWinter({pack(key)},"):-2])


def read_back(key):
    return summary(read(key), key)


if __name__ == "__main__":
    only = sys.argv[1:] or list(RESORTS)
    for kind in ("winter", "live", *(["summer"] if SUMMER else [])):
        (DOCS / kind).mkdir(parents=True, exist_ok=True)
        for p in (DOCS / kind).glob("*.js"):
            if p.stem not in RESORTS:
                p.unlink()
    with ProcessPoolExecutor() as pool:
        world = pool.submit(region)
        list(pool.map(write, only))
        list(pool.map(write_live, RESORTS))
        world = world.result()
        world["ground"] = write_grounds(pool, world)
    data = {k: read_back(k) for k in RESORTS}
    world["pins"] = {k: flat(*d["at"]) for k, d in data.items()
                     if k not in {d["wider"] for d in data.values()}}
    (DOCS / "tops.json").write_text(pack({k: snow.top(read(k)) for k in RESORTS if not RESORTS[k].get("wider")}) + "\n")  # where the snow forecast is asked for
    world.update(places.names())
    sketches = f"skiPistes({pack({k: prints.sketch(read(k)) for k in RESORTS if not RESORTS[k].get('wider')})})\n"
    (DOCS / "pistes.js").write_text(sketches)
    world["pistes"] = version(sketches)
    blob = pack(dict(resorts=data, region=world, names=common_names((k, read(k)) for k in RESORTS), laws=laws(read(k) for k in RESORTS))).replace("</", "<\\/")
    source = (APP / "template.html").read_text()
    shutil.rmtree(DOCS / "lang", ignore_errors=True)
    (DOCS / "lang").mkdir()
    spoken = {}
    for l in langs.have():
        js = langs.built(l, source, NAME)
        (DOCS / "lang" / f"{l}.js").write_text(js)
        spoken[l] = [langs.name(l), version(js)]
    page = langs.prepare(source).replace("/*TONGUES*/{}", pack(spoken)).replace("{{NAME}}", NAME).replace("{{COFFEE}}", html.escape(COFFEE)).replace("{{HOST}}", urlsplit(SITE).hostname).replace("/*NIGHT*/", (APP / "static" / "night.js").read_text()).replace("<!--SHARE-->", share(world["pins"])).replace("<!--COUNT-->", pages.COUNTER).replace("<!--AREAS-->", areas(data)).replace("/*DATA*/null", blob)
    (DOCS / "index.html").write_text(page)
    publish([u for made in (pages, parts, ranks) for u in made.write(DOCS, SITE, NAME, data, read)])
    fixes.write(DOCS, NAME)
    print("docs/index.html", len(page) // 1024, "KB")
