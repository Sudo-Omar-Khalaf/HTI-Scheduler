import React, { useMemo, useState } from 'react'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000/api'

function UploadForm({ onParsed }) {
  const [file, setFile] = useState(null)
  const [loading, setLoading] = useState(false)
  const onSubmit = async (e) => {
    e.preventDefault()
    if (!file) return
    setLoading(true)
    const form = new FormData()
    form.append('file', file)
    const res = await fetch(`${API}/upload`, { method: 'POST', body: form })
    if (!res.ok) {
      alert('فشل في قراءة الجدول')
      setLoading(false)
      return
    }
    const data = await res.json()
    onParsed(data)
    setLoading(false)
  }
  return (
    <form onSubmit={onSubmit} className="flex items-center gap-3">
      <input type="file" accept=".xlsx,.xlsm,.xls" onChange={(e)=>setFile(e.target.files?.[0]||null)} className="block" />
      <button disabled={!file||loading} className="px-3 py-2 bg-blue-600 text-white rounded disabled:opacity-50">
        {loading? 'جاري التحميل...' : 'رفع الجدول'}
      </button>
    </form>
  )
}

function CourseSelector({ groups, desired, setDesired, credits, setCredits, prefs, setPrefs }) {
  const courseCodes = useMemo(()=>Array.from(new Set(groups.map(g=>g.course_code))).sort(), [groups])
  const groupsByCourse = useMemo(()=>{
    const m = {}
    for (const g of groups) {
      (m[g.course_code] ||= new Set()).add(g.group_code)
    }
    const out = {}
    for (const k of Object.keys(m)) out[k] = Array.from(m[k]).sort()
    return out
  }, [groups])
  return (
    <div className="grid md:grid-cols-2 gap-4">
      {courseCodes.map(code => (
        <div key={code} className="p-3 border rounded bg-white">
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={desired.includes(code)} onChange={(e)=>{
              if (e.target.checked) setDesired([...desired, code])
              else setDesired(desired.filter(x=>x!==code))
            }} />
            <span className="font-semibold">{code}</span>
          </label>
          <div className="mt-2 text-sm flex items-center gap-2">
            <span>الساعات:</span>
            <input type="number" min={0} className="w-20 border rounded px-2 py-1" value={credits[code]||0} onChange={(e)=>setCredits({...credits, [code]: Number(e.target.value||0)})} />
          </div>
          <div className="mt-2 text-sm">
            <div>المجموعات المفضلة:</div>
            <div className="flex flex-wrap gap-2 mt-1">
              {groupsByCourse[code]?.map(g => (
                <label key={g} className="flex items-center gap-1 text-xs border rounded px-2 py-1">
                  <input type="checkbox" checked={prefs[code]?.includes(g)||false} onChange={(e)=>{
                    const cur = new Set(prefs[code]||[])
                    if (e.target.checked) cur.add(g)
                    else cur.delete(g)
                    setPrefs({...prefs, [code]: Array.from(cur)})
                  }} />
                  <span>G{g}</span>
                </label>
              ))}
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}

function EligibilityForm({ maxCredits, setMaxCredits }) {
  return (
    <div className="p-3 border rounded bg-white w-full md:w-64">
      <label className="text-sm">الحد الأقصى للساعات</label>
      <input type="number" min={0} value={maxCredits} onChange={(e)=>setMaxCredits(Number(e.target.value||0))} className="mt-1 w-full border rounded px-2 py-1" />
    </div>
  )
}

function ScheduleGrid({ selected }) {
  const days = ['saturday','sunday','monday','tuesday','wednesday']
  const dayNames = { saturday: 'السبت', sunday: 'الأحد', monday: 'الاثنين', tuesday: 'الثلاثاء', wednesday: 'الأربعاء' }
  const timeSlots = ["9.00 - 9.45", "9.45 - 10.30", "10.40- 11.25", "11.25 - 12.10", "12.20 - 1.05", "1.05 - 1.50", "2.00 - 2.45", "2.45 - 3.30"]
  const grid = {}
  for (const d of days) grid[d] = Array(8).fill('')
  for (const g of selected) {
    for (const s of g.sessions) {
      if (!days.includes(s.day)) continue
      const idx = s.slot-1
      grid[s.day][idx] = `${g.course_code} G${g.group_code}${s.room?` (${s.room})`:''}`
      for (let k=1;k<(s.span||1);k++) if (idx+k<8) grid[s.day][idx+k] = '…'
    }
  }
  return (
    <div className="overflow-auto">
      <table className="min-w-[640px] w-full border border-slate-300">
        <thead className="bg-slate-100">
          <tr>
            <th className="p-2 border">اليوم/الحصة</th>
            {Array.from({length:8}).map((_,i)=>(<th key={i} className="p-2 border">{i+1}</th>))}
          </tr>
          <tr>
            <th className="p-2 border">التوقيت</th>
            {timeSlots.map((t,i)=>(<th key={i} className="p-2 border text-xs">{t}</th>))}
          </tr>
        </thead>
        <tbody>
          {days.map(d => (
            <tr key={d}>
              <td className="p-2 border font-semibold">{dayNames[d] || d}</td>
              {grid[d].map((cell,i)=>(<td key={i} className="p-2 border text-xs">{cell}</td>))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function App() {
  const [parsed, setParsed] = useState([])
  const [desired, setDesired] = useState([])
  const [credits, setCredits] = useState({})
  const [prefs, setPrefs] = useState({})
  const [maxCredits, setMaxCredits] = useState(18)
  const [results, setResults] = useState([])
  const [picked, setPicked] = useState(null)
  const [generating, setGenerating] = useState(false)

  const generate = async () => {
    setGenerating(true)
    try {
      const req = { desired_courses: desired, max_credits: maxCredits, credits_per_course: credits, group_preferences: prefs }
      const res = await fetch(`${API}/generate`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ req, groups: parsed }) })
      if (!res.ok) { alert('تعذر توليد الجداول'); return }
      const data = await res.json()
      setResults(data)
      setPicked(data[0]||null)
    } finally {
      setGenerating(false)
    }
  }

  const exportXlsx = async () => {
    if (!picked) return
    const res = await fetch(`${API}/schedule/export/xlsx`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(picked) })
    const blob = await res.blob()
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = 'schedule.xlsx'
    a.click()
  }
  const exportCsv = async () => {
    if (!picked) return
    const res = await fetch(`${API}/schedule/export/csv`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(picked) })
    const blob = await res.blob()
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = 'schedule.csv'
    a.click()
  }

  return (
    <div className="container mx-auto p-4 space-y-4">
      <h1 className="text-2xl font-bold">نظام توليد الجداول</h1>
      <UploadForm onParsed={setParsed} />

      {parsed.length>0 && (
        <div className="space-y-4">
          <CourseSelector groups={parsed} desired={desired} setDesired={setDesired} credits={credits} setCredits={setCredits} prefs={prefs} setPrefs={setPrefs} />
          <div className="flex items-center gap-3">
            <EligibilityForm maxCredits={maxCredits} setMaxCredits={setMaxCredits} />
            <button onClick={generate} disabled={generating} className="px-4 py-2 bg-emerald-600 text-white rounded disabled:opacity-50">
              {generating ? 'جاري التوليد...' : 'توليد الجداول'}
            </button>
          </div>
        </div>
      )}

      {results.length>0 && (
        <div className="space-y-4">
          <div className="flex items-center gap-2 flex-wrap">
            {results.map(r => (
              <button key={r.id} onClick={()=>setPicked(r)} className={`px-3 py-1 rounded border ${picked?.id===r.id?'bg-emerald-100 border-emerald-400':'bg-white'}`}>
                {r.id} | {r.total_credits} سـاعة
              </button>
            ))}
          </div>
          {picked && <ScheduleGrid selected={picked.selected} />}
          <div className="flex gap-2">
            <button onClick={exportXlsx} className="px-3 py-2 bg-blue-600 text-white rounded">تصدير Excel</button>
            <button onClick={exportCsv} className="px-3 py-2 bg-slate-700 text-white rounded">تصدير CSV</button>
          </div>
        </div>
      )}
    </div>
  )
}
