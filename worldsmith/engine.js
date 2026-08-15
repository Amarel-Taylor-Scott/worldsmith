/* worldsmith engine — hand-rolled WebGL voxel-world flythrough.
 *
 * Honors the web_animation harness contract:
 *   ?autostart=1  ?seed=N  ?hud=0  ?fixedstep=1  ?loop=0  ?t=SEC
 *   window.__start()  window.__READY__  window.__FATAL__
 *   window.__tick(dt)  window.__seek(t)  window.__DURATION__
 *
 * NOTHING random happens per frame. Python generated the world (heightmap,
 * biomes, every feature voxel, the sampled camera path) at generate time and
 * shipped it in window.SPEC. This file builds ONE static vertex buffer from
 * those arrays at init (sun light baked into vertex colors — no per-frame
 * lighting math), then every frame is: camera lerp from the sampled path +
 * three draw calls (sky, world, water) + caption quads. Every frame is a pure
 * function of t, so seeks are exact and ?fixedstep=1 recording is
 * deterministic.
 *
 * The lattice noise here (hash2/vnoise2/fbm2) is the SAME function as
 * worldsmith/noise.py — used only for per-column color jitter, and pinned
 * bit-for-bit by tests/test_noise.py under node.
 */
(() => {
'use strict';

const PARAMS = new URLSearchParams(location.search);
const SPEC = window.SPEC;

function showFatal(title, msg) {
  window.__FATAL__ = title;
  const d = document.createElement('div');
  d.style.cssText = 'position:fixed;inset:0;z-index:99;display:flex;flex-direction:column;' +
    'align-items:center;justify-content:center;gap:14px;text-align:center;padding:32px;' +
    'background:#0a0a12;color:#e8ecff;font-family:system-ui,sans-serif';
  d.innerHTML = '<div style="font-size:13px;letter-spacing:.22em;opacity:.7">' + title + '</div>' +
    '<div style="max-width:520px;line-height:1.8;font-size:13px;opacity:.55">' + (msg || '') + '</div>';
  document.body.appendChild(d);
}

if (!SPEC || !SPEC.terrain || !SPEC.camera) {
  showFatal('NO SPEC', 'window.SPEC is missing or has no terrain.');
  return;
}

const FIXED = PARAMS.get('fixedstep') === '1';
const HUD_OFF = PARAMS.get('hud') === '0';
const AUTOSTART = PARAMS.get('autostart') === '1';
const NO_WATER = PARAMS.get('nowater') === '1';   // debug/QA aid
const SEED = PARAMS.get('seed') !== null ? (parseInt(PARAMS.get('seed'), 10) >>> 0) : (SPEC.seed >>> 0);
let LOOP = (HUD_OFF || FIXED) ? false : PARAMS.get('loop') !== '0';

/* ---------------------------------------------------------------- noise
 * Mirrors worldsmith/noise.py exactly (tests/test_noise.py pins it via node).
 */
function hash2(ix, iz, seed) {
  // additive combine (matches noise.py): int32 sums are exact in float64,
  // and >>>0 is the same mod-2^32 the Python side applies with & 0xFFFFFFFF
  let h = (Math.imul(ix, 0x27D4EB2D) + Math.imul(iz, 0x165667B1)
           + Math.imul(seed | 0, 0x9E3779B9)) >>> 0;
  h = (h ^ (h >>> 15)) >>> 0;
  h = Math.imul(h, 0x2C1B3C6D) >>> 0;
  h = (h ^ (h >>> 12)) >>> 0;
  h = Math.imul(h, 0x297A2D39) >>> 0;
  h = (h ^ (h >>> 15)) >>> 0;
  return h / 4294967296;
}
function vnoise2(x, z, seed) {
  const x0 = Math.floor(x), z0 = Math.floor(z);
  const fx = x - x0, fz = z - z0;
  const ux = fx * fx * (3.0 - 2.0 * fx);
  const uz = fz * fz * (3.0 - 2.0 * fz);
  const a = hash2(x0, z0, seed);
  const b = hash2(x0 + 1, z0, seed);
  const c = hash2(x0, z0 + 1, seed);
  const d = hash2(x0 + 1, z0 + 1, seed);
  const top = a + (b - a) * ux;
  const bot = c + (d - c) * ux;
  return top + (bot - top) * uz;
}
function fbm2(x, z, seed, octaves, lacunarity, gain) {
  let amp = 1.0, freq = 1.0, total = 0.0, norm = 0.0;
  for (let o = 0; o < octaves; o++) {
    total += vnoise2(x * freq, z * freq, (seed + o * 1013) >>> 0) * amp;
    norm += amp;
    amp *= gain;
    freq *= lacunarity;
  }
  return total / norm;
}

/* ---------------------------------------------------------------- utils */
const clamp = (v, a = 0, b = 1) => v < a ? a : v > b ? b : v;
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (t) => t * t * (3 - 2 * t);

function hexRgb(hx) {
  hx = hx.replace('#', '');
  return [parseInt(hx.slice(0, 2), 16) / 255,
          parseInt(hx.slice(2, 4), 16) / 255,
          parseInt(hx.slice(4, 6), 16) / 255];
}

/* ---------------------------------------------------------------- mat4 */
function mat4Perspective(fovY, aspect, near, far) {
  const f = 1 / Math.tan(fovY / 2), nf = 1 / (near - far);
  return new Float32Array([
    f / aspect, 0, 0, 0,
    0, f, 0, 0,
    0, 0, (far + near) * nf, -1,
    0, 0, 2 * far * near * nf, 0,
  ]);
}
function mat4LookAt(eye, tgt, up) {
  let zx = eye[0] - tgt[0], zy = eye[1] - tgt[1], zz = eye[2] - tgt[2];
  let zl = Math.hypot(zx, zy, zz) || 1; zx /= zl; zy /= zl; zz /= zl;
  let xx = up[1] * zz - up[2] * zy, xy = up[2] * zx - up[0] * zz, xz = up[0] * zy - up[1] * zx;
  let xl = Math.hypot(xx, xy, xz) || 1; xx /= xl; xy /= xl; xz /= xl;
  const yx = zy * xz - zz * xy, yy = zz * xx - zx * xz, yz = zx * xy - zy * xx;
  return new Float32Array([
    xx, yx, zx, 0,
    xy, yy, zy, 0,
    xz, yz, zz, 0,
    -(xx * eye[0] + xy * eye[1] + xz * eye[2]),
    -(yx * eye[0] + yy * eye[1] + yz * eye[2]),
    -(zx * eye[0] + zy * eye[1] + zz * eye[2]), 1,
  ]);
}
function mat4Mul(a, b) {           // a * b (column-major)
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) {
    for (let r = 0; r < 4; r++) {
      o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] +
                     a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
    }
  }
  return o;
}
function mat4Invert(m) {
  // General 4x4 inverse (used once per frame for the sky ray reconstruction).
  const inv = new Float32Array(16);
  const a = m;
  inv[0] = a[5]*a[10]*a[15]-a[5]*a[11]*a[14]-a[9]*a[6]*a[15]+a[9]*a[7]*a[14]+a[13]*a[6]*a[11]-a[13]*a[7]*a[10];
  inv[4] = -a[4]*a[10]*a[15]+a[4]*a[11]*a[14]+a[8]*a[6]*a[15]-a[8]*a[7]*a[14]-a[12]*a[6]*a[11]+a[12]*a[7]*a[10];
  inv[8] = a[4]*a[9]*a[15]-a[4]*a[11]*a[13]-a[8]*a[5]*a[15]+a[8]*a[7]*a[13]+a[12]*a[5]*a[11]-a[12]*a[7]*a[9];
  inv[12] = -a[4]*a[9]*a[14]+a[4]*a[10]*a[13]+a[8]*a[5]*a[14]-a[8]*a[6]*a[13]-a[12]*a[5]*a[10]+a[12]*a[6]*a[9];
  inv[1] = -a[1]*a[10]*a[15]+a[1]*a[11]*a[14]+a[9]*a[2]*a[15]-a[9]*a[3]*a[14]-a[13]*a[2]*a[11]+a[13]*a[3]*a[10];
  inv[5] = a[0]*a[10]*a[15]-a[0]*a[11]*a[14]-a[8]*a[2]*a[15]+a[8]*a[3]*a[14]+a[12]*a[2]*a[11]-a[12]*a[3]*a[10];
  inv[9] = -a[0]*a[9]*a[15]+a[0]*a[11]*a[13]+a[8]*a[1]*a[15]-a[8]*a[3]*a[13]-a[12]*a[1]*a[11]+a[12]*a[3]*a[9];
  inv[13] = a[0]*a[9]*a[14]-a[0]*a[10]*a[13]-a[8]*a[1]*a[14]+a[8]*a[2]*a[13]+a[12]*a[1]*a[10]-a[12]*a[2]*a[9];
  inv[2] = a[1]*a[6]*a[15]-a[1]*a[7]*a[14]-a[5]*a[2]*a[15]+a[5]*a[3]*a[14]+a[13]*a[2]*a[7]-a[13]*a[3]*a[6];
  inv[6] = -a[0]*a[6]*a[15]+a[0]*a[7]*a[14]+a[4]*a[2]*a[15]-a[4]*a[3]*a[14]-a[12]*a[2]*a[7]+a[12]*a[3]*a[6];
  inv[10] = a[0]*a[5]*a[15]-a[0]*a[7]*a[13]-a[4]*a[1]*a[15]+a[4]*a[3]*a[13]+a[12]*a[1]*a[7]-a[12]*a[3]*a[5];
  inv[14] = -a[0]*a[5]*a[14]+a[0]*a[6]*a[13]+a[4]*a[1]*a[14]-a[4]*a[2]*a[13]-a[12]*a[1]*a[6]+a[12]*a[2]*a[5];
  inv[3] = -a[1]*a[6]*a[11]+a[1]*a[7]*a[10]+a[5]*a[2]*a[11]-a[5]*a[3]*a[10]-a[9]*a[2]*a[7]+a[9]*a[3]*a[6];
  inv[7] = a[0]*a[6]*a[11]-a[0]*a[7]*a[10]-a[4]*a[2]*a[11]+a[4]*a[3]*a[10]+a[8]*a[2]*a[7]-a[8]*a[3]*a[6];
  inv[11] = -a[0]*a[5]*a[11]+a[0]*a[7]*a[9]+a[4]*a[1]*a[11]-a[4]*a[3]*a[9]-a[8]*a[1]*a[7]+a[8]*a[3]*a[5];
  inv[15] = a[0]*a[5]*a[10]-a[0]*a[6]*a[9]-a[4]*a[1]*a[10]+a[4]*a[2]*a[9]+a[8]*a[1]*a[6]-a[8]*a[2]*a[5];
  let det = a[0]*inv[0] + a[1]*inv[4] + a[2]*inv[8] + a[3]*inv[12];
  if (!det) return inv;
  det = 1.0 / det;
  for (let i = 0; i < 16; i++) inv[i] *= det;
  return inv;
}

