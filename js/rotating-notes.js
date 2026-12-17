/* Rotating notes next to each paper on the research page.

   In research.html, put after a journal line:
     <span class="rotating-note" data-status="published" data-paper="rp"></span>
   data-status picks the phrase list below; data-paper is the key used in
   scripts/update_citations.py (only needed for published papers).

   Numbers come from /files/citations.json, written by the GitHub Action.
   Phrases that need a number are skipped when that number is missing or zero. */

const PHRASES = {
  published: [
    "{cites} citations so far",
    "+{year} new citations this year",
    "getting recent reads",
  ],
  submitted: ["under review", "waiting on the referees", "fingers crossed"],
  revising:  ["one more revision", "almost there", "last push"], 
  wip: ["work in progress", "running estimations"],
};

const MIN_MS = 2500; // each note changes every 2.5 to 5 seconds
const MAX_MS = 5000;

function startNote(el, numbers) {
  const values = {
    "{cites}": numbers.cites,
    "{year}": numbers.this_year,
    "{recent}": numbers.recent,
  };
  const list = (PHRASES[el.dataset.status] || PHRASES.wip).filter((phrase) =>
    Object.keys(values).every((tag) => !phrase.includes(tag) || values[tag] > 0)
  );
  if (!list.length) return;
  let i = -1;
  const swap = () => {
    let next = Math.floor(Math.random() * list.length);
    if (next === i && list.length > 1) next = (next + 1) % list.length; // never repeat
    i = next;
    let text = list[i];
    for (const tag in values) text = text.replace(tag, values[tag]);
    el.textContent = " · " + text;
    setTimeout(swap, MIN_MS + Math.random() * (MAX_MS - MIN_MS));
  };
  swap();
}

async function initRotatingNotes() {
  let papers = {};
  try {
    const data = await fetch("/files/citations.json", { cache: "no-cache" }).then((r) => r.json());
    papers = data.papers || {};
  } catch (err) {
    /* no numbers available: text-only phrases still rotate */
  }
  document.querySelectorAll(".rotating-note").forEach((el) => {
    startNote(el, papers[el.dataset.paper] || {});
  });
}

document.addEventListener("DOMContentLoaded", initRotatingNotes);
