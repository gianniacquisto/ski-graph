# Architecture

How the parts fit together. The [README](README.md) introduces the app, and [FEATURES.md](FEATURES.md) covers what each part of it does, how each question is answered and the limits of the data.

La Piste du Dahu is a static site. Python turns public map data into graphs ahead of time and writes finished files to `docs/`, which GitHub Pages serves. Everything after that happens in the visitor's browser. There is no server, database, account or API key. While the page is open the browser asks for live data: which lifts and pistes are open today, the weather, and the coming snow, a small file that a scheduled job makes for everybody.

```mermaid
flowchart TD
  OSM[OpenStreetMap via Overpass] --> F
  AWS[AWS terrain tiles] --> F
  COP[Copernicus terrain, seven areas] --> F
  NE[Natural Earth borders] --> F
  C2C[Camptocamp] --> F
  LR[LiftRadar, names only] --> F
  F["1. Download<br>fetch.py, copernicus.py, trails_fetch.py, tours.py, live.py"] --> DATA[("data/<br>committed cache")]
  DATA --> B["2. Build and analyse<br>build.py, outlines.py, analyze.py, trails.py, tours.py, peaks.py, villages.py, amenities.py"]
  R["resorts.py<br>the list of areas"] --> F
  R --> B
  B --> X["3. Write<br>export.py, pages.py,<br>parts.py, ranks.py"]
  T["app/template.html"] --> X
  X --> DOCS[("docs/<br>committed site")]
  DOCS -->|GitHub Pages, from main| BR["4. Browser<br>draws the map, answers live questions"]
  LR2[LiftRadar, what is open today] --> BR
  OM[Open-Meteo, the weather] --> BR
  OM --> SN["Four times a day<br>snow.yml, snow.py"]
  SN -->|snow.json on the branch snow| BR
```

## 1. Download

`fetch.py` gets pistes, lifts, summits, villages, toilets, restaurants, bars, shops, borders and terrain; `trails_fetch.py` gets footpaths, waymarked routes and landmarks; `tours.py` gets ski touring routes; `live.py` gets the names LiftRadar uses for lifts and pistes. `copernicus.py` then writes over the terrain of seven areas in Sweden and Finland, where the usual source is 17 to 35 m off; run it again after fetching those. Only these talk to the network, and only when run by hand. What is already in `data/` is not downloaded again unless `--force` is given, which does not refresh terrain tiles or borders.

    python -m skigraph.fetch         # pistes, lifts, summits, villages, places, borders and terrain
    python -m skigraph.copernicus    # better terrain for the areas in Sweden and Finland, after fetching those; needs `pip install rasterio`
    python -m skigraph.trails_fetch  # footpaths; slow when Overpass is busy
    python -m skigraph.tours         # ski touring routes
    python -m skigraph.live          # LiftRadar's names, see "Open today" in FEATURES.md for when to run it again

`fetch` and `trails_fetch` take area names, to download only those.

`data/` is committed, so the site can be rebuilt offline and a change in OpenStreetMap never reaches the app by surprise.

## 2. Build and analyse

`resorts.py` is the configuration: one entry per area, with its box on the map, base station, recommended runs and hand-made corrections. There are 219 entries for 217 areas, because Avoriaz and Montgenèvre are also inside a larger linked area (`wider`).

| Graph | Built by | Nodes | Edges |
|---|---|---|---|
| Winter, `MultiDiGraph` | `build.py` | junctions and lift stations | runs, lifts and short walks, one way each, weighted by time |
| Summer, `MultiGraph` | `trails.py` | path junctions and landmarks | paths, walked either way, with a time for each direction |

Most of `build.py` repairs the map data: joining runs that nearly touch, turning runs that point uphill, merging lifts split in pieces, and dropping what is cut off from the rest. Pistes that OpenStreetMap has only as outlines are left out, except in the areas with `outlines` (Glenshee and Cairngorm): `outlines.py` takes the name of an outline for the line inside it, or draws the line from its highest point to its lowest.