/* ---------------------------------------------------------------- canvas/gl */
const canvas = document.getElementById('stage');
const gl = canvas.getContext('webgl', { antialias: true, alpha: false, depth: true,
                                        preserveDrawingBuffer: FIXED }) ||
           canvas.getContext('experimental-webgl', { antialias: true, alpha: false,
                                                     preserveDrawingBuffer: FIXED });
if (!gl) { showFatal('NO WEBGL', 'This browser refused a WebGL context.'); return; }

let W = 0, H = 0, DPR = 1, BASE = 0;
function sizeAll() {
  W = window.innerWidth; H = window.innerHeight;
  DPR = FIXED ? 1 : Math.min(window.devicePixelRatio || 1, 2);
  BASE = Math.min(W, H);
  canvas.width = Math.round(W * DPR);
  canvas.height = Math.round(H * DPR);
  canvas.style.width = W + 'px';
  canvas.style.height = H + 'px';
}

/* clampPx: type sizes are written for a 1080-wide design; the bounds scale
 * with the frame so a bigger render is the same picture with more pixels. */
const DESIGN = 1080;
const clampPx = (v, lo, hi) => {
  const s = BASE / DESIGN;
  return clamp(v, lo * s, hi * s);
};

/* ---------------------------------------------------------------- spec */
const P = SPEC.palette;
const SIZE = SPEC.size;
const HS = SPEC.terrain.heights;
const BIO = SPEC.terrain.biomes;
const WATER = SPEC.water_level;
const CAM = SPEC.camera;
const DUR = SPEC.duration;
window.__DURATION__ = DUR;

