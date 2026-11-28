import { useState } from 'react'
import { api } from '../api.js'
import { useToast } from '../context/Toast.jsx'

const factorsFor = incident => [
  { factor: 'Speed recorded', responsible: 'Telemetry', description: `${incident.sp} km/h against a ${incident.lim} km/h limit` },
  { factor: 'Signal recorded', responsible: 'Telemetry', description: incident.signal || 'Not recorded' },
  { factor: 'Braking recorded', responsible: 'Telemetry', description: incident.braking || 'Not recorded' },
]

export function buildIncidentReport(incident) {
  return {
    analysis: {
      user_fault_percentage: null,
      other_vehicle_fault_percentage: null,
      confidence: null,
      factors: factorsFor(incident),
      disclaimer: 'This report is not a legal determination of fault.',
    },
  }
}

export default function IncidentReport({ incident, reportData, onClose }) {
  const [downloading, setDownloading] = useState('')
  const toast = useToast()
  if (!incident) return null

  const reportIncident = reportData?.incident || {}
  const analysis = reportData?.analysis || buildIncidentReport(incident).analysis
  const factors = analysis.factors || []
  const assessments = reportData?.damage_assessments || []
  const download = async format => {
    setDownloading(format)
    try {
      const blob = await api.incidents.downloadReport(incident.id, format)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `${incident.id}-report.${format}`
      anchor.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (error) {
      toast(`Could not download ${format.toUpperCase()} report: ${error.message}`)
    } finally {
      setDownloading('')
    }
  }

  return (
    <div className="report-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) onClose() }}>
      <section className="report-modal card" role="dialog" aria-modal="true" aria-labelledby="report-title">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <div>
            <span className="pill dm">Detailed incident record</span>
            <h2 id="report-title" style={{ marginTop: 10 }}>Incident report</h2>
          </div>
          <button className="tg" aria-label="Close report" onClick={onClose}>×</button>
        </div>
        <p className="muted">{reportIncident.id || incident.id} · Generated {reportData?.generated_at ? new Date(reportData.generated_at).toLocaleString() : 'just now'}</p>

        <h3>Incident overview</h3>
        <div className="grid g2 report-facts">
          <div><small className="muted">Date and time</small><div>{reportIncident.date || incident.d} {reportIncident.time || ''}</div></div>
          <div><small className="muted">Location</small><div>{reportIncident.location || incident.loc}</div></div>
          <div><small className="muted">Severity / status</small><div>{reportIncident.severity || incident.sev} · {reportIncident.status || incident.st}</div></div>
          <div><small className="muted">Driver / vehicle</small><div>{reportData?.user?.name || 'Not recorded'} · {reportData?.user?.vehicle_type || 'Not recorded'}</div></div>
          <div><small className="muted">Vehicle registration</small><div>{reportData?.user?.vehicle_number || 'Not recorded'}</div></div>
          <div><small className="muted">Insurance</small><div>{reportData?.insurance ? `${reportData.insurance.provider} · ${reportData.insurance.coverage_type}` : 'No active policy recorded'}</div></div>
        </div>

        <h3>Telemetry and observations</h3>
        <div className="grid g2 report-facts">
          <div><small className="muted">Speed / limit</small><div>{reportIncident.speed || `${incident.sp} km/h`} / {reportIncident.speed_limit || `${incident.lim} km/h`}</div></div>
          <div><small className="muted">Braking</small><div>{reportIncident.braking || incident.braking || 'Not recorded'}</div></div>
          <div><small className="muted">Traffic signal</small><div>{reportIncident.signal || incident.signal || 'Not recorded'}</div></div>
          <div><small className="muted">Impact point</small><div>{reportIncident.impact || incident.impact || 'Not recorded'}</div></div>
        </div>

        <h3>Rule-based analysis</h3>
        {analysis.user_fault_percentage == null
          ? <p className="muted">No fault analysis is available for this incident.</p>
          : <p>Your vehicle {analysis.user_fault_percentage}% · Other vehicle {analysis.other_vehicle_fault_percentage}% · Confidence {analysis.confidence}%</p>}
        {factors.length > 0 && <ul>{factors.map((factor, index) => <li key={`${factor.factor}-${index}`}><b>{factor.factor}</b> — {factor.responsible}: {factor.description}</li>)}</ul>}

        <h3>Linked damage assessments ({assessments.length} image{assessments.length === 1 ? '' : 's'})</h3>
        {assessments.length === 0
          ? <p className="muted">No damage photos are linked. Add images from the incident card to include them in the report.</p>
          : <div className="damage-list">{assessments.map((item, index) => (
            <article className="damage-item" key={item.id}>
              <div className="row"><b>Photo {index + 1}</b><small className="muted">{new Date(item.created_at).toLocaleString()}</small></div>
              <p>{item.assessment.summary}</p>
              {item.assessment.damages.map((damage, damageIndex) => (
                <p key={`${damage.component}-${damageIndex}`}><b>{damage.component} · {damage.severity}</b> — {damage.description} ({damage.confidence}% confidence){damage.repair_estimate_inr ? ` · ${damage.repair_estimate_inr}` : ''}</p>
              ))}
              {item.assessment.repair_estimate_inr && <small>Overall preliminary estimate: {item.assessment.repair_estimate_inr}</small>}
            </article>
          ))}</div>}

        <h3>Suggested follow-up</h3>
        <ul>{(reportData?.next_steps || [
          'Review the recorded incident details for accuracy.',
          'Keep original photos and supporting documents.',
          'Contact your insurer or a qualified professional for claim guidance.',
        ]).map((step, index) => <li key={`${step}-${index}`}>{step}</li>)}</ul>
        <p className="note">{reportData?.disclaimer || analysis.disclaimer || 'This report is not a legal or insurance determination.'}</p>
        <div className="row">
          <button className="btn" disabled={Boolean(downloading)} onClick={() => download('pdf')}>{downloading === 'pdf' ? 'Preparing PDF…' : 'Download detailed PDF'}</button>
          <button className="btn g" disabled={Boolean(downloading)} onClick={() => download('json')}>{downloading === 'json' ? 'Preparing JSON…' : 'Download JSON'}</button>
          <button className="chip" onClick={() => window.print()}>Print</button>
        </div>
      </section>
    </div>
  )
}
