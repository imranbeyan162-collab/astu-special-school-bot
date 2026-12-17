// Checks how the bot's text is turned into HTML on the page.
import assert from 'node:assert/strict';
import test from 'node:test';
import { formatAnswer } from '../static/js/format.js';

test('contact answer: list, phone, email and Telegram links', () => {
  const html = formatAnswer('Reach us:\n- Phone: 022 211 8846\n- Email: astuss@gmail.com\n- Telegram: @ASTU_SPS');
  assert.match(html, /^<p>Reach us:<\/p><ul><li>/);
  assert.match(html, /href="tel:\+251222118846">022 211 8846</);
  assert.match(html, /href="mailto:astuss@gmail\.com">astuss@gmail\.com</);
  assert.match(html, /href="https:\/\/t\.me\/ASTU_SPS"/);
  assert.equal(html.includes('t.me/gmail'), false);
  assert.equal(html.split('<li>').length, 4);
});

test('bold text and several paragraphs', () => {
  assert.equal(formatAnswer('**Mr. Garedew Jima** is here.\n\nBye.'),
    '<p><strong>Mr. Garedew Jima</strong> is here.</p><p>Bye.</p>');
});

test('thin spaces from the AI become normal spaces', () => {
  assert.equal(formatAnswer('Call 022\u202f211\u202f8846'),
    '<p>Call <a href="tel:+251222118846">022 211 8846</a></p>');
});

test('numbered lists', () => {
  assert.equal(formatAnswer('1. One\n2. Two'), '<ol><li>One</li><li>Two</li></ol>');
});

test('nobody can slip code into the page', () => {
  for (const bad of ['<img src=x onerror=alert(1)>', 'https://a.com/"onmouseover="alert(1)', "'><script>alert(1)</script>"]) {
    const html = formatAnswer(bad);
    assert.doesNotMatch(html, /<(img|script)/);
    assert.doesNotMatch(html, /"\s*onmouseover="/);
  }
});

test('Amharic text is kept as it is', () => {
  assert.equal(formatAnswer('ሰላም፣ እንኳን ደህና መጡ።'), '<p>ሰላም፣ እንኳን ደህና መጡ።</p>');
});
