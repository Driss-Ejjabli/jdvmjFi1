const CSRF = document.querySelector('meta[name=csrf]') ? document.querySelector('meta[name=csrf]').content : '';
const AR = document.documentElement.lang === 'ar';

function toast(msg, kind){
  const el = document.createElement('div');
  el.className = 'toast ' + (kind || 'ok');
  el.textContent = msg === 'OK' ? (AR ? 'تم' : 'Done') : msg === '!' ? (AR ? 'خطأ' : 'Error') : msg;
  document.getElementById('toasts').appendChild(el);
  setTimeout(function(){ el.remove(); }, 2600);
}

async function api(url, opts){
  opts = opts || {};
  const o = {method: opts.method || 'GET', headers: {'X-CSRF': CSRF, 'Content-Type': 'application/json'}};
  if (opts.body) o.body = JSON.stringify(opts.body);
  const r = await fetch(url, o);
  try { return await r.json(); } catch (e) { return {ok: r.ok}; }
}

function modal(title, html){
  document.getElementById('modal-title').textContent = title;
  document.getElementById('modal-body').innerHTML = html;
  document.getElementById('modal').classList.remove('hidden');
}

function closeModal(){ document.getElementById('modal').classList.add('hidden'); }

document.addEventListener('click', function(e){
  const m = document.getElementById('modal');
  if (m && e.target === m) closeModal();
});

function drawBars(sel, data){
  const box = document.querySelector(sel);
  if (!box) return;
  const max = Math.max(1, Math.max.apply(null, data.map(function(d){ return d.value; })));
  box.innerHTML = data.map(function(d){
    return '<div class="bar-row"><span class="bar-label">' + d.label + '</span>'
      + '<span class="bar" style="inline-size:' + (d.value / max) * 100 + '%"></span>'
      + '<span class="mono tiny">' + d.value + '</span></div>';
  }).join('');
}
