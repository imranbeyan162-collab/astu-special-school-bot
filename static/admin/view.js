// Small rules for the complaints list, kept apart from the page so they can be tested.

// Complaints that wait for an answer come first. The server already sends newest first.
export function inOrder(complaints) {
  return [...complaints].sort((a, b) => (b.status === 'New') - (a.status === 'New'));
}

export function headline(complaints) {
  if (!complaints.length) return 'No complaints yet';
  const waiting = complaints.filter((c) => c.status === 'New').length;
  if (!waiting) return 'All answered';
  return waiting === 1 ? '1 needs an answer' : `${waiting} need an answer`;
}

export function isShown(complaint, filter, search) {
  if (filter === 'new' && complaint.status !== 'New') return false;
  if (filter === 'answered' && complaint.status === 'New') return false;
  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  const text = [complaint.subject, complaint.message, complaint.category, complaint.student_name,
    complaint.grade_section, complaint.contact_info, complaint.ticket_id].join(' ').toLowerCase();
  return words.every((word) => text.includes(word));
}

export function sender(complaint) {
  const named = complaint.student_name && complaint.student_name !== 'Anonymous';
  return [
    ['Name', named ? complaint.student_name : ''],
    ['Grade and section', complaint.grade_section],
    ['Phone or Telegram', complaint.contact_info],
  ].filter(([, value]) => value);
}
