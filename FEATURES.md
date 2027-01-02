# Features

What each part of the app does, the rules it follows and the limits of its data. The [README](README.md) is the short introduction, and [ARCHITECTURE.md](ARCHITECTURE.md) explains how the code is put together. Names `like this` say where to look in the code: in `app/template.html`, unless another file is given.

- [Questions and how they are answered](#questions-and-how-they-are-answered)
- [The daily dahu](#the-daily-dahu)
- [Where am I?](#where-am-i)
- [Open today](#open-today)
- [Weather](#weather)
- [Coming snow](#coming-snow)
- [Sun clock](#sun-clock)
- [Navigate: directions, toilets, restaurants, bars and shops](#navigate-directions-toilets-restaurants-bars-and-shops)
- [Ski touring](#ski-touring)
- [Summer](#summer)
- [The map](#the-map)
- [The page](#the-page)
- [Pages for search engines](#pages-for-search-engines)
- [Map fixes for mappers](#map-fixes-for-mappers)

## Questions and how they are answered

| Question | Method |
|---|---|
| Ways from A to B | Dijkstra: the fastest, then again with what it used counting for more, or left out, for up to two others |
| Best place for a group to meet | `closeness_centrality` |
| Where do my friend and I meet soonest | two Dijkstra searches, then the lift station with the smallest time for whoever arrives last (`midway()`) |
| When do I have to turn back | the way home that reaches its last lift soonest (`lastWay()`) |
| What can I ski at my level, or with a lift closed | descendants and ancestors of the base |
| Where could I get stuck | reachable from the base, but not an ancestor of it |
| Which pistes are flat on a snowboard | stretches of 200 m or more under 3%, from the terrain |
| Easiest way down from each lift | shortest path on the lowest colour that connects |
| A recommended day (hidden for now, `PICKS` in `export.py`) | runs picked from guides and reviews, linked by shortest paths |
| How far can I get | shortest times from the start: a piste counts once you can reach its top and ski it in the time on the slider |
| What can I ski in a few hours | greedy: most new skiing per minute, always leaving time to get back |
| Ski every run | directed Chinese postman: `network_simplex`, then `eulerian_circuit` (close to the best on areas where separate loops have to be joined) |
| Longest run without a lift | `dag_longest_path` |
| Steepest runs | average gradient, and the steepest 100 m in a row along the run (red and black only) |
| Which pistes are in the sun | the place of the sun, and the shadows it throws over the terrain, see [Sun clock](#sun-clock) |
| The dahu's runs | the slope of the ground across each piste: stretches of 200 m or more with the hill on one side |
| The random skier | a Markov chain that picks each way on with equal chance: its stationary distribution, and expected hitting times from the fundamental matrix |
| So near, yet so far | all-pairs `dijkstra`, over places 50 to 200 m apart |
| Graph lab, in the menu | how hops grow with the number of junctions, ways per junction, first digits of piste lengths against Benford's law, and the strangest areas. *Most vertical per hour*, from the shortest path back to each lift, and the busiest junction, from `edge_betweenness_centrality`, are ways to sort that list |

`skigraph/analyze.py` has one function for each answer worked out ahead of time; the rest are computed in the browser.

### Times and levels

Default lift speeds, the 90 second boarding time and walking limits are assumptions, set at the top of `build.py`. Ski speeds come from the [GPS tracks of 1,259 skiers at La Plagne](https://arxiv.org/abs/2011.11976), stops on the piste included: one for each colour, where black is slower than blue and red. "Your level" in the settings (beginner, intermediate or advanced) makes every ski time longer or shorter.

### Linked resorts

Linked resorts are one graph, so every answer can use the pistes of all of them. Avoriaz and Montgenèvre open on their whole linked area; a switch narrows the map to the resort alone.

### Piste colours

Each colour can be switched on or off. Nothing harder than the hardest one chosen is ever used; an easier colour that is off costs eight times its time, so it only serves as a link. The longest run and the steepest runs are stricter: they use the chosen colours alone, and say how much of the way has no colour on the map.

### Ways from A to B

`ways()` gives up to three to choose from. The others take at most 35% and four minutes longer than the fastest, are no harder, and differ by their lifts and pistes for at least 30% of the time on them. Drag lifts, or any lift or piste of the route shown, can be left out for that area until it is closed.

Directions name the lifts to ride and the pistes to follow, leaving out stretches too short to look for (`SIGN_M` and its neighbours in the template); every section is one tap away. **Start** shows one step at a time in large type, with a sketch of it. Every way has it: from A to B, to a toilet, restaurant or shop, to the start of a touring route, a mapped hike, a waymarked route (a step to each landmark) and the day plan. Start and finish are found by searching lift stations and pistes, by tapping the map, or from the phone's location.

### Hands in gloves

While the steps are open the screen stays on, where the browser can do that. Each step is read aloud; the speaker button turns that off, and the choice is remembered. Only voices stored on the device and in the language of the app are used, as others would send the words to a server. Without such a voice the button is not there.

With the location on, the steps change by themselves (`reached()`): at the end of a step, and at each new piste inside one, the phone buzzes and says what comes next. That happens 35 to 90 metres before the point, sooner at higher speed, and only with a position good to 60 metres. Someone already on the next step is taken there. iPhones do not let web pages vibrate, so there the voice is the signal. With the screen locked or another app in front, the page gets no position and stays silent.

### Meeting a friend

*Meet friends* sends a link with the visitor's position, through the phone's own share sheet or copied. The friend's phone opens the area, asks where they are, and lists up to three lift stations by the time of whoever gets there last, each at their own level, hardest colour and pace, on skis or a snowboard. Only stations both can leave again towards the base are offered, where there are any. A second link sends the chosen spot back, and opens as a route to it.

The link holds the position to 10 metres, the minute, the hardest colour, the level and whether they snowboard. It is the part of the address after `#`, which browsers do not send to websites. The position does not update: the page says how old it is, and warns after 30 minutes. Times assume both leave now.

### Home in time

*Be home by* takes where the visitor sleeps and when the lifts close, both kept on the device for each area. It shows the latest time to turn back: closing time, less the time to board the last lift needed, less 10 minutes in reserve. From the top of that lift the way home is all downhill or on foot. Where no lift is needed it says so. Closing times are typed by the visitor, as no open source has them for all areas, and one time stands for all lifts.

The countdown shows on the map and in the directions for the rest of that day, follows the location, and warns 30 and 15 minutes before and when time is up. It is a web page, so it cannot warn while it is closed or the phone is locked.

### Snowboard and drag lifts

The settings switch between ski and snowboard. On a snowboard the flat stretches are dotted on the map, listed by piste and named in directions, and their length is counted at 1.5 m/s, pushing on one foot. That time counts double when looking for a route, so it goes around a flat where that costs less. Skiers and snowboarders can avoid drag lifts too, with the button on a route: it is remembered, applies to day plans as well, and drag lifts are then used only where nothing else leads there. `flats()` in `analyze.py` finds the stretches. They are estimates: where a track crosses a steep slope the terrain data is too rough to tell, and nothing is marked. The reference answers worked out ahead of time (where to meet, farthest places, every run) stay those of a skier, and say so.

### The dahu's runs

A dahu has shorter legs on one side, so it needs the hill always on that side. `#piau-dahu` shows the pistes that suit the left and the right dahu, longest first. `sides()` compares the ground 60 m to the left and right of a piste: it counts from a slope of 8 in 100 across it (`ONESIDED`), and up to 75 m without one do not end a stretch (`SLACK`). Sections of a piste that follow each other count as one.

### Comparing areas

The list of mountains can be sorted: by height, length, lifts, steepness, the longest run and more, or in summer by the length of footpaths and the number of waymarked routes (`MEASURES`). Each area shows the value it is sorted by, and where a piste or lift is behind it, its name; a tap then opens the area on that piste. The search box and the two menus work with any order. Sorted by coming snow in dark mode, the rows run from dark for the most to pale for the least, as the pins of the map do. The order is in the address, as in `#list-bykm`, and the older `#stats` opens the list by length of pistes. Totals for all the areas are at the top of the graph lab (`#stats-lab`), where a resort inside a linked area is counted once, with that area.

## The daily dahu

A puzzle a day, the same for everyone, opened from the top of the list of mountains or at `#daily`. The first time, three rules and a **Start** button show before the puzzle; **How to play** brings them back. It names two lift stations, and the player picks a way on at each junction, in the panel or on the map, without going back. Where there is only one way on, the way continues by itself. While playing, the panel names B, says what the last choice cost and asks which way to go next; where the way out of A had no choice, it says what was already taken. Each choice then shows as good (it costs less than 20 seconds over the best one), a small detour (less than 3 minutes) or a long one. The score is the time of the best way as a percentage of the player's, with the good choices counted as perfect. *Share my score* sends the score and a row of coloured squares, which give nothing away.

- **Same for everyone.** The date on the visitor's device picks the area and the two stations (`dahuArea()`, `dahuPair()`), so there is no server and no list to keep up. Times are those of an intermediate skier on skis with everything open, whatever the settings or today's closures. An update of the site that changes the areas or the map data can change the puzzle of that day.
- **Worth solving.** The best way takes 15 to 70 minutes and 2 to 5 lifts, and has 4 to 8 choices, at least 3 of which cost 45 seconds or more when wrong. A test checks that every area gives such a puzzle. Small areas have few of them, so the same one can come back there months later.
- **Kept on the device.** The choices of the day, the last score and the number of days in a row. *Show me the best way* gives up, and ends that row.

Ways on that never lead to B are not offered. The Navigate button is hidden during the puzzle, but nothing stops a player from looking up the answer.

## Where am I?

The button on the map marks the visitor's position, names the nearest piste or lift and follows them until the map is dragged. It asks for permission once, stays on for later visits until the button is tapped again and is used on the page only. It leaves the page only in a link the visitor chooses to send (see [Meeting a friend](#meeting-a-friend)). Inside the resort, up to 2 km from a junction, routes start from there unless another start is picked. `track()` and `mine()` in the template are the only way to the position; a position less certain than `VAGUE` metres is not used.

## Open today

The page asks [LiftRadar](https://liftradar.eu/api) (CC BY 4.0) which lifts and pistes the resorts report open, and directions avoid what is closed. The browser asks it directly, when an area opens and at most once an hour after that, so this needs no server and no scheduled job. LiftRadar reads the resorts at about 08:20, 09:40 and 13:40, so a lift that closes later still shows as open; the page always gives the time of the report.

- **Only directions avoid closures** (`closed()`): routes from A to B, the way to a toilet, restaurant or ski tour, and the way home in the turn-back countdown. The map draws closed pistes and lifts dashed there. Every other answer, such as what suits my level, how far I can get, day plans and where to meet, counts all pistes and lifts, and the map draws them as usual. A day plan still lists what on it is reported closed. A lift the visitor marks as closed by hand is left out everywhere.
- **Show all.** "Closed pistes and lifts" in the settings makes directions use and draw what is closed too (`ski-shut`). The button under a route switches the same setting. What is reported closed on a route is still named under it.
- **Never open by mistake.** A lift or piste is open or closed only when a report read today says so, by an id and name known here. A report from another day, one the resort itself dated earlier, two that disagree or none at all make it unknown. Unknown ones stay in routes and are listed under them (`today` in the template).
- Nothing is avoided when the report was read before 09:30 (`EARLY`), as lifts that have not started yet read as closed, from 17:00 (`LATE`), as visitors are then planning another day, or when no lift at all is open. When closures leave no way from A to B, the usual route shows with what is closed on it.
- `skigraph/live.py` works out ahead of time which of LiftRadar's lifts is which of ours, by name, then by the height of both ends or, for pistes, height and colour. What cannot be told apart is left out. It writes `docs/live/<area>.js`; areas without one say that openings are not known.
- Run `python -m skigraph.live` and then the export at the start of a season, or when many lifts of an area show as unknown. `data/live.json` holds names, ids and heights only, never a state. The heights come from OpenSkiData (© OpenStreetMap contributors, ODbL).
- The files read are marked experimental by LiftRadar and may change without notice; everything then shows as unknown.

## Weather

Each area opens with a line of weather: the temperature at its highest lift, and the snow, wind or sky to expect. It leads to `#piau-weather`: now, the next 24 hours and seven days, at the top or the base, with new snow, gusts and the freezing level. Hours and days are those of the area (`ZONES`).

The browser asks [Open-Meteo](https://open-meteo.com/) directly, with no key and no server. It is free for non-commercial use only, up to 10,000 calls a day, under CC BY 4.0, so the credit under the forecast has to stay. Its terms count voluntary donations as non-commercial, which covers the Buy Me a Coffee button. Check them again before adding adverts or anything paid. A forecast is asked for again after half an hour (`FRESH`). The last six areas are kept in the browser for a day (`KEPT`), so there is something to read without signal; the page then says how old it is. These are model estimates, not the resort's own measurements, and snow depth is left out on purpose because models are poor at it in mountains.

## Coming snow

In winter the map of all areas has a **Snow** switch. Switched on, the pins are coloured by the new snow forecast for the next seven days, today included, from grey for none through pale to dark for the most, and the names carry the amount. A tap on a day shows that day alone. Areas with most snow are named first. A tap on the title of the box lists the five areas that get most, in the chosen country and mountain range. The list of mountains can be sorted by the snow of the seven days, with the switch on or off. The switch starts off at each visit.

- The amounts are for the highest lift station of each area, as on its weather page, and are estimates by weather models. Today's is for the whole day, so part of it may have fallen already. Days are counted in Paris time everywhere. They say nothing about the snow that was there before, and the last days are less certain than the first.
- They come from [Open-Meteo](https://open-meteo.com/) too (CC BY 4.0, credited in the list), but through one file made four times a day for everybody, from October to May. Asking for 217 areas counts as 217 calls, so about 46 visitors a day would use up the free limit if each browser asked by itself.
- A forecast older than 30 hours (`STALE`) is not shown, nor an area with a day missing: its pin is then yellow, as in summer.

## Sun clock

The sun button on the map of an area (`#sunsw`) turns the sun clock on, and a second tap brings back what was open before. A map that was moved by hand stays where it is. It is not there in summer.

`#piau-sun` shows which pistes are in the sun and lays the mountains' shadows over the map. It opens on the time it is now and moves on with it, every half minute. The slider goes from sunrise to sunset, **Play the day** runs through it in twelve seconds, and **Now** goes back to the real time. The curve over the slider is the share of the pistes in the sun all day long. Once the sun has set, the slider is that of the next day.

- Times are those of the area, wherever the visitor is (`ZONES`).
- The sun's place is worked out from the date and the position of the area (`sunOver()` in `app/static/night.js`), to a fraction of a degree. Sunrise and sunset are for a flat horizon, without the few minutes that the air adds.
- Shadows come from the same heights as the relief: the fine grid of the area and the rougher ring of mountains around it. Trees, buildings, and mountains beyond that ring are left out, and a clear sky is assumed.
- In the far north the sun does not rise around midwinter. The page then says so and shows no slider.

## Navigate: directions, toilets, restaurants, bars and shops

**Navigate** is a button on the winter map, apart from the tabs (`NAV` in the template). Like the buttons for the visitor's place and the sun clock beside it, it shows an icon only; its name appears under the mouse and is read out by screen readers. It opens `#avoriaz-go`: a search box that leads to the way from A to B, and each kind of place once, with the closest one and the time to it. The kinds are toilets, restaurants, bars, places to buy a ski pass, ski rental, ski schools, groceries, bakeries, pharmacies and cash machines (`GROUP`).

Picking a kind (`#avoriaz-eat`) shows those on the map and lists them by the time to get there from a lift, a piste, a village or the phone's location, on the colours the visitor skis. **Closest toilet** (or restaurant, and so on) takes the phone's location and opens the first of the list. A place shows what OpenStreetMap knows of it (food, terrace, hours, phone, website, menu), the piste and lift beside it, how long it takes, the way there (`approach()`, as for ski touring, but keeping to streets and paths where there are some, and searching up to 3 km around when none is near) and the other places around it. The map then shows every kind around it, the chosen kind filled in. **Photos and reviews** opens a Google Maps search for its name and village. Outside Navigate, toilets, restaurants and bars by the pistes show once the map is zoomed in.

`skigraph/amenities.py` keeps what lies within 1 km of a piste or lift station and leaves out private toilets. "By the pistes" means within 120 m (`PISTE_M`). Cafés, fast food and staffed mountain huts count as restaurants, pubs as bars. A sports shop counts as ski rental if the map says so or its name is that of a rental chain (`RENTS`); the others are listed with a line that says to ask first. Ski schools are found by tag or by name (`SCHOOL_NAME`), as many are mapped as a plain building or office. Most ticket counters do not say on the map what they sell: one counts as selling ski passes by its name or the lift company, or, when it has no telling name, within 150 m of a lift (`sells_passes()`). Opening hours are shown as mapped and are not used to hide anything, since few places have them.

## Ski touring

Touring is in beta: its tab and its pages carry a **Beta** label (`BETA` in the template). It is open to everyone.

Where OpenStreetMap has ski touring routes (`piste:type=skitour`) around a resort, a **Touring** tab draws those that start within 500 m of a lift or piste (`START_M` in `tours.py`), to pick there or from a list, with length, climb, time up, a height profile and a GPX file. Six Pyrenean areas have none there and use [Camptocamp](https://www.camptocamp.org) instead: up to 30 routes each with a drawn track and a ski rating of at most 3.3, best documented first (`CAMP_*` in `tours.py`).

- `skigraph/tours.py` downloads them (`python -m skigraph.tours`, cached in `data/tours*.json`), joins their pieces and measures them. They stay out of the graph, so no route, day plan or total uses them. Away from the pistes the app never makes one up.
- **Beside the pistes** (`beside()`): up to eight climbs per area, from the base or a lift near a village to the top of a lift, along the easiest pistes and never a black one. They are worked out from the piste map, and the page says so and asks visitors to check with the resort. Areas in Italy, where climbing on pistes is forbidden unless the resort allows it, and areas in `NO_CLIMB_AREAS` have none.
- Stretches on ground of 30° or more are red. That is the steepness of the ground itself, read across 50 m of terrain data, so short steep pitches are missed and slopes above the route are not looked at. The page says that it knows nothing about snow or avalanche risk.
- Time up is Munter's rule at 4 units an hour, a unit being 1 km or 100 m of climb.
- **Getting to the start** (`approach()` in the template) finds the quickest way from a lift, a piste, a village or the phone's location. It joins the winter graph to the roads, tracks and paths graded easy in `docs/summer/`, loaded only when lifts and pistes do not lead there. Other summer paths are never used, since they can cross avalanche slopes in winter, and at most 300 m at either end is off the map. Beyond 6 km on foot it only offers directions by car, a Google Maps link that carries the start and nothing about the user.
- Unnamed routes are called after the landmark at their top, or the nearest one.

## Summer

The **Hike** tab of an area swaps the pistes for footpaths, and **Ski** brings them back, at any time of the year. `#piau-summer` opens the paths directly. The map and the list of all areas have no switch: they are about hiking from May to October and about skiing the rest of the year, by the device's date (`WARM`), and so is an area when it is opened from them. An address of an area that names a season (`#piau-winter`) or a question about pistes opens that one whatever the date. Zooming out of an area and straight back into it keeps what was open.

Hiking is in beta: its tab and its pages carry a **Beta** label, and it is open to everyone. The **Hike** tab opens on all the waymarked routes of the area, on the map and in a list, and the other two questions are in the [menu](#the-menu). Hemsedal and Jahorina have no waymarked route in OpenStreetMap, so the tab opens there on mapping a hike (`opens()`). `#piau-summer-hike` opens that directly elsewhere.

- **Map a hike**: up to eight stops, one way, there and back, or as a loop that avoids the way out (paths already used cost three times their time). It gives distance, climb, time, difficulty, a height profile, directions and a GPX file.
- **Waymarked routes**: the signed walking routes in OpenStreetMap that cross the map, drawn in the colour of their difficulty and picked there or from a list. Where several share a path, a tap opens the shortest and lists the others. The open route shows its length, climb, descent, walking time, difficulty, height profile, kinds of path, the landmarks along it with the time to each, a link to drive to its start and a GPX file, and can be turned round. OpenStreetMap gives its paths in no order, so `tread()` works out how to walk them: branches and variants stay on the map but out of the figures, and gaps are named.
- **Where can I walk in a few hours**: huts, lakes, passes and peaks that can be reached and returned from in time.

Times follow DIN 33466: 4 km/h on the flat, 300 m/h up, 500 m/h down, the smaller part counting half. Difficulty is OSM's `sac_scale` in four steps; paths without one are shown as not graded and are always allowed, with a warning. Lifts are only landmarks, because OSM rarely says which run in summer. The map reaches 2 to 4 km beyond the ski area.

Footpaths load from `docs/summer/<resort>.js` when a summer map is first opened.

## The map

### All areas

On a phone the home page opens on the map of all areas, and a second tab holds the list of mountains (`#list`), highest first, with its search box, the same two menus and the choice of order. The screens that are not a mountain, the daily dahu and the graph lab (`SHELF`), are in the [menu](#the-menu). Wide screens show the map and the list side by side, without tabs or menu, so those two have buttons above the list there. Zoom in on that map to see the pistes, and further to open an area; zoom out of an area to come back. The land goes on around an open area once its map is moved, with the areas next to it: move the map across to one, or tap its name, to open it.

Two menus narrow that map to a country, a mountain range or both, and move it there; on wide screens the list beside it follows. The choice is in the address, as in `#map-france-alps`. An area on a border counts in both countries.

The map shows every country with an area whole and fades out over the 175 km around them, so it has no visible edge.

### Turned to fit the phone

On an upright phone a resort opens turned to the side from which its pistes come out largest, which can be from the north; the compass shows where north is. About a third of the areas come out at least half as large again. Areas that gain less than 15% keep their usual view, and so do wide screens.

### Turning the map

A twist with two fingers turns the map around the point between them, and the two turn buttons turn it around the middle of the map, so what you are looking at stays in place when zoomed in. While the map follows your position, the buttons turn it around you. The map starts to turn only once the fingers clearly twist, so that a pinch to zoom leaves it as it is.

### Simulated skiers

On the opening screen of a resort in winter, dots ride the lifts and ski the pistes in the colours picked, reported closed or not, at 60 times real speed. **They are not real people**, and the map says so: each takes a way at random at every junction, so a crowd on the map says nothing about queues. A row in the settings turns them off. They also stay away with reduced motion set on the device, and on phones too slow to draw them smoothly.

### How far can I get

A wave of colour spreads from the start over the lifts and pistes, up to the time on the slider, with the share of the pistes reached. It starts at the place last used as a start, or at a tap on the map, and the details of a piste or lift have a button for it. It knows nothing about queues or breaks, and does not count the way back: for that, use "A few hours".

### Relief

The relief is shaded per pixel with WebGL 2, with a coarser ring of mountains around each resort (`AROUND` in `fetch.py`) for the skyline. Without WebGL 2 the map is drawn with flat shades and no ring.

### Summits and villages

Summits are named with their height, which phones show once zoomed in. OpenStreetMap has several hundred around each resort, so those farthest from any higher summit come first, and a Wikipedia article counts double. Names hidden behind higher ground are left out.

Villages are picked the same way, by their distance to a larger one, and more of them show once zoomed in, as do hamlets away from the pistes. The `places` of a resort in `resorts.py` are always named and in larger type; the rest come from OpenStreetMap (`villages.py`), leaving out those that repeat one of `places`.

## The page

### Tabs and addresses

The tabs of a resort are activities: skiing, ski touring where there are routes, and hiking where there is a summer map (`ACTS`). Touring and hiking carry a Beta label. Hiking opens on the waymarked routes. Skiing opens on the weather, the four colours and what is open today. The other questions are in the [menu](#the-menu) (`NAME` and `GIST` hold what a search result says). Each question has its own address, such as `#avoriaz-steep-en`, so the browser's back button returns to the first page. The map of a resort turns slowly once it is opened, until the map is touched or something is picked. On phones it sways a little to each side instead, because it is turned to the side that fits an upright screen best. It stays still with reduced motion set on the device.

### The menu

**Menu** is the last tab at the bottom of the screen, in every area and, on a phone, on the two home pages. It opens one sheet without submenus (`features()`). Everything has one place: what is in the menu is not on the pages too, and what a page or the map already shows is not in the menu. So the weather, what is open today, the round buttons on the map (the visitor's place, the sun clock and Navigate) and the search, order and snow of the home pages are not on the sheet. What a skier needs on the day has an icon, in groups: get around, plan your day, and the app, with the poster, the settings and saving for offline. The longest run, the curiosities, the daily dahu and the graph lab are names only, at the end. In summer the sheet holds the walks instead of the questions about pistes, and on the home pages the daily dahu, the graph lab, the settings and the hints. What is not available is left out, such as toilets where none is mapped. Wide screens show the map of all areas beside the list with everything in sight, so there is no menu there, and a gear at the top opens the settings. So it does on the daily dahu, which has no tabs.

In an area, the search box at its top finds a feature by its name or by other words for it, such as "lunch" for food and drink, in the language of the app. It also finds what is on the page or the map, such as the weather or Navigate. After the features come the lifts and pistes by that name and open the way there. Capitals and accents do not matter. The sheet opens without the keyboard, and takes the full height of the screen while searching, so that the box stays in sight.

At the foot of the sheet stands a goat emoji, without a label. A tap makes it hop and tell what a dahu is (`egg()`). It steps aside during a search.

### Tapping the map

A tap on the winter map picks the closest piste or lift and gives three answers about it, each a button to the whole answer (`three()`):

- **Take me there:** the time from the visitor, or else from the start they picked or the base, with today's closures and their colours.
- **How far from here?** The share of the pistes within an hour of the tapped place.
- **What is near?** The closest toilet, restaurant or bar, and the time to it.

The figures of the piste or lift follow, with buttons to start a route there or to mark a lift as closed. Under them, **Something wrong here?** opens OpenStreetMap's page for a new note, at the tapped point or halfway along the piste or lift if it was picked another way. The visitor writes and sends the note there, and OpenStreetMap may ask them to sign in; the app sends nothing itself. Mappers read notes, and a fix reaches the app with the next map update. "From here" means the junction nearest to the tapped point, along that piste or lift. The tap does something else where the question needs it: it picks a start or finish in directions, the start in "How far can I get?", a route in touring, and a stop of the hike in summer.

### The panel

On phones the panel slides over the map and rests at one of three heights (`SNAP`). It can also be put away altogether, with the arrow at its top or by dragging it down past the lowest height, and a **Show panel** button brings it back. On wide screens a tab on the edge of the side column does the same (`stow()`).

### Settings

The top bar is 60 px high on phones (`BAR`). The settings are in the [menu](#the-menu), or behind the gear where there is none: text size, piste colours that stay apart with red-green colour blindness (`APART`), whether directions avoid closed pistes and lifts, the simulated skiers, language, and a button to add the app to the home screen. Where the browser has an install window the button opens it; on iPhone and iPad, which have none, it says where to tap (`toScreen()`). It is hidden once the app is installed. Text size starts from the phone's or browser's own setting where the browser shares it (`phoneSize`) and zooms everything but the map (`--z`). Buttons are at least 44 px high. Each area opens with the colours picked last.

**Units**: everything stays metric inside, and `ht()`, `kms()`, `dist()`, `deg()`, `cm()` and `kmh()` turn it into feet, miles and °F where it is written out, so new text should use them and never add " m" or " km" itself.

The settings also list the saved maps (`stored()`) and hold the links under About (`about()`).

**Light and dark** are not a setting. The app is light by day and dark at night where the visitor is, and changes by itself when night falls. The dark mode of the device plays no part. Night is when the sun is more than 6° under the horizon. The place is the visitor's position while their location is on, or else the city of their time zone in Europe; elsewhere the clock gives a rough one (`whereabout()` in `app/static/night.js`). The plain pages do the same. Colours used by the page are the CSS variables at the top of the template; colours drawn on the map are in `THEMES`.

### Languages

The app is in English, French and 22 more European languages: it follows the browser language, the settings have a list, and addresses like `#avoriaz-fr` open one resort in one language. English and French sit inline in the template as `tr('English','French')`. The others are in `app/lang/<language>.json`, by English text; `skigraph/langs.py` explains how values and plurals are written. After adding or changing a text, run `python -m skigraph.langs`, which lists what each language lacks, and translate it. Until then it shows in English. The texts of the plain pages for search engines are in `app/lang/pages/`, in the same way. The notes on single resorts and the privacy note are in English and French only.

### Hints for a first visit

A first visitor lands on the real map and gets three short hints, one at a time, in a dark card over it. On the map of all areas: tap a ski area or zoom in to it. In an area: tap any piste or lift for the way there, how far you can go from it and what is near. Then: everything else is in the menu, such as the closest toilet, meeting friends and ideas for the day. In summer the last two speak of the waymarked routes and of walks. Each goes by itself once it has been followed, or with its cross. A link straight to an area starts at the second. Anyone who used the app before on that device sees none. "Show the hints again" in the menu of the home pages, or at the end of the page on a wide screen, or `#welcome`, starts them over. On a phone an open area's hint steps aside while a message shows in the same place.

### Favourites and offline

**Favourites** are kept in the browser, on that device only. The star in the top bar saves the open area; the star beside the name of a waymarked or ski touring route saves that route. They are listed at the top of the home page, above the areas saved offline, and a route opens straight on its map.

**Save for offline**, in the menu of an area, keeps an area on the device, so its map and routes open without signal; saved areas come first on the home page. Links and areas that were not saved still need a connection.

### Posters

**Make a poster** turns the open area into something to share or print. It is in the menu of an area. A button on a route from A to B, the longest run, a ski touring route, a mapped hike or a waymarked route puts that route on the poster, with its own figures. From the list of waymarked routes the menu makes a poster of them all. There are three kinds:

- **To print**, the first choice: an illustration of the mountains in a few flat colours, without the map, the pistes or the figures. It shows the real ground around the most striking summit of the area, with heights drawn steeper than they are, and names the area and that summit. It is signed La Piste du Dahu, with the horns of the icon, and has no web address. The trees are drawn where forest is likely at that height and latitude, not where there is one. A JPEG of 3240 × 4584 pixels in the shape of A4 and A3. On a route it is the poster of the whole area.
- **Still**: a JPEG of 2160 × 2700 pixels (4:5).
- **Turning**: a video of 32 seconds in which the map makes one full turn, so it can play round and round. MP4, 1080 × 1350 pixels (4:5), about 10 to 12 MB, without sound. The still one shows while the video is made, with how much is done. Browsers that cannot make such a video, or draw the map without the graphics card, do not offer it.

The turning and the still one have the name, the map turned to fill the sheet, a band with the length of each piste colour, and the figures. Each colour is as wide as its share, but never too narrow for its length to be written on it. Ski touring routes have no band, as they have no colours.

All come light or dark, in the language, units and piste colours in use. **Share** opens the phone's share sheet and shows only where the browser can share files; **Download** is always there. Under them, **Buy me a coffee** stands out as the main button, with a line saying the poster is free: nothing is asked for or held back, and it must stay that way for the terms of the [weather](#weather). It is left out where the app has no such address. A note says what the poster is drawn from: the one to print from terrain data with only the summit’s name from OpenStreetMap, the other two from OpenStreetMap data and terrain data. They are made on the device and sent nowhere. The visitor's position is never on them: a route that starts there shows the lift station or junction it starts from.

The area's poster shows every piste, whatever colours are switched on and whatever is closed today. The turning and the still poster carry the credit to OpenStreetMap that the licence of the map data requires, and that of Camptocamp where its data is on it. The one to print shows no map, only the name of a summit, which is [too little to need it](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines). The first two also name the source of the terrain, which for the one to print stands in the app. The notice of Copernicus is on all three in the seven areas with its data, so a change to the design has to keep them readable.

## Pages for search engines

The map is one address, so search engines see one page. `skigraph/pages.py` therefore writes a plain page per area in each of the 24 languages, from the same data: `docs/fr/cauterets/`, `docs/en/cauterets/`, `docs/de/cauterets/` and so on, with the picture, figures, every named run and lift, and links into the map. Areas with at least `TOURS` touring routes also get a page about them, and the start of each language, such as `docs/fr/`, lists everything. The export makes them all again each time and puts them in the sitemap; addresses come from the area's name, so renaming an area moves its page.

The privacy note is two more of these pages, `docs/en/privacy/` and `docs/fr/confidentialite/`, linked from every page and from the settings of the app. Other languages link to the English one.

### Visit counts

[GoatCounter](https://www.goatcounter.com) counts visits to every page, without cookies and without following anyone. In the map it also counts each ski area opened, once a visit, as `/map/<area>`. It shows totals: pages and areas, where visitors came from, their browser, system, language, screen width and country. It does not count which other features are used. Opens without a connection are not counted, and blockers of trackers hide some visits. Adding `#toggle-goatcounter` to an address and reloading it stops counting in that browser, and again turns it back on. The privacy note says what is sent.

Two more kinds of page are made the same way, and a test checks both:

- **Rankings** (`skigraph/ranks.py`, at `docs/fr/classements/`, `docs/en/rankings/` and the same in the other languages): the largest and highest areas, the biggest drops, the longest descents, the steepest pistes and the most easy skiing, each for Europe and a few countries. All are measured on our own data, and each page says how. Runs mapped across a cliff are left out (`JUMP` in `pages.py`).
- **Resorts inside a linked area** (`skigraph/parts.py`), such as Val Thorens in Les 3 Vallées. `PARTS` lists them with the villages each covers. A page holds only the pistes that lead down to that resort first and the lifts that start there, so no two repeat each other, plus ski times to its neighbours.

They share `app/static/page.css`. Their pictures, also used as link previews, are taken from the built map: run `node bench/pictures.js <area>` for a new area, or without names after a change to how the map looks. An area's resorts get theirs in the same run. It starts Python for them: set `PYTHON` if yours is not `python`.

The home page is one address in all languages. What search engines and link previews read there (`share`, `areas`) is in French, with "plan des pistes" beside the name, since that is what most people type; in English they search for "ski map". Avoid "carte des pistes", which mostly brings up cycle paths.

## Map fixes for mappers

[lapistedudahu.eu/fix/](https://lapistedudahu.eu/fix/) lists places where OpenStreetMap looks wrong or incomplete, for people who edit the map. It covers a few areas for now (`FIXES` in `skigraph/fixes.py`), in English only. The app does not link to it and search engines are asked not to list it. Each place links to the map object, to the editor and to a new map note. The page asks mappers to put `#lapistedudahu` in their changeset comment.

Before inviting people to work through the lists together, follow the [Organised Editing Guidelines](https://osmfoundation.org/wiki/Organised_Editing_Guidelines): a wiki page for the activity, and a post to the affected communities at least two weeks ahead.

| List | What is listed |
|---|---|
| Lifts without a line | both stations are mapped, at least 50 m apart, and no lift line passes within 60 m of both |
| Pistes that may be drawn uphill | the line climbs 15 m or more on the terrain and hardly goes down. Runs tagged as two-way or for classic cross-country are left out |
| Pistes with an outline and no line | named, falls 50 m or more. Freeride, training slopes and the areas with `outlines` are left out |
| Lifts without a name | except carpets, rope tows and funiculars |
| Pistes without a name or number | 300 m or longer, with a difficulty |

These are candidates, not proven mistakes. Of the 39 runs that the uphill rule found in all areas on 2 January 2027, a second terrain model (Copernicus) agreed that 33 climb by more than 5 m. Climbs of less than 15 m are left out because the two models then disagreed about as often as not. The lists show the map as last downloaded, so something may be fixed already. Nothing edits OpenStreetMap by itself.