Touring routes (`tours.py`, which also works out climbs beside the pistes from the ski graph), summits (`peaks.py`), villages (`villages.py`) and toilets, restaurants, bars and shops (`amenities.py`) are drawn on the map but are in neither graph.

`analyze.py` holds one function per precomputed question. `terrain.py` looks up heights in the cached tiles. `latin.py` writes Bulgarian and Serbian names (and Greek) in Latin letters.

## 3. Write

`python -m skigraph.export` builds the areas in parallel and writes:

| Output | Holds | Loaded |
|---|---|---|
| `docs/index.html` | the whole app, a summary of every area and the overview map (about 1 MB, 350 KB gzipped) | first |
| `docs/winter/<area>.js` | graph, relief, touring routes, summits, villages, toilets, restaurants, bars, shops and precomputed answers (110 KB to 1.2 MB) | when the area is opened |
| `docs/summer/<area>.js` | walking graph and wider relief (300 KB to 2.8 MB) | when its summer map is opened, or a touring approach needs paths |
| `docs/pistes.js` | a light sketch of the pistes and lifts of every area, from `prints.py` (about 600 KB, 210 KB gzipped) | when the map of all areas is zoomed in |
| `docs/ground/<i>_<j>.js` | finer ground for that map, in tiles of 102 km around the areas, one height every 750 m, and `n<i>_<j>.js` four times smaller and finer within 11 km of an area, from `ground.py` (about 40 KB, 22 KB gzipped each) | when the map is zoomed in near them |
| `docs/live/<area>.js` | which of LiftRadar's lifts and pistes is which here (up to 25 KB), from `live.py` | when the area is opened, followed by today's state from liftradar.eu |
| `docs/en/`, `docs/fr/`, `docs/de/` and the other languages | plain pages for search engines, from `pages.py`, `parts.py` (resorts inside a linked area) and `ranks.py` (rankings) | on their own |
| `docs/lang/<language>.js` | the texts of the app in one language (45 to 75 KB), from `app/lang/` and `langs.py` | when that language is in use |
| `docs/fix/` | lists for mappers of what looks wrong in OpenStreetMap, from `fixes.py`, which reads `data/` itself (see "Map fixes for mappers" in FEATURES.md) | on their own |
| `docs/tops.json` | the highest lift station of every area, for the snow job below (7 KB) | never by the page |
| `docs/fonts/` | Barlow, the typeface, from `app/static/fonts/` | with the page |
| `docs/sw.js` | opens saved areas without a connection, see below | when a first area is saved |
| `sitemap.xml`, icons, manifest and so on | copied from `app/static/` or generated | as needed |

`index.html` is `app/template.html` with eight placeholders filled in: `/*NIGHT*/` (`app/static/night.js`), `{{NAME}}`, `{{COFFEE}}`, `{{HOST}}` (the address on posters), `/*TONGUES*/{}` (the languages in `docs/lang/`), `<!--SHARE-->`, `<!--AREAS-->` and `/*DATA*/null`.

With area names as arguments, only those areas are built again; the summaries of the others are read back from `docs/winter/`. A change to the Python that affects every area therefore needs a full export.

Pictures in `docs/img/` are the exception: `bench/pictures.js` takes them from the built map, and is run separately.

### The data files

Each file is a script that makes one call, `skiWinter("piau", {…})` or `skiTrails("piau", {…})`. A script tag works even when the page is opened from a folder, where `fetch()` does not. The page asks for `winter/piau.js?<hash>`, a hash of the contents, so a changed file is never served from an old cache.

Positions are whole metres east and north of the area's base station. Nodes and edges refer to each other by index:

