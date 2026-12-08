import { useMemo, useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { Activity, ArrowDown, ArrowRight, Box, Boxes, BrainCircuit, CircleHelp, ExternalLink, Eye, Layers3, Menu, PackageCheck, Play, Route, ScanLine, Sparkles, Truck, X } from 'lucide-react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { demoOrders, demoProducts, demoRobots, existingScreens } from './data'
import { WarehouseScene } from './WarehouseScene'

const appUrl = 'https://ml-cca-mxhriosdrzud3ekgxaha3x.streamlit.app/'
const fade = { hidden: { opacity: 0, y: 18 }, visible: { opacity: 1, y: 0, transition: { duration: 0.45 } } }

export default function App() {
  const reduceMotion = useReducedMotion()
  const [menuOpen, setMenuOpen] = useState(false)
  const [animateRobots, setAnimateRobots] = useState(true)
  const [filter, setFilter] = useState('All items')
  const [preview, setPreview] = useState<string | null>(null)
  const products = useMemo(() => filter === 'Low stock' ? demoProducts.filter(p => p.lowStock) : demoProducts, [filter])
  const uploadPreview = (file?: File) => { if (!file || !file.type.startsWith('image/')) return; setPreview(URL.createObjectURL(file)) }
  return <div className="app-shell">
    <header className="topbar"><a className="brand" href="#top"><span className="brand-mark"><Boxes size={19}/></span><span>smartfulfill<span className="brand-ai">.ai</span><small>WAREHOUSE INTELLIGENCE</small></span></a>
      <button className="mobile-menu" aria-label="Toggle navigation" onClick={() => setMenuOpen(!menuOpen)}>{menuOpen ? <X/> : <Menu/>}</button>
      <nav className={menuOpen ? 'nav-links open' : 'nav-links'}>{[['Overview','#top'],['Warehouse','#warehouse'],['Operations','#operations'],['Analytics','#analytics'],['Live app','#existing']].map(([label,href]) => <a key={label} href={href} onClick={() => setMenuOpen(false)}>{label}</a>)}</nav>
      <a className="top-cta" href={appUrl} target="_blank" rel="noreferrer">Open SmartFulfill <ExternalLink size={14}/></a>
    </header>
    <main id="top">
      <section className="hero section-width">
        <motion.div className="hero-copy" initial="hidden" animate="visible" variants={fade}>
          <div className="eyebrow"><span className="live-dot"/>A NEW VIEW OF WAREHOUSE OPERATIONS</div>
          <h1>Every movement,<br/><span>in a clearer dimension.</span></h1>
          <p>Explore an interactive 3D warehouse concept for SmartFulfill AI. See how inventory, autonomous robots and routes can come together in one operational view.</p>
          <div className="hero-actions"><a className="button primary" href="#warehouse">Explore the twin <ArrowDown size={16}/></a><a className="button secondary" href={appUrl} target="_blank" rel="noreferrer">Open the working app <ArrowRight size={16}/></a></div>
          <div className="hero-note"><Sparkles size={14}/> This standalone experiment uses illustrative demo data. It does not connect to the live warehouse database.</div>
        </motion.div>
        <motion.div className="hero-stats" initial="hidden" animate="visible" variants={{ visible: { transition: { staggerChildren: 0.12 } } }}>
          {[['08','existing app screens'],['03','sample autonomous robots'],['3D','interactive warehouse view']].map(([n,t]) => <motion.div variants={fade} key={t}><strong>{n}</strong><span>{t}</span></motion.div>)}
        </motion.div>
      </section>

      <section id="warehouse" className="section-width section-block">
        <div className="section-heading"><div><div className="eyebrow">01 / WAREHOUSE DIGITAL TWIN</div><h2>One floor. <span>Many signals.</span></h2><p>Orbit the sample layout, inspect a package, and follow each robot's illustrative path.</p></div><button className={'toggle-button '+(animateRobots?'enabled':'')} onClick={() => setAnimateRobots(!animateRobots)}>{animateRobots ? <Activity size={15}/> : <Play size={15}/>} Robot motion <b>{animateRobots ? 'ON' : 'OFF'}</b></button></div>
        <div className="scene-card"><WarehouseScene animate={animateRobots && !reduceMotion}/><div className="scene-foot"><span><Layers3 size={15}/> Six storage zones · receiving · dispatch · charging</span><span><CircleHelp size={15}/> Scroll or drag to explore the scene</span></div></div>
      </section>

      <section id="operations" className="section-width section-block">
        <div className="section-heading"><div><div className="eyebrow">02 / SAMPLE OPERATIONS</div><h2>A live-feeling <span>floor view.</span></h2><p>Illustrative snapshots show how different warehouse signals could sit side by side.</p></div><span className="demo-pill large">ALL VALUES ARE DEMONSTRATION ONLY</span></div>
        <div className="ops-grid">
          <article className="panel inventory-panel"><div className="panel-heading"><div><span className="panel-icon mint-bg"><Box size={17}/></span><div><h3>Inventory sample</h3><small>Illustrative product positions</small></div></div><select aria-label="Filter sample products" value={filter} onChange={e=>setFilter(e.target.value)}><option>All items</option><option>Low stock</option></select></div>
            <div className="inventory-list">{products.map(p=><div className="inventory-row" key={p.id}><span className="product-cube">▧</span><span className="product-info"><b>{p.name}</b><small>{p.sku} · {p.shelf}</small></span><span className="stock-count">{p.quantity}<small>units</small></span>{p.lowStock && <em>LOW</em>}</div>)}</div><div className="panel-link" onClick={()=>document.getElementById('existing')?.scrollIntoView({behavior:'smooth'})}>See the real inventory screen <ArrowRight size={14}/></div>
          </article>
          <article className="panel robots-panel"><div className="panel-heading"><div><span className="panel-icon blue-bg"><Truck size={17}/></span><div><h3>Autonomous fleet</h3><small>Three illustrative robot states</small></div></div><span className="demo-pill">DEMO</span></div>
            {demoRobots.map((r,i)=><div className="robot-row" key={r.id}><div className={'robot-avatar r'+i}><Truck size={17}/></div><div className="robot-meta"><b>{r.id}</b><small>{r.state} · {i===0?'Zone B pick':i===1?'Zone C transfer':'Charge bay'}</small><div className="battery"><i style={{width:`${r.battery}%`}}/></div></div><strong>{r.battery}%</strong></div>)}
            <div className="robot-status"><span className="live-dot"/>Sample telemetry · not connected to robots</div>
          </article>
          <article className="panel route-panel"><div className="panel-heading"><div><span className="panel-icon violet-bg"><Route size={17}/></span><div><h3>Route activity</h3><small>Visualized sample robot routes</small></div></div><span className="demo-pill">SIMULATED</span></div>
            <div className="route-visual"><div className="route-node">A</div><div className="route-line"><i/><i/><i/></div><div className="route-node">B</div><div className="route-line"><i/><i/><i/></div><div className="route-node active">C</div><div className="route-line"><i/><i/><i/></div><div className="route-node">D</div></div><div className="route-summary"><span>DEMO-01 · Zone A → C</span><b>12.4 m</b></div><div className="route-summary"><span>DEMO-02 · Zone D → B</span><b>16.8 m</b></div>
            <div className="panel-link" onClick={()=>document.getElementById('existing')?.scrollIntoView({behavior:'smooth'})}>Open route optimisation <ArrowRight size={14}/></div>
          </article>
        </div>
      </section>

      <section className="section-width section-block feature-block"><div className="section-heading"><div><div className="eyebrow">03 / INTELLIGENT WORKFLOWS</div><h2>Designed around <span>the whole operation.</span></h2><p>Concept modules frame the kinds of signals a warehouse platform can bring together.</p></div></div>
        <div className="feature-grid">{[[ScanLine,'AI-assisted product detection','Image-based object detection belongs in the live app, with its real model and camera workflow.'],[PackageCheck,'Order fulfilment','Follow sample orders from queue through picking, packing, and dispatch.'],[BrainCircuit,'Operational insights','Explore throughput trends and key warehouse signals in context.']].map(([Icon,title,desc])=><article className="feature-card" key={title as string}><span className="feature-icon"><Icon size={20}/></span><h3>{title as string}</h3><p>{desc as string}</p><a href={appUrl} target="_blank" rel="noreferrer">Explore in the working app <ArrowRight size={14}/></a></article>)}</div>
      </section>

      <section id="analytics" className="section-width section-block analytics-layout"><div><div className="eyebrow">04 / SAMPLE ANALYTICS</div><h2>Patterns at a <span>glance.</span></h2><p>The chart is made from static illustrative values. It is not calculated from production records.</p><div className="analytics-stat"><strong>175</strong><span>sample orders across the demonstration day</span></div></div>
        <div className="panel chart-panel"><div className="panel-heading"><div><span className="panel-icon mint-bg"><Activity size={17}/></span><div><h3>Illustrative order activity</h3><small>Sample hourly volume · not live data</small></div></div><span className="demo-pill">DEMO SERIES</span></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><AreaChart data={demoOrders} margin={{top:10,right:12,left:-18,bottom:0}}><defs><linearGradient id="ordersFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#67dfbc" stopOpacity={0.28}/><stop offset="100%" stopColor="#67dfbc" stopOpacity={0}/></linearGradient></defs><CartesianGrid stroke="#243643" vertical={false}/><XAxis dataKey="day" axisLine={false} tickLine={false} tick={{fill:'#8094a3',fontSize:11}}/><YAxis axisLine={false} tickLine={false} tick={{fill:'#8094a3',fontSize:11}}/><Tooltip contentStyle={{background:'#14232e',border:'1px solid #334956',borderRadius:10,color:'#e6f0f4'}}/><Area type="monotone" dataKey="orders" stroke="#67dfbc" strokeWidth={2.5} fill="url(#ordersFill)"/></AreaChart></ResponsiveContainer></div></div>
      </section>

      <section className="section-width section-block vision-layout"><div className="vision-card"><div className="vision-copy"><div className="eyebrow">05 / IMAGE PREVIEW</div><h2>Bring an image<br/><span>into the concept.</span></h2><p>Preview an image locally in this browser. This prototype does not run object detection or send the file anywhere.</p><label className="button primary upload-button"><Eye size={16}/>Choose a local image<input type="file" accept="image/*" onChange={e=>uploadPreview(e.target.files?.[0])}/></label><small>For real YOLO detection, open the existing AI Product Detection screen.</small></div><div className="vision-preview">{preview?<img src={preview} alt="Local image preview"/>:<div className="preview-empty"><ScanLine size={40}/><span>Local preview area</span><small>Image stays in this browser tab</small></div>}<div className="scan-frame"><i/><i/><i/><i/></div></div></div></section>

      <section id="existing" className="section-width section-block access-block"><div className="section-heading"><div><div className="eyebrow">06 / EXISTING SMARTFULFILL APP</div><h2>The working app, <span>one click away.</span></h2><p>These are the eight existing screens. Each link opens the real Streamlit app; use its sidebar to select the named screen because it does not expose independent screen URLs.</p></div><a className="button secondary" href={appUrl} target="_blank" rel="noreferrer">Open Streamlit app <ExternalLink size={15}/></a></div>
        <div className="screen-grid">{existingScreens.map((name,i)=><a className="screen-link" href={appUrl} target="_blank" rel="noreferrer" key={name}><span className="screen-num">0{i+1}</span><span><b>{name}</b><small>Opens the app · select in sidebar</small></span><ExternalLink size={15}/></a>)}</div>
        <div className="route-note"><CircleHelp size={16}/><span><b>About navigation:</b> the existing Streamlit application uses sidebar navigation, not eight separate web routes. These links take you to the actual app without implying unsupported deep links.</span></div>
      </section>
    </main>
    <footer className="footer"><a className="brand" href="#top"><span className="brand-mark"><Boxes size={17}/></span><span>smartfulfill<span className="brand-ai">.ai</span><small>ISOLATED 3D FRONTEND EXPERIMENT</small></span></a><span>Standalone concept · Demo data only · Original application remains unchanged</span><a href="#top">Back to top ↑</a></footer>
  </div>
}
