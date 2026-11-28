import { useState } from 'react'
import Chat from '../components/Chat.jsx'
import Orb from '../components/Orb.jsx'
import { NAME } from '../components/Assistant.jsx'
import { useToast } from '../context/Toast.jsx'
import { useDemoData } from '../context/DemoData.jsx'
import { api } from '../api.js'

const BLANK = { name: '', relationship: '', phone: '' }
const NEXT = { Requested: 'Accepted', Accepted: 'In Progress', 'In Progress': 'Completed' }

export default function Help() {
  const { incidents, contacts, sosRequests, assistanceRequests, refresh } = useDemoData()
  const latestIncidentId = incidents[0]?.id
  const [form, setForm] = useState(BLANK), [editing, setEditing] = useState(null), [assistanceLocation, setAssistanceLocation] = useState('')
  const [sosSending, setSosSending] = useState(false)
  const toast = useToast()
  const saveContact = async e => {
    e.preventDefault()
    const contact = { name: form.name.trim(), relationship: form.relationship.trim(), phone: form.phone.trim() }
    try {
      if (editing) await api.contacts.update(editing, contact)
      else await api.contacts.create(contact)
      await refresh()
      setForm(BLANK); setEditing(null)
      toast(editing ? 'Contact updated.' : 'Contact saved.')
    } catch (error) {
      toast(`Could not save contact: ${error.message}`)
    }
  }
  const addSos = async () => {
    if (!navigator.geolocation) { toast('This browser does not support current-location access.'); return }
    setSosSending(true)
    try {
      const position = await new Promise((resolve, reject) => {
        navigator.geolocation.getCurrentPosition(resolve, error => {
          const messages = {
            1: 'Location permission was denied. Allow location access and try SOS again.',
            2: 'Your current location is unavailable. Try again where GPS or network location is available.',
            3: 'Getting your current location timed out. Try SOS again.',
          }
          reject(new Error(messages[error.code] || 'Could not get your current location.'))
        }, { enableHighAccuracy: true, maximumAge: 0, timeout: 15000 })
      })
      const { latitude, longitude, accuracy } = position.coords
      await api.sos.create({
        incident_id: latestIncidentId,
        latitude,
        longitude,
        location: `Current GPS location (accuracy ±${Math.round(accuracy)} m)`,
      })
      await refresh()
      toast('Demo SOS request recorded by the backend. Nobody was contacted; call 112 for real emergencies.')
    } catch (error) {
      toast(`Could not record SOS with your current location: ${error.message}`)
    } finally {
      setSosSending(false)
    }
  }
  const addAssistance = async type => {
    if (!assistanceLocation.trim()) { toast('Enter your location before requesting assistance.'); return }
    try {
      await api.assistance.create({ assistance_type: type, location: assistanceLocation.trim() })
      await refresh()
      toast(`${type} request recorded as a simulation only. It was not dispatched.`)
    } catch (error) {
      toast(`Could not record assistance request: ${error.message}`)
    }
  }
  const advanceAssistance = async request => {
    const status = NEXT[request.status]
    if (!status) return
    try {
      await api.assistance.update(request.id, status)
      await refresh()
    } catch (error) {
      toast(`Could not update assistance request: ${error.message}`)
    }
  }
  const deleteContact = async id => {
    try {
      await api.contacts.delete(id)
      await refresh()
      toast('Contact deleted.')
    } catch (error) {
      toast(`Could not delete contact: ${error.message}`)
    }
  }
  return (
    <>
      <div className="vh"><h1>SOS &amp; assistant</h1><p className="muted">Requests are stored as backend simulations only. If you are in danger, call 112 now.</p></div>
      <div className="grid g2">
        <div className="card" style={{ textAlign: 'center' }}>
          <h3>Emergency SOS</h3>
          <p className="muted">SOS captures your device’s current GPS coordinates when you press the button. Location permission is required.</p>
          <button className="sos" aria-label="Record demo SOS using current location" onClick={addSos} disabled={sosSending}>{sosSending ? 'Getting location…' : 'SOS'}</button>
          <label className="f" style={{ textAlign: 'left', marginTop: 18 }}><span>Location for assistance request</span><input required value={assistanceLocation} onChange={e => setAssistanceLocation(e.target.value)} placeholder="Enter a nearby street or landmark" /></label>
          <div className="row" style={{ justifyContent: 'center' }}>{['Rescue Team', 'Towing', 'Medical Assistance'].map(r => <button key={r} className="chip" onClick={() => addAssistance(r)}>{r}</button>)}</div>
          <p className="note">Records a prototype request only; no emergency service or contact is notified. Call 112 in a real emergency.</p>
          {(sosRequests.length > 0 || assistanceRequests.length > 0) && <div className="request-list"><h3>Recorded requests</h3>{sosRequests.map(r => <div className="request-row" key={r.id}><span><b>SOS</b> · {r.createdAt}</span><span className="pill dm">{r.status}</span></div>)}{assistanceRequests.map(r => <div className="request-row" key={r.id}><span><b>{r.type}</b> · {r.createdAt}</span>{NEXT[r.status] ? <button className="chip" onClick={() => advanceAssistance(r)}>{r.status} · advance</button> : <span className="pill dm">{r.status}</span>}</div>)}</div>}
        </div>
        <div className="card chat">
          <div className="row" style={{ marginBottom: 10, flexWrap: 'nowrap' }}><span className="orb" style={{ width: 44, height: 44, flex: 'none' }}><Orb /></span><div style={{ flex: 1 }}><b className="dsp">{NAME}</b><div className="muted" style={{ fontSize: 13 }}>Your virtual assistant · rule-based</div></div></div>
          <Chat welcome={`Namaste, I’m ${NAME}. Ask me about accidents, insurance, towing or reports. Call 112 if anyone is in danger.`} quick={['What do I do after an accident?', 'Insurance help', 'Need towing', 'Get my report']} placeholder={`Ask ${NAME}`} incidentId={latestIncidentId} />
        </div>
      </div>
      <section className="sec contacts-section">
        <h2>Emergency contacts</h2><p className="muted">Manage contacts stored in your backend account. The app will not call or notify them.</p>
        <div className="grid g2" style={{ marginTop: 18 }}>
          <form className="card" onSubmit={saveContact}><h3 style={{ marginBottom: 16 }}>{editing ? 'Edit contact' : 'Add a contact'}</h3>
            <label className="f"><span>Name</span><input required minLength="2" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="Contact name" /></label>
            <label className="f"><span>Relationship</span><input required value={form.relationship} onChange={e => setForm({ ...form, relationship: e.target.value })} placeholder="e.g. Family" /></label>
            <label className="f"><span>Phone</span><input required type="tel" pattern="[+0-9() -]{7,20}" value={form.phone} onChange={e => setForm({ ...form, phone: e.target.value })} placeholder="Phone number" /></label>
            <div className="row"><button className="btn">{editing ? 'Save contact' : 'Add contact'}</button>{editing && <button type="button" className="btn g" onClick={() => { setForm(BLANK); setEditing(null) }}>Cancel</button>}</div>
          </form>
          <div>{contacts.length ? contacts.map(c => <article className="card contact-card" key={c.id}><div><b>{c.name}</b><div className="muted">{c.relationship} · {c.phone}</div></div><div className="row"><button className="chip" onClick={() => { setEditing(c.id); setForm({ name: c.name, relationship: c.relationship, phone: c.phone }) }}>Edit</button><button className="chip" onClick={() => deleteContact(c.id)}>Delete</button></div></article>) : <div className="card"><h3>No contacts saved</h3><p className="muted">Add a trusted contact for reference.</p></div>}</div>
        </div>
      </section>
      <p className="note">Account records are stored by the backend; emergency contact notifications are not implemented.</p>
    </>
  )
}
