import {useEffect, useState} from 'react'
import {Upload, Home, History, BarChart3, ShieldCheck, Sparkles, MessageSquare, Tag, Scale, ScanLine, Check, Loader2, LayoutDashboard,
  FolderClock, BellRing, Link2, Lightbulb, Pencil, ArrowRight, Brain, Search, FileSearch, ShoppingBag, Menu, X} from 'lucide-react'
import {api, post, inr, num, Card, Btn, Stars, CatIcon, ProductThumb} from './lib.jsx'
import {Recommend, Prices, PriceHistory, Health, Alternatives, Chat, Tracker} from './pages.jsx'

const ANALYSIS_NAV = [['recommend', 'Dashboard', LayoutDashboard], ['prices', 'Price Comparison', Scale], ['history', 'Price History', History],
  ['health', 'Product Health', ShieldCheck], ['alts', 'Alternatives', Sparkles], ['chat', 'Chat Assistant', MessageSquare]]
const STEPS = ['Extracting text from screenshot (OCR)', 'Identifying product details', 'Retrieving specifications and reviews', 'Comparing prices across platforms', 'Generating AI insights and recommendations']
const STEP_MS = 650

export default function App() {
  const [page, setPage] = useState('landing')
  const [samples, setSamples] = useState([])
  const [ex, setEx] = useState(null)          // extracted screenshot fields + catalog match
  const [data, setData] = useState(null)      // full analysis
  const [err, setErr] = useState('')
  const [step, setStep] = useState(0)
  const [busy, setBusy] = useState(false)
  const [menu, setMenu] = useState(false)
  const [lastReq, setLastReq] = useState(null)
  const [cfg, setCfg] = useState({mode: 'demo'})

  useEffect(() => { api('/config').then(setCfg).catch(() => {}) }, [])
  useEffect(() => { api('/products').then(setSamples).catch(() => setErr('Backend not reachable. Start it with: uvicorn app.main:app --reload')) }, [])
  const go = p => { setPage(p); setMenu(false); window.scrollTo(0, 0) }

  const run = async (req, source) => {
    setErr(''); setStep(0); go('progress')
    const t = setInterval(() => setStep(s => Math.min(s + 1, STEPS.length)), STEP_MS)
    try {
      const [r] = await Promise.all([req(), new Promise(r => setTimeout(r, STEPS.length * STEP_MS))])
      r.source = source
      setEx(r)
      if (!r.product_id) { setPage('upload'); setErr('NOMATCH') } else setPage('details')
    } catch (e) { setErr(e.message); setPage('upload') } finally { clearInterval(t) }
  }
  const fromText = (t, source = 'text') => run(() => post('/analyze/text', {text: t}), source)
  const fromFile = f => {
    if (!f) return
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(f.type)) { setErr('Please upload a JPG, PNG or WEBP image.'); return }
    if (f.size > 10 * 1024 * 1024) { setErr('That image is larger than 10 MB.'); return }
    run(() => { const fd = new FormData(); fd.append('file', f); return api('/analyze/upload', {method: 'POST', body: fd}) }, 'screenshot')
  }
  const analyse = async (pid, body) => {
    setBusy(true); setErr('')
    try { setData(await post(`/products/${pid}/analysis`, body)); setLastReq({pid, body}); go('recommend') } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  const reload = async () => { if (lastReq) setData(await post(`/products/${lastReq.pid}/analysis?log=false`, lastReq.body)) }
  const openProduct = pid => analyse(pid, {source: 'sample'})

  if (page === 'landing') return <Landing go={() => go('upload')}/>

  const needs = ANALYSIS_NAV.some(([k]) => k === page) && !data
  const NavBtn = ([k, l, I], disabled) => <button key={k} disabled={disabled} onClick={() => go(k)}
    className={'w-full flex gap-2.5 items-center px-3 py-2 rounded-lg text-sm mb-0.5 transition disabled:opacity-40 ' +
      (page === k ? 'bg-indigo-100 text-blue-700 font-semibold' : 'text-gray-600 hover:bg-slate-50')}><I size={17}/>{l}</button>

  return <div className="flex min-h-screen">
    <aside className={(menu ? 'fixed inset-0 z-30 w-64 ' : 'hidden ') + 'md:static md:block md:w-60 bg-white border-r border-indigo-100 p-4 shrink-0'}>
      <div className="flex items-center justify-between mb-6"><Logo onClick={() => go('landing')}/>
        <button className="md:hidden" onClick={() => setMenu(false)} aria-label="Close menu"><X/></button></div>
      {NavBtn(['landing', 'Home', Home])}{NavBtn(['upload', 'Upload', Upload])}{NavBtn(['mine', 'My Analyses', FolderClock])}{NavBtn(['tracked', 'Price Tracker', BellRing])}
      <p className="text-[11px] uppercase tracking-wider text-gray-400 font-semibold mt-5 mb-2 px-3">Current analysis</p>
      {data && <p className="px-3 mb-2 text-xs text-gray-500 line-clamp-2">{data.product.name}</p>}
      {ANALYSIS_NAV.map(n => NavBtn(n, !data))}
      <div className="mt-6 text-[11px] text-gray-400 px-3 leading-relaxed">{cfg.mode === 'live' ? 'Real mode: products, prices, specs and reviews come live from Google Shopping India. No orders are placed.' : 'Demo mode: seeded demo catalog. Add a SerpApi key for real products. No orders are placed.'}</div>
    </aside>
    <main className="flex-1 min-w-0 p-4 md:p-8">
      <button className="md:hidden mb-3 flex items-center gap-2 text-sm" onClick={() => setMenu(true)}><Menu size={18}/>Menu</button>
      <div className="max-w-6xl mx-auto">
        {err && err !== 'NOMATCH' && page !== 'upload' && <Alert>{err}</Alert>}
        {page === 'upload' && <UploadPage {...{samples, fromText, fromFile, err, ex, live: cfg.mode === 'live', openProduct: pid => fromText(samples.find(s => s.id === pid).name, 'sample')}}/>}
        {page === 'progress' && <Progress step={step}/>}
        {page === 'details' && ex && <Details ex={ex} samples={samples} busy={busy} confirm={analyse} search={t => fromText(t, 'text')}/>}
        {page === 'mine' && <MyAnalyses open={openProduct}/>}
        {page === 'tracked' && <Tracker open={openProduct}/>}
        {needs && <Card className="text-center py-12"><FileSearch className="mx-auto text-blue-500 mb-3" size={40}/><p className="mb-4 text-gray-600">Analyze a product first to see this page.</p><Btn onClick={() => go('upload')}>Upload a screenshot</Btn></Card>}
        {data && page === 'recommend' && <Recommend d={data} go={go}/>}
        {data && page === 'prices' && <Prices d={data} reload={reload}/>}
        {data && page === 'history' && <PriceHistory d={data} reload={reload}/>}
        {data && page === 'health' && <Health d={data}/>}
        {data && page === 'alts' && <Alternatives d={data} open={openProduct} busy={busy} search={t => fromText(t, 'text')}/>}
        {data && page === 'chat' && <Chat d={data}/>}
      </div>
    </main>
  </div>
}

