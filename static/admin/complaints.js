import { request, setError, signOutButton } from './api.js';
import { headline, inOrder, isShown, sender } from './view.js';
import { friendlyDate } from '../js/dates.js';

const $ = (id) => document.getElementById(id);
const wide = matchMedia('(min-width: 900px)');
const form = $('answerForm');

let complaints = [];
let loaded = false;
let filter = 'all';
let shown = '';          // what the right side was last drawn from
let listScroll = 0;
const drafts = new Map(); // unsent answers, kept while looking at other complaints

const openCode = () => decodeURIComponent(location.hash.slice(1));
const statusClass = (status) => `state state-${status.toLowerCase().replace(' ', '-')}`;

function element(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  item.textContent = text;
  return item;
}

// The list

function drawList() {
  const visible = complaints.filter((c) => isShown(c, filter, $('search').value));
  $('headline').textContent = headline(complaints);
  const waiting = complaints.filter((c) => c.status === 'New').length;
  document.title = `${waiting ? `(${waiting}) ` : ''}Complaints | ASTU Special School`;

  $('rows').replaceChildren(...visible.map((c) => {
    const link = document.createElement('a');
    link.href = `#${c.ticket_id}`;
    if (c.ticket_id === openCode()) link.setAttribute('aria-current', 'true');
    link.append(
      element('span', 'row-title', c.subject),
      element('span', 'meta', `${c.category}, ${friendlyDate(c.created_at)}`),
      element('span', statusClass(c.status), c.status),
    );
    const row = document.createElement('li');
    row.append(link);
    return row;
  }));

  $('empty').hidden = visible.length > 0;
  $('empty').textContent = complaints.length
    ? 'Nothing here matches.'
    : 'When a student sends one, it shows up here by itself.';
}

// One complaint

function drawComplaint() {
  const code = openCode();
  const c = complaints.find((item) => item.ticket_id === code);
  $('desk').classList.toggle('has-open', Boolean(code));
  $('complaint').hidden = !c;
  $('nothing').hidden = Boolean(c);
  if (!c) {
    $('nothing').textContent = code ? 'This complaint was not found. It may have been deleted.'
      : complaints.length ? 'Choose a complaint to read it.' : '';
    shown = '';
    return;
  }

  const version = [c.ticket_id, c.status, c.admin_notes].join('\n');
  if (version === shown) return;
  const sameComplaint = shown.startsWith(`${c.ticket_id}\n`);
  shown = version;

  $('subject').textContent = c.subject;
  $('meta').replaceChildren(
    element('span', statusClass(c.status), c.status),
    element('span', '', `${c.category}. Sent ${friendlyDate(c.created_at)}. Code ${c.ticket_id}.`),
  );
  $('message').textContent = c.message;

  const about = sender(c);
  $('sender').replaceChildren(...(about.length ? about : [['Name', 'Not given']]).map(([label, value]) => {
    const line = document.createElement('div');
    line.append(element('dt', '', label), element('dd', '', value));
    return line;
  }));

  const draft = drafts.get(c.ticket_id);
  const decision = draft?.decision ?? { 'Not approved': 'Not approved', New: '' }[c.status] ?? 'Approved';
  form.querySelectorAll('[name="decision"]').forEach((radio) => { radio.checked = radio.value === decision; });
  form.elements.answer.value = draft?.answer ?? c.admin_notes ?? '';

  $('sendAnswer').textContent = c.status === 'New' ? 'Send answer' : 'Change answer';
  $('markSolved').hidden = c.status !== 'Approved';
  setError($('answerError'), '');
  if (!sameComplaint) $('done').textContent = '';
}

function keepDraft() {
  drafts.set(openCode(), {
    decision: form.querySelector('[name="decision"]:checked')?.value ?? '',
    answer: form.elements.answer.value,
  });
  setError($('answerError'), '');
  $('done').textContent = '';
}

form.addEventListener('input', keepDraft);

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const code = openCode();
  const decision = form.querySelector('[name="decision"]:checked')?.value;
  const answer = form.elements.answer.value.trim();
  if (!decision) {
    setError($('answerError'), 'Choose Approved or Not approved.');
    form.querySelector('[name="decision"]').focus();
    return;
  }
  if (!answer) {
    setError($('answerError'), decision === 'Approved' ? 'Write an answer for the student.' : 'Tell the student why it was not approved.');
    form.elements.answer.focus();
    return;
  }
  await save($('sendAnswer'), code, `/api/admin/complaints/${code}/answer`, { decision, answer },
    'Sent. The student can read it now with their code.');
});

$('markSolved').addEventListener('click', () => {
  const code = openCode();
  save($('markSolved'), code, `/api/admin/complaints/${code}/solved`, {}, 'Marked as solved. The student can see it.');
});

async function save(button, code, url, body, message) {
  button.disabled = true;
  setError($('answerError'), '');
  try {
    await request(url, { method: 'POST', body });
    if (!url.endsWith('/solved')) drafts.delete(code);
    await loading?.catch(() => {}); // that one started before the answer was saved
    await load();
    if (openCode() === code) $('done').textContent = message;
  } catch (error) {
    if (openCode() === code) setError($('answerError'), error.message);
  } finally {
    button.disabled = false;
  }
}

// Deleting

$('askDelete').addEventListener('click', () => {
  setError($('deleteError'), '');
  $('deleteBox').showModal();
});
$('keep').addEventListener('click', () => $('deleteBox').close());
$('confirmDelete').addEventListener('click', async () => {
  const code = openCode();
  $('confirmDelete').disabled = true;
  try {
    await request(`/api/admin/complaints/${code}`, { method: 'DELETE' });
    drafts.delete(code);
    $('deleteBox').close();
    history.replaceState(null, '', location.pathname);
    await load();
    openFirst();
  } catch (error) {
    setError($('deleteError'), error.message);
  } finally {
    $('confirmDelete').disabled = false;
  }
});

// Loading, and staying up to date

let loading = null;

function load() {
  loading ??= request('/api/admin/complaints').then((data) => {
    complaints = inOrder(data.complaints);
    loaded = true;
    setError($('loadError'), '');
    drawList();
    drawComplaint();
  }).finally(() => { loading = null; });
  return loading;
}

function refresh() {
  return load().catch((error) => {
    if (!loaded) $('headline').textContent = 'Complaints';
    setError($('loadError'), error.message);
  });
}

// On a computer the right side would be empty, so open the first complaint.
function openFirst() {
  const first = complaints.find((c) => isShown(c, filter, $('search').value));
  if (!wide.matches || openCode() || !first) return;
  history.replaceState(null, '', `#${first.ticket_id}`);
  drawList();
  drawComplaint();
}

$('search').addEventListener('input', drawList);
document.querySelectorAll('[data-filter]').forEach((button) => {
  button.addEventListener('click', () => {
    filter = button.dataset.filter;
    document.querySelectorAll('[data-filter]').forEach((b) => b.setAttribute('aria-pressed', String(b === button)));
    drawList();
  });
});

$('rows').addEventListener('click', () => { listScroll = scrollY; });
window.addEventListener('hashchange', () => {
  drawList();
  drawComplaint();
  if (openCode()) {
    $('detail').focus({ preventScroll: true });
    $('detail').scrollTop = 0;
    if (!wide.matches) scrollTo(0, 0);
  } else if (!wide.matches) {
    scrollTo(0, listScroll);
  }
});

setInterval(() => { if (!document.hidden) refresh(); }, 30000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
window.addEventListener('beforeunload', (event) => { if (drafts.size) event.preventDefault(); });

signOutButton();
refresh().then(openFirst);
