/* The hero's voice, in glass: one bar for each beat, twisting as it speaks. Scrolling untwists
   the bars and lays them flat, from the far end to the near one, into the line that leads down
   the page. Without WebGL, or with reduced motion, the drawn bars of app.js stay in its place. */
const VERTEX = `
attribute vec2 at;    // around the bar, and along it
attribute float bar;  // which bar, counted from the left
uniform vec2 size;    // half the width and half the height of the view
uniform float count, time, rise, fold, stir, hand;
varying vec3 normal, place;
varying float along, order;
const float PI = 3.14159265;

float ease(float x) { x = 1. - clamp(x, 0., 1.); return 1. - x * x * x * x; }
float swell(float i) {
  float calm = .30 + .22 * sin(i * .42 - time * .55) + .16 * sin(i * .19 + time * .33);
  float voice = .16 + .84 * abs(sin(i * .55 + time * 1.7) * cos(i * .21 - time * 1.1));
  return mix(calm, voice, stir);
}
vec3 shape(vec2 p, float wide, float tall, float turn, float twist) {
  float around = p.x * 2. * PI, end = min(wide, tall);
  float cap = clamp((abs(p.y) - .7) / .3, 0., 1.) * PI * .5;
  float y = sign(p.y) * (min(abs(p.y) / .7, 1.) * (tall - end) + end * sin(cap));
  vec2 c = vec2(cos(around), sin(around));
  vec2 q = sign(c) * pow(abs(c), vec2(.72)) * vec2(wide, wide * .5) * max(cos(cap), .02);
  float a = turn + twist * y;
  return vec3(q.x * cos(a) - q.y * sin(a), y, q.x * sin(a) + q.y * cos(a));
}
void main() {
  float i = bar, part = (bar + .5) / count, far = abs(part - .5) * 2.;
  float up = ease(rise * 1.7 - far * .7);                      // comes in from the middle outward
  float down = ease(fold * 1.6 - (1. - part) * .6);             // lies down from the far end
  float ends = size.x - .09, gap = 2. * ends / count, wide = gap * .41;
  float x = (i + .5) * gap - ends;
  float near = exp(-pow((x - hand) / .42, 2.)) * (1. - down);
  float edge = smoothstep(0., .16, min(part, 1. - part));
  float tall = mix(.02, (.16 + .74 * swell(i)) * mix(.45, 1., edge) + near * .1, up * (1. - down));
  float turn = (i * .23 + time * .42 + (1. - up) * 2.6 + near * 1.1) * (1. - down);
  float twist = (3.1 + near * 1.4) * (1. - down);
  wide *= mix(1., .25, down);
  vec2 e = vec2(.004, 0.);
  vec2 p = vec2(at.x, clamp(at.y, -.992, .992));
  vec3 here = shape(p, wide, tall, turn, twist);
  vec3 u = shape(p + e.xy, wide, tall, turn, twist) - shape(p - e.xy, wide, tall, turn, twist);
  vec3 v = shape(p + e.yx, wide, tall, turn, twist) - shape(p - e.yx, wide, tall, turn, twist);
  normal = cross(v, u);
  here.x += x;
  here.z += .16 * sin(i * .31 + time * .25);
  place = here;
  along = here.y / max(tall, .05);
  order = up * (1. - smoothstep(.82, 1., down));
  float w = 1. - here.z / 7.;
  gl_Position = vec4(here.x / size.x, here.y / size.y, -here.z * .2, w);
}`;

const FRAGMENT = `
precision highp float;
varying vec3 normal, place;
varying float along, order;
uniform float side;
const vec3 INDIGO = vec3(.169, .169, .722), VIOLET = vec3(.655, .545, .98), SKY = vec3(.749, .796, .984);

// A room to look at through the glass: a pale sky, a violet floor, two tall lamps and a window
vec3 room(vec3 d) {
  vec3 c = mix(mix(INDIGO, VIOLET, .3), mix(VIOLET, SKY, .45), smoothstep(-.8, .3, d.y));
  c = mix(c, vec3(1.), smoothstep(.1, .95, d.y) * .8);
  c += vec3(1.) * smoothstep(.10, .02, abs(d.x - .52 - d.y * .12)) * .75;
  c += vec3(.86, .82, 1.) * smoothstep(.16, .04, abs(d.x + .60)) * .55;
  c = mix(c, INDIGO * 1.1, smoothstep(.12, .02, abs(d.x + .16 + d.y * .1)) * .5);
  return c;
}
void main() {
  vec3 n = normalize(normal) * (gl_FrontFacing ? 1. : -1.);
  vec3 eye = normalize(vec3(place.x * .16, place.y * .16, -1.));
  if (dot(n, eye) > 0.) n = -n;
  float face = clamp(-dot(n, eye), 0., 1.);
  float rim = .04 + .96 * pow(1. - face, 4.);
  vec3 through = vec3(                                          // each colour bends a little more
    room(refract(eye, n, 1. / 1.38)).r, room(refract(eye, n, 1. / 1.46)).g, room(refract(eye, n, 1. / 1.56)).b);
  vec3 back = room(reflect(eye, n));
  vec3 c = mix(through, INDIGO, .55 * pow(1. - face, 1.3));     // thicker glass at the sides
  c = mix(c, back, rim);
  float shine = pow(max(dot(n, normalize(vec3(.42, .62, 1.))), 0.), 90.);
  c += shine * .9;
  float a = mix(.62, .97, pow(1. - face, 1.1)) + shine + rim * .3;
  a = clamp(a * mix(.45, 1., side), 0., 1.) * order;
  gl_FragColor = vec4(min(c, 1.) * a, a);
}`;

