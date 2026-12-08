import { useMemo, useState } from 'react'
import { Canvas, ThreeEvent, useFrame } from '@react-three/fiber'
import { ContactShadows, Environment, Float, Html, OrbitControls } from '@react-three/drei'
import * as THREE from 'three'
import { demoProducts, demoRobots, Product } from './data'

function Rack({ x, z, name, selected, onSelect }: { x: number; z: number; name: string; selected: boolean; onSelect: () => void }) {
  const accent = selected ? '#74f0c0' : '#46617a'
  return <group position={[x, 0, z]} onClick={(e) => { e.stopPropagation(); onSelect() }}>
    <mesh position={[0, 1.65, 0]} castShadow><boxGeometry args={[2.15, 3.3, 1.15]} /><meshStandardMaterial color="#172b3d" metalness={0.35} roughness={0.55} /></mesh>
    {[0.15, 1.15, 2.15, 3.1].map((y, i) => <mesh key={y} position={[0, y, 0.61]} castShadow><boxGeometry args={[2.3, 0.09, 1.3]} /><meshStandardMaterial color={i === 3 ? '#39536a' : accent} metalness={0.48} roughness={0.35} /></mesh>)}
    {[-0.98, 0.98].map((xx) => <mesh key={xx} position={[xx, 1.65, 0.62]} castShadow><boxGeometry args={[0.1, 3.3, 0.1]} /><meshStandardMaterial color="#71879a" metalness={0.65} roughness={0.3} /></mesh>)}
    <Html position={[0, 3.55, 0.4]} center distanceFactor={12}><span className="scene-label">{name}</span></Html>
  </group>
}

function MovingRobot({ path, color, active }: { path: [number, number][]; color: string; active: boolean }) {
  const ref = useMemo(() => new THREE.Group(), [])
  const curve = useMemo(() => new THREE.CatmullRomCurve3(path.map(([x, z]) => new THREE.Vector3(x, 0.32, z))), [path])
  useFrame(({ clock }) => {
    const t = active ? (clock.getElapsedTime() * 0.035) % 1 : 0.28
    const p = curve.getPoint(t)
    ref.position.copy(p)
    ref.rotation.y = Math.atan2(curve.getTangent(t).x, curve.getTangent(t).z)
  })
  return <group ref={ref}>
    <mesh castShadow><boxGeometry args={[0.8, 0.42, 0.68]} /><meshStandardMaterial color={color} metalness={0.45} roughness={0.28} emissive={color} emissiveIntensity={0.15} /></mesh>
    <mesh position={[0, 0.27, 0]}><boxGeometry args={[0.44, 0.12, 0.38]} /><meshStandardMaterial color="#d7e5ee" metalness={0.35} /></mesh>
    {[[-0.27, -0.25], [0.27, -0.25], [-0.27, 0.25], [0.27, 0.25]].map(([x, z], i) => <mesh key={i} position={[x, -0.18, z]} rotation={[0, 0, Math.PI / 2]}><cylinderGeometry args={[0.11, 0.11, 0.09, 16]} /><meshStandardMaterial color="#101820" /></mesh>)}
    <pointLight color={color} intensity={0.4} distance={1.7} />
  </group>
}