const BIOME_KEYS = ['seabed', 'sand', 'grass', 'scrub', 'forest', 'rock', 'peak'];
const BIOME_RGB = BIOME_KEYS.map(k => hexRgb(P.biomes[k]));
const FEATURE_RGB = SPEC.features.colors.map(hexRgb);
const WATER_Y = WATER - 0.18;
const SKIRT_Y = -2;

/* Baked sun. Light dir points FROM the scene TOWARD the sun. */
const sunEl = P.sun_elev * Math.PI / 180;
const sunAz = P.sun_azim * Math.PI / 180;
const SUN = [Math.cos(sunEl) * Math.cos(sunAz), Math.sin(sunEl),
             Math.cos(sunEl) * Math.sin(sunAz)];
const AMB = P.ambient, SUNS = P.sun_strength, SIDE = P.side_shade;

function faceShade(nx, ny, nz) {
  const d = Math.max(0, nx * SUN[0] + ny * SUN[1] + nz * SUN[2]);
  return AMB + SUNS * d;
}
const SHADE_TOP = faceShade(0, 1, 0);
const SHADE_X0 = faceShade(-1, 0, 0) * SIDE;
const SHADE_X1 = faceShade(1, 0, 0) * SIDE;
const SHADE_Z0 = faceShade(0, 0, -1) * SIDE;
const SHADE_Z1 = faceShade(0, 0, 1) * SIDE;

/* ---------------------------------------------------------------- shaders */
function compile(type, src) {
  const s = gl.createShader(type);
  gl.shaderSource(s, src);
  gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
    throw new Error('shader: ' + gl.getShaderInfoLog(s) + '\n' + src);
  }
  return s;
}
function program(vs, fs) {
  const p = gl.createProgram();
  gl.attachShader(p, compile(gl.VERTEX_SHADER, vs));
  gl.attachShader(p, compile(gl.FRAGMENT_SHADER, fs));
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
    throw new Error('link: ' + gl.getProgramInfoLog(p));
  }
  return p;
}

const WORLD_VS = `
attribute vec3 aPos; attribute vec3 aCol;
uniform mat4 uVP;
varying vec3 vCol; varying vec3 vPos;
void main(){
  vCol = aCol;
  vPos = aPos;
  gl_Position = uVP * vec4(aPos, 1.0);
}`;
// Fog distance is computed PER FRAGMENT from the interpolated world position:
// interpolating the distance itself across a big polygon (the ocean floor)
// badly overestimates it mid-quad and painted a hard fog seam at the world edge.
const WORLD_FS = `
precision highp float;
varying vec3 vCol; varying vec3 vPos;
uniform vec3 uCam; uniform vec3 uFog; uniform float uFogD;
void main(){
  float d = distance(vPos, uCam);
  float f = 1.0 - exp(-uFogD * uFogD * d * d);
  gl_FragColor = vec4(mix(vCol, uFog, clamp(f, 0.0, 1.0)), 1.0);
}`;

