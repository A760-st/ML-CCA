import { useMemo, useState } from 'react'
import { Canvas, ThreeEvent } from '@react-three/fiber'
import { ContactShadows, Html, OrbitControls } from '@react-three/drei'
import * as THREE from 'three'

export type ProductSnapshot = { id: number; name: string; sku: string; category: string; quantity: number; shelf: string; x: number; y: number; low_stock: boolean; selected: boolean }
export type RobotSnapshot = { robot_id: string; state: string; status: string; battery_pct: number; display_x: number; display_y: number; destination_x: number | null; destination_y: number | null; planned_path: number[][]; order_id: number | null; phase: string | null }
export type OrderSnapshot = { id: number; customer: string; status: string; priority: string; lifecycle: string; item_count: number }
export type WarehouseData = { products: ProductSnapshot[]; robots: RobotSnapshot[]; orders: OrderSnapshot[]; obstacles: number[][]; static_obstacles: number[][]; layout: { rows: number; columns: number; shelves: number[][]; picking: number[][]; charging: number[][]; packing: number[]; dispatch: number[]; entrances: number[][] } }

const cell = 1.18
const world = ([x, y]: number[]) => [(x - 9.5) * cell, (y - 6.5) * cell] as [number, number]
const stateColors: Record<string, string> = { IDLE: '#48a7df', NAVIGATING: '#38d9f5', PICKING: '#ffc66d', RETURNING: '#65dda2', RETURNING_TO_CHARGE: '#a88afa', CHARGING: '#a88afa', WAITING: '#ff778c', OFFLINE: '#687b8e' }

function Rack({ gridX, gridY, highlighted, onSelect }: { gridX: number; gridY: number; highlighted: boolean; onSelect: () => void }) {
  const [x, z] = world([gridX, gridY])
  const accent = highlighted ? '#36d9ed' : '#38556a'
  return <group position={[x, 0, z]} onClick={(e) => { e.stopPropagation(); onSelect() }}>
    <mesh position={[0, 1.12, 0]} castShadow><boxGeometry args={[0.9, 2.2, 0.82]}/><meshStandardMaterial color="#162b3b" metalness={0.35} roughness={0.62}/></mesh>
    {[0.32, 0.92, 1.53, 2.06].map((y) => <mesh key={y} position={[0, y, 0.43]} castShadow><boxGeometry args={[1.04, 0.07, 0.94]}/><meshStandardMaterial color={accent} metalness={0.45} roughness={0.35}/></mesh>)}
    {[-0.43, 0.43].map((xx) => <mesh key={xx} position={[xx, 1.1, 0.48]}><boxGeometry args={[0.055, 2.2, 0.06]}/><meshStandardMaterial color="#71879a" metalness={0.55}/></mesh>)}
  </group>
}

function ProductToken({ product, selected, onSelect }: { product: ProductSnapshot; selected: boolean; onSelect: () => void }) {
  const [x, z] = world([product.x, product.y])
  const color = product.quantity === 0 ? '#ff667e' : product.low_stock ? '#ffbd62' : selected ? '#39e2f2' : '#68c9bc'
  return <group position={[x, 0.48, z]} onClick={(e: ThreeEvent<MouseEvent>) => { e.stopPropagation(); onSelect() }}>
    <mesh castShadow><boxGeometry args={[0.38, 0.42, 0.34]}/><meshStandardMaterial color={color} emissive={color} emissiveIntensity={selected ? 0.3 : 0.12} roughness={0.42}/></mesh>
    <Html position={[0, 0.5, 0]} center distanceFactor={10} occlude><span className="sf3d-label">{product.sku} · {product.quantity}</span></Html>
  </group>
}

