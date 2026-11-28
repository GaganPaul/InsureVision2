import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import Icon from '../components/Icon.jsx'
import CountUp from '../components/CountUp.jsx'
import { CARDS } from '../data.js'
import { RM } from '../hooks.js'

function Carousel() {
  const [i, setI] = useState(0), [hold, setHold] = useState(false), x0 = useRef(null), a = ((i % 6) + 6) % 6
  useEffect(() => { if (RM || hold) return; const t = setInterval(() => setI(n => n + 1), 4200); return () => clearInterval(t) }, [hold])
  const key = e => { if (e.key === 'ArrowLeft') setI(n => n - 1); if (e.key === 'ArrowRight') setI(n => n + 1) }
  const up = e => { if (x0.current != null) { const dx = e.clientX - x0.current; if (dx > 40) setI(n => n - 1); else if (dx < -40) setI(n => n + 1) } x0.current = null }
  return (
    <>
      <div className="stage" onPointerDown={e => (x0.current = e.clientX)} onPointerUp={up} onMouseEnter={() => setHold(true)} onMouseLeave={() => setHold(false)}>
        <div className="ring" tabIndex={0} aria-label="Feature carousel" onKeyDown={key} style={{ transform: `rotateY(${-i * 60}deg)` }}>
          {CARDS.map((c, k) => (
            <article key={c[0]} className={'c3' + (k === a ? ' on' : '')} style={{ '--i': k, background: c[4] }} aria-hidden={k !== a}>
              <div style={{ width: 44, height: 44, borderRadius: 14, background: '#ffffff30', display: 'grid', placeItems: 'center' }}><Icon n={c[1]} style={{ stroke: '#fff' }} /></div>
              <h3>{c[0]}</h3><small>{c[2]}</small><div className="big">{c[3]}</div>
            </article>
          ))}
        </div>
      </div>
      <div className="cn">
        <button aria-label="Previous feature" onClick={() => setI(i - 1)}>‹</button>
        <div className="row" style={{ gap: 7 }}>{CARDS.map((c, k) => <span key={c[0]} className={'dot' + (k === a ? ' on' : '')} onClick={() => setI(i + ((k - i) % 6 + 6) % 6)} />)}</div>
        <button aria-label="Next feature" onClick={() => setI(i + 1)}>›</button>
      </div>
    </>
  )
}

