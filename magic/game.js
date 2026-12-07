const field = document.querySelector('#field');
const target = document.querySelector('#target');
const sky = document.querySelector('#sky');
const homeLink = document.querySelector('#home-link');
function showError(message) {
  const error = document.querySelector('#error');
  error.hidden = false;
  error.textContent = message;
}
let path, step;

function restart() {
  const cells = [0, 1, 2, 3, 5, 6, 7, 8];
  for (let i = cells.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [cells[i], cells[j]] = [cells[j], cells[i]];
  }
  path = [4, ...cells].map(cell => [cell % 3, Math.floor(cell / 3)].map(v =>
    (v + .5 + (Math.random() - .5) * .25) / 3));
  step = 0;
  sky.replaceChildren();
  field.classList.remove('night');
  target.hidden = false;
  place();
}

function coordinates([x, y]) {
  const w = field.clientWidth, h = field.clientHeight;
  const dx = target.offsetWidth, dy = target.offsetHeight;
  const horizontal = Math.min(w * .9, Math.max(0, w - dx - 32));
  const vertical = Math.min(h * .88, Math.max(0, h - dy - 32));
  return [w / 2 + (x - .5) * horizontal, h / 2 + (y - .5) * vertical];
}

function place() {
  const [x, y] = coordinates(path[step]);
  target.style.left = `${x}px`;
  target.style.top = `${y}px`;
}

function jump() { if (step < 8) { step++; place(); } }

function reveal() {
  const points = path.map(coordinates);
  sky.setAttribute('viewBox', `0 0 ${field.clientWidth} ${field.clientHeight}`);
  function draw(tag, attrs, delay) {
    const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, val] of Object.entries(attrs)) el.setAttribute(key, val);
    el.style.animationDelay = `${delay}s`;
    sky.append(el);
  }
  points.forEach(([x, y], i) => {
    if (i) draw('line', {x1: points[i-1][0], y1: points[i-1][1], x2: x, y2: y, pathLength: 1}, (i-1)*.24);
    draw('circle', {cx: x, cy: y, r: i === 8 ? 5 : 3.5}, i*.24);
  });
  target.hidden = true;
  field.classList.add('night');
  homeLink.hidden = false;
  sky.removeAttribute('aria-hidden');
  sky.setAttribute('role', 'img');
  sky.setAttribute('aria-label', 'Созвездие из девяти точек маршрута кнопки');
}

target.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') jump(); });
const routeKey = 'magic:yandex-route';
target.addEventListener('click', () => {
  if (step < 8) return jump();
  try { sessionStorage.setItem(routeKey, JSON.stringify(path)); }
  catch { showError('Для входа разреши временное хранилище вкладки.'); return; }
  location.assign('/auth/yandex');
});
window.addEventListener('resize', () => { if (!target.hidden) place(); });
restart();
const mode = document.body.dataset.return;
if (mode === 'retry' && document.body.dataset.error) showError(document.body.dataset.error);
let saved;
try {
  saved = JSON.parse(sessionStorage.getItem(routeKey));
  sessionStorage.removeItem(routeKey);
} catch {}
if ((mode === 'success' || mode === 'retry') && Array.isArray(saved) && saved.length === 9 &&
    saved.every(p => Array.isArray(p) && p.length === 2 && p.every(n => Number.isFinite(n) && n >= 0 && n <= 1))) {
  path = saved;
  step = 8;
  place();
  if (mode === 'success') reveal();
} else if (mode === 'success') {
  showError('Вход подтверждён, но вкладка не сохранила маршрут. Попробуй ещё раз.');
}
