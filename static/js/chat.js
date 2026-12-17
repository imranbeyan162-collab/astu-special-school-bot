import { formatAnswer } from './format.js';

const text = JSON.parse(document.getElementById('homeText').textContent);
const ask = document.getElementById('ask');
const headline = document.getElementById('headline');
const thread = document.getElementById('thread');
const composer = document.getElementById('composer');
const question = document.getElementById('question');
const send = document.getElementById('send');
const questions = document.getElementById('questions');
const newChat = document.querySelector('[data-new-chat]');

let history = [];
let waiting = false;
let chatNumber = 0;

function setLanguage(code) {
  const { headline: words, placeholder, button, questions: list } = text[code];
  const accent = document.createElement('span');
  accent.textContent = words[1];
  headline.replaceChildren(`${words[0]} `, accent, words[2]);
  question.placeholder = placeholder;
  send.textContent = button;
  for (const part of [headline, composer, questions]) part.lang = code;
  questions.querySelectorAll('button span').forEach((label, i) => { label.textContent = list[i][1]; });
  document.querySelectorAll('[data-language]').forEach((b) => {
    b.setAttribute('aria-pressed', String(b.dataset.language === code));
  });
}

function fitToText() {
  question.style.height = 'auto';
  question.style.height = `${Math.min(question.scrollHeight, 160)}px`;
}

function addToThread(className, html) {
  const item = document.createElement('div');
  item.className = className;
  item.innerHTML = html;
  thread.append(item);
  return item;
}

async function askQuestion(message) {
  if (!message || waiting) return;
  waiting = true;
  const thisChat = chatNumber;
  ask.classList.add('has-thread');
  newChat.hidden = false;
  question.value = '';
  fitToText();

  const asked = addToThread('asked', '');
  asked.textContent = message;
  const answer = addToThread('answer is-waiting', '<p>Finding the answer<span aria-hidden="true"></span></p>');
  asked.scrollIntoView({ block: 'start' });

  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, history }),
    });
    const data = await response.json();
    if (!data.reply) throw new Error(data.error || 'No answer');
    if (thisChat !== chatNumber) return;
    answer.className = 'answer';
    answer.innerHTML = formatAnswer(data.reply);
    history.push({ role: 'user', content: message }, { role: 'assistant', content: data.reply });
  } catch {
    if (thisChat !== chatNumber) return;
    answer.className = 'answer is-error';
    answer.innerHTML = '<p>The answer didn\'t arrive. Check your internet connection, then ask again.</p>';
    if (!question.value) {
      question.value = message;
      fitToText();
    }
  } finally {
    if (thisChat === chatNumber) {
      waiting = false;
      asked.scrollIntoView({ block: 'start' });
    }
  }
}

function startAgain() {
  chatNumber += 1;
  waiting = false;
  history = [];
  thread.replaceChildren();
  ask.classList.remove('has-thread');
  newChat.hidden = true;
  window.scrollTo(0, 0);
  question.focus({ preventScroll: true });
}

composer.addEventListener('submit', (event) => {
  event.preventDefault();
  askQuestion(question.value.trim());
});

question.addEventListener('input', fitToText);
question.addEventListener('keydown', (event) => {
  // isComposing: Amharic keyboards use Enter to finish a letter.
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    askQuestion(question.value.trim());
  }
});

questions.addEventListener('click', (event) => {
  const button = event.target.closest('button');
  if (button) askQuestion(button.textContent.trim());
});

document.querySelectorAll('[data-language]').forEach((button) => {
  button.addEventListener('click', () => setLanguage(button.dataset.language));
});

newChat.addEventListener('click', startAgain);

// Looks for new posts on the school's Telegram. The server does it at most every 15 minutes.
fetch('/api/refresh', { method: 'POST' }).catch(() => {});
