import math
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Wedge, Polygon
from PIL import Image
import streamlit as st

# ==============================================================================
# PAGE CONFIG & DARK THEME
# ==============================================================================
st.set_page_config(
    page_title="Orloj — Astronomical Clock Overlay",
    page_icon="🕰️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp { background-color: #0e1015; color: #e8e0cc; }
    .clock-readout {
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        background: rgba(20, 22, 28, 0.92);
        border: 1px solid #c9a24b;
        border-radius: 6px;
        padding: 12px 14px;
        color: #f3dfb0;
        font-size: 0.92rem;
        line-height: 1.5;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# ASTRONOMICAL CONSTANTS (J2000.0)
# ==============================================================================
ZODIAC_SIGNS = [
    ("♈", "Aries"), ("♉", "Taurus"), ("♊", "Gemini"), ("♋", "Cancer"),
    ("♌", "Leo"), ("♍", "Virgo"), ("♎", "Libra"), ("♏", "Scorpio"),
    ("♐", "Sagittarius"), ("♑", "Capricorn"), ("♒", "Aquarius"), ("♓", "Pisces"),
]

MONTH_NAMES = [
    "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
    "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"
]

FEAST_DAYS = {
    (1, 1): "Circumcision",
    (1, 6): "Epiphany",
    (2, 2): "Candlemas",
    (3, 21): "Vernal Equinox",
    (3, 25): "Annunciation",
    (5, 1): "St. Philip & James",
    (6, 21): "Summer Solstice",
    (6, 24): "St. John the Baptist",
    (7, 6): "Jan Hus",
    (8, 15): "Assumption",
    (9, 22): "Autumnal Equinox",
    (9, 28): "St. Wenceslas",
    (11, 1): "All Saints",
    (12, 6): "St. Nicholas",
    (12, 21): "Winter Solstice",
    (12, 25): "Christmas",
}


# ==============================================================================
# ASTRONOMICAL ENGINE (REAL DATES -> ANGLES)
# ==============================================================================
def datetime_to_jd(dt: datetime) -> float:
    """Convert UTC datetime to Julian Date."""
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    y, m = dt.year, dt.month
    d = dt.day + (dt.hour + (dt.minute + dt.second / 60.0) / 60.0) / 24.0
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + (a // 4)
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def compute_orloj_state(dt_utc: datetime) -> dict:
    """Compute Orloj angles from Julian Date (J2000.0 epoch)."""
    jd = datetime_to_jd(dt_utc)
    d = jd - 2451545.0

    # Greenwich Mean Sidereal Time (deg)
    gmst_deg = (280.46061837 + 360.98564736629 * d) % 360.0

    # Sun mean longitude & ecliptic longitude
    sun_mean_lon = (280.460 + 0.9856474 * d) % 360.0
    sun_mean_anom = math.radians((357.528 + 0.9856003 * d) % 360.0)
    sun_ecliptic_lon = (
        sun_mean_lon
        + 1.915 * math.sin(sun_mean_anom)
        + 0.020 * math.sin(2.0 * sun_mean_anom)
    ) % 360.0

    # Solar hour angle on 24h dial (0h bottom / 12h top, clockwise)
    utc_hours = dt_utc.hour + dt_utc.minute / 60.0 + dt_utc.second / 3600.0
    sun_hand_deg = (90.0 - (utc_hours / 24.0) * 360.0 + 180.0) % 360.0

    # Moon mean longitude (sidereal) & elongation (synodic phase cycle)
    moon_mean_lon = (218.316 + 13.176396 * d) % 360.0
    moon_elong_deg = (moon_mean_lon - sun_ecliptic_lon) % 360.0
    moon_hand_deg = (sun_hand_deg + moon_elong_deg) % 360.0

    # Illuminated fraction of the Moon (0 = New, 1 = Full)
    phase_fraction = 0.5 * (1.0 - math.cos(math.radians(moon_elong_deg)))
    is_waxing = moon_elong_deg < 180.0

    # Zodiac ring rotates opposite to Sun hand at sidereal rate
    zodiac_ring_deg = (sun_hand_deg - sun_ecliptic_lon) % 360.0

    # Seasonal Sun radius offset (0 = Summer Solstice inner, 1 = Winter Solstice outer)
    year_phase = math.cos(math.radians(sun_ecliptic_lon - 90.0))
    sun_season_t = 0.5 * (1.0 - year_phase)

    # Calendar dial
    year_start = datetime(dt_utc.year, 1, 1, tzinfo=timezone.utc)
    is_leap = (dt_utc.year % 4 == 0 and dt_utc.year % 100 != 0) or (dt_utc.year % 400 == 0)
    days_in_year = 366 if is_leap else 365
    day_of_year = (dt_utc - year_start).days + 1
    calendar_deg = ((day_of_year - 1) / days_in_year) * 360.0

    if phase_fraction < 0.03:
        phase_name = "New Moon"
    elif phase_fraction > 0.97:
        phase_name = "Full Moon"
    elif 0.46 < phase_fraction < 0.54:
        phase_name = "First Quarter" if is_waxing else "Last Quarter"
    elif is_waxing:
        phase_name = "Waxing Crescent" if phase_fraction < 0.5 else "Waxing Gibbous"
    else:
        phase_name = "Waning Gibbous" if phase_fraction > 0.5 else "Waning Crescent"

    return {
        "jd": jd,
        "gmst_deg": gmst_deg,
        "sun_ecliptic_lon": sun_ecliptic_lon,
        "sun_hand_deg": sun_hand_deg,
        "moon_ecliptic_lon": moon_mean_lon,
        "moon_hand_deg": moon_hand_deg,
        "moon_elong_deg": moon_elong_deg,
        "phase_fraction": phase_fraction,
        "phase_name": phase_name,
        "is_waxing": is_waxing,
        "zodiac_ring_deg": zodiac_ring_deg,
        "sun_season_t": sun_season_t,
        "day_of_year": day_of_year,
        "days_in_year": days_in_year,
        "calendar_deg": calendar_deg,
    }


# ==============================================================================
# MOON PHASE SPHERE RENDERER
# ==============================================================================
def draw_moon_phase(ax, cx: float, cy: float, r: float, phase_fraction: float, is_waxing: bool):
    """Draw a filled crescent/gibbous lunar sphere matching the Orloj style."""
    ax.add_patch(Circle((cx, cy), r, facecolor="#14161c", edgecolor="#d4af37", linewidth=1.2, zorder=18))

    theta_start, theta_end = (-90, 90) if is_waxing else (90, 270)
    ax.add_patch(Wedge((cx, cy), r * 0.96, theta_start, theta_end, facecolor="#f4e6c1", edgecolor="none", zorder=19))

    k = 1.0 - 2.0 * phase_fraction  # +1 new, 0 quarter, -1 full
    rx = max(abs(k) * r * 0.96, 0.0001)
    ys = np.linspace(-r * 0.96, r * 0.96, 60)
    xs = np.sqrt(np.maximum(0.0, 1.0 - (ys / (r * 0.96)) ** 2)) * rx

    if is_waxing:
        poly_x = cx + xs if k > 0 else cx - xs
        poly_color = "#14161c" if k > 0 else "#f4e6c1"
    else:
        poly_x = cx - xs if k > 0 else cx + xs
        poly_color = "#14161c" if k > 0 else "#f4e6c1"

    poly_pts = np.column_stack([poly_x, cy + ys])
    ax.add_patch(Polygon(poly_pts, closed=True, facecolor=poly_color, edgecolor="none", zorder=20))


# ==============================================================================
# ASTRONOMICAL DIAL + FLAT-EARTH OVERLAY
# ==============================================================================
def render_astronomical_dial(
    state: dict,
    bg_img: Image.Image | None,
    overlay_opacity: float,
    map_rotation: float,
    dial_scale: float,
    ice_wall_r: float,
    summer_r: float,
    winter_r: float,
):
    fig, ax = plt.subplots(figsize=(8.2, 8.2), facecolor="#0e1015")
    ax.set_facecolor("#0e1015")
    limit = 1.25
    ax.set_xlim(-limit, limit)
    ax.set_ylim(-limit, limit)
    ax.set_aspect("equal")
    ax.axis("off")

    # 1. Flat-Earth Background Layer
    if bg_img is not None:
        rotated_img = bg_img.rotate(map_rotation, resample=Image.BICUBIC, expand=False)
        ax.imshow(
            rotated_img,
            extent=[-ice_wall_r, ice_wall_r, -ice_wall_r, ice_wall_r],
            alpha=overlay_opacity,
            zorder=1,
        )
    else:
        ax.add_patch(Circle((0, 0), ice_wall_r, facecolor="#122130", edgecolor="#2f4f6f", linewidth=1.5, alpha=overlay_opacity, zorder=1))
        for rr in (0.3, 0.55, 0.8):
            ax.add_patch(Circle((0, 0), rr * ice_wall_r, fill=False, edgecolor="#2c445a", linestyle="--", linewidth=0.8, alpha=overlay_opacity, zorder=2))
        for ang in range(0, 360, 30):
            rad = math.radians(ang + map_rotation)
            ax.plot([0, ice_wall_r * math.cos(rad)], [0, ice_wall_r * math.sin(rad)], color="#2c445a", linewidth=0.6, alpha=overlay_opacity, zorder=2)

    # 2. Ice Wall Edge Ring
    ax.add_patch(Circle((0, 0), ice_wall_r, fill=False, edgecolor="#9ed8f5", linewidth=3.2, alpha=0.85, zorder=4))
    ax.add_patch(Circle((0, 0), ice_wall_r + 0.018, fill=False, edgecolor="#d4af37", linewidth=1.2, alpha=0.9, zorder=4))

    # 3. Outer Dial Rim, Day Ticks, & 24-Hour Numerals
    outer_r = 1.0 * dial_scale
    ax.add_patch(Circle((0, 0), outer_r, fill=False, edgecolor="#d4af37", linewidth=2.5, zorder=6))
    ax.add_patch(Circle((0, 0), outer_r * 0.90, fill=False, edgecolor="#9e7f2f", linewidth=1.2, zorder=6))

    for day_i in range(30):
        ang = math.radians(90 - day_i * (360.0 / 30.0))
        ax.plot(
            [outer_r * 0.96 * math.cos(ang), outer_r * math.cos(ang)],
            [outer_r * 0.96 * math.sin(ang), outer_r * math.sin(ang)],
            color="#e8cf86", linewidth=1.0, zorder=7,
        )

    for h in range(1, 25):
        ang = math.radians(90 - (h / 24.0) * 360.0 + 180.0)
        ax.text(
            outer_r * 0.945 * math.cos(ang),
            outer_r * 0.945 * math.sin(ang),
            str(h), color="#f3dfb0", fontsize=8, fontweight="bold",
            ha="center", va="center", zorder=8,
        )

    # 4. Offset Seasonal Sun Path Circles (Summer / Winter)
    offset_dir_rad = math.radians(state["zodiac_ring_deg"])
    ecc_offset = 0.065 * dial_scale
    ox, oy = ecc_offset * math.cos(offset_dir_rad), ecc_offset * math.sin(offset_dir_rad)

    ax.add_patch(Circle((ox, oy), summer_r * dial_scale, fill=False, edgecolor="#ffae42", linestyle="--", linewidth=1.3, alpha=0.85, zorder=9))
    ax.add_patch(Circle((ox, oy), winter_r * dial_scale, fill=False, edgecolor="#5ec4ff", linestyle="--", linewidth=1.3, alpha=0.85, zorder=9))

    # 5. Eccentric Rotating Zodiac Ring (12 signs)
    zodiac_r = 0.68 * dial_scale
    zodiac_w = 0.14 * dial_scale
    ax.add_patch(Circle((ox, oy), zodiac_r, fill=False, edgecolor="#c9a24b", linewidth=2.0, zorder=10))
    ax.add_patch(Circle((ox, oy), zodiac_r - zodiac_w, fill=False, edgecolor="#c9a24b", linewidth=1.4, zorder=10))

    for idx, (glyph, _) in enumerate(ZODIAC_SIGNS):
        seg_start = math.radians(state["zodiac_ring_deg"] + idx * 30.0)
        seg_mid = math.radians(state["zodiac_ring_deg"] + idx * 30.0 + 15.0)
        ax.plot(
            [ox + (zodiac_r - zodiac_w) * math.cos(seg_start), ox + zodiac_r * math.cos(seg_start)],
            [oy + (zodiac_r - zodiac_w) * math.sin(seg_start), oy + zodiac_r * math.sin(seg_start)],
            color="#c9a24b", linewidth=1.0, zorder=10,
        )
        ax.text(
            ox + (zodiac_r - zodiac_w * 0.5) * math.cos(seg_mid),
            oy + (zodiac_r - zodiac_w * 0.5) * math.sin(seg_mid),
            glyph, color="#ffd97d", fontsize=12, ha="center", va="center", zorder=11,
        )

    # 6. Geocentric Earth (North Pole Center)
    ax.add_patch(Circle((0, 0), 0.045 * dial_scale, facecolor="#2c7bb6", edgecolor="#d4af37", linewidth=1.5, zorder=14))
    ax.text(0, 0, "N", color="#ffffff", fontsize=8, fontweight="bold", ha="center", va="center", zorder=15)

    # 7. Sun Hand & Solar Disc
    sun_rad = math.radians(state["sun_hand_deg"])
    sun_r_now = (summer_r + (winter_r - summer_r) * state["sun_season_t"]) * dial_scale
    sx, sy = ox + sun_r_now * math.cos(sun_rad), oy + sun_r_now * math.sin(sun_rad)
    tip_x, tip_y = outer_r * 0.90 * math.cos(sun_rad), outer_r * 0.90 * math.sin(sun_rad)

    ax.plot([0, tip_x], [0, tip_y], color="#f5c542", linewidth=2.4, zorder=15)
    ax.add_patch(Circle((sx, sy), 0.052 * dial_scale, facecolor="#ffb703", edgecolor="#fff3b0", linewidth=1.5, zorder=16))

    # 8. Moon Hand & Filled Phase Sphere
    moon_rad = math.radians(state["moon_hand_deg"])
    moon_dist = 0.62 * dial_scale
    mx, my = moon_dist * math.cos(moon_rad), moon_dist * math.sin(moon_rad)
    ax.plot([0, mx], [0, my], color="#bfc9d9", linewidth=1.6, zorder=15)
    draw_moon_phase(ax, mx, my, 0.055 * dial_scale, state["phase_fraction"], state["is_waxing"])

    plt.tight_layout(pad=0.2)
    return fig


# ==============================================================================
# CALENDAR DIAL (365/366 DAYS & FEASTS)
# ==============================================================================
def render_calendar_dial(dt_utc: datetime, state: dict):
    fig, ax = plt.subplots(figsize=(5.0, 5.0), facecolor="#0e1015")
    ax.set_facecolor("#0e1015")
    ax.set_xlim(-1.18, 1.18)
    ax.set_ylim(-1.18, 1.18)
    ax.set_aspect("equal")
    ax.axis("off")

    rot_offset = state["calendar_deg"]
    days_n = state["days_in_year"]

    ax.add_patch(Circle((0, 0), 1.0, facecolor="#1a1612", edgecolor="#d4af37", linewidth=2.5, zorder=1))
    ax.add_patch(Circle((0, 0), 0.80, fill=False, edgecolor="#9e7f2f", linewidth=1.2, zorder=2))
    ax.add_patch(Circle((0, 0), 0.50, facecolor="#241e18", edgecolor="#c9a24b", linewidth=1.4, zorder=2))

    for d_idx in range(days_n):
        ang = math.radians(90.0 + d_idx * (360.0 / days_n) - rot_offset)
        r_in = 0.94 if d_idx % 5 == 0 else 0.97
        ax.plot([r_in * math.cos(ang), 1.0 * math.cos(ang)], [r_in * math.sin(ang), 1.0 * math.sin(ang)], color="#e0c270", linewidth=0.5, zorder=3)

    for m_idx, m_name in enumerate(MONTH_NAMES):
        ang = math.radians(90.0 + (m_idx + 0.5) * 30.0 - rot_offset)
        ax.text(0.87 * math.cos(ang), 0.87 * math.sin(ang), m_name, color="#f3dfb0", fontsize=7.5, fontweight="bold", ha="center", va="center", zorder=4)

    ax.add_patch(Polygon([[0, 1.02], [-0.04, 1.11], [0.04, 1.11]], closed=True, facecolor="#ff595e", edgecolor="#fff", linewidth=0.8, zorder=10))

    feast = FEAST_DAYS.get((dt_utc.month, dt_utc.day), "—")
    ax.text(0, 0.14, dt_utc.strftime("%b %d"), color="#ffd97d", fontsize=14, fontweight="bold", ha="center", va="center", zorder=6)
    ax.text(0, -0.02, f"Day {state['day_of_year']}/{days_n}", color="#cfc5ad", fontsize=8.5, ha="center", va="center", zorder=6)
    ax.text(0, -0.18, feast, color="#9ed8f5", fontsize=8, ha="center", va="center", zorder=6)

    plt.tight_layout(pad=0.2)
    return fig


# ==============================================================================
# SESSION STATE & SIDEBAR CONTROLS
# ==============================================================================
if "playing" not in st.session_state:
    st.session_state.playing = False
if "sim_dt" not in st.session_state:
    st.session_state.sim_dt = datetime.now(timezone.utc)
if "last_wall" not in st.session_state:
    st.session_state.last_wall = time.time()

st.sidebar.title("🕰️ Orloj Controls")

c1, c2, c3 = st.sidebar.columns(3)
if c1.button("▶ Play" if not st.session_state.playing else "⏸ Pause", use_container_width=True):
    st.session_state.playing = not st.session_state.playing
    st.session_state.last_wall = time.time()
    st.rerun()

if c2.button("+1h", use_container_width=True):
    st.session_state.sim_dt += timedelta(hours=1)
    st.rerun()

if c3.button("Now", use_container_width=True):
    st.session_state.sim_dt = datetime.now(timezone.utc)
    st.rerun()

speed = st.sidebar.slider("Speed (× real-time)", min_value=1, max_value=1000, value=120, step=10)

st.sidebar.divider()
st.sidebar.subheader("Flat-Earth Map Overlay")
uploaded_map = st.sidebar.file_uploader("Upload North-Pole Map (PNG/JPG)", type=["png", "jpg", "jpeg"])
bg_image = Image.open(uploaded_map).convert("RGBA") if uploaded_map else None

overlay_opacity = st.sidebar.slider("Map Opacity", 0.0, 1.0, 0.72, 0.02)
map_rotation = st.sidebar.slider("Map Rotation (°)", -180.0, 180.0, 0.0, 1.0)
dial_scale = st.sidebar.slider("Clock Dial Scale", 0.65, 1.15, 0.98, 0.01)
ice_wall_r = st.sidebar.slider("Ice Wall Radius", 0.80, 1.20, 1.05, 0.01)
summer_r = st.sidebar.slider("Summer Path Radius (Inner)", 0.20, 0.55, 0.36, 0.01)
winter_r = st.sidebar.slider("Winter Path Radius (Outer)", 0.55, 0.90, 0.74, 0.01)

if st.session_state.playing:
    now_wall = time.time()
    dt_wall = max(0.0, now_wall - st.session_state.last_wall)
    st.session_state.last_wall = now_wall
    st.session_state.sim_dt += timedelta(seconds=dt_wall * speed)

state = compute_orloj_state(st.session_state.sim_dt)

# ==============================================================================
# MAIN LAYOUT
# ==============================================================================
st.title("Prague Astronomical Clock (Orloj) — Flat-Earth Overlay")

col_main, col_side = st.columns([1.85, 1.0])

with col_main:
    astro_fig = render_astronomical_dial(
        state=state,
        bg_img=bg_image,
        overlay_opacity=overlay_opacity,
        map_rotation=map_rotation,
        dial_scale=dial_scale,
        ice_wall_r=ice_wall_r,
        summer_r=summer_r,
        winter_r=winter_r,
    )
    st.pyplot(astro_fig, use_container_width=True)
    plt.close(astro_fig)

with col_side:
    dt_str = st.session_state.sim_dt.strftime("%Y-%m-%d  %H:%M:%S UTC")
    st.markdown(
        f"""
        <div class="clock-readout">
        <b>{dt_str}</b><br/>
        JD: {state['jd']:.4f}<br/>
        GMST: {state['gmst_deg']:.2f}°<br/>
        Sun Ecliptic Lon: {state['sun_ecliptic_lon']:.2f}°<br/>
        Moon Phase: {state['phase_name']} ({state['phase_fraction']*100:.1f}%)<br/>
        Elongation: {state['moon_elong_deg']:.1f}°
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.subheader("Calendar Dial")
    cal_fig = render_calendar_dial(st.session_state.sim_dt, state)
    st.pyplot(cal_fig, use_container_width=True)
    plt.close(cal_fig)

if st.session_state.playing:
    time.sleep(0.15)
    st.rerun()
