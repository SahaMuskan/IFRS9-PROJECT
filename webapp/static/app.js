// Upload page: file picker + drag/drop + enable submit.
const input = document.getElementById('pdfs');
const drop = document.getElementById('drop');
const list = document.getElementById('filelist');
const go = document.getElementById('go');

function refresh() {
  const n = input.files.length;
  if (n === 0) { list.textContent = 'No files selected'; go.disabled = true; return; }
  const names = Array.from(input.files).slice(0, 12).map(f => f.name);
  list.textContent = (n > 12 ? '(first 12 of ' + n + ') ' : '') + names.join(', ');
  go.disabled = false;
}
input.addEventListener('change', refresh);
['dragenter', 'dragover'].forEach(e =>
  drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.add('hover'); }));
['dragleave', 'drop'].forEach(e =>
  drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.remove('hover'); }));
drop.addEventListener('drop', ev => { input.files = ev.dataTransfer.files; refresh(); });
document.getElementById('uform').addEventListener('submit', () => {
  go.disabled = true; go.textContent = 'Uploading…';
});
