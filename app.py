import streamlit as st
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
import io

st.set_page_config(page_title="Tartarian Clock on Flat Earth", layout="wide")
st.title("Prague / Tartarian Astronomical Clock Overlay on Flat Earth Map")
st.caption("Earth fixed at center • Adjustable concentric celestial circles • Match the video overlay")

# Sidebar controls
st.sidebar.header("Clock Overlay Controls")
opacity = st.sidebar.slider("Overlay Opacity", 0.1, 1.0, 0.7, 0.05)
rotation = st.sidebar.slider("Rotation (degrees)", 0, 360, 0, 1)
scale = st.sidebar.slider("Overall Scale", 0.5, 2.0, 1.0, 0.05)
center_x = st.sidebar.slider("Center X offset", -0.3, 0.3, 0.0, 0.01)
center_y = st.sidebar.slider("Center Y offset", -0.3, 0.3, 0.0, 0.01)

st.sidebar.subheader("Circle Radii (relative to map)")
r_earth = st.sidebar.slider("Earth / Center", 0.01, 0.15, 0.04, 0.005)
r_inner = st.sidebar.slider("Inner (Moon / close)", 0.10, 0.40, 0.22, 0.01)
r_mid = st.sidebar.slider("Mid (Sun path)", 0.25, 0.55, 0.38, 0.01)
r_outer = st.sidebar.slider("Outer (Zodiac / 24h)", 0.40, 0.75, 0.55, 0.01)
r_edge = st.sidebar.slider("Edge / Ice Wall", 0.60, 0.95, 0.82, 0.01)

show_labels = st.sidebar.checkbox("Show labels", True)
show_cross = st.sidebar.checkbox("Show center cross", True)

# Image upload (use the map from the video or any flat-Earth map)
uploaded = st.file_uploader("Upload Flat Earth Map (PNG/JPG)", type=["png", "jpg", "jpeg"])

# Fallback generated map if none uploaded
def generate_base_map(size=1000):
    fig, ax = plt.subplots(figsize=(8, 8), dpi=100)
    ax.set_xlim(-1.1, 1.1)
    ax.set_ylim(-1.1, 1.1)
    ax.set_aspect("equal")
    ax.axis("off")
    # Simple polar grid + ice wall
    for r in np.linspace(0.1, 1.0, 10):
        circle = plt.Circle((0, 0), r, fill=False, color="lightgray", lw=0.5)
        ax.add_patch(circle)
    ax.add_patch(plt.Circle((0, 0), 1.0, fill=False, color="steelblue", lw=3, label="Ice Wall"))
    ax.plot(0, 0, "k+", markersize=12)
    ax.set_title("Generated Flat Earth Base (N. Pole center)", fontsize=10)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.05, facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf)

if uploaded is not None:
    base_img = Image.open(uploaded).convert("RGBA")
else:
    base_img = generate_base_map()
    st.info("No map uploaded — using generated flat-Earth base. Upload your own map from the video for exact match.")

# Create overlay figure
fig, ax = plt.subplots(figsize=(10, 10))
ax.imshow(base_img, extent=[-1, 1, -1, 1])
ax.set_xlim(-1, 1)
ax.set_ylim(-1, 1)
ax.set_aspect("equal")
ax.axis("off")

# Apply rotation and scale via transformation
theta = np.deg2rad(rotation)
cos_t, sin_t = np.cos(theta), np.sin(theta)

def draw_circle(radius, color, lw=2.5, label=None, linestyle="-"):
    # Transform center and radius
    cx = center_x * scale
    cy = center_y * scale
    r = radius * scale
    circle = plt.Circle((cx, cy), r, fill=False, color=color, lw=lw, alpha=opacity, linestyle=linestyle)
    ax.add_patch(circle)
    if show_labels and label:
        ax.text(cx + r * 0.7, cy + r * 0.15, label, color=color, fontsize=9, alpha=opacity,
                ha="left", va="center", rotation=rotation)

# Draw the clock-style concentric circles (Earth fixed at center)
draw_circle(r_earth, "black", lw=3, label="Earth" if show_labels else None)
draw_circle(r_inner, "#1f77b4", label="Inner / Moon" if show_labels else None)
draw_circle(r_mid, "#ff7f0e", label="Sun path" if show_labels else None)
draw_circle(r_outer, "#2ca02c", label="Zodiac / 24h" if show_labels else None)
draw_circle(r_edge, "navy", lw=3, label="Edge" if show_labels else None)

# Optional center marker
if show_cross:
    ax.plot(center_x * scale, center_y * scale, "k+", markersize=15, mew=2)

# Seasonal path examples (matching typical video overlays)
if st.sidebar.checkbox("Show seasonal Sun paths", True):
    draw_circle(r_mid * 0.75, "gold", lw=1.5, linestyle="--", label="Summer" if show_labels else None)
    draw_circle(r_mid * 1.15, "orangered", lw=1.5, linestyle="--", label="Winter" if show_labels else None)

st.pyplot(fig)

# Download button
buf = io.BytesIO()
fig.savefig(buf, format="png", bbox_inches="tight", dpi=150, facecolor="white")
buf.seek(0)
st.download_button("Download Overlay Image", data=buf, file_name="tartarian_clock_flat_earth.png", mime="image/png")

st.markdown("---")
st.markdown("""
**How to use**
1. Upload the flat-Earth map from the video (or any similar map).
2. Adjust radii, scale, rotation, and offsets until the circles match the clock overlay.
3. Download the result or screenshot.
4. Earth stays fixed at the center; all other circles represent the moving heavens.
""")