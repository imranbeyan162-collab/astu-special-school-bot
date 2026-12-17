const form = document.getElementById('complaintForm');
const formError = document.getElementById('formError');
const sendButton = document.getElementById('sendComplaint');
const sent = document.getElementById('sent');
const code = document.getElementById('code');
const copyButton = document.getElementById('copyCode');

function setFieldError(field, message) {
  const wrapper = field.closest('.field');
  wrapper.querySelector('.field-error')?.remove();
  field.toggleAttribute('aria-invalid', Boolean(message));
  field.removeAttribute('aria-describedby');
  if (!message) return;
  const note = document.createElement('p');
  note.className = 'field-error';
  note.id = `${field.id}-error`;
  note.textContent = message;
  field.setAttribute('aria-invalid', 'true');
  field.setAttribute('aria-describedby', note.id);
  wrapper.append(note);
}

function showFormError(message) {
  formError.textContent = message;
  formError.hidden = !message;
}

form.addEventListener('input', (event) => setFieldError(event.target, ''));

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  showFormError('');

  const missing = [...form.querySelectorAll('[required]')].filter((field) => !field.value.trim());
  missing.forEach((field) => setFieldError(field, field.dataset.error));
  if (missing.length) {
    missing[0].focus();
    return;
  }

  sendButton.disabled = true;
  sendButton.textContent = 'Sending';
  try {
    const response = await fetch('/api/complaints', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(Object.fromEntries(new FormData(form))),
    });
    const data = await response.json();
    if (!response.ok || !data.success) {
      showFormError(data.error || 'Your complaint was not sent. Try again.');
      return;
    }
    code.textContent = data.ticket_id;
    document.getElementById('toReply').href = `/reply#${data.ticket_id}`;
    form.reset();
    form.hidden = true;
    sent.hidden = false;
    window.scrollTo(0, 0);
    sent.focus({ preventScroll: true });
  } catch {
    showFormError('Your complaint was not sent. Check your internet connection and try again. What you wrote is still here.');
  } finally {
    sendButton.disabled = false;
    sendButton.textContent = 'Send complaint';
  }
});

copyButton.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(code.textContent);
    copyButton.textContent = 'Copied';
  } catch {
    // Some phones block copying. Select the code so it can be copied by hand.
    getSelection().selectAllChildren(code);
    copyButton.textContent = 'Selected, now copy it';
  }
});