const Logo = ({onClick}) => <button onClick={onClick} className="font-extrabold text-blue-700 flex gap-2 items-center text-lg"><span className="bg-blue-600 text-white rounded-lg p-1"><ShoppingBag size={18}/></span>VisionCart AI</button>
const Alert = ({children}) => <div role="alert" className="bg-red-50 border border-red-200 text-red-700 p-3 rounded-lg mb-4 text-sm">{children}</div>

function Landing({go}) {
  const features = [['Screenshot Analysis', ScanLine, 'OCR reads the name, price, rating and seller from your screenshot.'], ['AI Buying Decision', Brain, 'A clear verdict and score, with every claim linked to evidence.'],
    ['Review Insights', BarChart3, 'Aspect-based product health from customer reviews.'], ['Price Comparison', Scale, 'See which platform lists the lowest price.'],
    ['Best Time to Buy', Tag, 'Price-history trends suggest whether to buy now or wait.'], ['Better Alternatives', Sparkles, 'Similar products that beat it where it matters.']]
  return <div className="min-h-screen bg-gradient-to-b from-[#eef0ff] via-white to-[#eef0ff]">
    <nav className="flex justify-between items-center px-6 md:px-10 py-4 max-w-7xl mx-auto"><Logo onClick={() => {}}/>
      <div className="hidden md:flex gap-8 text-sm text-gray-600"><a href="#home">Home</a><a href="#features">Features</a><a href="#how">How It Works</a><a href="#about">About</a></div>
      <Btn onClick={go}>Get Started</Btn></nav>
    <section id="home" className="grid md:grid-cols-2 gap-10 px-6 md:px-10 py-14 md:py-20 max-w-7xl mx-auto items-center">
      <div><span className="text-xs font-semibold bg-indigo-100 text-blue-700 px-3 py-1.5 rounded-full inline-flex items-center gap-1"><Sparkles size={13}/>AI-Powered Shopping Decision Companion</span>
        <h1 className="text-5xl md:text-6xl font-extrabold mt-5 leading-[1.05] text-slate-900">Smarter Shopping<br/>with <span className="text-blue-600">AI Insights</span></h1>
        <p className="text-gray-600 my-6 text-lg max-w-lg">Upload a product screenshot from Amazon or Flipkart and get evidence-based buying recommendations, review summaries and better alternatives.</p>
        <div className="flex gap-3"><Btn onClick={go}>Get Started <ArrowRight size={16}/></Btn><a href="#how"><Btn ghost>How it works</Btn></a></div></div>
      <div className="relative h-80">
        <div className="absolute left-4 top-10 w-44 h-60 rounded-3xl bg-slate-900 shadow-2xl -rotate-6 grid place-items-center text-white"><CatIcon cat="Earbuds" size={70}/></div>
        <Card className="absolute right-2 top-0 w-72 rotate-3 shadow-xl">
          <div className="flex items-center gap-2 font-bold text-green-700 text-xl"><span className="bg-green-600 text-white rounded-full p-1"><Check size={18}/></span>Worth Buying</div>
          {['Good value for money', 'Excellent review ratings', 'Better price on Flipkart', 'Price near its 6-month low'].map(t => <p key={t} className="text-sm text-gray-700 mt-2.5 flex gap-2"><Check size={16} className="text-green-600"/>{t}</p>)}
          <div className="mt-3"><Stars v={4.5}/></div></Card></div>
    </section>
    <section id="features" className="px-6 md:px-10 max-w-7xl mx-auto pb-16"><div className="grid grid-cols-2 md:grid-cols-6 gap-4">{features.map(([l, I, d]) =>
      <Card key={l} className="text-center !p-4"><I className="mx-auto text-blue-600 mb-2" size={26}/><p className="font-semibold text-sm">{l}</p><p className="text-xs text-gray-500 mt-1">{d}</p></Card>)}</div></section>
    <section id="how" className="px-6 md:px-10 max-w-7xl mx-auto pb-16"><h2 className="text-3xl font-bold text-center mb-8">How it works</h2>
      <div className="grid md:grid-cols-3 gap-5">{[['1', 'Upload a screenshot', 'Drop a product page screenshot, paste a product name, or pick a sample.', Upload], ['2', 'We extract and retrieve', 'OCR reads the listing, then the product is matched to the catalog and its specs and reviews are retrieved.', Search], ['3', 'Get an explainable verdict', 'See the verdict, product health, prices and alternatives. Every claim shows its sources.', Brain]].map(([n, t, d, I]) =>
        <Card key={n}><div className="flex items-center gap-3 mb-2"><span className="w-8 h-8 rounded-full bg-blue-600 text-white grid place-items-center font-bold">{n}</span><I className="text-blue-600" size={20}/></div><p className="font-semibold">{t}</p><p className="text-sm text-gray-600 mt-1">{d}</p></Card>)}</div></section>
    <section id="about" className="px-6 md:px-10 max-w-3xl mx-auto pb-20 text-center"><h2 className="text-2xl font-bold mb-3">About</h2>
      <p className="text-gray-600 text-sm leading-relaxed">VisionCart AI is a visual shopping decision companion built with React, FastAPI and a Python AI layer (OCR, retrieval over specs and reviews, and an explainable decision engine). It works alongside e-commerce sites: it does not process payments or place orders. With a SerpApi key it works on real products: prices, specifications, ratings and user reviews are fetched live from Google Shopping India. Without a key it runs on a seeded demo catalog of smartphones, laptops and earbuds.</p>
      <Btn className="mt-6" onClick={go}>Try it now <ArrowRight size={16}/></Btn></section>
  </div>
}

