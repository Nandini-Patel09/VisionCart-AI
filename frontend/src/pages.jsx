import {useEffect, useRef, useState} from 'react'
import {LineChart, Line, BarChart, Bar, Cell, LabelList, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, ReferenceDot, ReferenceLine} from 'recharts'
import {Check, X, Send, ExternalLink, Calendar, TrendingDown, Info, Quote, ThumbsUp, ThumbsDown, Minus, Bot, User, Lightbulb, Loader2,
  Cpu, Battery, Camera, Monitor, Hammer, Mic, Music, Keyboard, Award, Wifi, Tag, MessageSquare, History, Droplets, Flower2, Package, ShieldCheck, Truck, Ruler, Shirt, Sparkles, ArrowRight, RefreshCw, BellRing, BellOff} from 'lucide-react'
import {api, post, inr, num, Card, Btn, Stars, Ring, Sources, ProductThumb, scoreColor} from './lib.jsx'

const ASPECT_ICON = {'skin feel': Droplets, effectiveness: Sparkles, fragrance: Flower2, packaging: Package, authenticity: ShieldCheck, delivery: Truck, 'size & fit': Ruler, material: Shirt, value: Tag, connectivity: Wifi, overall: MessageSquare, performance: Cpu, battery: Battery, camera: Camera, display: Monitor, build: Hammer, mic: Mic, sound: Music, keyboard: Keyboard}
const ASPECT_LABEL = {build: 'Build & Design', sound: 'Sound Quality', mic: 'Mic Quality', camera: 'Camera Quality'}
const label = a => ASPECT_LABEL[a] || a[0].toUpperCase() + a.slice(1)
const searchUrl = (p, plat) => plat === 'Flipkart' ? `https://www.flipkart.com/search?q=${encodeURIComponent(p.name)}` : `https://www.amazon.in/s?k=${encodeURIComponent(p.name)}`

export function ProductHeader({p}) {
  return <Card className="flex flex-wrap gap-4 items-center"><ProductThumb cat={p.category} image={p.image}/>
    <div className="flex-1 min-w-[220px]"><h2 className="font-bold leading-snug">{p.name}</h2>
      <p className="text-sm text-gray-500 flex flex-wrap items-center gap-2 mt-1"><Stars v={p.rating}/><span>{p.rating} ({num(p.review_count)} ratings)</span><span>· {p.platform}</span><b className="text-slate-900 text-base">{inr(p.price)}</b>
        {p.mrp > p.price && <span className="line-through text-xs">{inr(p.mrp)}</span>}</p></div>
    {(p.link || ['Amazon', 'Flipkart'].includes(p.platform)) && <a href={p.link || searchUrl(p, p.platform)} target="_blank" rel="noreferrer"><Btn ghost>{p.link ? 'View' : 'Search'} on {p.platform} <ExternalLink size={14}/></Btn></a>}</Card>
}
const Demo = ({children}) => <p className="text-[11px] text-gray-400 mt-3 flex gap-1 items-start"><Info size={12} className="mt-0.5 shrink-0"/>{children}</p>

export function Recommend({d, go}) {
  const r = d.recommendation, tone = r.verdict === 'Worth Buying' ? 'green' : r.verdict === 'Not Recommended' ? 'red' : 'amber'
  const C = {green: ['text-green-700', 'bg-green-600', '#16a34a', 'bg-green-50 border-green-200'], amber: ['text-amber-700', 'bg-amber-500', '#f59e0b', 'bg-amber-50 border-amber-200'], red: ['text-red-700', 'bg-red-600', '#dc2626', 'bg-red-50 border-red-200']}[tone]
  return <div className="space-y-4"><ProductHeader p={d.product}/>
    <h2 className="text-2xl font-bold text-blue-700">AI Buying Recommendation</h2>
    <Card className={'flex flex-wrap gap-6 items-center border ' + C[3]}>
      <span className={'text-white rounded-full p-3 ' + C[1]}>{tone === 'green' ? <Check size={36}/> : tone === 'red' ? <X size={36}/> : <Minus size={36}/>}</span>
      <div className="flex-1 min-w-[240px]"><h3 className={'text-3xl font-extrabold ' + C[0]}>{r.verdict}</h3><p className="text-sm text-gray-700 mt-1">{r.summary}</p></div>
      <Ring v={r.score} max={10} label="/ 10" color={C[2]}/></Card>
    <Card><h3 className="font-semibold text-sm mb-3">Best Suited For</h3><div className="flex gap-2 flex-wrap">{r.best_suited_for.map(x => <span key={x} className="bg-indigo-100 text-blue-700 text-sm px-3 py-1 rounded-full">{x}</span>)}</div></Card>
    <div className="grid md:grid-cols-2 gap-4">
      <Card><h3 className="font-semibold mb-3 flex items-center gap-2"><ThumbsUp size={17} className="text-green-600"/>Pros</h3>{r.pros.map(x => <div key={x.claim} className="text-sm mb-2.5 flex gap-2"><Check size={17} className="text-green-600 shrink-0 mt-0.5"/><div>{x.claim}{x.score && <b className="text-xs text-gray-400 ml-1">{x.score}/5</b>}<Sources ids={x.sources} evidence={d.evidence}/></div></div>)}
        {!r.pros.length && <p className="text-sm text-gray-500">No strong positives in the evidence.</p>}</Card>
      <Card><h3 className="font-semibold mb-3 flex items-center gap-2"><ThumbsDown size={17} className="text-red-600"/>Cons</h3>{r.cons.map(x => <div key={x.claim} className="text-sm mb-2.5 flex gap-2"><X size={17} className="text-red-600 shrink-0 mt-0.5"/><div>{x.claim}{x.score && <b className="text-xs text-gray-400 ml-1">{x.score}/5</b>}<Sources ids={x.sources} evidence={d.evidence}/></div></div>)}
        {!r.cons.length && <p className="text-sm text-gray-500">No significant cons found in the evidence.</p>}</Card></div>
    <Card className="bg-green-50/60 border-green-100 flex gap-3 items-start"><Lightbulb className="text-green-700 shrink-0" size={20}/><p className="text-sm text-gray-700">
      {d.alternatives.length ? <>Want to compare? {d.alternatives.length} similar product{d.alternatives.length > 1 ? 's score' : ' scores'} better in some areas. <button className="text-blue-700 font-semibold" onClick={() => go('alts')}>See alternatives →</button></> : 'No better-scoring alternatives in this category at a similar price.'}
      {' '}Best time to buy: <b>{d.prices.best_time.recommendation}</b>. <button className="text-blue-700 font-semibold" onClick={() => go('history')}>Price history →</button></p></Card>
    <Demo>Every claim above links to the review, specification or price records it came from. {d.disclaimer}</Demo></div>
}

