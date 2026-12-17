// Talking to the server, and signing in.

export function setError(element, message) {
  element.textContent = message;
  element.hidden = !message;
}

export function passcodeForm(form, whenSignedIn) {
  const input = form.elements.code;
  const error = form.querySelector('[data-error]');
  const show = form.querySelector('[data-show]');
  const button = form.querySelector('[type="submit"]');

  show.addEventListener('click', () => {
    const visible = input.type === 'password';
    input.type = visible ? 'text' : 'password';
    show.textContent = visible ? 'Hide' : 'Show';
    show.setAttribute('aria-pressed', String(visible));
  });

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    setError(error, '');
    if (!input.value.trim()) {
      setError(error, 'Type the passcode first.');
      input.focus();
      return;
    }
    button.disabled = true;
    try {
      const response = await fetch('/api/admin/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code: input.value }),
      });
      const data = await response.json();
      if (response.ok) {
        input.value = '';
        whenSignedIn();
        return;
      }
      setError(error, data.error || 'That did not work. Try again.');
      input.select();
    } catch {
      setError(error, 'No connection. Check your internet and try again.');
    } finally {
      button.disabled = false;
    }
  });
}

// When the session ends, ask for the passcode on top of the page, so nothing written is lost.
const box = document.getElementById('signInAgain');
let waiting = null;

if (box) {
  passcodeForm(box.querySelector('form'), () => {
    const { resolve } = waiting;
    waiting = null;
    box.close();
    resolve();
  });
  box.addEventListener('close', () => { if (waiting) box.showModal(); });
}

function signInAgain() {
  if (!waiting) {
    waiting = {};
    waiting.promise = new Promise((resolve) => { waiting.resolve = resolve; });
    box.showModal();
  }
  return waiting.promise;
}

export async function request(url, { method = 'GET', body } = {}) {
  let response;
  try {
    response = await fetch(url, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new Error('No connection. Check your internet and try again.');
  }
  if (response.status === 401) {
    await signInAgain();
    return request(url, { method, body });
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || 'That did not work. Try again.');
  return data;
}

export function signOutButton() {
  document.getElementById('signOut').addEventListener('click', async () => {
    await fetch('/api/admin/logout', { method: 'POST' }).catch(() => {});
    location.href = '/';
  });
}
