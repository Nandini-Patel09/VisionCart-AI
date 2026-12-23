import {useState} from 'react'
import {Headphones, Smartphone, Laptop, Package, Star, ChevronDown, ChevronUp} from 'lucide-react'

const BASE = import.meta.env.VITE_API_URL || '/api'
export const api = (u, o) => fetch(BASE + u, o).then(async r => {
  if (!r.ok) {
    const b = await r.json().catch(() => ({}))
    const d = b.detail
    throw new Error(Array.isArray(d) ? d.map(x => x.msg).join('; ') : d || r.statusText)
  }
  return r.json()
})
export const post = (u, b) => api(u, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(b)})
export const inr = n => n == null ? '—' : '₹' + Number(n).toLocaleString('en-IN', {maximumFractionDigits: 0})
export const num = n => n == null ? '—' : Number(n).toLocaleString('en-IN')

export const CAT_ICON = {Earbuds: Headphones, Smartphones: Smartphone, Laptops: Laptop}
export const CatIcon = ({cat, size = 28, className = ''}) => {
  const I = CAT_ICON[cat] || Package
  return <I size={size} className={className}/>
}
export const ProductThumb = ({cat, size = 'md', image}) => {
  const s = {sm: 'w-12 h-12', md: 'w-16 h-16', lg: 'w-40 h-40'}[size]
  const i = {sm: 22, md: 30, lg: 72}[size]
  if (image) return <div className={`${s} shrink-0 rounded-xl bg-white border border-slate-200 grid place-items-center overflow-hidden`}><img src={image} alt="" referrerPolicy="no-referrer" className="max-w-full max-h-full object-contain"/></div>
  return <div className={`${s} shrink-0 rounded-xl bg-gradient-to-br from-slate-800 to-slate-950 text-white grid place-items-center shadow-inner`}><CatIcon cat={cat} size={i}/></div>
}

export const Card = ({className = '', children}) => <div className={'bg-white rounded-2xl shadow-sm border border-indigo-100/70 p-5 ' + className}>{children}</div>
export const Btn = ({onClick, children, ghost, disabled, className = '', type = 'button'}) =>
  <button type={type} disabled={disabled} onClick={onClick}
    className={'inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg font-semibold text-sm transition disabled:opacity-50 ' +
      (ghost ? 'border border-blue-600 text-blue-600 bg-white hover:bg-blue-50 ' : 'bg-blue-600 text-white hover:bg-blue-700 shadow-sm shadow-blue-600/30 ') + className}>{children}</button>

export const Stars = ({v, size = 14}) => <span className="inline-flex">{[1, 2, 3, 4, 5].map(i =>
  <Star key={i} size={size} className={v >= i - 0.25 ? 'fill-amber-400 text-amber-400' : v >= i - 0.75 ? 'fill-amber-200 text-amber-400' : 'text-gray-300'}/>)}</span>

export const Ring = ({v, max, label, color = '#16a34a', size = 130}) => {
  const r = size / 2 - 12, c = 2 * Math.PI * r
  return <svg width={size} height={size} role="img" aria-label={`${v} ${label}`}>
    <circle cx={size / 2} cy={size / 2} r={r} stroke="#e5e7eb" strokeWidth="11" fill="none"/>
    <circle cx={size / 2} cy={size / 2} r={r} stroke={color} strokeWidth="11" fill="none" strokeDasharray={c} strokeDashoffset={c * (1 - v / max)} strokeLinecap="round" transform={`rotate(-90 ${size / 2} ${size / 2})`}/>
    <text x="50%" y="50%" textAnchor="middle" fontSize={size / 4.6} fontWeight="800" fill="#0f172a">{v}</text>
    <text x="50%" y="50%" dy={size / 6} textAnchor="middle" fontSize="11" fill="#6b7280">{label}</text></svg>
}

export const scoreColor = s => s >= 4 ? 'bg-green-500' : s >= 3.5 ? 'bg-amber-400' : 'bg-red-500'

/** Evidence chip: every claim can be expanded to show the exact review / spec / price records behind it. */
export function Sources({ids, evidence = {}}) {
  const [open, setOpen] = useState(false)
  if (!ids?.length) return null
  return <span className="inline">
    <button onClick={() => setOpen(o => !o)} className="ml-1.5 inline-flex items-center gap-0.5 text-[11px] font-medium text-blue-600 bg-blue-50 rounded px-1.5 py-0.5 hover:bg-blue-100">
      {ids.length} source{ids.length > 1 ? 's' : ''}{open ? <ChevronUp size={11}/> : <ChevronDown size={11}/>}</button>
    {open && <span className="block mt-1.5 mb-1 space-y-1">{ids.map(id => {
      const e = evidence[id]
      return <span key={id} className="block text-xs text-gray-700 bg-slate-50 border border-slate-200 rounded-md px-2 py-1.5">
        <span className="font-mono text-[10px] text-gray-400 mr-1">{id}</span>
        {e ? <>“{e.text}” <span className="text-gray-400">· {e.source}{e.rating ? ` · ${e.rating}★` : ''}</span></> : 'record'}
      </span>
    })}</span>}
  </span>
}
