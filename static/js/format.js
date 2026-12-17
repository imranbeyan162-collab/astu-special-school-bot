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
const LINKS = /(https?:\/\/[^\s<>&]+[^\s<>&.,;:!?)\]])|([\w.+-]+@[\w-]+\.[\w.-]*\w)|(?<![\w@/])@(\w{4,32})|(?<!\d)((?:\+251[ -]?|0)\d(?:[ -]?\d){8})(?!\d)/g;

function formatInline(text) {
  return escapeHtml(text)
    .replace(LINKS, (match, url, email, telegram, phone) => {
      if (url) return `<a href="${url}" target="_blank" rel="noopener">${url}</a>`;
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