- node: `[x, y, height, label, is a station]`
- winter edge: `u`, `v` (from, to), `t` (`run`, `lift` or `walk`), `r` (colour, 0 to 4), `n` (name), `len`, `drop`, `s` (seconds), `p` (points), and where they apply `f` (flat stretches as `[from, to]` in metres along the run) and `g` (1 for a drag lift)
- summer edges are packed tighter; `unpack()` in the template opens them

A change to this format has to be made in `export.py` or `trails.py`, in the template, and in `pages.py`, which reads the winter files too.

## 4. In the browser

`app/template.html` is the whole app: styles, markup and plain JavaScript, with no framework, dependencies or bundler. Its sections start with comments such as `/* Graph */`, `/* Questions */`, `/* Panel */` and `/* Relief … */`.

**Who computes what.** Answers that depend on the visitor's choices are worked out live. Slow ones that are the same for everybody come ready-made in the winter file.

| Live | Precomputed |
|---|---|
| routes, how far I can get, what suits my level, where I could get stuck, closed lifts, a few hours of skiing, and the longest and steepest runs once a colour is off or a lift is marked as closed | ski every run, meeting points, and the curiosities: random skier, near but far (`lab()` in `analyze.py`) |
| which pistes are in the sun, the dahu's runs | |
| hikes, how far I can walk, the way to a touring route, the nearest toilets, restaurants, bars and shops | longest and steepest runs on every colour, easiest way down, recommended day. Laps, farthest places, most-used links, sectors and how much each lift matters are still in the file: the order of the list of mountains and the plain pages use some, and no question shows them |

**State.** `S` holds the visitor's choices: area, season, question, colours, start and finish. `D`, `N` and `E` are the open area's data, nodes and edges.

**Closures.** `closed()` gives what directions must not use: lifts marked by hand (`S.closed`) and what is reported closed today, unless the visitor chose to show all (`heed`, kept as `ski-shut`). Only directions call it. Every other answer takes `S.closed`, so a new tool should do the same.

**Level.** Run times in the data are for an intermediate skier. `strap()` divides them by `skill`, one of `PACES`, kept as `ski-pace`. Answers worked out at export keep their choice of way; the ones that also keep a time say so (`onSkis()`).

**Snowboard.** `board` and `shy` are outside `S`, as they hold for every area. `strap()` adds the time to push to `e.s` of the runs with flats, and `toll()` is what a section counts for when comparing ways. `saddle()` applies a change of either, and has to clear any answer kept from before.

**The daily dahu.** `dahuNo()` is the number of the day and `dahuArea()` the area it picks, by hashing the day with each key, so a new area changes few other days. `dahuPair()` draws stations from a generator seeded with the day and area until a pair fits, and `dahuWay()` replays the choices made, kept as the first section of each. These are in the Graph section and use only `e.s0`, never a setting. `Q.daily` shows the puzzle on its area like any other question. `#daily` always opens today's, whatever area the address names. `dahuIntro()` shows the three rules instead of the choices until Start has written `ski-daily` on the device, or after How to play (`S.how`).

**Address.** The part after `#` names the area, season, question and language, as in `#avoriaz-steep-en`, or the country and mountain range the map of all areas is narrowed to, as in `#map-france-alps`. On a phone the bare address is that map and `#list` the list of areas; wide screens show both at once. `#list-bykm` sorts the list by that entry of `MEASURES`, `#stats` is an older address for the same, and `#stats-lab` opens the graph lab, drawn by `labs()` from `stats()` and `laws()` in `export.py`. `write()` sets it, `read()` parses it, and the `hashchange` listener calls `open()` for another area or season and `ask()` for another question. This is what makes links and the back button work. The season is named only where it differs from the one of today's date (`WARM`), so a link without one follows the date of whoever opens it. A link from a page about pistes names `winter`. What the address does not say, such as which route or piste to pick, waits in `wish` until the area has loaded (`wished()`): a favourite route, or the piste or lift behind a row of the sorted list. Links between friends add one more part, written by `pack()` and taken in by `heard()`: `at…` in `#piau-meet-at…` is a position, `to…` in `#piau-route-to…` a spot to go to. Both are in tens of metres from the base station, so they survive an update of the graph, where node numbers would not. Moving a base station breaks links already sent.

