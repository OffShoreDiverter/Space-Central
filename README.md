# Space Central

Cooper's space pages, hosted on GitHub Pages at https://offshorediverter.github.io/space-central/

- `index.html`: home screen with the next launch countdown and links to both pages
- `launches.html`: upcoming launches worldwide (China excluded), Pacific time, NSF streams
- `sky.html`: what you can see from Tigard tonight (built file, don't edit by hand)

Everything runs in the browser and pulls free, keyless data (Launch Library 2, Spaceflight News API, CelesTrak, Open-Meteo, NOAA SWPC).

## Editing the sky page

Edit `src/sky.src.html`, then rebuild `sky.html` (it inlines the libraries in `src/vendor/`):

    python3 tools/build_sky.py
