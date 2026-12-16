# Space Central

Cooper's space hub, hosted on GitHub Pages at https://offshorediverter.github.io/Space-Central/

One phone-first page with five tabs:

- **Missions:** who's on the ISS and Tiangong, a solar system map, and cards for the deep-space probes (distance, signal time, speed, what's next).
- **Satellites:** mega-constellation counts, a live ISS and Tiangong map with visible passes over Tigard, famous satellites and launches from the last 30 days.
- **Scoreboard:** all-time stats for every active US orbital rocket, plus a Starship flight-by-flight tracker.
- **Hall of fame:** retired US rockets and their career stats.
- **Records:** firsts, records and milestones from rockets worldwide.

## How the data stays fresh

`.github/workflows/update-data.yml` runs `tools/update_data.py` every hour. It writes `data/hub.json` from free, keyless sources:

- [Launch Library 2](https://thespacedevs.com/llapi): crew, stations, rocket stats, launches. The free tier allows 15 requests an hour, so each run refreshes only the stalest items.
- [NASA JPL Horizons](https://ssd.jpl.nasa.gov/horizons/): planet and probe positions, every 6 hours.
- [CelesTrak](https://celestrak.org): satellite orbits and constellation counts, every 6 hours.

The page computes the station positions and Tigard pass times in the browser with `vendor/satellite.js`.

## Hand-kept facts

`data/curated.json` holds what no free API provides: probe status lines and upcoming events, Starship flight outcomes, the records feed, famous satellites and constellation target sizes. Edit it to add a record or log a new Starship flight.