const WATER_VS = `
attribute vec2 aXZ;
uniform mat4 uVP; uniform float uT; uniform float uWaterY;
varying vec3 vPos; varying float vWave;
float waveH(vec2 p, float t){
  return sin(p.x*0.35 - t*1.15 + p.y*0.10)*0.10
       + sin(p.x*0.13 + p.y*0.31 + t*0.75)*0.07
       + sin(p.x*0.21 - p.y*0.18 - t*1.60)*0.04;
}
void main(){
  float h = waveH(aXZ, uT);
  vec3 pos = vec3(aXZ.x, uWaterY + h, aXZ.y);
  vPos = pos; vWave = h;
  gl_Position = uVP * vec4(pos, 1.0);
}`;
const WATER_FS = `
precision highp float;
varying vec3 vPos; varying float vWave;
uniform vec3 uCam;
uniform vec3 uDeep; uniform vec3 uShallow; uniform vec3 uCrest;
uniform vec3 uFog; uniform float uFogD; uniform float uAlpha;
uniform float uT; uniform float uGlow;
void main(){
  float crest = clamp((vWave + 0.10) / 0.21, 0.0, 1.0);
  vec3 c = mix(uDeep, uShallow, crest * 0.85 + 0.10);
  float sparkle = sin(vPos.x*1.7 + uT*1.9) * sin(vPos.z*1.3 - uT*1.4);
  float glint = smoothstep(0.86, 0.995, sparkle);
  c = mix(c, uCrest, glint * 0.6);
  if (uGlow > 0.0) {
    float pulse = 0.5 + 0.5 * sin(uT * 1.3 + vPos.x * 0.20 + vPos.z * 0.13);
    c += uCrest * uGlow * 0.25 * pulse;
  }
  float d = distance(vPos, uCam);
  float f = 1.0 - exp(-uFogD * uFogD * d * d);
  gl_FragColor = vec4(mix(c, uFog, clamp(f, 0.0, 1.0)), uAlpha);
}`;

const SKY_VS = `
attribute vec2 aPos;
varying vec2 vNdc;
void main(){ vNdc = aPos; gl_Position = vec4(aPos, 0.9999, 1.0); }`;
const SKY_FS = `
precision highp float;
varying vec2 vNdc;
uniform mat4 uInvVP; uniform vec3 uCam;
uniform vec3 uTop; uniform vec3 uBot; uniform vec3 uSunDir; uniform float uGlowAmt;
void main(){
  vec4 far = uInvVP * vec4(vNdc, 1.0, 1.0);
  vec3 dir = normalize(far.xyz / far.w - uCam);
  float h = clamp(dir.y * 0.5 + 0.5, 0.0, 1.0);
  vec3 c = mix(uBot, uTop, pow(h, 0.62));
  float horiz = pow(clamp(1.0 - abs(dir.y), 0.0, 1.0), 3.0);
  c += uBot * horiz * uGlowAmt;
  float s = max(dot(dir, uSunDir), 0.0);
  c += uBot * pow(s, 220.0) * 1.6 + uBot * pow(s, 8.0) * 0.18;
  gl_FragColor = vec4(c, 1.0);
}`;

const CAP_VS = `
attribute vec2 aPos; attribute vec2 aUV;
uniform vec2 uRes; uniform vec2 uOff; uniform vec2 uScale;
varying vec2 vUV;
void main(){
  vec2 px = uOff + aPos * uScale;
  vec2 clip = vec2(px.x / uRes.x * 2.0 - 1.0, 1.0 - px.y / uRes.y * 2.0);
  vUV = aUV;
  gl_Position = vec4(clip, 0.0, 1.0);
}`;
const CAP_FS = `
precision highp float;
varying vec2 vUV;
uniform sampler2D uTex; uniform float uAlpha;
void main(){
  vec4 c = texture2D(uTex, vUV);
  gl_FragColor = vec4(c.rgb, c.a * uAlpha);
}`;

let progWorld, progWater, progSky, progCap;
const loc = {};
function initPrograms() {
  progWorld = program(WORLD_VS, WORLD_FS);
  progWater = program(WATER_VS, WATER_FS);
  progSky = program(SKY_VS, SKY_FS);
  progCap = program(CAP_VS, CAP_FS);
  loc.world = {
    aPos: gl.getAttribLocation(progWorld, 'aPos'),
    aCol: gl.getAttribLocation(progWorld, 'aCol'),
    uVP: gl.getUniformLocation(progWorld, 'uVP'),
    uCam: gl.getUniformLocation(progWorld, 'uCam'),
    uFog: gl.getUniformLocation(progWorld, 'uFog'),
    uFogD: gl.getUniformLocation(progWorld, 'uFogD'),
  };
  loc.water = {
    aXZ: gl.getAttribLocation(progWater, 'aXZ'),
    uVP: gl.getUniformLocation(progWater, 'uVP'),
    uT: gl.getUniformLocation(progWater, 'uT'),
    uWaterY: gl.getUniformLocation(progWater, 'uWaterY'),
    uCam: gl.getUniformLocation(progWater, 'uCam'),
    uDeep: gl.getUniformLocation(progWater, 'uDeep'),
    uShallow: gl.getUniformLocation(progWater, 'uShallow'),
    uCrest: gl.getUniformLocation(progWater, 'uCrest'),
    uFog: gl.getUniformLocation(progWater, 'uFog'),
    uFogD: gl.getUniformLocation(progWater, 'uFogD'),
    uAlpha: gl.getUniformLocation(progWater, 'uAlpha'),
    uGlow: gl.getUniformLocation(progWater, 'uGlow'),
  };
  loc.sky = {
    aPos: gl.getAttribLocation(progSky, 'aPos'),
    uInvVP: gl.getUniformLocation(progSky, 'uInvVP'),
    uCam: gl.getUniformLocation(progSky, 'uCam'),
    uTop: gl.getUniformLocation(progSky, 'uTop'),
    uBot: gl.getUniformLocation(progSky, 'uBot'),
    uSunDir: gl.getUniformLocation(progSky, 'uSunDir'),
    uGlowAmt: gl.getUniformLocation(progSky, 'uGlowAmt'),
  };
  loc.cap = {
    aPos: gl.getAttribLocation(progCap, 'aPos'),
    aUV: gl.getAttribLocation(progCap, 'aUV'),
    uRes: gl.getUniformLocation(progCap, 'uRes'),
    uOff: gl.getUniformLocation(progCap, 'uOff'),
    uScale: gl.getUniformLocation(progCap, 'uScale'),
    uTex: gl.getUniformLocation(progCap, 'uTex'),
    uAlpha: gl.getUniformLocation(progCap, 'uAlpha'),
  };
}

