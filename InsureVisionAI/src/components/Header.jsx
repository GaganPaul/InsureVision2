import { Link, NavLink } from 'react-router-dom'
import Icon from './Icon.jsx'
import { useAuth } from '../context/Auth.jsx'
import { useToast } from '../context/Toast.jsx'
const LINKS = [['/', 'Home'], ['/dashboard', 'Dashboard'], ['/incidents', 'Incidents'], ['/damage-assessment', 'Damage'], ['/services', 'Nearby'], ['/insurance', 'Insurance'], ['/help', 'SOS']]
export default function Header({ theme, setTheme }) {
  const { user, signOut } = useAuth(), toast = useToast()
  const logout = async () => {
    try { await signOut() } catch (error) { toast(`Could not complete sign out: ${error.message}`) }
  }
  return (
    <header>
      <Link className="logo" to="/"><i><Icon n="shield" style={{ stroke: '#fff' }} /></i>InsureVision<span style={{ color: 'var(--b2)' }}>AI</span></Link>
      <nav>{LINKS.map(([to, l]) => <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => isActive ? 'on' : ''}>{l}</NavLink>)}</nav>
      {user ? <><Link className="btn" id="lg" to="/dashboard" style={{ padding: '8px 16px', fontSize: 14 }}>Hi, {user.name}</Link><button className="chip" type="button" onClick={logout}>Sign out</button></> : <Link className="btn" id="lg" to="/login" style={{ padding: '8px 16px', fontSize: 14 }}>Sign in</Link>}
      <button
        className="tg theme-toggle"
        id="th"
        type="button"
        aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
        title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
        onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
      >
        <Icon n={theme === 'dark' ? 'sun' : 'moon'} />
      </button>
    </header>
  )
}