**What an area opens on.** `opens()` gives the first question of a season: the colours in winter, all the waymarked routes in summer, or mapping a hike where the area has none. That question is left out of the address. `above()` leads back to it, and `BETA` lists the activities that carry a Beta label.

**The menu.** `features()` lists what the menu holds on the page that is open, in groups of `[icon, name, what a tap does, other words, a line for the results, 1 if it is on the page or the map]`, and leaves out what an area lacks. `openMenu()` draws it in `#menu`, and `listMenu()` filters it. A new feature belongs there, with words people may type for it, and not on a page as well: what does stay on a page or the map gets the 1, and then only the search finds it. `geared()` shows the gear only where there is no menu. Its name is best the one it already has elsewhere (`NAME`, `GROUP`). Lifts and pistes come from `matches()`, the search of Navigate, and `headTo()` opens the way to one. Translations go by English text, so the menu of a restaurant is "Food menu" there, a text of its own.

**Hints.** `hint()` shows the three hints of a first visit in `#hint`, over the map, and `panel()` calls it each time. `HINTS()` holds the texts, with a summer version of the last two. `ski-hint` counts the hints that are over: `begin()` sets it to 0 when `known()` finds no earlier visit, and no value means none to show. `hint()` also decides when one has been followed: an area opened, a piste or lift tapped (in summer a waymarked route, or two taps where there is none), another question asked. Opening the menu (`openMenu()`) ends the third too. `greetAgain()` starts over. Keep it at three: to tell of something new, reword one. Then look at them at `#welcome` on a phone-sized and a desktop window, in a longer language such as German, and run `tests/test_hints.py`.

**Posters.** `posterOf()` says what goes on a poster: title, figures, metres on each colour, and the `view` the map has to show. `print()` draws the still one and each frame of the turning one with the map's own code: it borrows the two canvases, `cam`, `S`, `view` and the theme, sets them to the size of the sheet, and gives everything back before the browser paints again. A new variable that the drawing depends on therefore belongs in `was` there. `POSTER` is set meanwhile, and `lid()`, `fit()`, `north()` and `draw()` look at it. A device that cannot hold the full size gets half of it. `credits()` writes the credits on every kind, on the one to print only that of Copernicus; `cop` in the summary of an area (`export.py`) marks the seven with Copernicus terrain.

`film()` draws the 800 frames of the turning poster one after the other, faster or slower than they play, and encodes them with the browser's `VideoEncoder` (H.264); `mp4()` writes the file, without a library. `codec()` tells whether the browser can do this, and without it or WebGL the choice is not offered. Between two frames the canvases keep the size of the film, so a copy of the map covers them until the end. What one frame hands to the next is in `film.set`, and names fade by the time in the film (`FADE.f`), not by the clock.

`art()` is the poster to print. It does not use the map: `mountains()` walks over the heights of `D.terrain` and `D.around` column by column, from near to far, and paints what comes into sight in a few flat colours. It picks the summit that is high and steep on all sides, then tries places all around it and keeps the one with the best score. The line under which firs grow is a guess from the latitude, not data.

**Languages.** `tr(English, French)` holds every text. At export `langs.prepare()` adds to each call a short id and the values inside its English text, so in other languages `tr()` looks the id up in the loaded `docs/lang/` file and fills the values in. Keep each half one string, a template string if it has values; words picked by a condition inside it must be plain strings, as in `${n===1?'route':'routes'}`. Texts that come from a table (`DAYS`, `CUISINE`, `PERK`) or from the build (`nm()`, areas, countries, ranges) are looked up by their English words. To add a language, add `app/lang/<language>.json` and `app/lang/pages/<language>.json`, and its plural forms to `CATEGORIES` and `plural()` if it has none there. `tests/test_langs.py` checks the values and plural forms.