/* ---------------------------------------------------------------- world mesh
 * One static interleaved buffer: [x,y,z, r,g,b] × verts. Terrain columns emit
 * a top face plus only the exposed side faces (down to each neighbor's top),
 * feature voxels emit top + 4 sides. Sun light is baked per face; per-column
 * jitter comes from the shared lattice noise so it is identical every run.
 */
let worldBuf = null, worldCount = 0;
let waterBuf = null, waterCount = 0;
let skyBuf = null, quadBuf = null;
let glReady = false;

const hAt = (x, z) => (x < 0 || z < 0 || x >= SIZE || z >= SIZE) ? SKIRT_Y : HS[z * SIZE + x];

function columnColor(x, z) {
  const b = BIO[z * SIZE + x];
  const c = BIOME_RGB[b];
  const j = 1.0 + (vnoise2(x * 0.93 + 0.37, z * 0.93 + 0.71, SEED) - 0.5) * 2.0 * P.jitter;
  let r = c[0] * j, g = c[1] * j, bl = c[2] * j;
  const h = HS[z * SIZE + x];
  if (h < WATER) {                       // depth-darken the seabed
    const depth = Math.min(1, (WATER - h) / 4);
    const k = 1.0 - depth * 0.55;
    r *= k; g *= k; bl *= k;
  }
  return [Math.min(1, r), Math.min(1, g), Math.min(1, bl)];
}

function buildWorldMesh() {
  const verts = [];
  const push = (x, y, z, c, s) => { verts.push(x, y, z, c[0] * s, c[1] * s, c[2] * s); };
  const quad = (ax, ay, az, bx, by, bz, cx, cy, cz, dx, dy, dz, col, s) => {
    push(ax, ay, az, col, s); push(bx, by, bz, col, s); push(cx, cy, cz, col, s);
    push(ax, ay, az, col, s); push(cx, cy, cz, col, s); push(dx, dy, dz, col, s);
  };

  for (let z = 0; z < SIZE; z++) {
    for (let x = 0; x < SIZE; x++) {
      const h = HS[z * SIZE + x];
      const col = columnColor(x, z);
      // top face (y = h), CCW from above
      quad(x, h, z, x, h, z + 1, x + 1, h, z + 1, x + 1, h, z, col, SHADE_TOP);
      // exposed sides down to each neighbor's top (or the skirt at the edge)
      const nW = hAt(x - 1, z);
      if (nW < h) quad(x, nW, z, x, nW, z + 1, x, h, z + 1, x, h, z, col, SHADE_X0);
      const nE = hAt(x + 1, z);
      if (nE < h) quad(x + 1, nE, z + 1, x + 1, nE, z, x + 1, h, z, x + 1, h, z + 1, col, SHADE_X1);
      const nN = hAt(x, z - 1);
      if (nN < h) quad(x + 1, nN, z, x, nN, z, x, h, z, x + 1, h, z, col, SHADE_Z0);
      const nS = hAt(x, z + 1);
      if (nS < h) quad(x, nS, z + 1, x + 1, nS, z + 1, x + 1, h, z + 1, x, h, z + 1, col, SHADE_Z1);
    }
  }

  // deep-ocean floor: one big dark quad under the water beyond the world edge,
  // so translucent water over the void reads as deep sea, not as a seam
  // (same trick as the voxel-harbor scene's "deep plane below to hide gaps").
  {
    const pad = Math.round(SIZE * 1.4);
    const fy = -1.4;
    const d = BIOME_RGB[0];
    // exactly the depth-darkened seabed color at h=0, so the world edge is
    // invisible under the water — the shoal mottling just fades into this
    const k = 1.0 - Math.min(1, WATER / 4) * 0.55;
    const floorCol = [d[0] * k, d[1] * k, d[2] * k];
    quad(-pad, fy, -pad, -pad, fy, SIZE + pad, SIZE + pad, fy, SIZE + pad,
         SIZE + pad, fy, -pad, floorCol, SHADE_TOP);
  }

  // feature voxels: cube with bottom at y, top at y+1 (bottom face skipped)
  const fv = SPEC.features.voxels;
  for (let i = 0; i < fv.length; i++) {
    const x = fv[i][0], y = fv[i][1], z = fv[i][2];
    const c = FEATURE_RGB[fv[i][3]] || FEATURE_RGB[0];
    const y1 = y + 1;
    quad(x, y1, z, x, y1, z + 1, x + 1, y1, z + 1, x + 1, y1, z, c, SHADE_TOP);
    quad(x, y, z, x, y, z + 1, x, y1, z + 1, x, y1, z, c, SHADE_X0);
    quad(x + 1, y, z + 1, x + 1, y, z, x + 1, y1, z, x + 1, y1, z + 1, c, SHADE_X1);
    quad(x + 1, y, z, x, y, z, x, y1, z, x + 1, y1, z, c, SHADE_Z0);
    quad(x, y, z + 1, x + 1, y, z + 1, x + 1, y1, z + 1, x, y1, z + 1, c, SHADE_Z1);
  }

  const arr = new Float32Array(verts);
  worldBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, worldBuf);
  gl.bufferData(gl.ARRAY_BUFFER, arr, gl.STATIC_DRAW);
  worldCount = arr.length / 6;
}