const AROUND = 20;
const ALONG = 28;

/** Draws the glass into `canvas`. Returns false when this device cannot. */
export function glass(canvas) {
  const gl = canvas.getContext("webgl", { alpha: true, antialias: true, powerPreference: "low-power" });
  const many = gl?.getExtension("ANGLE_instanced_arrays");
  if (!many) return false;

  const names = ["size", "count", "time", "rise", "fold", "stir", "hand", "side"];
  let set = {};
  const build = () => {
    const program = gl.createProgram();
    for (const [type, text] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, text);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return false;
    gl.useProgram(program);
    const points = [];
    const faces = [];
    for (let y = 0; y <= ALONG; y++) for (let x = 0; x <= AROUND; x++) points.push(x / AROUND, (y / ALONG) * 2 - 1);
    for (let y = 0; y < ALONG; y++) for (let x = 0; x < AROUND; x++) {
      const p = y * (AROUND + 1) + x;
      faces.push(p, p + 1, p + AROUND + 1, p + 1, p + AROUND + 2, p + AROUND + 1);
    }
    const feed = (name, data, parts) => {
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
      const where = gl.getAttribLocation(program, name);
      gl.enableVertexAttribArray(where);
      gl.vertexAttribPointer(where, parts, gl.FLOAT, false, 0, 0);
      return where;
    };
    feed("at", points, 2);
    many.vertexAttribDivisorANGLE(feed("bar", Array.from({ length: 64 }, (_, i) => i), 1), 1);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(faces), gl.STATIC_DRAW);
    set = Object.fromEntries(names.map((name) => [name, gl.getUniformLocation(program, name)]));
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.enable(gl.CULL_FACE);
    return true;
  };
  if (!build()) return false;

  let count = 0;
  let wide = 1;
  const fit = () => {
    const { width, height } = canvas.getBoundingClientRect();
    const sharp = Math.min(devicePixelRatio, 2);
    canvas.width = Math.round(width * sharp);
    canvas.height = Math.round(height * sharp);
    gl.viewport(0, 0, canvas.width, canvas.height);
    wide = width / height;
    count = Math.max(15, Math.min(52, Math.round(width / 27)));
    gl.uniform2f(set.size, wide, 1);
    gl.uniform1f(set.count, count);
  };

  // The hand and the scroll pull on a spring, so both feel like they have weight
  const pull = { fold: [0, 0, 0], hand: [9, 0, 9] }; // where it is, its speed, where it is going
  const step = (one, dt) => {
    one[1] += ((one[2] - one[0]) * 90 - one[1] * 18) * dt;
    one[0] += one[1] * dt;
  };
  const read = () => { pull.fold[2] = Math.min(1, Math.max(0, scrollY / (innerHeight * 0.62))); };
  let time = 0;
  let before = 0;
  let frame = 0;
  let near = false;

  const draw = (now) => {
    const dt = Math.min((now - before) / 1000, 0.05);
    before = now;
    time += dt;
    step(pull.fold, dt);
    step(pull.hand, dt);
    gl.uniform1f(set.time, time);
    gl.uniform1f(set.rise, Math.min(1, Math.max(0, (time - 0.25) / 1.5)));
    gl.uniform1f(set.fold, Math.min(1, Math.max(0, pull.fold[0])));
    gl.uniform1f(set.stir, Math.min(1, time / 0.8) * (1 - 0.75 * Math.min(1, Math.max(0, (time - 4.2) / 1.8))));
    gl.uniform1f(set.hand, pull.hand[0]);
    gl.clear(gl.COLOR_BUFFER_BIT);
    for (const [face, side] of [[gl.FRONT, 0], [gl.BACK, 1]]) { // the far side first, then the near one
      gl.cullFace(face);
      gl.uniform1f(set.side, side);
      many.drawElementsInstancedANGLE(gl.TRIANGLES, AROUND * ALONG * 6, gl.UNSIGNED_SHORT, 0, count);
    }
    frame = requestAnimationFrame(draw);
  };
  const run = () => {
    const on = near && !document.hidden;
    if (on && !frame) {
      before = performance.now();
      frame = requestAnimationFrame(draw);
    } else if (!on) {
      cancelAnimationFrame(frame);
      frame = 0;
    }
  };

  fit();
  read();
  pull.fold[0] = pull.fold[2]; // a page opened halfway down does not fold in front of the reader
  new ResizeObserver(fit).observe(canvas);
  new IntersectionObserver(([entry]) => { near = entry.isIntersecting; run(); }).observe(canvas);
  document.addEventListener("visibilitychange", run);
  addEventListener("scroll", read, { passive: true });
  if (matchMedia("(hover:hover) and (pointer:fine)").matches) {
    const hero = canvas.closest(".sky");
    hero.addEventListener("pointermove", (e) => {
      const { left, width } = canvas.getBoundingClientRect();
      const to = ((e.clientX - left) / width * 2 - 1) * wide;
      if (pull.hand[2] === 9) pull.hand[0] = to;
      pull.hand[2] = to;
    });
    hero.addEventListener("pointerleave", () => { pull.hand[2] = 9; });
  }
  canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); cancelAnimationFrame(frame); frame = 0; near = false; });
  canvas.addEventListener("webglcontextrestored", () => { if (build()) { fit(); near = true; run(); } });
  return true;
}
