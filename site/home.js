const menu = document.querySelector('.menu');
const nav = document.querySelector('nav');
const compact = window.matchMedia('(max-width:820px)');
function showMenu(open) {
  nav.classList.toggle('open', open);
  nav.inert = compact.matches && !open;
  menu.setAttribute('aria-expanded', String(open));
}
showMenu(false);
compact.addEventListener('change', () => showMenu(false));
menu.addEventListener('click', () => showMenu(!nav.classList.contains('open')));
document.addEventListener('click', event => {
  if (nav.classList.contains('open') && !menu.contains(event.target)) showMenu(false);
});
document.addEventListener('focusin', event => {
  if (nav.classList.contains('open') && !nav.contains(event.target) && !menu.contains(event.target)) showMenu(false);
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && nav.classList.contains('open')) {
    showMenu(false);
    menu.focus();
  }
});

const sky = document.querySelector('.sky');
const screens = document.querySelectorAll('.screen');
const range = document.querySelector('#hour');
const readout = document.querySelector('output');

function preview() {
  const minutes = range.valueAsNumber;
  const phase = minutes < 360 ? 'early' : minutes < 1080 ? 'day' : 'night';
  const time = [Math.floor(minutes / 60), minutes % 60]
    .map(n => String(n).padStart(2, '0')).join(':');
  readout.value = time;
  range.setAttribute('aria-valuetext', time);
  range.style.setProperty('--progress', (minutes / 1439 * 100) + '%');
  if (sky.dataset.phase !== phase) {
    sky.dataset.phase = phase;
    screens.forEach(image => image.setAttribute('aria-hidden', String(image.dataset.period !== phase)));
  }
}
range.addEventListener('input', preview);
document.querySelectorAll('[data-hour]').forEach(button => {
  button.addEventListener('click', () => {
    range.value = Number(button.dataset.hour) * 60;
    preview();
  });
});
preview();

const views = document.querySelectorAll('.switch button');
views.forEach(button => {
  button.addEventListener('click', () => {
    views.forEach(view => {
      const image = document.getElementById(view.getAttribute('aria-controls'));
      view.setAttribute('aria-pressed', String(view === button));
      image.setAttribute('aria-hidden', String(view !== button));
    });
  });
});

const stage = document.querySelector('.stage');
const zoom = document.querySelector('.zoom');
zoom.addEventListener('click', () => {
  const full = stage.classList.toggle('full');
  zoom.textContent = full ? '查看特写' : '查看整机';
});