function buildWaterMesh() {
  const step = SIZE / 28;
  const pad = Math.round(SIZE * 1.4);  // reach deep into the fog — reads as open sea
  const cells = Math.ceil((SIZE + 2 * pad) / step);
  const verts = [];
  for (let i = 0; i < cells; i++) {
    for (let j = 0; j < cells; j++) {
      const x0 = -pad + i * step, z0 = -pad + j * step;
      const x1 = x0 + step, z1 = z0 + step;
      verts.push(x0, z0, x0, z1, x1, z1, x0, z0, x1, z1, x1, z0);
    }
  }
  const arr = new Float32Array(verts);
  waterBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, waterBuf);
  gl.bufferData(gl.ARRAY_BUFFER, arr, gl.STATIC_DRAW);
  waterCount = arr.length / 2;
}

function buildStaticQuads() {
  skyBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, skyBuf);
  gl.bufferData(gl.ARRAY_BUFFER,
    new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  quadBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, quadBuf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([
    0, 0, 0, 0,  1, 0, 1, 0,  1, 1, 1, 1,
    0, 0, 0, 0,  1, 1, 1, 1,  0, 1, 0, 1,
  ]), gl.STATIC_DRAW);
}

/* ---------------------------------------------------------------- captions
 * Rendered ONCE into textures (2D canvas → texture), drawn as alpha quads on
 * the same WebGL canvas so canvas-only capture sees them.
 */
let capTex = [];
function buildCaptions() {
  for (const c of capTex) gl.deleteTexture(c.tex);
  capTex = [];
  const ink = P.caption.ink, kickCol = P.caption.kicker;
  const bd = hexRgb(P.caption.backdrop).map(v => Math.round(v * 255));
  const bdA = P.caption.backdrop_alpha;
  for (const cap of SPEC.captions) {
    const big = !!cap.big;
    const px = Math.round(clampPx(BASE * (big ? 0.052 : 0.030), big ? 20 : 13, big ? 64 : 34));
    const kickPx = Math.round(px * 0.42);
    const padX = Math.round(px * 0.9), padY = Math.round(px * 0.55);
    const cv = document.createElement('canvas');
    const x2 = cv.getContext('2d');
    const font = (w, p) => `${w} ${p}px system-ui, -apple-system, "Segoe UI", sans-serif`;
    x2.font = font(big ? 700 : 600, px);
    const tw = x2.measureText(cap.text).width;
    const kickText = cap.kicker ? cap.kicker.split('').join(' ') : '';
    let kw = 0;
    if (kickText) { x2.font = font(600, kickPx); kw = x2.measureText(kickText).width; }
    const w = Math.ceil(Math.max(tw, kw) + padX * 2);
    const kickH = cap.kicker ? Math.round(kickPx * 1.7) : 0;
    const h = Math.ceil(px * 1.45 + padY * 2 + kickH);
    cv.width = Math.round(w * DPR); cv.height = Math.round(h * DPR);
    x2.setTransform(DPR, 0, 0, DPR, 0, 0);   // device-resolution glyphs
    // backdrop: rounded bar
    x2.fillStyle = `rgba(${bd[0]},${bd[1]},${bd[2]},${bdA})`;
    const r = Math.min(14, h / 3);
    x2.beginPath();
    x2.moveTo(r, 0); x2.arcTo(w, 0, w, h, r); x2.arcTo(w, h, 0, h, r);
    x2.arcTo(0, h, 0, 0, r); x2.arcTo(0, 0, w, 0, r); x2.closePath();
    x2.fill();
    x2.textAlign = 'center'; x2.textBaseline = 'middle';
    if (cap.kicker) {
      x2.font = font(600, kickPx);
      x2.fillStyle = kickCol;
      x2.fillText(cap.kicker.split('').join(' '), w / 2, padY + kickPx * 0.8);
    }
    x2.font = font(big ? 700 : 600, px);
    x2.fillStyle = ink;
    x2.fillText(cap.text, w / 2, padY + kickH + px * 0.72);
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, cv);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    capTex.push({ tex, w, h, cap });
  }
}

