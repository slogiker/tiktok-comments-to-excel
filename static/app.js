const form = document.querySelector('#export');
const button = document.querySelector('#download');
const status = document.querySelector('#status');
const liveSettings = document.querySelector('#live-settings');
const demoMode = () => form.elements.mode.value === 'demo';

function setMode() {
  const demo = demoMode();
  liveSettings.hidden = demo;
  document.querySelector('#demo-note').hidden = !demo;
  for (const control of liveSettings.querySelectorAll('input')) {
    control.disabled = demo;
    control.required = !demo;
  }
  button.textContent = demo ? 'Download demo Excel' : 'Export to Excel';
  if (demo) {
    form.elements.token.value = '';
    form.elements.confirm.checked = false;
  }
}
form.querySelectorAll('[name="mode"]').forEach(radio => radio.addEventListener('change', setMode));
setMode();

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (button.disabled) return;
  const demo = demoMode();
  const data = new FormData(form);
  if (!data.getAll('columns').length) {
    status.textContent = 'Select at least one Excel column.';
    status.focus();
    return;
  }
  const radios = [...form.querySelectorAll('[name="mode"]')];
  radios.forEach(radio => radio.disabled = true);
  button.disabled = true;
  form.elements.token.value = '';
  form.elements.confirm.checked = false;
  status.textContent = demo ? 'Building your demo workbook…' : 'Fetching comments from Apify. Keep this page open; it can take a few minutes.';
  try {
    const response = await fetch(form.action, {method: 'POST', body: data,
      headers: {'X-Export-Key': form.dataset.key}});
    if (!response.ok) {
      const info = await response.json().catch(() => ({}));
      const fallback = demo ? 'Could not generate the example.' : 'Export failed. Check Apify Console before retrying.';
      status.textContent = info.error || fallback;
      return;
    }
    const blob = await response.blob();
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = response.headers.get('X-Export-Filename') || 'tiktok-comments.xlsx';
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
    const count = Number(response.headers.get('X-Export-Rows'));
    status.textContent = count ? `Downloaded ${count} ${count === 1 ? 'row' : 'rows'}. Look in your browser’s downloads.` : 'No comments were returned. The downloaded workbook contains column headers only.';
  } catch {
    status.textContent = demo ? 'Could not reach the local app. Check that it is still running.' : 'Connection lost. Check Apify Console before retrying; a run might have started.';
  } finally {
    button.disabled = false;
    radios.forEach(radio => radio.disabled = false);
    status.focus();
  }
});
