// Valida y normaliza noticia.json antes de renderizar.
import fs from 'node:fs';

const ESTILOS = ['comic', 'manga', 'noticiero', '3d', 'minimal'];
const SEGUROS = ['noticiero', 'minimal'];
const LIMITES = {medio: 30, etiqueta: 18, titular: 70, bajada: 120, fuente: 40, cintillo: 70};

const archivo = new URL('../noticia.json', import.meta.url);
const d = JSON.parse(fs.readFileSync(archivo, 'utf8'));

const forzado = (process.env.ESTILO || '').trim().toLowerCase();
if (forzado && forzado !== 'auto') d.estilo = forzado;

d.estilo = String(d.estilo || 'comic').toLowerCase();
if (!ESTILOS.includes(d.estilo)) d.estilo = 'noticiero';
if (d.sensible === true && !SEGUROS.includes(d.estilo)) {
  console.log(`Noticia sensible: estilo ${d.estilo} cambiado a noticiero`);
  d.estilo = 'noticiero';
}

for (const [clave, max] of Object.entries(LIMITES)) {
  let v = String(d[clave] ?? '').replace(/\s+/g, ' ').trim();
  if (v.length > max) {
    console.log(`Aviso: "${clave}" recortado (${v.length} > ${max})`);
    v = v.slice(0, max - 1).replace(/\s+\S*$/, '') + '…';
  }
  d[clave] = v;
}
d.imagen = String(d.imagen || '');

fs.writeFileSync(archivo, JSON.stringify(d, null, 2) + '\n');
console.log(`Listo. Estilo: ${d.estilo}`);