function captionAlpha(cap, t) {
  const RAMP = 0.55;
  if (t < cap.t0 || t > cap.t1) return 0;
  const a = smooth(clamp((t - cap.t0) / RAMP));
  const b = smooth(clamp((cap.t1 - t) / RAMP));
  return Math.min(a, b);
}

/* ---------------------------------------------------------------- camera */
function cameraAt(t) {
  const n = CAM.pos.length;
  const f = clamp(t / CAM.dt, 0, n - 1.000001);
  const i = Math.min(n - 2, Math.floor(f));
  const u = f - i;
  const p = CAM.pos, q = CAM.tgt;
  return {
    eye: [lerp(p[i][0], p[i + 1][0], u), lerp(p[i][1], p[i + 1][1], u), lerp(p[i][2], p[i + 1][2], u)],
    tgt: [lerp(q[i][0], q[i + 1][0], u), lerp(q[i][1], q[i + 1][1], u), lerp(q[i][2], q[i + 1][2], u)],
  };
}

/* ---------------------------------------------------------------- frame */
const FOG_RGB = hexRgb(P.fog);
const SKY_TOP = hexRgb(P.sky_top);
const SKY_BOT = hexRgb(P.sky_bot);
const WD = hexRgb(P.water.deep), WS = hexRgb(P.water.shallow), WC = hexRgb(P.water.crest);

function renderFrame(t) {
  t = clamp(t, 0, DUR);
  if (!glReady || gl.isContextLost()) { updateHud(t); return; }
  const { eye, tgt } = cameraAt(t);
  const proj = mat4Perspective(CAM.fov * Math.PI / 180, W / H, 0.5, SIZE * 6);
  const view = mat4LookAt(eye, tgt, [0, 1, 0]);
  const vp = mat4Mul(proj, view);
  const invVP = mat4Invert(vp);

  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.clearColor(SKY_BOT[0], SKY_BOT[1], SKY_BOT[2], 1);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

  // sky (depth test off — painted behind everything)
  gl.disable(gl.DEPTH_TEST);
  gl.disable(gl.BLEND);
  gl.useProgram(progSky);
  gl.bindBuffer(gl.ARRAY_BUFFER, skyBuf);
  gl.enableVertexAttribArray(loc.sky.aPos);
  gl.vertexAttribPointer(loc.sky.aPos, 2, gl.FLOAT, false, 0, 0);
  gl.uniformMatrix4fv(loc.sky.uInvVP, false, invVP);
  gl.uniform3fv(loc.sky.uCam, eye);
  gl.uniform3fv(loc.sky.uTop, SKY_TOP);
  gl.uniform3fv(loc.sky.uBot, SKY_BOT);
  gl.uniform3fv(loc.sky.uSunDir, SUN);
  gl.uniform1f(loc.sky.uGlowAmt, P.horizon_glow);
  gl.drawArrays(gl.TRIANGLES, 0, 3);

  // world (opaque)
  gl.enable(gl.DEPTH_TEST);
  gl.depthMask(true);
  gl.enable(gl.CULL_FACE);
  gl.cullFace(gl.BACK);
  gl.useProgram(progWorld);
  gl.bindBuffer(gl.ARRAY_BUFFER, worldBuf);
  gl.enableVertexAttribArray(loc.world.aPos);
  gl.vertexAttribPointer(loc.world.aPos, 3, gl.FLOAT, false, 24, 0);
  gl.enableVertexAttribArray(loc.world.aCol);
  gl.vertexAttribPointer(loc.world.aCol, 3, gl.FLOAT, false, 24, 12);
  gl.uniformMatrix4fv(loc.world.uVP, false, vp);
  gl.uniform3fv(loc.world.uCam, eye);
  gl.uniform3fv(loc.world.uFog, FOG_RGB);
  gl.uniform1f(loc.world.uFogD, P.fog_density);
  gl.drawArrays(gl.TRIANGLES, 0, worldCount);
  gl.disable(gl.CULL_FACE);

  // water (translucent, depth-tested but not depth-written)
  if (NO_WATER) { drawCaptions(t); updateHud(t); return; }
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
  gl.depthMask(false);
  gl.useProgram(progWater);
  gl.bindBuffer(gl.ARRAY_BUFFER, waterBuf);
  gl.enableVertexAttribArray(loc.water.aXZ);
  gl.vertexAttribPointer(loc.water.aXZ, 2, gl.FLOAT, false, 0, 0);
  gl.uniformMatrix4fv(loc.water.uVP, false, vp);
  gl.uniform1f(loc.water.uT, t);
  gl.uniform1f(loc.water.uWaterY, WATER_Y);
  gl.uniform3fv(loc.water.uCam, eye);
  gl.uniform3fv(loc.water.uDeep, WD);
  gl.uniform3fv(loc.water.uShallow, WS);
  gl.uniform3fv(loc.water.uCrest, WC);
  gl.uniform3fv(loc.water.uFog, FOG_RGB);
  gl.uniform1f(loc.water.uFogD, P.fog_density);
  gl.uniform1f(loc.water.uAlpha, P.water.alpha);
  gl.uniform1f(loc.water.uGlow, P.water.glow);
  gl.drawArrays(gl.TRIANGLES, 0, waterCount);

  drawCaptions(t);
  updateHud(t);
}

