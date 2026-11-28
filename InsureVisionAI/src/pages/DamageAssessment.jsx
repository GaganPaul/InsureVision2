import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api.js'
import { useDemoData } from '../context/DemoData.jsx'
import { useToast } from '../context/Toast.jsx'

const MAX_FILE_BYTES = 10 * 1024 * 1024
const MAX_TOTAL_BYTES = 30 * 1024 * 1024
const MAX_IMAGE_COUNT = 6
const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp']

function AssessmentResult({ assessment }) {
  const result = assessment.assessment
  return (
    <article className="card damage-result">
      <div className="row">
        <h2>{result.vehicle_detected ? result.vehicle_type : 'Image assessment'}</h2>
        <span className="pill dm">{assessment.image_mime_type}</span>
      </div>
      <p>{result.summary}</p>
      {result.damages.length > 0 ? (
        <div className="damage-list">
          {result.damages.map((damage, index) => (
            <section className="damage-item" key={`${damage.component}-${index}`}>
              <div className="row">
                <h3>{damage.component}</h3>
                <span className={`pill ${damage.severity === 'severe' ? 'er' : damage.severity === 'moderate' ? 'wr' : 'ok'}`}>
                  {damage.severity}
                </span>
              </div>
              <p>{damage.damage_type} · {damage.description}</p>
              <small className="muted">Visual confidence: {damage.confidence}%</small>
              {damage.repair_estimate_inr && <p>Preliminary repair estimate: {damage.repair_estimate_inr}</p>}
            </section>
          ))}
        </div>
      ) : <p className="muted">No specific visible damage was identified.</p>}
      {result.repair_estimate_inr && <p><b>Overall preliminary estimate:</b> {result.repair_estimate_inr}</p>}
      {result.limitations.length > 0 && (
        <div className="damage-limitations">
          <b>Limitations</b>
          <ul>{result.limitations.map((limitation, index) => <li key={`${limitation}-${index}`}>{limitation}</li>)}</ul>
        </div>
      )}
    </article>
  )
}

