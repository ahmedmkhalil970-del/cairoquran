// Prayer times exactly as the page computes them (index.html, prayerTimes): the country's method and madhab,
// the high-latitude rule above 48°, and Umm al-Qura's two-hour isha in Ramadan.
import * as adhan from 'adhan';

export const PRAYERS = ['fajr', 'dhuhr', 'asr', 'maghrib', 'isha'];
export const METHODS = ['MuslimWorldLeague', 'Egyptian', 'Karachi', 'UmmAlQura', 'Dubai', 'MoonsightingCommittee',
  'NorthAmerica', 'Kuwait', 'Qatar', 'Singapore', 'Tehran', 'Turkey'];

const partsFmt = new Map();
// The calendar date in a time zone for an instant.
export function cityDate(ms, tz) {
  let f = partsFmt.get(tz);
  if (!f) {
    f = new Intl.DateTimeFormat('en-US', { timeZone: tz, year: 'numeric', month: 'numeric', day: 'numeric' });
    partsFmt.set(tz, f);
  }
  const p = {};
  for (const x of f.formatToParts(new Date(ms))) p[x.type] = x.value;
  return { y: +p.year, mo: +p.month, d: +p.day };
}

let hijriFmt = null;
try { hijriFmt = new Intl.DateTimeFormat('en-u-ca-islamic-umalqura', { month: 'numeric', timeZone: 'UTC' }); } catch (e) {}
function isRamadan(y, mo, d) {
  try { return !!hijriFmt && parseInt(hijriFmt.format(new Date(Date.UTC(y, mo - 1, d, 12))), 10) === 9; } catch (e) { return false; }
}

// Prayer instants (ms) for one city-local date.
export function dayTimes(city, y, mo, d) {
  const params = adhan.CalculationMethod[city.method]();
  params.madhab = city.madhab === 'Hanafi' ? adhan.Madhab.Hanafi : adhan.Madhab.Shafi;
  const coords = new adhan.Coordinates(city.lat, city.lng);
  if (Math.abs(city.lat) > 48) params.highLatitudeRule = adhan.HighLatitudeRule.recommended(coords);
  const pt = new adhan.PrayerTimes(coords, new Date(y, mo - 1, d), params);
  const out = {};
  for (const k of PRAYERS) out[k] = pt[k].getTime();
  if (city.method === 'UmmAlQura' && isRamadan(y, mo, d)) out.isha = out.maghrib + 120 * 60000;
  return out;
}

// The first chosen prayer strictly after `after` (ms): { prayer, at }.
export function nextPrayer(city, prayers, after) {
  const base = cityDate(after, city.tz);
  for (let off = -1; off <= 3; off++) {
    const t = new Date(Date.UTC(base.y, base.mo - 1, base.d + off));
    const times = dayTimes(city, t.getUTCFullYear(), t.getUTCMonth() + 1, t.getUTCDate());
    let best = null;
    for (const k of PRAYERS) {
      if (prayers.indexOf(k) < 0 || !(times[k] > after)) continue;
      if (!best || times[k] < best.at) best = { prayer: k, at: times[k] };
    }
    if (best) return best;
  }
  return null;
}
