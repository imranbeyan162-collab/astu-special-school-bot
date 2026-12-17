import { friendlyDate } from './dates.js';

const form = document.getElementById('replyForm');
const ticket = document.getElementById('ticket');
const button = document.getElementById('checkReply');
const error = document.getElementById('replyError');
const result = document.getElementById('result');

const STATUS = {
  New: 'Received. The school has not answered yet.',
  Approved: 'The school approved it.',
  'Not approved': 'The school did not approve it.',
  Solved: 'Solved.',
};

function show(id, value) {
  document.getElementById(id).textContent = value;
}

function showError(message) {
  error.textContent = message;
  error.hidden = !message;
}

async function check() {
  const code = ticket.value.trim();
  showError('');
  result.hidden = true;
  if (!code) {
    showError('Enter your code first.');
    ticket.focus();
    return;
  }

  button.disabled = true;
  try {
    const response = await fetch('/api/complaints/track', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ticket_id: code }),
    });
    const data = await response.json();
    if (!response.ok || !data.success) {
      showError(data.error || 'That did not work. Try again.');
      return;
    }
    const complaint = data.complaint;
    ticket.value = complaint.ticket_id;
    show('status', STATUS[complaint.status] || complaint.status);
    show('replyText', complaint.admin_response || 'No reply yet. Come back later with the same code.');
    document.getElementById('replyText').classList.toggle('is-empty', !complaint.admin_response);
    show('sentTitle', complaint.subject);
    show('sentText', complaint.message);
    show('sentDate', `Sent ${friendlyDate(complaint.created_at)}`);
    result.hidden = false;
    result.focus({ preventScroll: true });
  } catch {
    showError('The reply could not be loaded. Check your internet connection and try again.');
  } finally {
    button.disabled = false;
  }
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  check();
});

// Opened from the "complaint sent" page: the code comes after the # in the address.
const fromLink = decodeURIComponent(location.hash.slice(1));
if (fromLink) {
  history.replaceState(null, '', location.pathname);
  ticket.value = fromLink;
  check();
}