export default function DamageAssessment() {
  const [searchParams] = useSearchParams()
  const incidentId = searchParams.get('incidentId')
  const { incidents } = useDemoData()
  const linkedIncident = incidents.find(item => item.id === incidentId)
  const [files, setFiles] = useState([])
  const [previews, setPreviews] = useState([])
  const [history, setHistory] = useState([])
  const [results, setResults] = useState([])
  const [loadingHistory, setLoadingHistory] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const toast = useToast()

  useEffect(() => {
    const urls = files.map(file => URL.createObjectURL(file))
    setPreviews(urls)
    return () => urls.forEach(url => URL.revokeObjectURL(url))
  }, [files])

  useEffect(() => {
    let active = true
    setLoadingHistory(true)
    api.vision.assessments(incidentId)
      .then(records => { if (active) setHistory(records) })
      .catch(error => toast(`Could not load assessment history: ${error.message}`))
      .finally(() => { if (active) setLoadingHistory(false) })
    return () => { active = false }
  }, [incidentId, toast])

  const chooseFiles = event => {
    const chosen = Array.from(event.target.files || [])
    if (chosen.length > MAX_IMAGE_COUNT) {
      event.target.value = ''
      toast(`Choose up to ${MAX_IMAGE_COUNT} images at a time.`)
      return
    }
    if (chosen.some(file => !ACCEPTED_TYPES.includes(file.type))) {
      event.target.value = ''
      toast('Choose JPEG, PNG, or WebP images only.')
      return
    }
    if (chosen.some(file => file.size > MAX_FILE_BYTES)) {
      event.target.value = ''
      toast('Each image must be 10 MB or smaller.')
      return
    }
    if (chosen.reduce((total, file) => total + file.size, 0) > MAX_TOTAL_BYTES) {
      event.target.value = ''
      toast('The combined image upload must be 30 MB or smaller.')
      return
    }
    setFiles(chosen)
    setResults([])
  }

  const submit = async event => {
    event.preventDefault()
    if (!files.length || submitting) return
    setSubmitting(true)
    try {
      const saved = await api.vision.analyzeImages(files, incidentId)
      setResults(saved)
      setHistory(current => [
        ...saved,
        ...current.filter(item => !saved.some(result => result.id === item.id)),
      ])
      toast(`${saved.length} image${saved.length === 1 ? '' : 's'} assessed and saved.`)
    } catch (error) {
      toast(`Could not assess these images: ${error.message}`)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
      <div className="vh">
        <h1>Vehicle damage assessment</h1>
        <p className="muted">Upload several clear photos for a preliminary Gemini visual assessment.</p>
      </div>
      {incidentId && (
        <div className="card damage-incident-link">
          <div>
            <b>{linkedIncident ? `Linked to incident ${linkedIncident.id}` : `Incident ${incidentId}`}</b>
            {linkedIncident && <div className="muted">{linkedIncident.loc} · {linkedIncident.d}</div>}
          </div>
          <Link className="btn g" to={`/incidents?incidentId=${encodeURIComponent(incidentId)}`}>View incident</Link>
        </div>
      )}
      <div className="grid g2 damage-layout">
        <form className="card damage-upload" onSubmit={submit}>
          <label className="damage-file">
            <span><b>Choose vehicle images</b><small className="muted">JPEG, PNG, or WebP · up to 6 images · 10 MB each</small></span>
            <input type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={chooseFiles} />
          </label>
          {files.length > 0 && (
            <div className="damage-preview-grid">
              {previews.map((url, index) => (
                <figure key={`${files[index].name}-${index}`}>
                  <img className="damage-preview" src={url} alt={`Selected damage photo ${index + 1}`} />
                  <figcaption className="muted">{files[index].name}</figcaption>
                </figure>
              ))}
            </div>
          )}
          <button className="btn" type="submit" disabled={!files.length || submitting}>
            {submitting ? `Analyzing ${files.length} image${files.length === 1 ? '' : 's'}…` : 'Assess selected images'}
          </button>
          <p className="note">Images are stored privately with your account. Results are AI-generated estimates, not an inspection, insurance decision, or legal determination.</p>
        </form>
        <section className="card damage-placeholder">
          <h2>{incidentId ? 'Incident evidence' : 'What to expect'}</h2>
          <p className="muted">
            {incidentId
              ? 'Every uploaded image and its findings will be attached to this incident and included in its detailed report.'
              : 'For the most useful results, start from an incident card so the photos are linked to its report.'}
          </p>
          {!incidentId && <Link className="btn g" to="/incidents">Choose an incident</Link>}
          <p className="muted">Use well-lit photos. The model reports visible damage only; a qualified repair professional should inspect the vehicle.</p>
        </section>
      </div>
      {results.length > 0 && (
        <section className="damage-history">
          <h2>New assessment results</h2>
          <div className="grid g2" style={{ marginTop: 14 }}>
            {results.map(item => <AssessmentResult key={item.id} assessment={item} />)}
          </div>
        </section>
      )}
      <section className="damage-history">
        <div className="row"><h2>{incidentId ? 'Assessments for this incident' : 'Past assessments'}</h2>{loadingHistory && <span className="muted">Loading…</span>}</div>
        {!loadingHistory && history.length === 0 ? <p className="muted">No saved assessments yet.</p> : (
          <div className="damage-history-list">
            {history.map(item => (
              <button
                className="card damage-history-item"
                key={item.id}
                type="button"
                onClick={() => setResults([item])}
              >
                <b>{item.assessment.vehicle_detected ? item.assessment.vehicle_type : 'Image assessment'}</b>
                <span className="muted">{new Date(item.created_at).toLocaleString()}</span>
                <small className="muted">{item.assessment.damages.length} visible damage item(s)</small>
              </button>
            ))}
          </div>
        )}
      </section>
    </>
  )
}