function UploadPage({samples, fromText, fromFile, err, ex, openProduct, live}) {
  const [link, setLink] = useState(''), [over, setOver] = useState(false), [cat, setCat] = useState('All')
  const cats = ['All', ...new Set(samples.map(s => s.category))]
  const shown = samples.filter(s => cat === 'All' || s.category === cat)
  return <Card className="!p-8"><h2 className="text-2xl font-bold text-center">Upload Product Screenshot</h2>
    <p className="text-center text-sm text-gray-500 mb-2">Upload a screenshot from Amazon or Flipkart to get AI-powered insights</p>
    <p className="text-center mb-6">{live ? <span className="text-xs bg-green-100 text-green-800 px-3 py-1 rounded-full">● Real mode: works for any product on Google Shopping India</span>
      : <span className="text-xs bg-amber-100 text-amber-800 px-3 py-1 rounded-full">Demo mode: 12 sample products. Add a SerpApi key for real products</span>}</p>
    {err === 'NOMATCH' ? <div className="bg-amber-50 border border-amber-200 text-amber-900 p-3 rounded-lg mb-4 text-sm">
      {live ? <>No product found on Google Shopping for “{ex?.query}”. Try a clearer screenshot, or paste the exact product name.</> : <>We couldn't match this to a product in the demo catalog{ex?.match_confidence ? ` (best match ${Math.round(ex.match_confidence * 100)}%)` : ''}.</>}
      {ex?.suggestions?.length > 0 && <> Did you mean: {ex.suggestions.map(s => <button key={s.id ?? s.name} onClick={() => s.id ? openProduct(s.id) : fromText(s.name)} className="underline font-medium mx-1">{s.name.split('(')[0].slice(0, 40)}</button>)}?</>}
    </div> : err && <Alert>{err}</Alert>}
    <label onDragOver={e => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)} onDrop={e => { e.preventDefault(); setOver(false); fromFile(e.dataTransfer.files[0]) }}
      className={'block border-2 border-dashed rounded-2xl p-12 text-center cursor-pointer transition ' + (over ? 'border-blue-600 bg-blue-100' : 'border-blue-300 bg-blue-50/60 hover:bg-blue-50')}>
      <span className="mx-auto w-14 h-14 rounded-full bg-blue-600 text-white grid place-items-center"><Upload size={26}/></span>
      <p className="font-semibold mt-3">Drag & drop your screenshot here</p><p className="text-blue-600 text-sm">or click to upload</p><p className="text-xs text-gray-500 mt-1">Supports JPG, PNG, WEBP (Max 10MB)</p>
      <input type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={e => { fromFile(e.target.files[0]); e.target.value = '' }}/></label>
    <div className="flex items-center gap-3 my-5 text-xs text-gray-400"><div className="flex-1 h-px bg-gray-200"/>or<div className="flex-1 h-px bg-gray-200"/></div>
    <form onSubmit={e => { e.preventDefault(); link.trim() && fromText(link.trim()) }} className="flex gap-2">
      <div className="flex-1 flex items-center border rounded-lg px-3 gap-2 focus-within:ring-2 ring-blue-200"><Link2 size={16} className="text-gray-400"/>
        <input value={link} onChange={e => setLink(e.target.value)} placeholder="Paste a product name, listing text or link (Amazon / Flipkart)" className="flex-1 py-2.5 text-sm outline-none"/></div>
      <Btn type="submit" disabled={!link.trim()}>Analyze</Btn></form>
    <div className="flex items-center justify-between mt-8 mb-3"><p className="text-sm font-semibold">{live ? 'Try with popular products (fetched live)' : 'Try with sample products'}</p>
      <div className="flex gap-1">{cats.map(c => <button key={c} onClick={() => setCat(c)} className={'text-xs px-3 py-1 rounded-full ' + (cat === c ? 'bg-blue-600 text-white' : 'bg-slate-100 text-gray-600')}>{c}</button>)}</div></div>
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">{shown.map(s => <button key={s.id} onClick={() => fromText(s.name, 'sample')} className="border border-slate-200 rounded-xl p-3 text-left hover:border-blue-400 hover:shadow-sm transition flex gap-3 items-center">
      <ProductThumb cat={s.category} size="sm"/><span className="min-w-0"><b className="text-xs line-clamp-2">{s.name}</b><span className="text-xs text-gray-500">{inr(s.price)} · {s.rating}★</span></span></button>)}</div>
  </Card>
}

