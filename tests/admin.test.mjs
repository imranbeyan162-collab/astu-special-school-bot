import assert from 'node:assert/strict';
import { test } from 'node:test';

import { headline, inOrder, isShown, sender } from '../static/admin/view.js';
import { friendlyDate } from '../static/js/dates.js';

const complaint = (changes) => ({
  ticket_id: 'ASTU-2222-2222', subject: 'Broken window', message: 'In room 4', category: 'Classrooms and campus',
  student_name: 'Anonymous', grade_section: '', contact_info: '', status: 'New', ...changes,
});

test('complaints that wait for an answer come first, newest first', () => {
  const list = [complaint({ ticket_id: 'd', status: 'Solved' }), complaint({ ticket_id: 'c' }),
    complaint({ ticket_id: 'b', status: 'Approved' }), complaint({ ticket_id: 'a' })];
  assert.deepEqual(inOrder(list).map((c) => c.ticket_id), ['c', 'a', 'd', 'b']);
});

test('the heading counts what needs an answer', () => {
  assert.equal(headline([]), 'No complaints yet');
  assert.equal(headline([complaint({ status: 'Approved' })]), 'All answered');
  assert.equal(headline([complaint(), complaint({ status: 'Solved' })]), '1 needs an answer');
  assert.equal(headline([complaint(), complaint()]), '2 need an answer');
});

test('filters and search', () => {
  const c = complaint({ student_name: 'Sara', status: 'Approved', message: 'መስኮቱ ተሰብሯል' });
  assert.ok(isShown(c, 'all', '') && isShown(c, 'answered', '') && !isShown(c, 'new', ''));
  assert.ok(isShown(c, 'all', 'WINDOW sara') && isShown(c, 'all', 'መስኮቱ') && isShown(c, 'all', 'astu-2222'));
  assert.ok(!isShown(c, 'all', 'window hanna'));
});

test('only what the student gave is shown', () => {
  assert.deepEqual(sender(complaint()), []);
  assert.deepEqual(sender(complaint({ student_name: 'Sara', contact_info: '@sara' })),
    [['Name', 'Sara'], ['Phone or Telegram', '@sara']]);
});

test('dates follow Ethiopian days', () => {
  const now = Date.parse('2026-12-17T22:30:00Z'); // already 18 December, 01:30 in Adama
  assert.equal(friendlyDate('2026-12-18 00:10:00', now), 'today 00:10');
  assert.equal(friendlyDate('2026-12-17 09:12:40', now), 'yesterday 09:12');
  assert.equal(friendlyDate('2026-12-04 09:12:40', now), '4 Dec');
  assert.equal(friendlyDate('2025-12-18 09:12:40', now), '18 Dec 2025');
  assert.equal(friendlyDate('something else', now), 'something else');
});