The plain pages are made in Python, where `t(English, French, x=…)` does the same with named values: `{x}`, or `{n|lift|lifts}` with the forms in the order of `CATEGORIES`. Their other languages are in `app/lang/pages/`, by English text, where `"addresses"` holds the words used in page addresses (`WORDS` in `pages.py`). Changing one of those words moves pages that search engines already know. Names of areas and runs are put in as they are, so a translation should not need to bend them: write "Pistenplan: {a}".

**Light and dark.** `app/static/night.js` runs before the first paint and decides which of the two it is, from the sun over the visitor. The export puts it inside the page, so that a saved page has it too, and the plain pages load it. `dress()` applies it, and `dusk()` looks again twice a minute. To see the other look while working on the app, change the clock of the browser (`page.clock` in Playwright), as `bench/pictures.js` does to take its pictures by day.

**Sun clock.** `castAt(t)` works out, for every point of the two height grids, the height under which the ground is in shade. `shadow()` does that in one pass along the sun's rays, a few milliseconds for an area. The graphics card gets those heights with the ground (`castUp()`) and shades each pixel under them (`clk` in the shader); `litBy()` compares them with the lines of the pistes. `CAST` holds the result while the question is open, and everything goes back to the usual light without it. The pieces of piste in the sun, and those of a dahu, are added to the end of `LINE`, after the first `OWN`. `#sunsw` is the button on the map, and `sunless` holds the question it goes back to. The code under `/* Sun */` must stay free of the browser, as `tests/test_sun.py` runs it in Node.

**One answer.** Each entry of `Q` is a question. Its `f()` returns the text for the panel and what to light up on the map. `panel()` shows the first and `draw()` the second.

**Coming snow.** `.github/workflows/snow.yml` runs `skigraph/snow.py` at 01:17, 07:17, 13:17 and 19:17 UTC from October to May. It asks Open-Meteo for the snow at every place in `docs/tops.json` and replaces `snow.json`, the only file of the branch `snow`, which never grows a history and never touches `main`. The page reads it from raw.githubusercontent.com (`SNOWFILE`), at most every half hour and only when it shows the map of all areas or the list of mountains in winter. `snowOf(area)` gives the cm for the days chosen on the map (`snowPick`), `snowWeek(area)` those of all seven and `snowDays()` the dates; `snowKey()` draws the Snow switch and, once it is on (`snowOn`), the box above the map. Without the file, or with an old one, the map looks as it did before. The job also runs when its own files change on `main`, and by hand under *Actions*. It fetches only `snow.py` and `tops.json`, so `snow.py` may use nothing else. GitHub [stops scheduled jobs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows) of a public repository that has had no activity for 60 days: after a quiet summer, turn it on again under *Actions*.

**The map** is three stacked canvases. `#land` is the relief, drawn with WebGL 2, or with flat shades where that is missing. `#top` is a 2D canvas with pistes, lifts, routes and names. While the map moves it draws quick frames, then one full frame when it stops. `#crowd`, above both, holds the simulated skiers. An area that has just been opened turns slowly, or sways on a phone (`SWAY`), (`spin()`) until the visitor touches the map or picks something; any other move of the camera ends it through `halt()` or `sail()`.

**Turning by hand.** `turn(a, x, y)` takes the ground under a point of the screen (`under()`) and keeps it there while `cam.az` changes; without that the map would turn around the middle of the whole area. A two-finger twist passes the point between the fingers. The buttons go through `swivel()`, which takes the middle of the free part of the map, or the visitor while the map follows them, and moves there with `voyage()`, so that the point holds still on the way too.

**Which side faces you.** `facing()` gives the direction an area is first seen from. On an upright phone it tries them all and keeps the one where the pistes come out largest, in `FRONT`; elsewhere it is the area's own `view`. `sunAt()` turns the light of the relief along with it, so that shades keep falling the same way on the screen.

