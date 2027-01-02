"""Lists for mappers of what looks wrong or missing in OpenStreetMap, one page per area in FIXES, at docs/fix/.

Only candidates: a person checks each one before changing the map. Nothing here writes to OpenStreetMap.
"""
import html, json, re, shutil
from urllib.parse import urlsplit
from .build import dist, inside, length, load, project
from .fetch import DATA, extent
from .pages import COUNTER, slug
from .resorts import RESORTS
from .terrain import Terrain

FIXES = ("piau", "luzardiden", "portesdusoleil", "paradiski")  # the areas with a list, a few until the lists have proved right
RISE_M = 15     # a run drawn uphill by less is as often the terrain data as the map
BACK = .25      # ... and so is one that also goes down by more than this share of the climb
HIGH_M = 50     # an outline has to fall this far to be worth a line: flatter ones are mostly beginner areas
LONG_M = 300    # shorter runs without a name are mostly links
GAP_M = 50      # stations closer than this are too little to say that a lift is missing its line
BY_M = 60       # a lift line this close to both stations is theirs, whatever it is called
SMALL = {"magic_carpet", "rope_tow", "funicular"}  # often have no name of their own
TRAINING = re.compile(r"stade|stadium|slalom", re.I)  # race training slopes, rightly drawn as areas

OSM = "https://www.openstreetmap.org/"
TAG = "#lapistedudahu"  # asked for in changeset comments, as the Organised Editing Guidelines do


def uphill(runs, z):
    """Runs whose line climbs, which in OpenStreetMap says that they are skied from the low end to the high one."""
    for r in runs:
        t = r["tags"]
        if "no" in (t.get("oneway"), t.get("piste:oneway")) or t.get("piste:grooming") == "classic":  # skied both ways, or for cross-country
            continue
        h = [z(*p) for p in r["pts"]]
        rise, down = h[-1] - h[0], sum(max(0, a - b) for a, b in zip(h, h[1:]))
        if rise >= RISE_M and down <= BACK * rise and length(r["pts"]) > 60:
            yield r, round(rise)


def bare(ways, z):
    """Named pistes mapped only as an outline, with no line inside and none of the same name elsewhere."""
    name = lambda t: t.get("piste:name") or t.get("name") or t.get("piste:ref") or t.get("ref")
    ring = lambda w: w["nodes"][0] == w["nodes"][-1]
    lines = [w for w in ways if not ring(w)]
    named = {name(w["tags"]) for w in lines}
    for w in ways:
        t = w["tags"]
        if not ring(w) or not name(t) or name(t) in named or t.get("piste:difficulty") == "freeride" or t.get("leisure") or TRAINING.search(name(t)):
            continue
        pts = [(g["lat"], g["lon"]) for g in w["geometry"]]
        h = [z(*p) for p in pts]
        if max(h) - min(h) >= HIGH_M and not any(sum(inside((g["lat"], g["lon"]), pts) for g in l["geometry"]) >= 2 for l in lines):
            yield w["id"], name(t), pts[0], round(max(h) - min(h))


def missing(lifts, mapped):
    """Lifts with both stations on the map and no line between them. mapped: every way tagged as a lift, closed or not."""
    for w in lifts:
        if w["kind"] != "unmapped" or dist(*w["pts"]) < GAP_M:
            continue
        near = lambda p, line: len(line) > 1 and min(project(p, a, b)[0] for a, b in zip(line, line[1:])) <= BY_M
        if not any(all(near(p, line) for p in w["pts"]) for line in mapped):
            yield w


