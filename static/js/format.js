// Turns the bot's plain text into safe HTML: paragraphs, lists, bold text and links.

function escapeHtml(text) {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

// One pass, so an email address is never mistaken for a Telegram name.
// The text is already escaped, so "&" in a web address is written "&amp;".
const URL = String.raw`https?:\/\/(?:[^\s<>&]|&amp;)*[^\s<>&.,;:!?)\]*]`;
const LINKS = new RegExp([
  String.raw`\[([^\]]+)\]\((${URL})\)`,
  `(${URL})`,
  String.raw`([\w.+-]+@[\w-]+\.[\w.-]*\w)`,
  String.raw`(?<![\w@/])@(\w{4,32})`,
  String.raw`(?<!\d)((?:\+251[ -]?|0)\d(?:[ -]?\d){8})(?!\d)`,
].join('|'), 'g');

function webLink(address, label) {
  return `<a href="${address}" target="_blank" rel="noopener">${label}</a>`;
}

// "https://docs.google.com/forms/d/e/1FAIpQLSe…" is shown as "docs.google.com/…".
function shortAddress(address) {
  const short = address.replace(/^https?:\/\/(?:www\.)?/, '').replace(/\/$/, '');
  return short.length > 40 ? `${short.split('/')[0]}/…` : short;
}

function formatInline(text) {
  return escapeHtml(text)
    .replace(LINKS, (match, label, labelled, url, email, telegram, phone) => {
      if (labelled) return webLink(labelled, /^https?:/.test(label) ? shortAddress(label) : label);
      if (url) return webLink(url, shortAddress(url));
      if (email) return `<a href="mailto:${email}">${email}</a>`;
      if (telegram) return `<a href="https://t.me/${telegram}" target="_blank" rel="noopener">@${telegram}</a>`;
      return `<a href="tel:+251${phone.replace(/\D/g, '').replace(/^(?:251|0)/, '')}">${phone}</a>`;
    })
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '$1');
}

export function formatAnswer(text) {
  let html = '';
  let list = '';
  const closeList = () => {
    if (list) html += `</${list}>`;
    list = '';
  };

  // The AI likes thin spaces and special hyphens, which look squeezed on the page.
  const plain = text.replace(/[\u00a0\u2009\u202f]/g, ' ').replace(/\u2011/g, '-');

  for (const raw of plain.split('\n')) {
    const line = raw.trim();
    const bullet = line.match(/^[-*•]\s+(.+)/);
    const numbered = line.match(/^\d+[.)]\s+(.+)/);
    const wanted = bullet ? 'ul' : numbered ? 'ol' : '';
    if (wanted) {
      if (list !== wanted) {
        closeList();
        html += `<${wanted}>`;
        list = wanted;
      }
      html += `<li>${formatInline((bullet || numbered)[1])}</li>`;
    } else if (line) {
      closeList();
      html += `<p>${formatInline(line.replace(/^#+\s+/, ''))}</p>`;
    }
  }
  closeList();
  return html;
}