**Simulated skiers.** `alive()` says when they belong on the map, and `enliven()`, called by `draw()`, runs them until it says no. Each one in `herd` is a link and the seconds spent on it; `onward()` moves them on and picks the next link at random among those in `view.fill`, so colours and lifts marked as closed hold for them too. `skiers()` draws as many as the free part of the map has room for. When frames come late (`lag`) they stop.

**How far can I get.** `wave()` takes the times from the start (`times()`) and gives, for each piste, when it has been skied; `within1()` adds up those within a time. `ripple()` keeps that answer while nothing it depends on changes, `flow()` plays it, and `spreading()` draws it when the answer has a `wave`, in seconds, with the colours of `heat()`.

**Between the two maps.** The map of all areas and the map of one area are separate scenes, in different projections. From high up the first shows heights 17 times over, from steeply above; on the way in `lens()` turns that into the view an open area has, so the two look alike where one replaces the other. Zooming in opens an area once its pistes fill most of the screen (`openK()`), and zooming out closes it at a smaller size (`leaveK()`), so that the map does not flip back and forth. `through()` decides this. `open()` notices when one map replaces the other: `crossing()` keeps a picture of the map that is left and `cross()` starts the new one at the same place, scale and direction. After a pinch the map stays under the fingers while the picture fades, and once they let go the area moves to the free part of the screen (`land1()`). A tap on a pin flies there first (`swoop()`) while the data loads, and then the camera moves on by itself. Turning back before the data is there cancels it. Zooming out and in again keeps the question and choices that were open (`kept1`). With reduced motion the maps change at once.

**The land around an open area.** The sky belongs to the view the page frames by itself. Once the visitor moves the map, `relief()` first draws the map of all areas behind the open one, lined up with it at its base (`elsewhere()` runs code with that map in place of the open one), and lets the sky fade (`spread()`, `veil`). Close to the scale at which an area opens, its own ground also takes the colours and light of that map (`lands()`, `look` in the shader), so nothing jumps there. `neighbours()` puts the names of other areas on it and fetches the nearest ones ahead. When the map comes to rest with the pistes of another area in the middle, `slip()` opens that one in place; a tap on its name does the same (`across()`). While a way is drawn, only the tap does.

**Keeping that zoom smooth.** The graphics card draws the land and the sketched pistes (`region()`, `sketches()`), only the blocks and areas in sight, and the whole-region mesh stays there when an area opens (`wide()`). Tiles of finer ground fade in over it (`finer()`), four downloads at a time, and run into the rough heights where no tile follows. While the map moves names keep their place at their pins, and are laid out again a few times a second.

**Kept on the device.** Text size, piste colours, units (`ski-units`), language, colours, ski or snowboard (`ski-board`), avoiding drag lifts (`ski-drags`), using closed pistes and lifts in directions (`ski-shut`), hiding the simulated skiers (`ski-crowd`), whether location is on and that the device has been here before (`ski-met`), how many hints are over (`ski-hint`) are in `localStorage`. So are the choices, score and days in a row of the daily dahu (`ski-daily`), and the favourites (`ski-favourites`, a list): an area by its key, a route by its area and name, because its place in the list can change when the map data is updated. Touring routes that share a name are told apart by start and length (`sameRoute()`). So are where the visitor sleeps and when the lifts close, by area (`ski-home`), and whether directions are silent (`ski-hush`). The visitor's position stays in the page, apart from the link made by `sendMe()`; a friend's position (`pal`) is never stored. The last weather forecasts (`ski-weather`) are kept there too. The page itself makes three kinds of outside request: today's openings (LiftRadar), the weather (Open-Meteo, which is sent the area's position, never the visitor's) and the coming snow (a file at GitHub, the same for everybody). Without a saved area there is no service worker, so the app needs a connection. The privacy note (`privacy()` in `pages.py`) tells visitors all this in both languages: a change to what is kept or contacted changes the note and its date (`REVISED`) too.

