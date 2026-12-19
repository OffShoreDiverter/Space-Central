# Space Central

Cooper's space hub, hosted on GitHub Pages at https://offshorediverter.github.io/Space-Central/

One phone-first page with four tabs. A line under the title says what changed since your last visit, and tabs with news get a dot.

- **Missions:** the next launches worldwide with live countdowns, who's on the ISS and Tiangong, a probe map (top-down views out to Mars and Jupiter, a zoom on Earth, the Moon and the L1 and L2 points, and a distance scale out to Voyager 1; tap any craft for a short line, or a ringed planet for the missions around it), and cards for every active probe, NASA's first for the deep-space probes (distance, signal time, speed, latest news, what's next).
- **Science:** live signal times to every probe, today's numbers (Earth's distance from the Sun, the Moon's phase, how far Voyager 1 has moved since your last visit) and short explainers.
- **Satellites:** mega-constellation counts, a live ISS and Tiangong map with visible passes over Tigard, a satellite of the day and launches from the last 30 days.
- **Scoreboard:** all-time stats for every active US orbital rocket, a Starship tracker with the next flight's countdown and a short story for each flight, and the hall of fame of retired US rockets.
- **Records:** this week in space history, plus firsts, records and milestones from rockets worldwide.

## How the data stays fresh

`.github/workflows/update-data.yml` runs `tools/update_data.py` every hour. It writes `data/hub.json` from free, keyless sources:

- [Launch Library 2](https://thespacedevs.com/llapi): crew, stations, rocket stats, launches. The free tier allows 15 requests an hour, so each run refreshes only the stalest items.
- [NASA JPL Horizons](https://ssd.jpl.nasa.gov/horizons/): planet and probe positions, every 6 hours.
- [CelesTrak](https://celestrak.org): satellite orbits and constellation counts, every 6 hours.
- [Spaceflight News API](https://spaceflightnewsapi.net): the latest headline for each probe, every 6 hours.

The page computes the station positions and Tigard pass times in the browser with `vendor/satellite.js`.

## Hand-kept facts

`data/curated.json` holds what no free API provides: probe status lines and upcoming events, Starship flight outcomes and stories, the records feed, the space history dates, famous satellites and constellation target sizes. Edit it to add a record or log a new Starship flight.
