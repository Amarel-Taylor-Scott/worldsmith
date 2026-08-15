"""worldsmith — seeded 3D voxel worlds → WebGL flythrough → recordable video.

Deterministic core: Python generates the whole world (terrain, biomes, trees,
landmarks, camera path) into a spec; the inlined WebGL engine only uploads and
interpolates. Same seed → same world → same video, frame for frame.

Optional AI layer: `worldsmith brief` asks a local Ollama model for a "world
brief" (name, mood, theme, terrain params, captions), clamps every field into
documented ranges, and saves the brief INTO the spec — so everything downstream
is reproducible offline.
"""

__version__ = "0.1.0"
