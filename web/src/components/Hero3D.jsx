import { useMemo, useRef } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import * as THREE from 'three'

// A queue of pull requests as floating glass cards. Every 12 s they glide from a jumble into risk-ordered lanes;
// violet-rimmed cards are first-time contributors, kept out of the "review later" lane by the fair threshold.
// overlay=true: fewer, larger foreground cards on the right plus rising particles, drawn over the hero artwork.
const BAND = ['#ff6568', '#8a8a92', '#d9ee50']  // review later / normal / likely to land

function Cards({ n, overlay }) {
  const group = useRef()
  const meshes = useRef([])
  const card = useMemo(() => new THREE.BoxGeometry(overlay ? 0.5 : 0.42, overlay ? 0.66 : 0.56, 0.02), [overlay])
  const edges = useMemo(() => new THREE.EdgesGeometry(card), [card])
  const items = useMemo(() => {
    const rnd = (a, b) => a + Math.random() * (b - a)
    return Array.from({ length: n }, () => {
      const risk = Math.random()
      const band = risk > 0.72 ? 0 : risk > 0.4 ? 1 : 2
      return {
        risk, band, newcomer: Math.random() < 0.25 && band !== 2,
        chaos: overlay ? new THREE.Vector3(rnd(-2.0, 3.6), rnd(-2.8, 2.8), rnd(0.5, 3.2)) : new THREE.Vector3(rnd(-3.2, 4.6), rnd(-2.6, 2.8), rnd(-3, 1.2)),
        rot: new THREE.Euler(rnd(-0.7, 0.7), rnd(-0.9, 0.9), rnd(-0.5, 0.5)),
        phase: rnd(0, Math.PI * 2),
      }
    })
  }, [n, overlay])
  const ordered = useMemo(() => {
    const sorted = items.map((it, i) => [it, i]).sort((a, b) => b[0].risk - a[0].risk)
    const pos = new Array(items.length)
    const perRow = overlay ? 2 : 6
    sorted.forEach(([, i], rank) => {
      const lane = items[i].newcomer && items[i].band === 0 ? 1 : items[i].band  // fair threshold: newcomers not pushed back
      const col = rank % perRow
      pos[i] = overlay
        ? new THREE.Vector3(1.2 + lane * 1.45 + (col - 0.5) * 0.7, 2.3 - Math.floor(rank / perRow) * 0.95, 0.6)
        : new THREE.Vector3((lane - 1) * 3.6 + (col - 2.5) * 0.48, 2.2 - Math.floor(rank / perRow) * 0.7, -0.5)
    })
    return pos
  }, [items, overlay])

  useFrame(({ clock, pointer }) => {
    const t = clock.getElapsedTime()
    const cycle = (t % 12) / 12
    // overlay: shards just drift and turn slowly in front of the artwork (the artwork already shows the sorted lanes)
    const k = overlay ? 0 : THREE.MathUtils.smoothstep(Math.sin(cycle * Math.PI * 2 - Math.PI / 2) * 0.5 + 0.5, 0.15, 0.85)
    meshes.current.forEach((m, i) => {
      if (!m) return
      const it = items[i]
      m.position.lerpVectors(it.chaos, ordered[i], k)
      m.position.y += Math.sin(t * 0.8 + it.phase) * 0.07
      if (overlay) {
        m.position.x += Math.sin(t * 0.25 + it.phase) * 0.25
        m.rotation.set(it.rot.x + Math.sin(t * 0.4 + it.phase) * 0.35, it.rot.y + t * 0.15, it.rot.z)
      } else {
        m.rotation.set(it.rot.x * (1 - k), it.rot.y * (1 - k) + Math.sin(t * 0.3 + it.phase) * 0.06, it.rot.z * (1 - k))
      }
    })
    if (group.current) {
      group.current.rotation.y = THREE.MathUtils.lerp(group.current.rotation.y, pointer.x * 0.3, 0.05)
      group.current.rotation.x = THREE.MathUtils.lerp(group.current.rotation.x, -pointer.y * 0.18, 0.05)
    }
  })

  return (
    <group ref={group}>
      {items.map((it, i) => (
        <mesh key={i} ref={(el) => (meshes.current[i] = el)} geometry={card}>
          {overlay
            ? <meshPhysicalMaterial color={it.newcomer ? '#f4fbc9' : '#e5e5ea'} roughness={0.05} metalness={0.1} clearcoat={1}
                                    emissive={it.newcomer ? '#d9ee50' : '#9a9aa3'} emissiveIntensity={0.6} transparent opacity={0.3} depthWrite={false} />
            : <meshPhysicalMaterial color={BAND[it.band]} roughness={0.15} metalness={0.2} clearcoat={1} clearcoatRoughness={0.2}
                                    emissive={it.newcomer ? '#d9ee50' : BAND[it.band]} emissiveIntensity={it.newcomer ? 0.7 : 0.22} transparent opacity={0.8} />}
          <lineSegments geometry={edges}>
            <lineBasicMaterial color={it.newcomer ? '#eef7a8' : overlay ? '#e5e5ea' : '#ffffff'} transparent opacity={overlay ? 0.75 : it.newcomer ? 1 : 0.45} />
          </lineSegments>
        </mesh>
      ))}
    </group>
  )
}

