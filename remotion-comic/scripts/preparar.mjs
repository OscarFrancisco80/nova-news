// Valida y normaliza noticia.json antes de renderizar.
import fs from 'node:fs';

const VIEJOS = ['comic', 'manga', 'noticiero', '3d', 'minimal'];
const NUEVOS = ['minimalism', 'maximalism', 'swiss', 'brutalism', 'surrealism', 'neo-brutalism', 'neoclassical', 'neumorphism', 'scrapbook', 'glassmorphism', 'claymorphism', 'bento', 'pixel', 'sketch', 'luxury', 'editorial', 'y2k', 'ethereal', 'bohemian', 'darkui', 'cyberpunk', 'anthropomorphic', 'victorian', 'cybercore', 'synthwave', 'graffiti', 'gothic', 'mixed', 'wabisabi'];
const SEGUROS = ['noticiero', 'minimal', 'minimalism', 'swiss', 'editorial', 'darkui', 'wabisabi'];
const TRANS = ['slide', 'wipe', 'flip', 'clock', 'fade', 'iris'];
const LIMITES = {medio: 30, etiqueta: 18, titular: 70, bajada: 120, fuente: 40, cintillo: 70, cta: 28};

const archivo = new URL('../noticia.json', import.meta.url);
const d = JSON.parse(fs.readFileSync(archivo, 'utf8'));

const forzado = (process.env.ESTILO || '').trim().toLowerCase();
if (forzado && forzado !== 'auto') d.estilo = forzado;

d.estilo = String(d.estilo || 'neo-brutalism').toLowerCase();
if (![...VIEJOS, ...NUEVOS].includes(d.estilo)) d.estilo = 'noticiero';
if (d.sensible === true && !SEGUROS.includes(d.estilo)) {
  const nuevo = NUEVOS.includes(d.estilo) ? 'swiss' : 'noticiero';
  console.log(`Noticia sensible: estilo ${d.estilo} cambiado a ${nuevo}`);
  d.estilo = nuevo;
}

for (const [clave, max] of Object.entries(LIMITES)) {
  let v = String(d[clave] ?? '').replace(/\s+/g, ' ').trim();
  if (v.length > max) {
    console.log(`Aviso: "${clave}" recortado (${v.length} > ${max})`);
    v = v.slice(0, max - 1).replace(/\s+\S*$/, '') + '…';
  }
  d[clave] = v;
}
d.puntos = (Array.isArray(d.puntos) ? d.puntos : []).map((x) => String(x).trim().slice(0, 60)).filter(Boolean).slice(0, 4);
d.transiciones = (Array.isArray(d.transiciones) ? d.transiciones : []).filter((x) => TRANS.includes(x));
d.imagen = String(d.imagen || '');
d.composicion = NUEVOS.includes(d.estilo) ? 'Montaje' : 'Noticia';

fs.writeFileSync(archivo, JSON.stringify(d, null, 2) + '\n');
console.log(`Listo. Estilo: ${d.estilo} | Composición: ${d.composicion}`);
