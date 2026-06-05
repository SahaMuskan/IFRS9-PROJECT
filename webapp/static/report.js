// Results page: poll job status, then render firm + section navigation.
let SECTIONS = [], FIRMS = [], cur = {firm: null, section: null};
let cssInjected = false;

function injectCss(css) {
  if (cssInjected) return;
  const s = document.createElement('style'); s.textContent = css;
  document.head.appendChild(s); cssInjected = true;
}

async function poll() {
  const r = await fetch('/api/job/' + JOB);
  const j = await r.json();
  const pct = j.total ? Math.round(100 * j.done / j.total) : 0;
  document.getElementById('barfill').style.width = pct + '%';
  document.getElementById('progtext').textContent =
    `Processed ${j.done} of ${j.total} report(s)…`;
  if (j.status === 'done' || j.status === 'error') {
    SECTIONS = j.sections; FIRMS = j.firms;
    document.getElementById('progress').classList.add('hidden');
    document.getElementById('results').classList.remove('hidden');
    document.getElementById('dl').href = '/download/' + JOB;
    renderFirms();
  } else {
    setTimeout(poll, 1500);
  }
}

function renderFirms() {
  const box = document.getElementById('firmbtns'); box.innerHTML = '';
  FIRMS.forEach(f => {
    const b = document.createElement('button');
    b.className = 'firmbtn' + (f.error ? ' err' : '');
    b.textContent = f.name + (f.error ? ' (failed)' : '');
    if (!f.error) b.onclick = () => selectFirm(f.slug, b);
    else b.title = f.error;
    box.appendChild(b);
  });
  const firstOk = FIRMS.find(f => !f.error);
  if (firstOk) {
    const btn = Array.from(box.children).find(c => c.textContent.startsWith(firstOk.name));
    selectFirm(firstOk.slug, btn);
  }
}

function selectFirm(slug, btn) {
  cur.firm = slug;
  document.querySelectorAll('.firmbtn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  const bar = document.getElementById('sectionbar'); bar.innerHTML = '';
  SECTIONS.forEach(([key, title]) => {
    const b = document.createElement('button');
    b.className = 'secbtn'; b.textContent = title;
    b.onclick = () => selectSection(key, b);
    bar.appendChild(b);
  });
  selectSection(SECTIONS[0][0], bar.children[0]);
}

async function selectSection(key, btn) {
  cur.section = key;
  document.querySelectorAll('.secbtn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  const c = document.getElementById('content');
  c.innerHTML = '<p>Loading…</p>';
  const r = await fetch(`/api/section/${JOB}/${cur.firm}/${key}`);
  if (!r.ok) { c.innerHTML = '<p>Could not load section.</p>'; return; }
  const j = await r.json();
  injectCss(j.css);
  c.innerHTML = "<div class='wrap'>" + j.html + "</div>";
}

poll();