function Progress({step}) {
  return <Card className="max-w-2xl mx-auto !p-8"><div className="flex justify-center gap-4 text-blue-600 mb-3"><ScanLine size={40}/><Brain size={40}/></div>
    <h2 className="text-2xl font-bold text-center">Analyzing Your Product...</h2><p className="text-sm text-gray-500 text-center mb-6">This may take a few moments. We're extracting information and generating AI insights.</p>
    {STEPS.map((s, i) => <div key={s} className="flex items-center gap-3 py-3 text-sm border-b last:border-0 border-slate-100">
      {i < step ? <span className="bg-green-600 text-white rounded-full p-0.5"><Check size={16}/></span> : i === step ? <Loader2 className="animate-spin text-blue-600" size={20}/> : <span className="w-5 h-5 rounded-full border text-[11px] grid place-items-center text-gray-400">{i + 1}</span>}
      <span className="flex-1">{s}</span><span className={'text-xs ' + (i < step ? 'text-green-600' : i === step ? 'text-blue-600' : 'text-gray-400')}>{i < step ? 'Completed' : i === step ? 'Analyzing...' : 'Pending'}</span></div>)}
    <div className="bg-amber-50 text-amber-800 text-xs p-3 rounded-lg mt-5 flex gap-2"><Lightbulb size={16}/>Tip: For best results, upload a clear screenshot showing product name, price and specifications.</div></Card>
}