## Counting visits

[GoatCounter](https://www.goatcounter.com)'s script, from `gc.zgo.at`, is on every page: `COUNTER` in `pages.py`, which the export also puts into the app and the fix pages. The script counts the visit itself. `tally()` in the template adds `/map/<area>` for each area opened, once per page load. Nothing after `#` is ever sent, and it must stay so, as a sent position is there. GoatCounter skips `localhost` and files. What it collects is in the privacy note, so a change to one changes the other.

## Checks

`python -m pytest` builds every area from `data/` and also needs Node. The code between `/* Graph */` and `/* Questions */` in the template is cut out and run in Node, and its routes and closures are compared with networkx. That code must therefore stay free of anything that needs a browser, and those two comments must stay. Other tests check the files in `docs/`.

The tests run on every processor at once (`pytest.ini`, with pytest-xdist from `requirements.txt`). `tests/conftest.py` keeps the tests of one area together, so that it is built once, and starts with the largest areas. A full run takes about six minutes on four processors. While working, run only what the change touches: one file (`python -m pytest tests/test_sun.py`) or one area (`python -m pytest -k piau`). `-n0` runs them one after the other, for a debugger.

The slowest answers in `analyze.py` do without networkx: `betweenness()`, `lift_criticality()` and `meeting_points()` give the same numbers many times faster, and `test_shortcuts_match_networkx` compares them on the areas of up to 200 places.

Nothing runs the tests or the export automatically; the only scheduled job fetches the snow forecast. The steps for a change are: edit, export, test, commit `docs/` with the source, and merge to `main`. GitHub Pages then publishes it.

**One pull request at a time.** Every merge changes `docs/`, so a pull request that was tested earlier has to be exported and tested again on the new `main`. Doing that for all open ones after each merge is wasted, as the next merge undoes it. So they wait in a queue: only the first one merges `main` into its branch, exports, runs all the tests once and is merged. Then the next one starts. A test run still counts as long as no file has changed since.

To check speed, `node bench/bench.js docs/index.html` times dragging, zooming, turning and answering in Chromium (needs [Playwright](https://playwright.dev)); add `--shots dir` to save screenshots and every answer, to compare two builds.

## Publishing

GitHub Pages serves `docs/` from `main`, so rebuild and push to update the live app.

The name is `NAME` and the public address `SITE` in `skigraph/export.py`. They feed the page, the link preview, the sitemap and, for a domain of its own, `docs/CNAME`; set up the domain's DNS before merging a change to it. The icons and the preview picture are in `app/static/`. Browsers without scripts read the plain list of areas that the page starts with (`areas`), which links to the pages below.

## Adding a ski area

1. Add an entry to `skigraph/resorts.py`, and its lift count to `LIFTS` in `tests/test_graph.py`.
2. Run the downloads under [1. Download](#1-download).
3. Check the graph. Names, split lifts and missing links differ from place to place, and these keys of the entry correct them:

| Key | Does |
|---|---|
| `wider` | ties a resort to its linked area |
| `links` | adds a walk across a village or between two runs |
| `join` | puts together a lift mapped in pieces |
| `skip` | leaves out a lift the map shows no way back from, or only off-piste |
| `outlines` | draws the pistes, or takes their names, from outlines |
| `places` | names villages that are always shown, in larger type |
| `picks` | the runs recommended for a day, left out where no guide to them was found |

4. Export, take its picture with `node bench/pictures.js <area>`, and run the tests.

**In a new country**, add the country to `COUNTRIES` in `fetch.py`, widen `REGION` there to some 200 km around it, delete `data/raw/countries.json` and `borders.json`, and run the download again. A test checks that every area lies in one of the countries. `skigraph/places.py` reads the country and mountain range from the label of the area (`area` in `resorts.py`), so a new country or range needs a line there; the tests check it against the borders.

## Where to change things

| To change | Edit |
|---|---|
| An area, or add one | `skigraph/resorts.py` |
| Its country or mountain range, or their names | `skigraph/places.py` |
| Speeds, walking limits, how the winter graph is joined | the constants at the top of `skigraph/build.py` |
| A precomputed answer | `skigraph/analyze.py`, `payload()` in `skigraph/export.py`, and `Q` in the template |
| A live answer | the `Graph` section and `Q` in the template |
| The daily dahu | `dahuPair()` and its neighbours at the end of the `Graph` section for the puzzle, `Q.daily` and the code above `Q` for the page |
| Meeting a friend, the countdown home | the `Meeting a friend` section in the template, and `midway()` and `lastWay()` in `Graph` |
| Voice, buzzing and steps that change by themselves | `say()`, `stepWords()` and `reached()` in the template |
| The weather | the `Weather` section, `sky()` and `Q.weather` in the template |
| The coming snow | `skigraph/snow.py` and its workflow, `snowKey()` and `week()` in the template, and the colours `snow` in `THEMES` |
| The sun clock | `Sun` in the template, `castAt()` and what follows it, and `Q.sun` |
| When it is light or dark | `app/static/night.js` |
| Favourites | the `Favourites` section in the template, and `sameRoute()` in `Graph` |
| Posters | the `Poster` section in the template |
| A question about an area | `NAME`, `GIST` and `Q` in the template, and its place in the menu |
| Something in the menu | `features()` in the template; a question about pistes that needs no icon goes in `REST` |
| A screen that is not about one area | `SHELF` in the template, for its place in the menu and its button above the list on wide screens |
| A way to sort the list of mountains | `MEASURES` in the template, and `stats()` in `export.py` for its figures |
| Look, wording or controls | `app/template.html` |
| The plain pages | `skigraph/pages.py` and `app/static/page.css` |
| The pistes on the map of all areas | `skigraph/prints.py`, and `sketches()` in the template |
| A resort inside a linked area that gets its own page | `PARTS` in `skigraph/parts.py`, then `bench/pictures.js <area>` |
| The rankings | `skigraph/ranks.py`, and `RANKS` in `skigraph/pages.py` |
| The note link on a tapped piste or lift | `osmNote()` in the template |
| The lists for mappers | `skigraph/fixes.py`: `FIXES` for the areas, the rules and the texts |
| The privacy note, or its contact | `privacy()` and `CONTACT` in `skigraph/pages.py` |
| Counting visits | `COUNTER` in `skigraph/pages.py`, `tally()` in the template |
| The name or address of the site | `NAME` and `SITE` in `skigraph/export.py` |
| The Buy Me a Coffee button | `COFFEE` in `skigraph/export.py` for its address, `coffee()` in the template for its looks, `posterCard()` for the one under a poster |
| Anything in `docs/` | not by hand: export overwrites it, and `bench/pictures.js` the pictures |

### Saved areas

"Save for offline" puts an area's two data files, the page and its fonts in one browser cache, `dahu-offline`. `app/static/sw.js`, a service worker, answers from it. It is registered with the first saved area and removed with the last, so other visitors never have it.

- **The page fills the cache, the worker only reads it.** The code is under `/* Offline */` in the template.
- **Page:** the network comes first, and the saved copy after a failure or 4 seconds. An update is therefore never held back.
- **Data:** the saved copy comes first, as its address has the hash of its contents.
- **Fonts:** the saved copy comes first, so a changed font file needs a new name.
- **Updates:** each visit with a connection downloads what changed in the saved areas. The newer page is saved only once the data it asks for is, so the two always match.

Saved areas belong to one address: a move to another domain means saving them again. The worker does nothing when the page is opened from a folder. A change to the worker has to keep working with pages saved earlier.
