# 3D diagrams

`3d_diagrams_dark.html` is a single, self-contained page with twenty interactive dark-theme 3D plots:

1. **3D Seismic Wave Visualization**: damped surface waves spreading from an epicentre.
2. **3D Radar Data Visualization**: 5,000 returns on a hemisphere, coloured by signal strength.
3. **3D Solar System Plot**: the Sun and four inner planets on tilted orbits (not to scale).
4. **3D Particle Simulation**: 1,500 particles pushed by a random field, coloured by speed.
5. **3D Monte Carlo Simulation Plot**: 60 random 3D walks with their average path.
6. **3D Lorenz Attractor**: a chaotic trajectory (σ=10, ρ=28, β=8/3), coloured by time.
7. **3D DNA Double Helix**: two strands with base-pair rungs.
8. **3D Torus Surface**: major radius 3, minor radius 1, coloured by the angle around the tube.
9. **3D Gaussian Mixture Density**: three clusters, with contour lines projected onto the floor.
10. **3D Saddle Surface with Gradient Flow**: z = x² − y², with paths following its gradient.
11. **3D Möbius Strip**: a one-sided surface.
12. **3D Hyperboloid of One Sheet**: a surface of revolution, coloured by height.
13. **3D Fibonacci Sphere**: 2,000 points spread evenly by the golden angle.
14. **3D Methane Molecule**: ball-and-stick CH₄ with tetrahedral geometry.
15. **3D Terrain Elevation**: a landscape from layered sine waves.
16. **3D Trefoil Knot**: a tube around the simplest non-trivial knot.
17. **3D Helicoid**: a spiral ramp around an axis.
18. **3D Spiral Galaxy**: 4,000 stars in two arms with a dense core.
19. **3D Klein Bottle**: a closed one-sided surface (figure-8 immersion).
20. **3D Histogram**: joint histogram of two correlated variables, drawn as bars.

Every plot has a **▶ 360° ਰੋਟੇਸ਼ਨ** button. It orbits the camera around the plot, one full turn in about 13 seconds, and **❚❚ ਰੋਕੋ** stops it. Dragging still works while it runs.

Open the file in a browser. It loads Plotly.js from cdnjs.cloudflare.com, so it needs internet access the first time.

Drag to rotate, scroll to zoom, double-click to reset. The random data uses fixed seeds, so the plots are the same on every load.

`test_diagrams.py` runs the plotting code with a recording stub and checks that all twenty figures have valid, finite data on a dark background, that each plot has a rotation button, and that the rotation keeps a constant distance and height.

## Controls

- **Theme:** the 🌙/☀ button switches between dark and light. Your choice is remembered in this browser. Without a saved choice, the page follows your system setting.
- **Rotation speed and direction:** the slider sets how fast the 360° rotation runs (0.2× to 3×). "⟲ ਦਿਸ਼ਾ ਉਲਟਾਓ" reverses it.
- **Search:** type part of a title to show only matching diagrams.
- **⛶ ਪੂਰੀ ਸਕਰੀਨ:** opens one diagram full screen.
- **⬇ ਡੇਟਾ (JSON):** downloads the x, y and z values of one diagram.