def found(key):
    """{kind of fault: [(way or node ids, what to say, a point on it)]} of one area."""
    raw = json.loads((DATA / "raw" / f"{key}.json").read_text())
    runs, lifts, *_ = load(key)
    z = Terrain(extent(key))
    ways = [e for e in raw["elements"] if e["type"] == "way"]
    named = [(p, w["name"]) for w in lifts if w["name"] and w["kind"] != "unmapped" for p in (w["pts"][0], w["pts"][-1])]

    def where(p):
        near = min(named, key=lambda x: dist(p, x[0]), default=None)
        return f"at {round(z(*p))} m" + (f", {round(dist(p, near[0]), -1):.0f} m from the end of the {near[1]} lift" if near else "")

    piste = lambda r: r["name"] or "A piste without a name"
    mid = lambda pts: pts[len(pts) // 2]
    mapped = [[(g["lat"], g["lon"]) for g in w["geometry"]] for w in ways if any(k.split(":")[-1] == "aerialway" for k in w["tags"])]
    return raw.get("osm3s", {}).get("timestamp_osm_base", "")[:10], {
        "missing": [(("node", w["nodes"]), f"{w['name']}, {round(dist(*w['pts']), -1):.0f} m between its stations, {where(w['pts'][0])}", w["pts"][0]) for w in missing(lifts, mapped)],
        "uphill": [(("way", [r["id"]]), f"{piste(r)}, {length(r['pts']):.0f} m long, climbs {rise} m as drawn, {where(mid(r['pts']))}", mid(r["pts"]))
                   for r, rise in sorted(uphill(runs, z), key=lambda x: -x[1])],
        "outline": [] if RESORTS[key].get("outlines") else
                   [(("way", [i]), f"{n}, falls {drop} m, {where(p)}", p) for i, n, p, drop in bare([w for w in ways if w["tags"].get("piste:type") == "downhill"], z)],
        "lift": [(("way", [w["id"]]), f"{w['kind'].replace('_', ' ').capitalize()}, {where(w['pts'][0])}", w["pts"][0])
                 for w in lifts if not w["name"] and w["kind"] not in SMALL],
        "piste": [(("way", [r["id"]]), f"{length(r['pts']):.0f} m, {where(mid(r['pts']))}", mid(r["pts"]))
                  for r in sorted(runs, key=lambda r: -length(r["pts"])) if not r["name"] and r["kind"] != "link" and length(r["pts"]) >= LONG_M],
    }


KINDS = {  # in the order of the page, the surest first
    "missing": ("Lifts without a line", "Both stations are on the map, the lift between them is not. Check that the lift still stands, then draw it from the bottom up."),
    "uphill": ("Pistes that may be drawn uphill", "The line of a downhill piste should run from top to bottom. The heights come from a terrain model that is rough on steep side slopes, so look at the ground before turning a line round."),
    "outline": ("Pistes with an outline and no line", "The piste is drawn as an area only, so routes cannot use it. It needs a line down it as well."),
    "lift": ("Lifts without a name", "Add the name on the station's sign, if it has one."),
    "piste": ("Pistes without a name or number", "Add the name or number on the piste's signs, if it has one. Many short connections rightly have none, so only the longer ones are listed."),
}


def links(ids, p):
    kind, ns = ids
    at = f"#map=17/{p[0]:.5f}/{p[1]:.5f}"
    return " ".join(f'<a href="{OSM}{kind}/{n}">{kind} {n}</a>' for n in ns) + f' · <a href="{OSM}edit?{kind}={ns[0]}">edit</a> · <a href="{OSM}note/new{at}">leave a note</a>'


def page(up, brand, title, body):
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{html.escape(title)}</title>
<meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" href="{up}icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{up}page.css">
<script src="{up}night.js"></script>
{COUNTER}</head>
<body><header><a class="name" href="{up}">{html.escape(brand)}</a></header>
<main>
{body}
</main></body></html>
"""


def write(docs, brand, keys=FIXES):
    shutil.rmtree(docs / "fix", ignore_errors=True)
    (docs / "fix").mkdir(parents=True)
    rows = []
    for k in keys:
        date, kinds = found(k)
        name, s = RESORTS[k]["name"], slug(RESORTS[k]["name"])
        total = sum(map(len, kinds.values()))
        body = [f"<h1>{html.escape(name)}: what to check in OpenStreetMap</h1>",
                f'<p>{total} places where the map looks wrong or incomplete, in {f"data downloaded on {date}" if date else "our last download of the map"}. They are found by a program and some are false alarms, or fixed since. Check each one before you change anything.</p>',
                f'<p>Use what you saw on the ground: signs, your own photos and GPS tracks. <a href="https://wiki.openstreetmap.org/wiki/Don%27t_copy_from_other_maps">Do not copy from piste maps or other maps</a>, and do not change these in bulk. If you edit from this list, put {TAG} in your changeset comment, so that others can see where it came from.</p>']
        for kind, (head, how) in KINDS.items():
            if kinds[kind]:
                body.append(f'<h2>{head} ({len(kinds[kind])})</h2><p>{how}</p><ul class="plain">' +
                            "".join(f"<li><strong>{html.escape(text)}</strong><small>{links(ids, p)}</small></li>" for ids, text, p in kinds[kind]) + "</ul>")
        body.append(f'<p class="note"><a href="../">Other areas</a>. Map data © <a href="{OSM}copyright">OpenStreetMap contributors</a>.</p>')
        (docs / "fix" / s).mkdir()
        (docs / "fix" / s / "index.html").write_text(page("../../", brand, f"{name}: map fixes | {brand}", "\n".join(body)))
        rows.append(f'<li><a href="{s}/">{html.escape(name)}</a>: {total}</li>')
    (docs / "fix" / "index.html").write_text(page("../", brand, f"Map fixes | {brand}",
        f'<h1>Help fix the ski map</h1><p>Where OpenStreetMap looks wrong or incomplete, for people who map. Anyone can edit the map.</p><ul class="plain">{"".join(rows)}</ul>'))