function RobotModel({ robot, onSelect }: { robot: RobotSnapshot; onSelect: () => void }) {
  const [x, z] = world([robot.display_x, robot.display_y])
  const color = stateColors[robot.state] || '#48a7df'
  const points = useMemo(() => robot.planned_path.map((p) => { const [px, pz] = world(p); return new THREE.Vector3(px, 0.2, pz) }), [robot.planned_path])
  const curve = useMemo(() => points.length > 1 ? new THREE.CatmullRomCurve3(points) : null, [points])
  return <group onClick={(e) => { e.stopPropagation(); onSelect() }}>
    {curve && <mesh><tubeGeometry args={[curve, Math.max(16, points.length * 3), 0.025, 5, false]}/><meshBasicMaterial color={color} transparent opacity={0.62}/></mesh>}
    {robot.destination_x !== null && robot.destination_y !== null && (() => { const [dx, dz] = world([robot.destination_x!, robot.destination_y!]); return <mesh position={[dx, 0.025, dz]} rotation={[-Math.PI / 2, 0, 0]}><ringGeometry args={[0.23, 0.32, 24]}/><meshBasicMaterial color={color} side={THREE.DoubleSide}/></mesh> })()}
    <group position={[x, 0.27, z]}>
      <mesh castShadow><boxGeometry args={[0.62, 0.32, 0.52]}/><meshStandardMaterial color={color} metalness={0.35} roughness={0.32} emissive={color} emissiveIntensity={0.1}/></mesh>
      <mesh position={[0, 0.2, 0]}><boxGeometry args={[0.34, 0.08, 0.32]}/><meshStandardMaterial color="#d8e7f1"/></mesh>
      {[[-0.21,-0.19],[0.21,-0.19],[-0.21,0.19],[0.21,0.19]].map(([wx,wz],i)=><mesh key={i} position={[wx,-0.15,wz]} rotation={[0,0,Math.PI/2]}><cylinderGeometry args={[0.075,0.075,0.06,12]}/><meshStandardMaterial color="#0a1520"/></mesh>)}
    </group>
    <Html position={[x, 0.75, z]} center distanceFactor={11}><span className="sf3d-label">{robot.robot_id} · {robot.state} · {Math.round(robot.battery_pct)}%</span></Html>
  </group>
}

function Contents({ data, onProduct, onRobot }: { data: WarehouseData; onProduct: (p: ProductSnapshot) => void; onRobot: (r: RobotSnapshot) => void }) {
  const occupied = new Set(data.products.map((p) => `${p.x},${p.y}`))
  return <>
    <color attach="background" args={['#07111d']}/><fog attach="fog" args={['#07111d', 19, 34]}/>
    <ambientLight intensity={1.05}/><directionalLight position={[4, 12, 8]} intensity={2.6} castShadow shadow-mapSize={[1024,1024]}/>
    <mesh rotation={[-Math.PI/2,0,0]} position={[0,-0.08,0]} receiveShadow><planeGeometry args={[25,18]}/><meshStandardMaterial color="#101e2a" roughness={0.88}/></mesh>
    <gridHelper args={[24,24,'#29465a','#162c3c']} position={[0,-0.05,0]}/>
    {data.layout.shelves.filter(([x,y])=>!occupied.has(`${x},${y}`)).map(([x,y])=><Rack key={`${x},${y}`} gridX={x} gridY={y} highlighted={false} onSelect={()=>{}}/>)}
    {data.products.map(p=><ProductToken key={p.id} product={p} selected={p.selected} onSelect={()=>onProduct(p)}/>)}
    {data.obstacles.map(([x,y])=>{const [wx,wz]=world([x,y]);return <mesh key={`o${x},${y}`} position={[wx,0.24,wz]}><boxGeometry args={[0.68,0.48,0.68]}/><meshStandardMaterial color="#f04f68" emissive="#681c2b"/></mesh>})}
    {data.static_obstacles.map(([x,y])=>{const [wx,wz]=world([x,y]);return <mesh key={`s${x},${y}`} position={[wx,0.12,wz]}><boxGeometry args={[0.62,0.24,0.62]}/><meshStandardMaterial color="#425261"/></mesh>})}
    {data.layout.picking.map((p,i)=>{const [x,z]=world(p);return <group key={`pick${i}`} position={[x,0.08,z]}><mesh><cylinderGeometry args={[0.32,0.32,0.16,24]}/><meshStandardMaterial color="#9b7afb" emissive="#2d1c57"/></mesh></group>})}
    {data.layout.charging.map((p,i)=>{const [x,z]=world(p);return <group key={`charge${i}`} position={[x,0.12,z]}><mesh><cylinderGeometry args={[0.34,0.34,0.2,24]}/><meshStandardMaterial color="#62cda5" emissive="#164534"/></mesh></group>})}
    {[data.layout.packing,data.layout.dispatch,...data.layout.entrances].map((p,i)=>{const [x,z]=world(p);const color=i===0?'#45aeca':i===1?'#f49a4f':'#4d9ed1';return <mesh key={`zone${i}`} position={[x,0.04,z]}><boxGeometry args={[0.68,0.08,0.68]}/><meshStandardMaterial color={color}/></mesh>})}
    {data.robots.map(r=><RobotModel key={r.robot_id} robot={r} onSelect={()=>onRobot(r)}/>)}
    <ContactShadows position={[0,-0.04,0]} opacity={0.25} scale={24} blur={2} far={7}/>
    <OrbitControls makeDefault target={[0,0.45,0]} minDistance={9} maxDistance={25} maxPolarAngle={Math.PI/2.05} enableDamping dampingFactor={0.08}/>
  </>
}

