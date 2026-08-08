const { JSDOM } = require('jsdom');
const fs = require('fs');
const html = fs.readFileSync('page_live_5.html', 'utf8');
const dom = new JSDOM(html, { runScripts: 'dangerously', url: 'http://127.0.0.1:8000/superadmin/packages/5/modifier/', resources: 'usable', pretendToBeVisual: true });
const { document } = dom.window;
setTimeout(() => {
  const cards = document.querySelectorAll('#options-container .card');
  console.log('nb cards:', cards.length);
  cards.forEach(c => {
    const lib = c.querySelector('.opt-libelle')?.value;
    const upg = c.querySelector('.opt-upgrade')?.checked;
    console.log('  card:', lib, '| upgrade:', upg, '| compoKey:', c.dataset.compoKey);
  });
  const upgrade = Array.from(cards).find(c => c.querySelector('.opt-upgrade')?.checked);
  if (upgrade) {
    const sel = upgrade.querySelector('.opt-cible-compo');
    console.log('--- DROPDOWN CIBLE (apres chargement) ---');
    Array.from(sel.options).forEach((o,i)=>console.log('  ['+i+'] value='+o.value+' | '+o.textContent.trim().slice(0,65)));
  }
}, 300);
