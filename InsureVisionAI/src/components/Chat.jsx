import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { actionFor } from '../data.js'
import { api } from '../api.js'
import { useToast } from '../context/Toast.jsx'

export default function Chat({ welcome, quick, placeholder, focusWhen, onLink, incidentId }) {
  const [msgs, setMsgs] = useState([{ r: 'a', t: welcome }]), [typing, setTyping] = useState(false), [q, setQ] = useState('')
  const end = useRef(), input = useRef()
  const toast = useToast()
  useEffect(() => { end.current && (end.current.scrollTop = end.current.scrollHeight) }, [msgs, typing])
  useEffect(() => { if (focusWhen) { const t = setTimeout(() => input.current?.focus(), 300); return () => clearTimeout(t) } }, [focusWhen])
  const ask = async text => {
    if (!text.trim()) return
    setMsgs(m => [...m, { r: 'u', t: text }]); setTyping(true)
    try {
      const response = await api.chat(text, incidentId)
      const fallbackAction = actionFor(text)
      const links = response.suggested_links?.length
        ? response.suggested_links
        : fallbackAction
          ? [{ label: fallbackAction[0], url: fallbackAction[1] }]
          : []
      setMsgs(m => [...m, { r: 'a', t: response.reply, links }])
    } catch (error) {
      toast(`Assistant request failed: ${error.message}`)
      setMsgs(m => [...m, { r: 'a', t: 'I could not connect to the assistant. Please try again.' }])
    } finally {
      setTyping(false)
    }
  }
  return (
    <>
      <div className="msgs" ref={end} aria-live="polite">
        {msgs.map((m, i) => <div key={i} className={'m ' + m.r}>{m.t}{m.links?.map(link => <Link key={link.url} className="chip on" style={{ display: 'inline-block', margin: '8px 6px 0 0' }} to={link.url} onClick={onLink}>{link.label}</Link>)}</div>)}
        {typing && <div className="m a ty"><i /><i /><i /></div>}
      </div>
      <div className="chips" style={{ margin: '10px 0 0' }}>{quick.map(s => <button key={s} className="chip" onClick={() => ask(s)}>{s}</button>)}</div>
      <form onSubmit={e => { e.preventDefault(); ask(q); setQ('') }}>
        <input ref={input} value={q} onChange={e => setQ(e.target.value)} placeholder={placeholder} aria-label={placeholder} autoComplete="off" />
        <button className="btn">Send</button>
      </form>
    </>
  )
}
