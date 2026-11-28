import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { sevClass } from '../data.js'
import { useToast } from '../context/Toast.jsx'
import { useDemoData } from '../context/DemoData.jsx'
import IncidentReport from '../components/IncidentReport.jsx'
import { api } from '../api.js'

function EvidenceImage({ assessment, onError }) {
  const [imageUrl, setImageUrl] = useState('')

  useEffect(() => {
    let active = true
    let createdUrl = ''
    api.vision.image(assessment.id)
      .then(blob => {
        createdUrl = URL.createObjectURL(blob)
        if (active) setImageUrl(createdUrl)
      })
      .catch(error => { if (active) onError(error) })
    return () => {
      active = false
      if (createdUrl) URL.revokeObjectURL(createdUrl)
    }
  }, [assessment.id, onError])

  return imageUrl
    ? <img className="incident-evidence-image" src={imageUrl} alt={`Damage evidence for incident ${assessment.incident_id}`} />
    : <div className="incident-evidence-placeholder" role="status">Loading private evidence image…</div>
}

function Item({ n, open, onToggle, onReport }) {
  const [analysis, setAnalysis] = useState(null)
  const [assessments, setAssessments] = useState([])
  const [loadingAnalysis, setLoadingAnalysis] = useState(false)
  const [loadingAssessments, setLoadingAssessments] = useState(false)
  const toast = useToast()

  useEffect(() => {
    if (!open) return undefined
    let active = true
    setLoadingAnalysis(true)
    setLoadingAssessments(true)
    Promise.allSettled([
      api.incidents.analysis(n.id),
      api.vision.assessments(n.id),
    ]).then(([analysisResult, assessmentResult]) => {
      if (!active) return
      if (analysisResult.status === 'fulfilled') setAnalysis(analysisResult.value)
      else toast(`Could not load incident analysis: ${analysisResult.reason.message}`)
      if (assessmentResult.status === 'fulfilled') setAssessments(assessmentResult.value)
      else toast(`Could not load linked damage photos: ${assessmentResult.reason.message}`)
    }).finally(() => {
      if (active) {
        setLoadingAnalysis(false)
        setLoadingAssessments(false)
      }
    })
    return () => { active = false }
  }, [n.id, open, toast])

  const you = analysis?.user_fault_percentage
  const other = you == null ? null : 100 - you
  const col = n.sev === 'Severe' ? 'var(--d)' : n.sev === 'Moderate' ? 'var(--am)' : 'var(--ok)'
  const imageError = useCallback(error => {
    toast(`Could not load private evidence image: ${error.message}`)
  }, [toast])

  return (
    <article className={'card inc' + (open ? ' open' : '')} style={{ borderLeftColor: col, marginBottom: 14 }}>
      <button className="hd" aria-expanded={open} onClick={onToggle}>
        <div style={{ flex: 1, minWidth: 200 }}><b className="dsp">{n.id}</b><div className="muted">{n.loc}</div><small className="muted">{n.d} · backend record</small></div>
        <span className={'pill ' + sevClass(n.sev)}>{n.sev}</span><span className="pill dm">{n.st}</span><span>{n.sp} km/h <span className="muted">/ {n.lim}</span></span>
      </button>
      <div className="dt"><div><div className="in">
        <div className="grid g2">
          <div><b>Responsibility (simulated)</b>
            {loadingAnalysis ? <p className="muted">Loading analysis…</p> : you == null ? <p className="muted">No analysis is available.</p> : <><div className="bar"><b style={{ width: open ? other + '%' : 0, background: 'var(--d)' }} /></div><small className="muted">Other vehicle {other}%</small><div className="bar"><b style={{ width: open ? you + '%' : 0, background: 'var(--b1)' }} /></div><small className="muted">You {you}% · confidence {analysis.confidence}%</small></>}</div>
          <div><b>Contributing factors</b><ul style={{ margin: '8px 0 0', paddingLeft: 20 }}>{(analysis?.factors || []).map((factor, index) => <li key={`${factor.factor}-${index}`}>{factor.factor} ({factor.responsible}) — {factor.description}</li>)}</ul></div>
        </div>
        <section className="incident-damage-section">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <div><b>Damage evidence</b><p className="muted" style={{ margin: '4px 0' }}>{loadingAssessments ? 'Loading linked photos…' : `${assessments.length} linked image assessment(s)`}</p></div>
            <Link className="btn g" to={`/damage-assessment?incidentId=${encodeURIComponent(n.id)}`}>Add damage photos</Link>
          </div>
          {assessments.length > 0 && (
            <div className="incident-evidence-grid">
              {assessments.map(item => (
                <article className="incident-evidence-card" key={item.id}>
                  <EvidenceImage assessment={item} onError={imageError} />
                  <div>
                    <b>{item.assessment.vehicle_type || 'Vehicle image'}</b>
                    <p className="muted">{item.assessment.summary}</p>
                    <small>{item.assessment.damages.length} visible damage item(s)</small>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
        <div className="row" style={{ marginTop: 16 }}>
          <button className="btn" onClick={() => onReport(n)}>Detailed report &amp; export</button>
          <button className="btn g" onClick={() => window.dispatchEvent(new CustomEvent('sarathi:open', { detail: { incidentId: n.id } }))}>Ask Sarathi</button>
          <span className="note" style={{ margin: 0 }}>Simulation only; not submitted to any insurer.</span>
        </div>
      </div></div></div>
    </article>
  )
}

export default function Incidents() {
  const { incidents, loading, refresh } = useDemoData()
  const [f, setF] = useState('All')
  const [report, setReport] = useState(null)
  const [loadingReport, setLoadingReport] = useState(false)
  const [openIncidentId, setOpenIncidentId] = useState(null)
  const [searchParams, setSearchParams] = useSearchParams()
  const toast = useToast()
  const list = useMemo(() => incidents.filter(n => f === 'All' || n.sev === f), [incidents, f])

  const previewReport = useCallback(async incident => {
    setLoadingReport(true)
    try { setReport({ incident, data: await api.incidents.report(incident.id) }) }
    catch (error) { toast(`Could not load report: ${error.message}`) }
    finally { setLoadingReport(false) }
  }, [toast])

  useEffect(() => {
    if (searchParams.get('report') !== '1' || loading) return
    const incidentId = searchParams.get('incidentId')
    const target = incidents.find(item => item.id === incidentId)
    if (!target) return
    setOpenIncidentId(target.id)
    void previewReport(target)
    const next = new URLSearchParams(searchParams)
    next.delete('report')
    setSearchParams(next, { replace: true })
  }, [incidents, loading, previewReport, searchParams, setSearchParams])

  const simulate = async () => {
    try {
      const result = await api.incidents.simulate({})
      await refresh()
      setOpenIncidentId(result.incident.id)
      toast('Simulated incident recorded. Add photos or open its detailed report.')
    } catch (error) {
      toast(`Could not record incident: ${error.message}`)
    }
  }

  return (
    <>
      <div className="vh"><h1>Incidents</h1><p className="muted">Review incidents, attach damage photos, ask Sarathi for context, and export a detailed report.</p><button className="btn" onClick={simulate}>Record simulated incident</button></div>
      <div className="chips">{['All', 'Minor', 'Moderate', 'Severe'].map(s => <button key={s} className={'chip' + (f === s ? ' on' : '')} onClick={() => setF(s)}>{s}</button>)}</div>
      {list.length ? list.map(n => (
        <Item
          key={n.id}
          n={n}
          open={openIncidentId === n.id}
          onToggle={() => setOpenIncidentId(current => current === n.id ? null : n.id)}
          onReport={previewReport}
        />
      )) : <p className="muted">{loading ? 'Loading incidents…' : 'No incidents match this filter.'}</p>}
      {loadingReport && <p className="muted">Loading detailed report…</p>}
      <p className="note">Sensor values and fault attribution are simulations, not legal findings or real accident detection.</p>
      <IncidentReport
        incident={report?.incident}
        reportData={report?.data}
        onClose={() => setReport(null)}
      />
    </>
  )
}