const ago = iso => { if (!iso) return ''; const m = Math.round((Date.now() - new Date(iso)) / 60000); return m < 1 ? 'just now' : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago` }

/** Live price status + refresh + track controls, shared by the price pages. */
export function LiveBar({d, reload}) {
  const L = d.prices.live, [busy, setBusy] = useState(''), [err, setErr] = useState(''), [target, setTarget] = useState('')
  const act = async (k, fn) => { setBusy(k); setErr(''); try { await fn(); await reload() } catch (e) { setErr(e.message) } finally { setBusy('') } }
  return <div className={'rounded-xl border p-3 mb-4 text-sm ' + (L.active ? 'bg-green-50 border-green-200' : 'bg-amber-50 border-amber-200')}>
    <div className="flex flex-wrap items-center gap-3">
      {L.active ? <span className="flex items-center gap-2 font-semibold text-green-800"><span className="w-2.5 h-2.5 rounded-full bg-green-500 animate-pulse"/>Live prices from Google Shopping, Amazon.in &amp; Flipkart · updated {ago(L.fetched_at)}</span>
        : L.enabled ? <span className="text-amber-900"><b>Live prices unavailable right now.</b> Showing demo prices.</span>
        : <span className="text-amber-900"><b>Demo prices.</b> Add <code className="bg-white px-1 rounded">SERPAPI_KEY</code> to the <code className="bg-white px-1 rounded">.env</code> file and restart the backend for live, real prices.</span>}
      <span className="flex-1"/>
      {L.enabled && <Btn ghost className="!py-1.5" disabled={!!busy} onClick={() => act('r', () => post(`/products/${d.product.id}/prices/refresh`, {}))}>{busy === 'r' ? <Loader2 className="animate-spin" size={14}/> : <RefreshCw size={14}/>}Refresh now</Btn>}
      {L.tracked ? <Btn ghost className="!py-1.5" disabled={!!busy} onClick={() => act('t', () => api(`/products/${d.product.id}/track`, {method: 'DELETE'}))}><BellOff size={14}/>Stop tracking</Btn>
        : <span className="flex gap-1.5 items-center"><input value={target} onChange={e => setTarget(e.target.value.replace(/[^\d]/g, ''))} placeholder="Target ₹ (optional)" className="border rounded-lg px-2 py-1.5 w-36 text-sm"/>
          <Btn className="!py-1.5" disabled={!!busy} onClick={() => act('t', () => api(`/products/${d.product.id}/track`, {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({target_price: target ? Number(target) : null})}))}><BellRing size={14}/>Track Price</Btn></span>}
    </div>
    {L.tracked && <p className="text-xs text-gray-600 mt-1.5">Tracking on: the backend re-checks this product's live price once a day while it is running, and every price is saved to its real price history.</p>}
    {L.error && <p className="text-xs text-red-700 mt-1.5">{L.error}</p>}{err && <p className="text-xs text-red-700 mt-1.5">{err}</p>}
  </div>
}

export function Prices({d, reload}) {
  const pv = d.prices, c = pv.comparison
  if (!c.length) return <div className="space-y-4"><ProductHeader p={d.product}/><Card><h2 className="text-2xl font-bold mb-3">Price Comparison</h2><LiveBar d={d} reload={reload}/><p className="text-sm text-gray-600">No store prices are available for this product right now.</p></Card></div>
  return <div className="space-y-4"><ProductHeader p={d.product}/>
    <Card><h2 className="text-2xl font-bold">Price Comparison</h2><p className="text-sm text-gray-500 mb-4">Compare prices across different platforms to get the best deal.</p>
      <LiveBar d={d} reload={reload}/>
      {pv.units > 1 && <p className="bg-amber-50 text-amber-900 text-sm p-3 rounded-lg mb-4">This listing is a <b>pack of {pv.units}</b>. Only offers for the same pack size are compared; per-unit prices are shown under each price.</p>}
      {pv.screenshot_price != null && <p className="bg-blue-50 text-blue-800 text-sm p-3 rounded-lg mb-4">Your screenshot shows <b>{inr(pv.screenshot_price)}</b>{pv.screenshot_platform ? ` on ${pv.screenshot_platform}` : ''}. It replaces that platform's row below, and the recommendation uses it.</p>}
      <div className="overflow-x-auto"><table className="w-full text-sm"><thead className="text-left text-gray-500 bg-slate-50"><tr><th className="p-3">Platform</th><th>Price (incl. delivery)</th><th>Discount vs MRP</th><th>Delivery</th><th className="text-right p-3">Link</th></tr></thead><tbody>
        {c.map(x => <tr key={x.platform} className={'border-t ' + (x.best_price ? 'bg-green-50' : '')}>
          <td className="p-3 font-medium"><span className="inline-flex items-center gap-2 flex-wrap"><span className="w-7 h-7 rounded-md bg-slate-900 text-white text-xs grid place-items-center font-bold">{x.platform[0]}</span>{x.platform}
            {x.best_price && <span className="text-[10px] bg-green-600 text-white px-2 py-0.5 rounded">Best Price</span>}
            {x.kind === 'screenshot' && <span className="text-[10px] bg-blue-600 text-white px-2 py-0.5 rounded">Your screenshot</span>}
            {x.kind === 'live' && <span className="text-[10px] bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded">Live</span>}
            {x.kind === 'demo' && <span className="text-[10px] bg-slate-100 text-slate-500 px-2 py-0.5 rounded">Demo</span>}
            {x.imported && <span title="International reseller: usually ships from abroad at a higher price" className="text-[10px] bg-orange-100 text-orange-800 px-2 py-0.5 rounded">Imported</span>}</span>
            {x.title && x.kind === 'live' && <span className="block text-[11px] font-normal text-gray-500 mt-1 line-clamp-1 max-w-md" title={x.title}>Listing: {x.title}</span>}</td>
          <td className="font-semibold">{inr(x.total)}{x.shipping > 0 && <span className="block text-xs font-normal text-orange-700">{inr(x.price)} + {inr(x.shipping)} delivery</span>}
            {x.per_unit && <span className="block text-xs font-normal text-gray-500">{inr(x.per_unit)} per unit</span>}</td><td className="text-green-600">{x.discount_pct}% off</td><td className="text-gray-600">{x.delivery}</td>
          <td className="text-right p-3">{x.link ? <a className="text-blue-600 border border-blue-200 rounded px-2.5 py-1 text-xs inline-flex items-center gap-1" href={x.link} target="_blank" rel="noreferrer">View <ExternalLink size={11}/></a>
            : ['Amazon', 'Flipkart'].includes(x.platform) ? <a className="text-blue-600 border border-blue-200 rounded px-2.5 py-1 text-xs inline-flex items-center gap-1" href={searchUrl(d.product, x.platform)} target="_blank" rel="noreferrer">Search <ExternalLink size={11}/></a> : <span className="text-xs text-gray-400">—</span>}</td></tr>)}</tbody></table></div>
      {pv.not_covered?.length > 0 && <div className="mt-4 border border-dashed border-slate-300 rounded-xl p-3">
        <p className="text-sm font-semibold text-gray-700 mb-2">Not covered here</p>
        {pv.not_covered.map(n => <div key={n.platform} className="flex items-center gap-3 text-sm py-1.5 border-t first:border-0 border-slate-100">
          <span className="w-7 h-7 rounded-md bg-slate-200 text-slate-600 text-xs grid place-items-center font-bold">{n.platform[0]}</span><b className="w-20 text-gray-700">{n.platform}</b>
          <span className="flex-1 text-xs text-gray-500">{n.reason} No price is shown rather than a guessed one.</span>
          <a className="text-blue-600 border border-blue-200 rounded px-2.5 py-1 text-xs inline-flex items-center gap-1 shrink-0" href={n.search_url} target="_blank" rel="noreferrer">Check on {n.platform} <ExternalLink size={11}/></a></div>)}</div>}
      <p className="bg-green-50 text-green-800 text-sm p-3 rounded-lg mt-4 flex gap-2 items-center"><Award size={18}/>{pv.cheapest_platform} offers the lowest price right now ({inr(c[0].total)}{c[0].shipping > 0 ? ' with delivery' : ''}).{pv.max_saving > 0 && ` You can save ${inr(pv.max_saving)} compared to ${c[c.length - 1].platform}.`}</p>
      <Demo>{pv.live.active ? 'Live offers come from Google Shopping India plus direct Amazon.in and Flipkart searches (via SerpApi), cached to save quota. Ranked by price including delivery. Prices can change at any moment; check the store before buying.' : 'Demo rows are seeded records, not live listings. "Search" opens the marketplace\'s own search page.'}</Demo></Card></div>
}

export function Tracker({open}) {
  const [rows, setRows] = useState(null), [cfg, setCfg] = useState(null), [err, setErr] = useState('')
  useEffect(() => { Promise.all([api('/tracked'), api('/config')]).then(([r, c]) => { setRows(r); setCfg(c) }).catch(e => setErr(e.message)) }, [])
  return <Card><h2 className="text-2xl font-bold mb-1">Price Tracker</h2>
    <p className="text-sm text-gray-500 mb-4">Products you are tracking. {cfg && (cfg.live_prices ? `The backend re-checks live prices every ${cfg.track_interval_hours} h while it is running.` : 'Live prices are off: add SERPAPI_KEY to .env to start tracking real prices.')}</p>
    {err && <p className="text-sm text-red-700">{err}</p>}
    {rows === null ? <Loader2 className="animate-spin text-blue-600"/> : !rows.length ? <p className="text-sm text-gray-500">Nothing tracked yet. Open a product's Price Comparison page and click "Track Price".</p> :
      <div className="overflow-x-auto"><table className="w-full text-sm"><thead className="text-left text-gray-500 bg-slate-50"><tr><th className="p-3">Product</th><th>Live price</th><th>Lowest tracked</th><th>Target</th><th>Data points</th><th>Updated</th></tr></thead><tbody>
        {rows.map(r => <tr key={r.id} onClick={() => open(r.id)} className="border-t cursor-pointer hover:bg-slate-50">
          <td className="p-3"><span className="flex items-center gap-3"><ProductThumb cat={r.category} size="sm"/><span className="line-clamp-2 font-medium">{r.name}</span></span></td>
          <td className="font-semibold">{r.live_price ? `${inr(r.live_price)} · ${r.live_platform}` : '—'}</td><td className="text-green-700">{inr(r.lowest_tracked)}</td>
          <td>{r.target_price ? <span className={r.target_hit ? 'bg-green-600 text-white text-xs px-2 py-0.5 rounded' : ''}>{inr(r.target_price)}{r.target_hit ? ' reached!' : ''}</span> : '—'}</td>
          <td>{r.points}</td><td className="text-gray-500">{ago(r.fetched_at) || '—'}</td></tr>)}</tbody></table></div>}
  </Card>
}

// Illustration only: a made-up 30-day curve around today's price, so a demo can show what the chart looks like once
// real days are saved. It is drawn in the browser, labelled "Sample data", never saved and never used in any verdict or stat.
function sampleHistory(price, seed) {
  let x = seed % 997 + 7
  const rnd = () => (x = (x * 9301 + 49297) % 233280) / 233280, out = []
  let v = price * 1.05
  for (let i = 30; i >= 1; i--) {
    v = Math.min(price * 1.1, Math.max(price * 0.94, v + (rnd() - 0.55) * price * 0.02))
    const dt = new Date(Date.now() - i * 864e5)
    out.push({month: dt.toLocaleDateString('en-GB', {day: '2-digit', month: 'short'}), price: Math.round(v / 10) * 10})
  }
  return out
}

export function PriceHistory({d, reload}) {
  const [sample, setSample] = useState(false)
  const b = d.prices.best_time, s = d.prices.stats, h = d.prices.history, early = !d.prices.history_enough
  const low = h.reduce((a, x) => x.price < a.price ? x : a, h[0])
  const tone = b.recommendation === 'Buy Now' ? 'green' : early && b.recommendation !== 'Switch Store' ? 'slate' : 'amber'
  const T = {green: ['bg-green-100 text-green-600', 'text-green-600'], amber: ['bg-amber-100 text-amber-600', 'text-amber-600'], slate: ['bg-slate-100 text-slate-500', 'text-slate-700']}[tone]
  const today = d.prices.comparison.map(c => ({store: c.platform, total: c.total, kind: c.kind}))
  const totals = today.map(x => x.total)
  const stats = h.length < 2 && totals.length
    ? [['Current Price', s.current], ['Lowest Store Today', Math.min(...totals)], ['Highest Store Today', Math.max(...totals)], ['MRP', s.mrp]]
    : [['Current Price', s.current], ['Lowest Price', s.lowest], ['Highest Price', s.highest], ['Average Price', s.average]]
  return <div className="space-y-4"><ProductHeader p={d.product}/><LiveBar d={d} reload={reload}/><div className="grid lg:grid-cols-5 gap-4">
    <Card className="lg:col-span-3"><h2 className="font-bold text-lg">{h.length < 2 ? "Today's Prices Across Stores" : 'Price History'}</h2>
      <p className="text-xs text-gray-500 mb-3">{d.prices.history_source === 'live'
        ? (h.length < 2 ? `Day 1 of tracking (started ${h[0]?.month}). Real prices from every store found today, delivery included. A chart over time appears from day 2.`
          : `Real prices tracked over ${d.prices.real_points} days (lowest per day, live fetches and your screenshots)`)
        : `Demo trend for the last 6 months. Real history appears after 3 days of tracking (${d.prices.real_points} so far).`}</p>
      {h.length < 2 && d.prices.history_source === 'live' && <div className="flex justify-end -mt-1 mb-2"><button onClick={() => setSample(x => !x)}
        className={'text-xs px-3 py-1 rounded-full border ' + (sample ? 'bg-amber-100 border-amber-300 text-amber-800' : 'border-gray-300 text-gray-600 hover:bg-gray-50')}>
        {sample ? "Back to today's real prices" : 'Show sample history chart (demo only)'}</button></div>}
      {h.length < 2 && sample ? <div className="relative border-2 border-dashed border-amber-300 rounded-xl p-2">
        <span className="absolute top-2 left-2 z-10 bg-amber-500 text-white text-xs font-bold px-2 py-0.5 rounded">SAMPLE DATA, NOT REAL PRICES</span>
        <div style={{height: 250}} className="opacity-80"><ResponsiveContainer><LineChart data={sampleHistory(s.current, d.product.id)} margin={{top: 30, right: 20, left: 0, bottom: 0}}>
          <CartesianGrid strokeDasharray="3 3" stroke="#fef3c7"/><XAxis dataKey="month" tick={{fontSize: 11}} interval={4}/>
          <YAxis domain={['auto', 'auto']} tick={{fontSize: 11}} tickFormatter={v => '₹' + v.toLocaleString('en-IN')} width={70}/>
          <Tooltip formatter={v => [inr(v), 'Sample price (not real)']}/><Line dataKey="price" stroke="#d97706" strokeDasharray="6 4" strokeWidth={2} dot={false}/></LineChart></ResponsiveContainer></div>
        <p className="text-[11px] text-amber-800 px-1">Illustration of how this chart will look after about 30 days of tracking. These prices are generated in your browser, are not saved, and are not used for any statistic or advice on this page.</p></div>
      : h.length < 2 ? (today.length ? <div style={{height: Math.max(150, 46 * today.length + 40)}}><ResponsiveContainer>
        <BarChart data={today} layout="vertical" margin={{top: 6, right: 90, left: 10, bottom: 6}}><CartesianGrid strokeDasharray="3 3" stroke="#eef0ff" horizontal={false}/>
          <XAxis type="number" domain={[0, Math.max(s.mrp || 0, ...totals) * 1.05]} tick={{fontSize: 11}} tickFormatter={v => '₹' + Math.round(v / 1000) + 'k'}/>
          <YAxis type="category" dataKey="store" tick={{fontSize: 12}} width={110}/><Tooltip formatter={v => [inr(v), 'Price incl. delivery']}/>
          {s.mrp > Math.max(...totals) && <ReferenceLine x={s.mrp} stroke="#94a3b8" strokeDasharray="4 4" label={{value: 'MRP ' + inr(s.mrp), fontSize: 10, fill: '#64748b', position: 'insideTopLeft'}}/>}
          <Bar dataKey="total" radius={[0, 6, 6, 0]} barSize={22}>{today.map((x, i) => <Cell key={i} fill={i === 0 ? '#16a34a' : '#818cf8'}/>)}
            <LabelList dataKey="total" position="right" formatter={inr} style={{fontSize: 12, fill: '#334155'}}/></Bar></BarChart></ResponsiveContainer></div>
        : <div className="h-[200px] grid place-items-center text-sm text-gray-500 bg-slate-50 rounded-xl">No store prices found today.</div>) :
      <div style={{height: 270}}><ResponsiveContainer><LineChart data={h} margin={{top: 20, right: 20, left: 0, bottom: 0}}><CartesianGrid strokeDasharray="3 3" stroke="#eef0ff"/>
        <XAxis dataKey="month" tick={{fontSize: 12}}/><YAxis domain={['auto', 'auto']} tick={{fontSize: 12}} tickFormatter={v => '₹' + v.toLocaleString('en-IN')} width={70}/>
        <Tooltip formatter={v => [inr(v), 'Price']}/><ReferenceLine y={s.average} stroke="#94a3b8" strokeDasharray="4 4" label={{value: 'avg', fontSize: 10, fill: '#94a3b8', position: 'right'}}/>
        <Line dataKey="price" stroke="#4f46e5" strokeWidth={2.5} dot={{r: 4}}/>
        <ReferenceDot x={low.month} y={low.price} r={7} fill="#16a34a" stroke="white" label={{value: 'Lowest ' + inr(low.price), position: low === h[h.length - 1] ? 'left' : 'top', fontSize: 11, fill: '#15803d'}}/></LineChart></ResponsiveContainer></div>}
      <div className="grid grid-cols-4 text-center text-sm mt-4 border-t pt-4">{stats.map(([k, v]) =>
        <div key={k}><div className="text-xs text-gray-500">{k}</div><b className={k.startsWith('Lowest') ? 'text-green-600' : ''}>{v ? inr(v) : '—'}</b></div>)}</div></Card>
    <Card className="lg:col-span-2"><h3 className="font-bold">Best Time to Buy (AI Prediction)</h3>
      <div className="flex items-center gap-3 my-4"><span className={'p-2.5 rounded-xl ' + T[0]}>{tone === 'green' ? <TrendingDown size={28}/> : tone === 'slate' ? <History size={28}/> : <Calendar size={28}/>}</span>
        <div><p className={'font-extrabold ' + (tone === 'slate' ? 'text-2xl ' : 'text-3xl ') + T[1]}>{b.recommendation}</p><p className="text-xs text-gray-600">{b.reason}</p></div></div>
      {[['Current Price', inr(s.current)],
        ['Expected Price Range', b.expected_range ? `${inr(b.expected_range[0])} – ${inr(b.expected_range[1])}` : <span className="font-normal text-gray-500">after 3 days of data</span>],
        ['Potential Saving', b.potential_saving ? inr(b.potential_saving) : '—'],
        ['Confidence', <span className={'text-xs px-2 py-0.5 rounded ' + (b.confidence === 'Medium' ? 'bg-amber-100 text-amber-700' : b.confidence === 'High' ? 'bg-green-100 text-green-700' : 'bg-slate-100 text-slate-600')}>{b.confidence}</span>]].map(([k, v]) =>
        <p key={k} className="text-sm flex justify-between border-t py-2.5"><span className="text-gray-500">{k}</span><b>{v}</b></p>)}
      {early && d.prices.history_source === 'live' && <div className="text-xs bg-blue-50 text-blue-800 rounded-lg p-3 mt-2">
        {d.prices.live.tracked ? <>This product is tracked: the app saves a real price every day while the backend is running. Advice appears after {b.days_needed} more day{b.days_needed === 1 ? '' : 's'}.</>
          : <>Click <b>Track Price</b> above to save a real price every day. Advice appears after {b.days_needed} more day{b.days_needed === 1 ? '' : 's'} of data. Each daily check uses 3 SerpApi searches.</>}</div>}
      <Demo>{b.disclaimer}</Demo></Card></div></div>
}

export function Health({d}) {
  const h = d.health_report, ri = h.review_insights
  const [filter, setFilter] = useState('all')
  const quotes = ri.highlights.filter(q => filter === 'all' || q.sentiment === filter)
  return <div className="space-y-4"><ProductHeader p={d.product}/>
    <Card><h2 className="text-2xl font-bold mb-4">Product Health Report</h2><div className="grid md:grid-cols-[220px_1fr] gap-8 items-center">
      <div className="text-center border rounded-2xl p-4"><h3 className="font-semibold mb-1">Overall Rating</h3><Ring v={h.overall_rating} max={5} label="out of 5" color={h.overall_rating >= 4 ? '#16a34a' : '#f59e0b'}/>
        <div className="mt-1"><Stars v={h.overall_rating} size={18}/></div><p className="text-xs text-gray-500 mt-1">{h.overall_from === 'ratings' ? <>Store rating from {num(d.product.review_count)} ratings. Aspect scores below come from the {ri.total} review mentions Google shows.</> : <>Aggregated from {ri.total} review records</>}</p>
        {h.rating_breakdown?.length > 0 && <div className="mt-3 space-y-1">{[...h.rating_breakdown].sort((a, b) => b.stars - a.stars).map(r => { const tot = h.rating_breakdown.reduce((t, x) => t + x.amount, 0)
          return <div key={r.stars} className="flex items-center gap-1.5 text-[11px] text-gray-500"><span className="w-5">{r.stars}★</span><div className="flex-1 h-1.5 bg-gray-100 rounded"><div className="h-1.5 rounded bg-amber-400" style={{width: 100 * r.amount / tot + '%'}}/></div><span className="w-10 text-right">{num(r.amount)}</span></div> })}</div>}</div>
      <div className="space-y-4">{Object.entries(h.aspects).map(([a, v]) => { const I = ASPECT_ICON[a] || Cpu
        return <div key={a} className="flex gap-3"><span className="bg-indigo-50 text-blue-700 rounded-lg p-2 h-fit"><I size={20}/></span><div className="flex-1">
          <div className="flex justify-between text-sm"><b>{label(a)}</b><b>{v.score}/5</b></div>
          <div className="h-2 bg-gray-100 rounded mt-1"><div className={'h-2 rounded ' + scoreColor(v.score)} style={{width: v.score * 20 + '%'}}/></div>
          <p className="text-xs text-gray-500 mt-1">“{v.quote}”<Sources ids={v.sources} evidence={d.evidence}/></p></div></div> })}</div></div></Card>
    <Card><h3 className="font-bold text-lg mb-3">Review Insights</h3>
      <div className="flex gap-2 flex-wrap mb-4">{[['all', `All Reviews (${ri.total})`, 'bg-indigo-100 text-blue-700'], ['positive', `Positive (${ri.percent.positive}%)`, 'bg-green-100 text-green-700'],
        ['negative', `Negative (${ri.percent.negative}%)`, 'bg-red-100 text-red-700'], ['neutral', `Neutral (${ri.percent.neutral}%)`, 'bg-amber-100 text-amber-700']].map(([k, l, c]) =>
        <button key={k} onClick={() => setFilter(k)} className={'text-xs px-3 py-1 rounded-full ' + c + (filter === k ? ' ring-2 ring-offset-1 ring-blue-400' : '')}>{l}</button>)}</div>
      <div className="grid md:grid-cols-2 gap-3">{quotes.map(q => <div key={q.id} className={'border-l-4 rounded-lg p-4 bg-slate-50 ' + (q.sentiment === 'positive' ? 'border-green-500' : q.sentiment === 'negative' ? 'border-red-500' : 'border-amber-400')}>
        <Quote size={16} className="text-gray-300 mb-1"/><p className="text-sm">“{q.text}”</p>
        <p className="text-xs text-gray-500 mt-2 flex items-center gap-2"><Stars v={q.rating} size={12}/>— {q.source} · {label(q.aspect)}</p></div>)}
        {!quotes.length && <p className="text-sm text-gray-500">No {filter} reviews among the highlights.</p>}</div>
      <Demo>{d.product.origin === 'live' ? 'Real user reviews from Google Shopping, split into sentences and tagged by aspect. Sentiment combines the reviewer\'s star rating with the words used.' : 'Review texts are seeded demo records grouped by aspect; sentiment comes from each review\'s rating.'}</Demo></Card></div>
}

export function Alternatives({d, open, busy, search}) {
  const live = d.product.origin === 'live', info0 = d.alt_search
  const [alts, setAlts] = useState(d.alternatives), [ev, setEv] = useState(d.evidence), [info, setInfo] = useState(info0)
  const [loading, setLoading] = useState(false), [err, setErr] = useState(null)
  useEffect(() => {
    if (!live || !info0 || info0.done || !info0.enabled || d.alternatives.length >= 3) return
    setLoading(true)
    post(`/products/${d.product.id}/alternatives/search`, {}).then(r => { setAlts(r.alternatives); setEv(e => ({...e, ...r.evidence})); setInfo(r.alt_search); setErr(r.error) })
      .catch(e => setErr(e.message)).finally(() => setLoading(false))
  }, [d.product.id])
  const cat = d.product.category === 'Other' ? 'products' : d.product.category.toLowerCase()
  return <div className="space-y-4"><ProductHeader p={d.product}/>
    <h2 className="text-2xl font-bold">Better Alternatives</h2><p className="text-sm text-gray-500 -mt-3">{live ? `Well-reviewed ${cat} in a similar price range that beat this one on rating or price` : 'Similar products with better features (based on reviews and specifications)'}</p>
    {loading && <Card><p className="text-sm text-gray-600 flex items-center gap-2"><Loader2 className="animate-spin text-blue-600" size={16}/>Searching Google Shopping for “{info?.query}” (1 SerpApi search, saved for a week)…</p></Card>}
    {!loading && err && <Card><p className="text-sm text-amber-700">Could not search for similar products: {err}</p></Card>}
    {!loading && !alts.length && <Card><p className="text-sm text-gray-600">{live
      ? <>No better option found. {info?.done ? <>Checked Google's related products and {info.found} results for “{info.query}”: none had a rating at least 0.1★ higher (from 20+ ratings), or a lower price at a similar rating, within 55–125% of {inr(d.product.price)}.</> : "None of the related products Google lists has a higher rating or a lower price at a similar rating."}</>
      : `This product already scores as well as or better than similar ${d.product.category.toLowerCase()} in the catalog.`}</p></Card>}
    <div className="grid md:grid-cols-3 gap-4">{alts.map(a => <Card key={a.product_id || a.name} className="flex flex-col">
      <div className="flex justify-center mb-3"><ProductThumb cat={a.category} image={a.image}/></div><b className="text-sm line-clamp-2 min-h-[2.5rem]">{a.name}</b>
      <p className="text-xs text-gray-500 flex items-center gap-1 mt-1"><Stars v={a.rating} size={12}/>{a.rating ? a.rating : ''} ({num(a.review_count)}){a.store ? ` · ${a.store}` : ''}</p>
      <p className="mt-1"><b>{inr(a.price)}</b> {a.mrp > a.price && <span className="line-through text-xs text-gray-400">{inr(a.mrp)}</span>}
        <span className={'text-xs ml-1 ' + (a.price_diff > 0 ? 'text-red-600' : 'text-green-600')}>({a.price_diff > 0 ? '+' : '−'}{inr(Math.abs(a.price_diff))})</span></p>
      <div className="flex-1 my-3">{a.better_in.map(x => <p key={x} className="text-sm text-gray-700 flex gap-1.5"><Check size={16} className="text-green-600 shrink-0"/>{a.product_id ? `Better ${label(x).toLowerCase()}` : x[0].toUpperCase() + x.slice(1)}</p>)}
        <Sources ids={a.sources} evidence={ev}/></div>
      <div className="flex gap-2"><Btn onClick={() => a.product_id ? open(a.product_id) : search(a.name)} disabled={busy}>{a.product_id ? 'View Product' : 'Analyze this product'} <ArrowRight size={15}/></Btn>
        {a.link && <a href={a.link} target="_blank" rel="noreferrer"><Btn ghost>Store <ExternalLink size={14}/></Btn></a>}</div></Card>)}</div>
    {alts.length > 0 && <Card><b>Why these alternatives?</b><p className="text-sm text-gray-600 mt-1">{live
      ? <>They come from Google's related products for this item{info?.done ? <> and a Google Shopping search for “{info.query}”</> : ''}. Each one has at least 20 ratings and a 4.0★ or better rating, costs 55–125% of this product's price, and is either rated at least 0.1★ higher or cheaper at a similar rating. Prices are as Google showed them on the day of the search; open the store to check.</>
      : <>They are in the same category, priced within about 60% of this product, and their review-derived aspect scores beat it by at least 0.2 points in the areas listed (or they add a feature like active noise cancellation).</>}</p></Card>}</div>
}

const SUGGESTED = {Earbuds: ['How is the battery performance?', 'How is the mic quality for calls?'], Smartphones: ['How is the camera quality?', 'Is it good for gaming?'], Laptops: ['Is it good for students?', 'How is the battery backup?']}
export function Chat({d}) {
  const [m, setM] = useState([{t: `Hi! Ask me anything about the ${d.product.name.split('(')[0].trim()}. I answer only from its specifications, reviews and price records, and I show my sources.`}])
  const [q, setQ] = useState(''), [wait, setWait] = useState(false), ref = useRef()
  const alt = d.alternatives[0]?.name.split(' ').slice(0, 3).join(' ')
  const qs = ['Is this product worth buying?', 'Which platform has the lowest price?', 'Should I buy now or wait?', ...(SUGGESTED[d.product.category] || []), ...(alt ? [`Compare with ${alt}`] : [])]
  const ask = async t => {
    if (!t.trim() || wait) return
    setM(x => [...x, {u: 1, t}]); setQ(''); setWait(true)
    try { const r = await post('/chat', {product_id: d.product.id, question: t, price: d.prices.screenshot_price ?? null, platform: d.prices.screenshot_platform ?? null}); setM(x => [...x, {t: r.answer, s: r.sources, ev: r.evidence}]) }
    catch (e) { setM(x => [...x, {t: 'Sorry, something went wrong: ' + e.message}]) } finally { setWait(false) }
  }
  useEffect(() => { ref.current?.scrollIntoView({behavior: 'smooth', block: 'nearest'}) }, [m, wait])
  return <div className="space-y-4"><ProductHeader p={d.product}/><div className="grid md:grid-cols-[260px_1fr] gap-4">
    <Card><h3 className="font-semibold mb-3">Suggested Questions</h3><div className="space-y-2">{qs.map(x => <button key={x} onClick={() => ask(x)} className="w-full text-left text-sm border rounded-lg px-3 py-2 hover:bg-indigo-50 hover:border-blue-300">{x}</button>)}</div></Card>
    <Card className="flex flex-col"><h2 className="font-bold mb-3">AI Shopping Assistant</h2>
      <div className="space-y-3 flex-1 min-h-[340px] max-h-[520px] overflow-y-auto pr-1">{m.map((x, i) => <div key={i} className={'flex gap-2 ' + (x.u ? 'justify-end' : '')}>
        {!x.u && <span className="bg-blue-600 text-white rounded-full p-1.5 h-fit"><Bot size={16}/></span>}
        <div className={'max-w-[80%] p-3 rounded-2xl text-sm ' + (x.u ? 'bg-blue-600 text-white rounded-br-sm' : 'bg-indigo-50 text-slate-800 rounded-bl-sm')}>{x.t}{x.s && <Sources ids={x.s} evidence={x.ev}/>}</div>
        {x.u && <span className="bg-slate-200 rounded-full p-1.5 h-fit"><User size={16}/></span>}</div>)}
        {wait && <div className="flex gap-2"><span className="bg-blue-600 text-white rounded-full p-1.5"><Bot size={16}/></span><Loader2 className="animate-spin text-blue-600 mt-1.5" size={18}/></div>}<div ref={ref}/></div>
      <form onSubmit={e => { e.preventDefault(); ask(q) }} className="flex gap-2 mt-3 border-t pt-3"><input value={q} onChange={e => setQ(e.target.value)} placeholder="Ask anything about this product..." className="flex-1 border rounded-lg px-3 py-2.5 text-sm outline-none focus:ring-2 ring-blue-200"/>
        <Btn type="submit" disabled={!q.trim() || wait}><Send size={16}/></Btn></form></Card></div></div>
}
