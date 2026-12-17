import { request, setError, signOutButton } from './api.js';
import { friendlyDate } from '../js/dates.js';

const $ = (id) => document.getElementById(id);
const INFORMATION = '/api/admin/information';
const FACTS = [['director', 'Director'], ['vice_director', 'Vice director'], ['phone', 'Phone'], ['email', 'Email'], ['telegram', 'Telegram']];

const LANGUAGES = [['en', 'English'], ['am', 'Amharic'], ['om', 'Afaan Oromo']];

let known = null;    // what the server has
let editing = null;  // the saved text in the open box
let changed = false; // something was typed in the open dialog

function element(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  item.textContent = text;
  return item;
}

// The page

function savedRow(note) {
  const row = document.createElement('li');
  const text = element('div', '', '');
  text.append(element('p', 'saved-text', note.text));
  if (note.versions) {
    const more = document.createElement('details');
    more.append(element('summary', '', 'See the translations'));
    for (const [language, label] of LANGUAGES) {
      if (note.versions[language]) more.append(element('strong', '', label), element('p', '', note.versions[language]));
    }
    text.append(more);
  }
  const end = element('div', 'saved-end', '');
  const edit = element('button', 'plain-link', 'Edit');
  edit.type = 'button';
  edit.setAttribute('aria-label', `Edit: ${note.text.slice(0, 60)}`);
  edit.addEventListener('click', () => openNote(note));
  end.append(element('span', 'meta', friendlyDate(note.added)), edit);
  row.append(text, end);
  return row;
}

function draw() {
  $('facts').replaceChildren(...FACTS.map(([name, label]) => {
    const line = document.createElement('div');
    line.append(element('dt', '', label), element('dd', '', known.facts[name]));
    return line;
  }));
  $('saved').replaceChildren(...known.notes.map(savedRow));
  $('nothing').hidden = known.notes.length > 0;
}

async function load() {
  known = await request(INFORMATION);
  setError($('loadError'), '');
  draw();
}

// The bot uses a new text at once. The AI then translates it.

let reading = false;

function showReading(message) {
  $('reading').textContent = message;
  $('reading').hidden = !message;
}

async function readNew() {
  if (reading) return;
  reading = true;
  try {
    let left = known.notes.filter((note) => !note.ready).length;
    while (left) {
      showReading('The AI is reading the new information…');
      const { waiting } = await request(`${INFORMATION}/read`, { method: 'POST' });
      await load();
      const now = known.notes.filter((note) => !note.ready).length;
      if (waiting >= left && now >= left) {
        showReading('The bot already uses the new information, but the AI is too busy to translate it now. It tries again the next time this page is opened.');
        return;
      }
      left = now;
    }
    showReading(known.translates || !known.notes.length ? ''
      : 'Translation is not switched on yet, so answers in another language can contain wrong words. Add GEMINI_API_KEY in this website\'s settings.');
  } catch {
    showReading('');
  } finally {
    reading = false;
  }
}

async function refresh() {
  try {
    await load();
  } catch (error) {
    setError($('loadError'), error.message);
    return;
  }
  readNew();
}

// Saving

async function send(form, message, url, options) {
  const error = form.querySelector('[data-error]');
  const buttons = form.querySelectorAll('button');
  setError(error, '');
  buttons.forEach((button) => { button.disabled = true; });
  try {
    await request(url, options);
  } catch (problem) {
    setError(error, problem.message);
    return false;
  } finally {
    buttons.forEach((button) => { button.disabled = false; });
  }
  changed = false;
  form.closest('dialog')?.close();
  $('done').textContent = message;
  $('done').scrollIntoView({ block: 'nearest' });
  refresh();
  return true;
}

$('newForm').addEventListener('input', () => {
  setError($('newForm').querySelector('[data-error]'), '');
  $('done').textContent = '';
});

$('newForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const text = $('newText').value;
  const saved = await send($('newForm'), 'Saved. The bot knows it now.', `${INFORMATION}/notes`, { method: 'POST', body: { text } });
  if (saved && $('newText').value === text) $('newText').value = '';
  $('newText').focus();
});

// Closing the page must not throw away what was typed.
addEventListener('beforeunload', (event) => {
  if ($('newText').value.trim() || changed) event.preventDefault();
});

// The two boxes

function openBox(box) {
  changed = false;
  setError(box.querySelector('[data-error]'), '');
  $('done').textContent = '';
  box.showModal();
}

// A changed text is translated again, so its old translations are hidden.
function showTranslations() {
  const same = $('noteText').value.trim() === editing.text;
  $('translations').hidden = !editing.versions || !same;
  $('translatedAgain').hidden = !editing.versions || same;
}

$('noteText').addEventListener('input', showTranslations);

function openNote(note) {
  editing = note;
  $('noteText').value = note.text;
  for (const field of $('translations').querySelectorAll('[data-language]')) {
    const { language } = field.dataset;
    field.hidden = language === note.language;
    field.querySelector('textarea').value = note.versions?.[language] ?? '';
  }
  showTranslations();
  $('deleteNote').textContent = 'Delete';
  openBox($('noteBox'));
}

$('editFacts').addEventListener('click', () => {
  if (!known) return;
  FACTS.forEach(([name]) => { $(name).value = known.facts[name]; });
  openBox($('factsBox'));
});

for (const box of [$('factsBox'), $('noteBox')]) {
  box.querySelector('[data-close]').addEventListener('click', () => { changed = false; box.close(); });
  box.addEventListener('input', () => {
    changed = true;
    setError(box.querySelector('[data-error]'), '');
  });
  // The Esc key must not either.
  box.addEventListener('cancel', (event) => {
    if (!changed) return;
    event.preventDefault();
    setError(box.querySelector('[data-error]'), 'This is not saved yet. Choose Save or Cancel.');
  });
}

$('factsForm').addEventListener('submit', (event) => {
  event.preventDefault();
  send($('factsForm'), 'Saved. The bot and the student website use it now.', `${INFORMATION}/facts`,
    { method: 'POST', body: Object.fromEntries(new FormData(event.target)) });
});

$('noteForm').addEventListener('submit', (event) => {
  event.preventDefault();
  const versions = Object.fromEntries([...$('translations').querySelectorAll('[data-language]:not([hidden])')]
    .map((field) => [field.dataset.language, field.querySelector('textarea').value]));
  send($('noteForm'), 'Saved. The bot knows it now.', `${INFORMATION}/notes`,
    { method: 'POST', body: { id: editing.id, text: $('noteText').value, versions } });
});

$('deleteNote').addEventListener('click', () => {
  if ($('deleteNote').textContent === 'Delete') {
    $('deleteNote').textContent = 'Yes, delete it';
    return;
  }
  send($('noteForm'), 'Deleted. The bot no longer uses it.', `${INFORMATION}/notes/${editing.id}`, { method: 'DELETE' });
});

signOutButton();
refresh();