function Details({ex, samples, busy, confirm, search}) {
  const d = ex.detected || {}
  const [edit, setEdit] = useState(false)
  const isLive = ex.product?.origin === 'live'
  const [q, setQ] = useState(ex.query || '')
  const [f, setF] = useState({product_id: ex.product_id, price: d.price ?? ex.product.price, rating: d.rating ?? ex.product.rating, review_count: d.review_count ?? ex.product.review_count, platform: d.platform || ex.product.platform || 'Amazon'})
  const changed = Number(f.product_id) !== ex.product_id
  const p = changed ? {...samples.find(s => s.id === Number(f.product_id)), specs: null} : ex.product
  const fromShot = k => d[k] != null
  const tag = k => <span className={'ml-2 text-[10px] px-1.5 py-0.5 rounded ' + (fromShot(k) ? 'bg-green-100 text-green-700' : 'bg-slate-100 text-slate-500')}>{fromShot(k) ? 'from screenshot' : isLive ? 'Google Shopping' : 'catalog'}</span>
  const input = (k, type = 'number', step) => <input type={type} step={step} value={f[k] ?? ''} onChange={e => { setF({...f, [k]: e.target.value}); setTouched(t => ({...t, [k]: true})) }} className="border rounded px-2 py-1.5 w-full text-sm"/>
  const rows = [
    ['Product Name', edit && isLive ? <form className="flex gap-2" onSubmit={e => { e.preventDefault(); q.trim() && search(q.trim()) }}><input value={q} onChange={e => setQ(e.target.value)} className="border rounded px-2 py-1.5 w-full text-sm" placeholder="Search a different product"/><Btn type="submit" className="!py-1.5">Search</Btn></form>
      : edit ? <select value={f.product_id} onChange={e => setF({...f, product_id: Number(e.target.value)})} className="border rounded px-2 py-1.5 w-full text-sm">{samples.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select> : p.name, null],
    ['Price', edit ? input('price') : inr(f.price), 'price'],
    ['Rating', edit ? input('rating', 'number', '0.1') : <span className="flex items-center gap-1.5">{f.rating} <Stars v={Number(f.rating)}/> <span className="text-gray-500">({num(f.review_count)} ratings)</span></span>, 'rating'],
    ...(edit ? [['Review count', input('review_count'), 'review_count']] : []),
    ['Platform', edit ? <select value={f.platform} onChange={e => { setF({...f, platform: e.target.value}); setTouched(t => ({...t, platform: true})) }} className="border rounded px-2 py-1.5 w-full text-sm">{[...new Set(['Amazon', 'Flipkart', f.platform])].map(o => <option key={o}>{o}</option>)}</select> : f.platform, 'platform'],
    ['Seller', d.seller_text || ex.product.seller, d.seller_text ? 'seller_text' : null],
    ...(isLive && ex.pack ? [['Pack size', ex.pack.found === 1 ? 'Single unit' : `Pack of ${ex.pack.found}`, null]] : []),
    ['Category', p.category, null]]
  // Only values read from the screenshot or typed by the user count as observed; catalog defaults are not sent.
  const [touched, setTouched] = useState({})
  const val = k => (fromShot(k) || touched[k]) ? f[k] : null
  const submit = () => confirm(Number(f.product_id), {price: Number(val('price')) || null, rating: Number(val('rating')) || null, review_count: Number(val('review_count')) || null,
    platform: val('platform') || null, source: ex.source || 'text'})
  return <Card className="!p-7"><div className="flex justify-between items-start gap-4"><div><h2 className="text-2xl font-bold">Extracted Product Information</h2>
    <p className="text-sm text-gray-500">You can edit the information if anything looks incorrect. {isLive ? <>Found on Google Shopping India for “{ex.query}” (name match {Math.round((ex.match_confidence || 0) * 100)}%).</> : <>Catalog match confidence: <b>{Math.round((ex.match_confidence || 0) * 100)}%</b></>}</p></div>
    <Btn ghost onClick={() => setEdit(e => !e)}><Pencil size={15}/>{edit ? 'Done' : 'Edit Details'}</Btn></div>
    {ex.pack?.note && <div className="bg-amber-50 border border-amber-200 text-amber-900 text-sm p-3 rounded-lg mt-4">{ex.pack.note} To try again, click Edit Details and search with the exact name and size from the listing.</div>}
    <div className="grid md:grid-cols-[180px_1fr] gap-8 mt-6"><div><ProductThumb cat={p.category} size="lg" image={p.image}/></div>
      <div className="divide-y divide-slate-100 border rounded-xl">{rows.map(([k, v, src]) => <div key={k} className="grid grid-cols-3 text-sm items-center px-4 py-2.5"><span className="text-gray-500">{k}{src && tag(src)}</span><span className="col-span-2 font-medium">{v}</span></div>)}</div></div>
    <h4 className="font-semibold mt-6 mb-3">Key Specifications <span className="text-xs font-normal text-gray-400">({isLive ? 'from Google Shopping' : 'catalog demo data'})</span></h4>
    {isLive && !Object.keys(p.specs || {}).length && <p className="text-sm text-gray-500">Google did not list specifications for this product.</p>}
    {changed && <p className="text-sm text-gray-500">Specifications for the corrected product load on the next page.</p>}
    <div className="grid grid-cols-2 md:grid-cols-3 gap-2 text-sm">{Object.entries(p.specs || {}).map(([k, v]) => <div key={k} className="bg-indigo-50/70 rounded-lg px-3 py-2"><span className="text-gray-500">{k}: </span><b className="font-medium">{v}</b></div>)}</div>
    {ex.ocr_text && ex.source === 'screenshot' && <details className="mt-5"><summary className="cursor-pointer text-sm text-blue-700">View OCR text</summary><pre className="mt-2 whitespace-pre-wrap break-words rounded bg-slate-50 p-3 text-xs text-gray-600">{ex.ocr_text}</pre></details>}
    <div className="text-right mt-6"><Btn onClick={submit} disabled={busy}>{busy ? <Loader2 className="animate-spin" size={16}/> : null}Confirm and Continue <ArrowRight size={16}/></Btn></div></Card>
}

function MyAnalyses({open}) {
  const [rows, setRows] = useState(null), [err, setErr] = useState('')
  useEffect(() => { api('/analyses?limit=50').then(setRows).catch(e => setErr(e.message)) }, [])
  const color = v => v === 'Worth Buying' ? 'bg-green-100 text-green-700' : v === 'Not Recommended' ? 'bg-red-100 text-red-700' : 'bg-amber-100 text-amber-700'
  return <Card><h2 className="text-2xl font-bold mb-1">My Analyses</h2><p className="text-sm text-gray-500 mb-5">Products you have analyzed, most recent first.</p>
    {err && <Alert>{err}</Alert>}
    {rows === null ? <Loader2 className="animate-spin text-blue-600"/> : !rows.length ? <p className="text-gray-500 text-sm">No analyses yet. Upload a screenshot to get started.</p> :
      <div className="divide-y">{rows.map(r => <button key={r.id} onClick={() => open(r.product_id)} className="w-full flex items-center gap-4 py-3 text-left hover:bg-slate-50 px-2 rounded-lg">
        <ProductThumb cat={r.category} size="sm" image={r.image}/><div className="flex-1 min-w-0"><p className="font-medium text-sm truncate">{r.name}</p>
          <p className="text-xs text-gray-500">{new Date(r.created_at).toLocaleString()} · {inr(r.price)} · via {r.source}</p></div>
        <span className={'text-xs font-semibold px-2.5 py-1 rounded-full ' + color(r.verdict)}>{r.verdict}</span><b className="text-sm w-12 text-right">{r.score}/10</b></button>)}</div>}
  </Card>
}