function drawCaptions(t) {
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
  gl.disable(gl.DEPTH_TEST);
  gl.depthMask(false);
  gl.useProgram(progCap);
  gl.bindBuffer(gl.ARRAY_BUFFER, quadBuf);
  gl.enableVertexAttribArray(loc.cap.aPos);
  gl.vertexAttribPointer(loc.cap.aPos, 2, gl.FLOAT, false, 16, 0);
  gl.enableVertexAttribArray(loc.cap.aUV);
  gl.vertexAttribPointer(loc.cap.aUV, 2, gl.FLOAT, false, 16, 8);
  gl.uniform2f(loc.cap.uRes, canvas.width, canvas.height);
  for (const entry of capTex) {
    const a = captionAlpha(entry.cap, t);
    if (a <= 0.001) continue;
    const sw = entry.w * DPR, sh = entry.h * DPR;
    const cx = (canvas.width - sw) / 2;
    const cy = entry.cap.big
      ? canvas.height * 0.16
      : canvas.height * 0.86 - sh;
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, entry.tex);
    gl.uniform1i(loc.cap.uTex, 0);
    gl.uniform1f(loc.cap.uAlpha, a);
    gl.uniform2f(loc.cap.uOff, cx, cy);
    gl.uniform2f(loc.cap.uScale, sw, sh);
    gl.drawArrays(gl.TRIANGLES, 0, 6);
  }
  gl.depthMask(true);
  gl.disable(gl.BLEND);
}

/* ---------------------------------------------------------------- playback */
let started = false, paused = false, tPlay = 0, lastNow = 0, elapsed = 0;

const $ = (id) => document.getElementById(id);

function updateHud(t) {
  if (HUD_OFF) return;
  const bar = $('barfill');
  if (bar) bar.style.width = (clamp(t / DUR) * 100).toFixed(2) + '%';
}

function start() {
  if (started) return;
  started = true;
  const boot = $('boot');
  if (boot) boot.classList.add('gone');
  const hud = $('hud');
  if (hud && !HUD_OFF) {
    hud.classList.add('on');
    setTimeout(() => { const k = $('keys'); if (k) k.classList.add('ghost'); }, 4200);
  }
  lastNow = performance.now();
}

function animate() {
  requestAnimationFrame(animate);
  const now = performance.now();
  let dt = (now - lastNow) / 1000;
  lastNow = now;
  if (dt > 0.1) dt = 0.1;
  if (started && !paused) {
    tPlay += dt;
    if (tPlay >= DUR) {
      if (LOOP) tPlay = 0;
      else tPlay = DUR;
    }
  }
  renderFrame(tPlay);
}

window.addEventListener('pointerdown', start);
window.addEventListener('keydown', (e) => {
  if (e.code === 'Space') {
    if (!started) start();
    else { paused = !paused; const pi = $('paused'); if (pi) pi.style.opacity = paused ? 1 : 0; }
    e.preventDefault();
  } else if (e.key === 'ArrowRight') { tPlay = clamp(tPlay + 5, 0, DUR); }
  else if (e.key === 'ArrowLeft') { tPlay = clamp(tPlay - 5, 0, DUR); }
  else if (e.key === 'r' || e.key === 'R') { tPlay = 0; }
  else if (e.key === 'l' || e.key === 'L') { LOOP = !LOOP; }
  else if (e.key === 'h' || e.key === 'H') { const hud = $('hud'); if (hud) hud.classList.toggle('on'); }
});

let resizeT = null;
window.addEventListener('resize', () => {
  clearTimeout(resizeT);
  resizeT = setTimeout(() => {
    sizeAll();
    buildCaptions();
    renderFrame(started ? tPlay : 0);
  }, 140);
});

/* ---------------------------------------------------------------- harness */
window.__start = start;
window.__tick = (dt) => { elapsed = clamp(elapsed + dt, 0, DUR); tPlay = elapsed; if (!started) started = true; renderFrame(elapsed); };
window.__seek = (t) => { elapsed = clamp(t, 0, DUR); tPlay = elapsed; if (!started) started = true; renderFrame(elapsed); };

/* ---------------------------------------------------------------- boot
 * All GL resources go through initGL so a lost context (this host runs its
 * GPU process under real memory pressure) can be rebuilt transparently: the
 * world data lives in SPEC, so a restore is just "build it again and redraw
 * the current t" — nothing visible changes.
 */
function initGL() {
  initPrograms();
  buildWorldMesh();
  buildWaterMesh();
  buildStaticQuads();
  buildCaptions();
  glReady = true;
}

canvas.addEventListener('webglcontextlost', (e) => {
  e.preventDefault();          // allow the restore path
  glReady = false;
});
canvas.addEventListener('webglcontextrestored', () => {
  try {
    initGL();
    renderFrame(tPlay);
  } catch (err) {
    showFatal('GL RESTORE FAILED', String(err && err.stack || err));
  }
});

(function init() {
  try {
    sizeAll();
    initGL();
    const t0 = parseFloat(PARAMS.get('t') || '0') || 0;
    if (t0 > 0) tPlay = elapsed = clamp(t0, 0, DUR);
    renderFrame(tPlay);
    if (!FIXED) animate();
    window.__READY__ = true;
    if (AUTOSTART) setTimeout(start, 120);
  } catch (err) {
    showFatal('ENGINE INIT FAILED', String(err && err.stack || err));
  }
})();

})();
