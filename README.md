# Prague Astronomical Clock (Orloj) — Flat-Earth Overlay

A Streamlit application that recreates the 1410 Prague Astronomical Clock (Orloj) as an animated, astronomically driven overlay on a North-Pole-centered flat-Earth map.

## Features
- **Astronomical Dial:** Fixed geocentric Earth, sidereal-rotating offset zodiac ring, 24-hour numerals, 30 day ticks, seasonal offset Sun paths (Summer/Winter), and a filled lunar phase sphere.
- **Calendar Dial:** 365/366-day rotating ring with month labels and selected feast days.
- **Astronomical Math:** Powered by Julian Date (`J2000.0`) formulas for GMST, solar ecliptic longitude, lunar elongation, and tropical year progress.
- **Flat-Earth Overlay:** Upload any PNG/JPG North-Pole map with sliders for opacity, rotation, dial scale, ice wall radius, and seasonal Sun paths.

## Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