// Glowing dust rising slowly through the scene.
function Particles({ count = 320 }) {
  const ref = useRef()
  const { positions, speeds } = useMemo(() => {
    const positions = new Float32Array(count * 3), speeds = new Float32Array(count)
    for (let i = 0; i < count; i++) {
      positions[i * 3] = Math.random() * 11 - 3.5
      positions[i * 3 + 1] = Math.random() * 8 - 4
      positions[i * 3 + 2] = Math.random() * 5 - 2.5
      speeds[i] = 0.08 + Math.random() * 0.25
    }
    return { positions, speeds }
  }, [count])
  const dot = useMemo(() => {  // soft round sprite so points render as glowing dots, not squares
    const c = document.createElement('canvas'); c.width = c.height = 64
    const g = c.getContext('2d'), grd = g.createRadialGradient(32, 32, 0, 32, 32, 32)
    grd.addColorStop(0, 'rgba(255,255,255,1)'); grd.addColorStop(0.35, 'rgba(255,255,255,0.55)'); grd.addColorStop(1, 'rgba(255,255,255,0)')
    g.fillStyle = grd; g.fillRect(0, 0, 64, 64)
    return new THREE.CanvasTexture(c)
  }, [])
  useFrame((_, dt) => {
    const p = ref.current?.geometry.attributes.position
    if (!p) return
    for (let i = 0; i < count; i++) {
      p.array[i * 3 + 1] += speeds[i] * dt
      if (p.array[i * 3 + 1] > 4) p.array[i * 3 + 1] = -4
    }
    p.needsUpdate = true
  })
  return (
    <points ref={ref}>
      <bufferGeometry><bufferAttribute attach="attributes-position" args={[positions, 3]} /></bufferGeometry>
      <pointsMaterial size={0.09} map={dot} color="#eef7a8" transparent opacity={0.9} sizeAttenuation depthWrite={false} blending={THREE.AdditiveBlending} />
    </points>
  )
}

export default function Hero3D({ overlay = false }) {
  return (
    <Canvas camera={{ position: [0, 0, 8.5], fov: 42 }} dpr={[1, 1.75]} gl={{ antialias: true, alpha: true }}>
      {!overlay && <fog attach="fog" args={['#05060a', 10, 17]} />}
      <ambientLight intensity={0.6} />
      <pointLight position={[6, 5, 6]} intensity={60} color="#d9ee50" />
      <pointLight position={[-6, -4, 5]} intensity={40} color="#ffffff" />
      <directionalLight position={[0, 4, 8]} intensity={0.9} />
      <Cards n={overlay ? 9 : 42} overlay={overlay} />
      <Particles count={overlay ? 360 : 220} />
    </Canvas>
  )
}