export default function Home() {
  const [elapsed, setElapsed] = useState(0)
  const [playing, setPlaying] = useState(!RM)
  const [replayId, setReplayId] = useState(0)
  const [impactView, setImpactView] = useState(false)
  const elapsedRef = useRef(0)
  const duration = 14
  const phase = RM ? 'STATIC PREVIEW' : elapsed < 2 ? 'ESTABLISHING' : elapsed < 5 ? 'CLOSING SPEED' : elapsed < 7.5 ? 'IMPACT' : elapsed < 10.5 ? 'SLOW MOTION' : 'AFTERMATH'

  useEffect(() => {
    if (!playing || RM) return
    const startTime = performance.now() - elapsedRef.current * 1000
    const timer = setInterval(() => {
      const next = ((performance.now() - startTime) / 1000) % duration
      elapsedRef.current = next
      setElapsed(next)
    }, 80)
    return () => clearInterval(timer)
  }, [playing, replayId])

  const replay = () => {
    if (RM) return
    elapsedRef.current = 0
    setElapsed(0)
    setReplayId(id => id + 1)
    setPlaying(true)
  }

  return (
    <>
      <section className="hero">
        <div className="aur hero-glow-a" />
        <div className="aur hero-glow-b" />
        <div className="hero-copy">
          <span className="hero-kicker"><i /> ROAD SAFETY, MADE CLEARER</span>
          <h1>Know what happened.<br /><span>Know the next step.</span></h1>
          <p>Turn a roadside incident into a clear fault breakdown, a ready report, and nearby help — all in one calm place.</p>
          <div className="row hero-actions"><Link className="btn" to="/incidents">Explore incidents <Icon n="chart" style={{ stroke: '#fff' }} /></Link><Link className="btn g" to="/help">Emergency support <Icon n="bolt" style={{ stroke: 'currentColor' }} /></Link></div>
          <div className="hero-proof"><span><b>01</b> Clear incident reports</span><span><b>02</b> Practical next steps</span></div>
        </div>
        <div className={`road-scene${playing ? '' : ' is-paused'}`} data-view={impactView ? 'impact' : 'cinematic'} role="group" aria-label="Illustrative collision animation. Two sports cars approach from opposite directions on a neon road at sunset.">
          <div className="scene-topline"><span className="scene-status"><i /> SIMULATED SCENARIO</span><span className="scene-phase">{phase} <b>{String(Math.floor(elapsed)).padStart(2, '0')}s</b></span></div>
          <div className="scene-art" key={replayId}>
          <svg className="road" viewBox="0 0 620 500" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
            <defs>
              <linearGradient id="sunset-sky" x1="0" x2="0" y1="0" y2="1"><stop stopColor="#14172F" /><stop offset=".42" stopColor="#453047" /><stop offset=".68" stopColor="#AD5663" /><stop offset="1" stopColor="#D88868" /></linearGradient>
              <linearGradient id="road-surface" x1="0" x2="0" y1="0" y2="1"><stop stopColor="#342540" /><stop offset=".38" stopColor="#17192C" /><stop offset="1" stopColor="#090D1A" /></linearGradient>
              <linearGradient id="road-reflection" x1="0" x2="0" y1="0" y2="1"><stop stopColor="#FFD282" stopOpacity=".8" /><stop offset="1" stopColor="#FF5D97" stopOpacity="0" /></linearGradient>
              <linearGradient id="road-cyan" x1="0" x2="1"><stop stopColor="#57F2E6" stopOpacity="0" /><stop offset=".5" stopColor="#57F2E6" /><stop offset="1" stopColor="#57F2E6" stopOpacity="0" /></linearGradient>
              <linearGradient id="road-pink" x1="0" x2="1"><stop stopColor="#FF5FA2" stopOpacity="0" /><stop offset=".5" stopColor="#FF5FA2" /><stop offset="1" stopColor="#FF5FA2" stopOpacity="0" /></linearGradient>
              <radialGradient id="sun-glow"><stop stopColor="#FFD8AA" stopOpacity=".58" /><stop offset=".38" stopColor="#E9938F" stopOpacity=".28" /><stop offset="1" stopColor="#FF76A4" stopOpacity="0" /></radialGradient>
              <radialGradient id="neon-sun-halo"><stop stopColor="#FFDF9C" stopOpacity=".78" /><stop offset=".32" stopColor="#FF8E9C" stopOpacity=".42" /><stop offset=".68" stopColor="#FF50B4" stopOpacity=".15" /><stop offset="1" stopColor="#FF50B4" stopOpacity="0" /></radialGradient>
              <linearGradient id="neon-sun-disc" x1="0" x2="0" y1="0" y2="1"><stop stopColor="#FFF4C7" /><stop offset=".38" stopColor="#FFD28B" /><stop offset="1" stopColor="#FF7799" /></linearGradient>
              <linearGradient id="sunset-haze" x1="0" x2="0" y1="0" y2="1"><stop stopColor="#FFE0B5" stopOpacity="0" /><stop offset=".55" stopColor="#FFC2A0" stopOpacity=".44" /><stop offset="1" stopColor="#FFCE9A" stopOpacity="0" /></linearGradient>
              <filter id="sun-soft-glow" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="16" /></filter>
              <filter id="neon-sun-blur" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="14" /></filter>
              <filter id="horizon-haze" x="-20%" y="-100%" width="140%" height="300%"><feGaussianBlur stdDeviation="18" /></filter>
              <clipPath id="neon-sun-clip"><circle cx="310" cy="145" r="52" /></clipPath>
            </defs>
            <path d="M0 0h620v500H0z" fill="url(#sunset-sky)" />
            <ellipse cx="310" cy="211" rx="266" ry="112" fill="url(#sun-glow)" filter="url(#sun-soft-glow)" />
            <path d="M0 226c76-23 120-7 196-22s134-16 216 0 135 0 208 19v51H0z" fill="#E9A082" opacity=".13" filter="url(#horizon-haze)" />
            <path d="M0 237c94-11 149 13 236 0s173-13 238 0 104 5 146-2v23H0z" fill="url(#sunset-haze)" opacity=".55" />
            <path d="m0 194 82-33 41 18 70-52 45 28 72-29 66 44 47-31 72 46 56-23 69 29v103H0z" fill="#442642" opacity=".76" />
            <circle cx="310" cy="145" r="88" fill="#FF5FAE" opacity=".42" filter="url(#neon-sun-blur)" />
            <circle cx="310" cy="145" r="72" fill="url(#neon-sun-halo)" />
            <circle cx="310" cy="145" r="52" fill="url(#neon-sun-disc)" />
            <g clipPath="url(#neon-sun-clip)" stroke="#FF5F9E" strokeOpacity=".64">
              <path d="M255 129h110M254 140h112M255 152h110M259 165h102M266 179h88M275 193h70" strokeWidth="4" />
            </g>
            <path d="m0 218 75-30 52 21 67-36 56 34 61-28 68 33 63-31 61 34 62-24 55 31v72H0z" fill="#221C32" />
            <path d="M0 246h620" stroke="#FFB17C" strokeOpacity=".34" />
            <path d="M0 257 262 162h96l262 95v243H0z" fill="url(#road-surface)" />
            <path d="m268 164-94 336h70l66-336zM352 164l94 336h-70l-66-336z" fill="url(#road-reflection)" opacity=".34" />
            <path d="m262 163-262 95m620 0-262-95" fill="none" stroke="#FF5FA2" strokeOpacity=".28" strokeWidth="13" filter="url(#sun-soft-glow)" />
            <path d="m262 163-262 95m620 0-262-95" fill="none" stroke="url(#road-pink)" strokeWidth="3" />
            <path d="M310 164v336" fill="none" stroke="#FFD59A" strokeOpacity=".9" strokeWidth="3" strokeDasharray="8 19" className="lane-line" />
            <path d="M298 169 0 500M322 169l298 331" fill="none" stroke="#F3DFCF" strokeOpacity=".48" strokeWidth="2" strokeDasharray="9 20" className="lane-line" />
            <path d="M286 170 0 500M334 170l286 330" fill="none" stroke="url(#road-cyan)" strokeWidth="2" opacity=".62" />
            <path d="M255 212h110M230 273h160M204 350h212M181 424h258" fill="none" stroke="#F6A2B0" strokeOpacity=".15" strokeWidth="1" />
            <path d="M49 246c18-14 25-35 22-62-8 17-17 26-30 29 15-15 18-34 10-56 17 20 24 43 20 67 6-16 17-25 34-28-15 11-21 26-20 45M572 246c-18-14-25-35-22-62 8 17 17 26 30 29-15-15-18-34-10-56-17 20-24 43-20 67-6-16-17-25-34-28 15 11 21 26 20 45" fill="none" stroke="#171B2D" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <svg className="car car--hero" viewBox="0 0 110 190" aria-hidden="true">
            <defs>
              <linearGradient id="supercar-paint" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#FF9A88" /><stop offset=".32" stopColor="#E94350" /><stop offset=".72" stopColor="#B91E3E" /><stop offset="1" stopColor="#70172F" /></linearGradient>
              <linearGradient id="car-glass" x1="0" x2="0" y1="0" y2="1"><stop stopColor="#27364D" /><stop offset=".5" stopColor="#101A2D" /><stop offset="1" stopColor="#344457" /></linearGradient>
              <filter id="car-shadow" x="-70%" y="-35%" width="240%" height="190%"><feGaussianBlur stdDeviation="7" /></filter>
            </defs>
            <ellipse cx="55" cy="103" rx="43" ry="76" fill="#080912" opacity=".65" filter="url(#car-shadow)" />
            <g fill="#080B12"><path d="M10 44h13v34H10zM87 44h13v34H87zM10 121h13v31H10zM87 121h13v31H87z" /></g>
            <path d="M39 7 27 13c-5 3-8 10-10 20L8 118c-2 29 9 54 28 64 11 6 27 6 38 0 19-10 30-35 28-64l-9-85c-2-10-5-17-10-20L71 7c-8-4-24-4-32 0Z" fill="url(#supercar-paint)" stroke="#FFC0AE" strokeOpacity=".7" strokeWidth="2" />
            <path d="m26 31 8-13c4-5 11-8 21-8s17 3 21 8l8 13-8 10H34z" fill="#FFB3A1" opacity=".55" />
            <path d="m29 43 7-7h38l7 7 7 35c-8 7-19 10-33 10s-25-3-33-10z" fill="url(#car-glass)" stroke="#FFE5D7" strokeOpacity=".45" strokeWidth="1.5" />
            <path d="M34 91c6-4 13-6 21-6s15 2 21 6l5 32c-7 6-16 9-26 9s-19-3-26-9z" fill="#182338" stroke="#FFDCCF" strokeOpacity=".48" strokeWidth="1.5" />
            <path d="M33 133c7 5 14 7 22 7s15-2 22-7l5 14c-6 9-15 14-27 14s-21-5-27-14z" fill="#4B2638" stroke="#F49A8F" strokeOpacity=".6" />
            <path d="M25 158h16M69 158h16" stroke="#FF3E62" strokeWidth="4" strokeLinecap="round" />
            <path d="M30 22h8M72 22h8" stroke="#FFF5D9" strokeWidth="3" strokeLinecap="round" />
            <path d="m16 112 9 6m69-6-9 6" stroke="#FFC4AD" strokeOpacity=".75" strokeWidth="2" />
          </svg>
          <svg className="car car--crossing" viewBox="0 0 110 190" aria-hidden="true">
            <defs>
              <linearGradient id="other-car-paint" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#CDD9DE" /><stop offset=".5" stopColor="#71818D" /><stop offset="1" stopColor="#394653" /></linearGradient>
            </defs>
            <g fill="#080B12"><path d="M10 44h13v34H10zM87 44h13v34H87zM10 121h13v31H10zM87 121h13v31H87z" /></g>
            <path d="M35 10c-9 3-14 11-16 25L10 119c-2 25 8 48 24 57 12 7 30 7 42 0 16-9 26-32 24-57l-9-84c-2-14-7-22-16-25-9-4-31-4-40 0Z" fill="url(#other-car-paint)" stroke="#EDF4EF" strokeOpacity=".66" strokeWidth="2" />
            <path d="m29 38 7-7h38l7 7 5 39c-8 7-18 10-31 10s-23-3-31-10z" fill="#182333" stroke="#E4EDF0" strokeOpacity=".42" />
            <path d="M34 91c7-4 14-6 21-6s14 2 21 6l5 31c-7 6-16 9-26 9s-19-3-26-9z" fill="#273644" stroke="#E4EDF0" strokeOpacity=".4" />
            <path d="M32 137h17m12 0h17" stroke="#FF435F" strokeWidth="4" strokeLinecap="round" />
            <path d="M29 24h9m34 0h9" stroke="#FFF5D9" strokeWidth="3" strokeLinecap="round" />
          </svg>
          <div className="scene-speed-lines" aria-hidden="true" />
          <div className="impact-effects" aria-hidden="true"><span className="impact-flash" /><i /><i /><i /><i /><i /><i /><b /><b /><b /><b /></div>
          </div>
          <button className="scene-view" type="button" onClick={() => setImpactView(view => !view)} aria-pressed={impactView} aria-label={`Switch to ${impactView ? 'cinematic' : 'impact'} camera angle`} disabled={RM}>
            {impactView ? 'IMPACT CAM' : 'CINEMATIC CAM'} <span aria-hidden="true">↗</span>
          </button>
          <div className="scene-bottom">
            <div className="scene-progress" role="progressbar" aria-label="Collision sequence progress" aria-valuemin="0" aria-valuemax="100" aria-valuenow={Math.round(elapsed / duration * 100)}><span style={{ width: `${elapsed / duration * 100}%` }} /></div>
            <div className="scene-caption"><span className="scene-car-icon"><Icon n="bolt" style={{ stroke: '#FF8B9D' }} /></span><span><b>Opposing directions. One point of impact.</b><small>Illustrative demo · not live tracking</small></span>
              <span className="scene-controls">
                <button type="button" onClick={replay} aria-label="Replay collision animation" disabled={RM}>↻</button>
                <button type="button" onClick={() => setPlaying(value => !value)} aria-label={playing ? 'Pause collision animation' : 'Resume collision animation'} disabled={RM}>{playing ? 'Ⅱ' : '▶'}</button>
              </span>
            </div>
          </div>
        </div>
      </section>
      <section className="sec rv">
        <div className="section-heading"><span className="section-kicker">A CLEARER WAY FORWARD</span><h2>Support for every step after the unexpected.</h2><p className="muted">Explore the tools built to help you understand an incident and decide what to do next.</p></div>
        <Carousel />
      </section>
      <section className="sec rv">
        <div className="section-heading"><span className="section-kicker">BUILT FOR CLARITY</span><h2>Useful guidance. Clear limits.</h2><p className="muted">A practical prototype for road incidents, reports, and assistance.</p></div>
        <div className="grid g4" style={{ marginTop: 22 }}>
          {[[87, '%', 'Demo confidence on the sample analysis'], [35, '%', 'Your share of responsibility in the sample'], [5, '', 'Demo services near MG Road'], [0, '', 'Real dispatches. This is a prototype.']].map(([n, s, t]) => <div className="card" key={t}><div className="num"><CountUp to={n} suffix={s} /></div><span className="muted">{t}</span></div>)}
        </div>
        <p className="note">Fault percentages come from simple demo rules, not a trained model, and are not a legal decision. In an emergency call 112.</p>
      </section>
    </>
  )
}
