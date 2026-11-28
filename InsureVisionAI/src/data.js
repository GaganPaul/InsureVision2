// Map pin positions are decorative; service details are fetched from the API.
export const SV = [
  { n: 'Apollo Hospital', t: 'hospital', r: 4.7, km: 2.1, m: 8, x: 62, y: 24, c: '#E5484D', i: 'cross' },
  { n: 'MG Road Auto Care', t: 'mechanic', r: 4.4, km: 1.2, m: 6, x: 26, y: 62, c: '#F59E0B', i: 'wrench' },
  { n: '24/7 Towing Service', t: 'towing', r: 4.5, km: 3.0, m: 12, x: 78, y: 58, c: '#0FB5A6', i: 'tow' },
  { n: 'Manipal Hospital', t: 'hospital', r: 4.6, km: 4.2, m: 14, x: 18, y: 22, c: '#E5484D', i: 'cross' },
  { n: 'Express Roadside Assist', t: 'rescue', r: 4.3, km: 2.8, m: 10, x: 55, y: 80, c: '#4338CA', i: 'bolt' }  ]
  export const CARDS = [
  ['Incident replay', 'alert', 'Simulated sensor event', '48 km/h', 'linear-gradient(150deg,#4338CA,#7C5CFF)'],
  ['Fault analysis', 'chart', 'Who contributed, and by how much', '65 / 35', 'linear-gradient(150deg,#0B7F78,#0FB5A6)'],
  ['Insurance desk', 'shield', 'Policies kept in one place', '1 active', 'linear-gradient(150deg,#1E2A78,#4338CA)'],
  ['Nearby help', 'pin', 'Hospitals, garages, towing', '5 listed', 'linear-gradient(150deg,#B45309,#F59E0B)'],
  ['Emergency SOS', 'bolt', 'Demo request, never a dispatch', '1 tap', 'linear-gradient(150deg,#C2262C,#FF6A5F)'],
  ['Sarathi assistant', 'chat', 'Plain answers after a crash', '24/7', 'linear-gradient(150deg,#312E81,#0FB5A6)']]
export const PROV = ['ICICI Lombard', 'HDFC ERGO', 'Bajaj Allianz', 'Tata AIG']
export const COV = ['Comprehensive', 'Third-party', 'Zero depreciation']
export const sevClass = s => s === 'Severe' ? 'er' : s === 'Moderate' ? 'wr' : 'ok'
const ACTS = { insur: ['Open Insurance', '/insurance'], hospital: ['See Nearby help', '/services'], tow: ['See Nearby help', '/services'], report: ['Open Incidents', '/incidents'], fault: ['Open Incidents', '/incidents'] }
export const actionFor = q => { const k = Object.keys(ACTS).find(k => q.toLowerCase().includes(k)); return k ? ACTS[k] : null }