function SceneContents({ selected, setSelected, animate }: { selected: Product | null; setSelected: (p: Product | null) => void; animate: boolean }) {
  const racks = [{ x: -5, z: -2.3, name: 'ZONE A' }, { x: -1.7, z: -2.3, name: 'ZONE B' }, { x: 1.7, z: -2.3, name: 'ZONE C' }, { x: 5, z: -2.3, name: 'ZONE D' }, { x: -3.3, z: 2.4, name: 'ZONE E' }, { x: 3.3, z: 2.4, name: 'ZONE F' }]
  return <>
    <color attach="background" args={['#09131e']} />
    <fog attach="fog" args={['#09131e', 17, 31]} />
    <ambientLight intensity={1.4} /><directionalLight position={[4, 11, 5]} intensity={3} castShadow shadow-mapSize={[2048, 2048]} />
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.08, 0]} receiveShadow><planeGeometry args={[22, 15]} /><meshStandardMaterial color="#101d29" roughness={0.85} /></mesh>
    <gridHelper args={[22, 22, '#294154', '#172b39']} position={[0, -0.055, 0]} />
    {racks.map((r) => <Rack key={r.name} {...r} selected={selected?.shelf.startsWith(r.name.slice(-1)) ?? false} onSelect={() => setSelected(demoProducts.find((p) => p.shelf.startsWith(r.name.slice(-1))) ?? null)} />)}
    {demoProducts.map((p, i) => <Float key={p.id} speed={1.3} floatIntensity={0.08} rotationIntensity={0}>
      <mesh position={[p.x, 0.72 + (i % 3) * 0.05, p.z]} castShadow onClick={(e: ThreeEvent<MouseEvent>) => { e.stopPropagation(); setSelected(p) }}>
        <boxGeometry args={[0.48, 0.5, 0.42]} /><meshStandardMaterial color={p.lowStock ? '#ffae68' : ['#63d9c3', '#719dff', '#b48aff'][i % 3]} roughness={0.4} metalness={0.15} emissive={p.lowStock ? '#9b4f19' : '#0c252d'} emissiveIntensity={0.28} />
      </mesh>
    </Float>)}
    <mesh position={[-8.5, 0.18, -5.2]}><boxGeometry args={[2.2, 0.35, 1.4]} /><meshStandardMaterial color="#397f73" emissive="#14372e" /></mesh>
    <Html position={[-8.5, 0.8, -5.2]} center><span className="scene-label">RECEIVING</span></Html>
    <mesh position={[8.5, 0.18, -5.2]}><boxGeometry args={[2.2, 0.35, 1.4]} /><meshStandardMaterial color="#bb8050" emissive="#492a18" /></mesh>
    <Html position={[8.5, 0.8, -5.2]} center><span className="scene-label">DISPATCH</span></Html>
    <mesh position={[0, 0.08, 5.1]}><cylinderGeometry args={[1.1, 1.1, 0.16, 32]} /><meshStandardMaterial color="#3b6f91" emissive="#122c41" /></mesh>
    <Html position={[0, 0.55, 5.1]} center><span className="scene-label">CHARGING</span></Html>
    {demoRobots.map((r, i) => <MovingRobot key={r.id} path={r.path} color={['#70e4c3', '#82a5ff', '#ffc479'][i]} active={animate} />)}
    <ContactShadows position={[0, -0.04, 0]} opacity={0.25} scale={22} blur={2} far={7} />
    <Environment preset="city" />
    <OrbitControls makeDefault target={[0, 0.8, 0]} minDistance={9} maxDistance={23} maxPolarAngle={Math.PI / 2.08} enableDamping dampingFactor={0.08} />
  </>
}

export function WarehouseScene({ animate }: { animate: boolean }) {
  const [selected, setSelected] = useState<Product | null>(null)
  const webgl = typeof window !== 'undefined' && (() => { try { const c = document.createElement('canvas'); return !!(window.WebGLRenderingContext && (c.getContext('webgl') || c.getContext('experimental-webgl'))) } catch { return false } })()
  if (!webgl) return <div className="scene-fallback"><div className="fallback-map"><span>RECEIVING</span><b>▥ ▥ ▥　 ▥ ▥ ▥</b><i>↗　DEMO ROBOT PATHS　↘</i><b>▥ ▥ ▥　 ▥ ▥ ▥</b><span>DISPATCH</span></div><p>WebGL is unavailable. Showing a lightweight warehouse map.</p></div>
  return <div className="scene-wrap"><Canvas shadows dpr={[1, 1.5]} camera={{ position: [11, 10, 13], fov: 38 }} onPointerMissed={() => setSelected(null)}><SceneContents selected={selected} setSelected={setSelected} animate={animate} /></Canvas>
    <div className="scene-overlay"><div className="scene-top"><span className="live-dot"/>INTERACTIVE DIGITAL TWIN <span className="demo-pill">DEMO DATA</span></div>
      {selected && <div className="selected-card"><button onClick={() => setSelected(null)}>×</button><small>SELECTED ITEM · SAMPLE</small><strong>{selected.name}</strong><span>{selected.sku} · Shelf {selected.shelf}</span><b>{selected.quantity} units {selected.lowStock ? '· Reorder soon' : '· In stock'}</b></div>}
      <div className="scene-legend"><span><i className="dot mint"/>Moving</span><span><i className="dot blue"/>Picking</span><span><i className="dot amber"/>Charging</span><span className="scene-hint">Drag to orbit · scroll to zoom · click a package</span></div>
    </div></div>
}
