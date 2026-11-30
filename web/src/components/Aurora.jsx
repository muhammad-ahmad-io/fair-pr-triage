import { useEffect, useRef } from 'react'
import { useCalm } from '../motionPref'

// Live aurora: a full-screen fragment shader (plain WebGL, no library) that paints flowing ribbons of
// electric violet, magenta and amber light. It drifts over time and bends toward the mouse.
// With animations off it renders a single still frame. Falls back to nothing if WebGL is unavailable.
const VERT = `attribute vec2 p; void main(){ gl_Position = vec4(p, 0.0, 1.0); }`
const FRAG = `
precision highp float;
uniform vec2 r; uniform float t; uniform vec2 m; uniform float light;
// value noise + fbm
float h(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float n(vec2 p){ vec2 i = floor(p), f = fract(p); vec2 u = f*f*(3.0-2.0*f);
  return mix(mix(h(i), h(i+vec2(1,0)), u.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), u.x), u.y); }
float fbm(vec2 p){ float v = 0.0, a = 0.5; for (int i = 0; i < 5; i++){ v += a*n(p); p *= 2.02; a *= 0.5; } return v; }
void main(){
  vec2 uv = gl_FragCoord.xy / r; vec2 q = uv; q.x *= r.x / r.y;
  vec2 mm = m; mm.x *= r.x / r.y;
  float T = t * 0.06;
  // domain warp toward the mouse
  vec2 w = q + 0.35 * vec2(fbm(q*1.3 + T), fbm(q*1.3 - T + 4.0));
  w += 0.18 * (mm - q) * exp(-2.5 * length(mm - q));
  float bands = 0.0; vec3 col = vec3(0.0);
  vec3 violet = vec3(0.85, 0.93, 0.31), magenta = vec3(0.95, 0.98, 0.78), amber = vec3(0.60, 0.72, 0.12), lime = vec3(1.0, 0.40, 0.41);  // hintmint lime, pale lime, olive, a little coral
  for (int i = 0; i < 3; i++){
    float fi = float(i);
    float y = 0.55 + 0.18*fi - 0.25*q.x*0.3 + 0.22*fbm(vec2(w.x*0.9 + T*(1.0+fi*0.3), fi*3.1 + T));
    float d = abs(uv.y - y);
    float ribbon = exp(-d*d*(70.0 - fi*15.0)) * (0.55 + 0.45*fbm(w*3.0 + fi + T*2.0));
    vec3 c = i == 0 ? mix(violet, magenta, uv.x) : i == 1 ? mix(magenta, amber, uv.x) : mix(violet, lime, 0.25 + 0.25*uv.x);
    col += c * ribbon * (i == 2 ? 0.18 : 0.75);
  }
  // soft glow pools and vignette
  col += violet * 0.20 * smoothstep(0.9, 0.0, length(uv - vec2(0.85, 0.75)));
  col += magenta * 0.10 * smoothstep(0.8, 0.0, length(uv - vec2(0.55, 1.0)));
  col *= smoothstep(1.25, 0.25, length((uv - vec2(0.7, 0.55)) * vec2(1.0, 1.3)));
  col = col * light;
  gl_FragColor = vec4(col, clamp(max(col.r, max(col.g, col.b)), 0.0, 1.0));
}`

export default function Aurora({ className = '', intensity = 1 }) {
  const ref = useRef(null)
  const calm = useCalm()
  useEffect(() => {
    const canvas = ref.current
    const gl = canvas?.getContext('webgl', { premultipliedAlpha: false, alpha: true, antialias: false })
    if (!gl) return
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s }
    const prog = gl.createProgram()
    gl.attachShader(prog, sh(gl.VERTEX_SHADER, VERT)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FRAG)); gl.linkProgram(prog)
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return
    gl.useProgram(prog)
    const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf)
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
    const loc = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0)
    const U = (k) => gl.getUniformLocation(prog, k)
    const uR = U('r'), uT = U('t'), uM = U('m'), uL = U('light')
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA)
    const isLight = () => document.documentElement.dataset.theme === 'light'
    let mouse = [0.75, 0.6], target = [0.75, 0.6], raf = 0, start = performance.now()
    const size = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5) * 0.6  // render at reduced resolution; the shader is soft anyway
      canvas.width = Math.max(1, canvas.clientWidth * dpr); canvas.height = Math.max(1, canvas.clientHeight * dpr)
      gl.viewport(0, 0, canvas.width, canvas.height)
    }
    const draw = (now) => {
      mouse = [mouse[0] + (target[0] - mouse[0]) * 0.04, mouse[1] + (target[1] - mouse[1]) * 0.04]
      gl.uniform2f(uR, canvas.width, canvas.height); gl.uniform1f(uT, calm ? 12 : (now - start) / 1000 + 12)
      gl.uniform2f(uM, mouse[0], mouse[1]); gl.uniform1f(uL, (isLight() ? 0.55 : 1) * intensity)
      gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.drawArrays(gl.TRIANGLES, 0, 3)
      if (!calm) raf = requestAnimationFrame(draw)
    }
    const onMove = (e) => {
      const b = canvas.getBoundingClientRect()
      target = [(e.clientX - b.left) / b.width, 1 - (e.clientY - b.top) / b.height]
    }
    // pause when scrolled out of view to save battery
    const io = new IntersectionObserver(([en]) => { cancelAnimationFrame(raf); if (en.isIntersecting) raf = requestAnimationFrame(draw) })
    size(); draw(performance.now())
    window.addEventListener('resize', size); window.addEventListener('pointermove', onMove); io.observe(canvas)
    return () => { cancelAnimationFrame(raf); io.disconnect(); window.removeEventListener('resize', size); window.removeEventListener('pointermove', onMove) }
  }, [calm, intensity])
  return <canvas ref={ref} className={`pointer-events-none block h-full w-full ${className}`} aria-hidden />
}
