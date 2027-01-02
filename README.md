# La Piste du Dahu

Free interactive 3D maps of 217 ski areas in 19 European countries, for skiing in winter and hiking in summer. They answer the questions a piste map can't: the quickest way to the other side of the resort, what you can ski on blue pistes alone, where to meet your friends, how far you can get in three hours.

### [Open the app: lapistedudahu.eu](https://lapistedudahu.eu/)

No account and nothing to install. It is made for the phone in your pocket, and works on a computer too.

[![A way from Zermatt to the Matterhorn Glacier Ride, drawn on the 3D map, with two routes to choose from](.github/readme/route.jpg)](https://lapistedudahu.eu/#zermatt-route-en)

| Every area on one map | How far you get in an hour | Directions, one step at a time | Footpaths in summer |
|:---:|:---:|:---:|:---:|
| <img src=".github/readme/areas.jpg" width="190" alt="Map of Europe with a pin for each ski area, with the snow forecast for the next seven days switched on"> | <img src=".github/readme/far.jpg" width="190" alt="Pistes coloured from orange to purple by the time it takes to reach them from Furi, above Zermatt: 76% in one hour"> | <img src=".github/readme/steps.jpg" width="190" alt="Step 1 of 9: the Patrullarve lift, 8 minutes, then the pistes to follow"> | <img src=".github/readme/hike.jpg" width="190" alt="Summer map of Zermatt and Cervinia with its waymarked routes and mountain huts"> |

## What it does

- **Find the way.** Up to three routes from A to B, on the piste colours you choose, with step-by-step directions. It can avoid drag lifts, and flat pistes if you are on a snowboard. Your phone can read each step aloud and move on by itself.
- **Meet up, and get home.** Send a friend a link, and their phone finds the spot you both reach soonest. A countdown tells you when to turn back for the last lift.
- **Find it in the menu.** Everything that is not on the map or the page is on one sheet, with a search that understands words such as "lunch" or "last lift".
- **Tap the map.** Any piste or lift answers three questions: how to get there, how far you can go from it, and what is near. Twist with two fingers to turn the map around the spot you are looking at.
- **Plan the day.** How far you can get, spreading over the map minute by minute, the most new skiing in the hours you have, the best place to meet, the longest and the steepest runs, and the places where you could get stuck.
- **Follow the sun.** See which pistes are in the sun now, with the mountains' shadows on the map, or slide through the day to find out when they will be.
- **Know what is open.** Directions go around the lifts and pistes that the resort reports closed today, where that is known, or show them all if you prefer. Each area has its weather for the week, and the map of Europe shows where it will snow in the next seven days.
- **Find what is near.** The closest toilet, restaurant, bar, ski rental, ski school or cash machine, and the way there.
- **Leave the lifts** (beta). Ski touring routes in winter, and in summer all the waymarked routes or a hike you map yourself, with height profiles and GPX files.
- **Play the daily dahu.** One puzzle a day, the same for everyone: find the quickest way from A to B, junction by junction, and share your score.
- **Share it.** Print an illustration of an area's mountains, or turn an area or a route into a poster, still or as a video in which its map turns.
- **Use it without signal.** Save an area and its map and routes open offline.

It covers the largest areas of the Alps and the Pyrenees, and others from Scotland and Norway to Bulgaria and southern Spain, in a list you can search and sort. The app is in 24 languages. Your favourites and settings stay on your device, and so does your location unless you send it to a friend yourself.

[FEATURES.md](FEATURES.md) describes each part in detail, with its methods, assumptions and limits. Times are estimates, and the app knows nothing about snow or avalanche risk: on the mountain, the resort's signs and staff come first.

## How it works

Each ski area is a directed graph: junctions are nodes, and pistes and lifts are one-way edges weighted by time. Python and [networkx](https://networkx.org) build the graphs from OpenStreetMap and work out the slow answers ahead of time. The rest, such as routes, is computed in the browser.

The result is a static site in `docs/`, served by GitHub Pages. There is no server, database or API key: the browser asks for the openings and the weather itself, and a scheduled GitHub job fetches the snow forecast for everyone. Visits are counted with [GoatCounter](https://www.goatcounter.com), without cookies. The app is plain JavaScript without a framework. [ARCHITECTURE.md](ARCHITECTURE.md) explains how the parts fit together.

## Run it yourself

The built site is in the repository, so opening `docs/index.html` in a browser is enough to try it.

To change something you need Python 3, and Node for the tests:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python -m skigraph.export piau   # rebuild the page and one area; without a name, all of them
python -m pytest                 # all the tests, about six minutes; add -k piau for one area
```

The map data is in `data/`, so nothing has to be downloaded first.

| Folder | Holds |
|---|---|
| `app/` | the page (`template.html`), its translations, fonts and icons |
| `skigraph/` | the Python that downloads the data, builds the graphs and writes the site |
| `data/` | the downloaded map data |
| `docs/` | the built site. Never edit it by hand, the export overwrites it |
| `tests/`, `bench/` | the tests, the speed check and the script that takes each area's picture |
| `.github/` | the job that fetches the snow forecast, and the pictures on this page |

More on this in ARCHITECTURE.md: [adding a ski area](ARCHITECTURE.md#adding-a-ski-area), [downloading the data again](ARCHITECTURE.md#1-download), [where to change things](ARCHITECTURE.md#where-to-change-things) and [publishing](ARCHITECTURE.md#publishing).

## Mistakes on the map

A missing lift or a piste in the wrong colour is best corrected in [OpenStreetMap](https://www.openstreetmap.org), where anyone can edit. The app shows the correction after its next map update. If you would rather not edit the map yourself, tap the piste or lift in the app, then **Something wrong here?**, to leave a note there. For mappers, [a list of places to check](https://lapistedudahu.eu/fix/) shows where the data of a few areas looks wrong or incomplete. For a problem with the app itself, [open an issue](https://github.com/gianniacquisto/la-piste-du-dahu/issues).

## Licence and credits

The code is © 2026 Gianni Acquisto, under the [GNU Affero General Public License, version 3 only](LICENSE) (AGPL-3.0-only): anyone may use and change it, but whoever runs a changed version as a website must offer its visitors that version's source under the same licence. Versions published before this change were under the MIT licence.

The map data in `data/` and `docs/` is not under the AGPL:

| Data | Source and terms |
|---|---|
| Pistes, lifts, paths, places | © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright) |
| Some ski touring routes in the Pyrenees (`data/tours_camptocamp.json`, and those built into `docs/`) | © [Camptocamp](https://www.camptocamp.org) contributors, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/), simplified; each one links to its page |
| Lift names and today's openings | [LiftRadar](https://liftradar.eu/api), CC BY 4.0 |
| Heights used to match those lifts | OpenSkiData, © OpenStreetMap contributors, ODbL |
| Weather, read live, and the snow forecast | [Open-Meteo](https://open-meteo.com/), CC BY 4.0, free for non-commercial use only |
| Terrain | [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/), under its sources' own terms |
| Terrain of seven areas in Sweden and Finland | Copernicus DEM GLO-30, © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA; all rights reserved |
| Country borders | [Natural Earth](https://www.naturalearthdata.com/), public domain |

The typeface is [Barlow](https://github.com/jpt/barlow), © The Barlow Project Authors, under the SIL Open Font License (`app/static/fonts/OFL.txt`).
