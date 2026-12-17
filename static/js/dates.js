// The server saves Ethiopian time as "2026-12-17 09:12:00".
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const DAY = 24 * 60 * 60 * 1000;

function dayInEthiopia(time) {
  return new Date(time + 3 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

export function friendlyDate(saved, now = Date.now()) {
  const parts = /^(\d{4})-(\d\d)-(\d\d) (\d\d:\d\d)/.exec(saved);
  if (!parts) return saved;
  const [, year, month, day, clock] = parts;
  const date = saved.slice(0, 10);
  if (date === dayInEthiopia(now)) return `today ${clock}`;
  if (date === dayInEthiopia(now - DAY)) return `yesterday ${clock}`;
  const short = `${Number(day)} ${MONTHS[month - 1]}`;
  return year === dayInEthiopia(now).slice(0, 4) ? short : `${short} ${year}`;
}