export function WarehouseScene({ data }: { data: WarehouseData }) {
  const [selected, setSelected] = useState<ProductSnapshot | null>(null)
  const [robot, setRobot] = useState<RobotSnapshot | null>(null)
  const webgl = typeof window !== 'undefined' && (()=>{try{const c=document.createElement('canvas');return !!(window.WebGLRenderingContext&&(c.getContext('webgl')||c.getContext('experimental-webgl')))}catch{return false}})()
  if (!webgl) return <div style={{padding:16,color:'#e7f2ff',fontFamily:'sans-serif'}}>WebGL unavailable. The existing 2D warehouse map below remains usable.</div>
  return <div style={{height:550,position:'relative',border:'1px solid #20384d',borderRadius:12,overflow:'hidden'}}>
    <style>{`.sf3d-label{font:10px sans-serif;color:#eaf7ff;background:#081522dd;border:1px solid #385870;border-radius:5px;padding:4px 6px;white-space:nowrap;pointer-events:none}`}</style>
    <Canvas shadows dpr={[1,1.35]} camera={{position:[12,11,14],fov:39}} onPointerMissed={()=>{setSelected(null);setRobot(null)}}><Contents data={data} onProduct={setSelected} onRobot={setRobot}/></Canvas>
    <div style={{position:'absolute',left:12,top:12,color:'#dff4ff',font:'11px sans-serif',background:'#07111ddb',padding:'8px 10px',borderRadius:8}}>LIVE APPLICATION DATA · SELECT PRODUCTS OR ROBOTS · DRAG TO ORBIT · SCROLL TO ZOOM</div>
    {data.orders.length>0&&<div style={{position:'absolute',left:12,top:52,width:190,maxHeight:145,overflow:'auto',padding:10,borderRadius:8,border:'1px solid #29445a',background:'#07111ddd',color:'#d8e8f7',font:'10px sans-serif'}}><b>OPEN ORDERS</b>{data.orders.slice(0,5).map(o=><div key={o.id} style={{paddingTop:6}}>#{o.id} · {o.priority} · {o.lifecycle} · {o.item_count} lines</div>)}</div>}
    {(selected||robot)&&<div style={{position:'absolute',right:12,top:54,width:225,padding:14,borderRadius:10,border:'1px solid #385870',background:'#091827ee',color:'#e7f2ff',font:'12px sans-serif'}}><button style={{float:'right'}} onClick={()=>{setSelected(null);setRobot(null)}}>×</button>{selected?<><small>PRODUCT · {selected.sku}</small><h3>{selected.name}</h3><div>Location {selected.shelf} · ({selected.x}, {selected.y})</div><div>Stock: {selected.quantity} {selected.low_stock?'· LOW STOCK':''}</div>{selected.selected&&<b>Included in selected open order</b>}</>:robot&&<><small>ROBOT</small><h3>{robot.robot_id}</h3><div>{robot.state} · {robot.status}</div><div>Battery: {robot.battery_pct.toFixed(0)}%</div><div>Cell: ({robot.display_x.toFixed(1)}, {robot.display_y.toFixed(1)})</div><div>Order: {robot.order_id??'None'} · {robot.phase??'Idle'}</div>{robot.planned_path.length>0&&<div>Remaining route: {robot.planned_path.length-1} cells</div>}</>}</div>}
    <div style={{position:'absolute',left:12,bottom:10,color:'#a6c0d3',font:'10px sans-serif'}}>Cyan normal · Amber low stock · Red out of stock/obstacle · Purple charge · Each grid step = application cell</div>
  </div>
}
