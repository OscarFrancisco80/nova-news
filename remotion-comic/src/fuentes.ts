import {cancelRender, continueRender, delayRender, staticFile} from 'remotion';

// Fuentes libres (OFL) guardadas en public/fonts
const LISTA: [string, string, string][] = [
  ['Playfair Display', '700', 'playfair-display-latin-700-normal.woff2'],
  ['Archivo Black', '400', 'archivo-black-latin-400-normal.woff2'],
  ['Space Grotesk', '700', 'space-grotesk-latin-700-normal.woff2'],
  ['Press Start 2P', '400', 'press-start-2p-latin-400-normal.woff2'],
  ['Orbitron', '700', 'orbitron-latin-700-normal.woff2'],
  ['Permanent Marker', '400', 'permanent-marker-latin-400-normal.woff2'],
  ['UnifrakturCook', '700', 'unifrakturcook-latin-700-normal.woff2'],
  ['Caveat', '700', 'caveat-latin-700-normal.woff2'],
];

const handle = delayRender('Cargando fuentes extra');
Promise.all(
  LISTA.map(([n, w, f]) => new FontFace(n, `url(${staticFile('fonts/' + f)})`, {weight: w}).load()),
)
  .then((loaded) => {
    loaded.forEach((f) => (document.fonts as unknown as {add: (x: FontFace) => void}).add(f));
    continueRender(handle);
  })
  .catch((e) => cancelRender(e));
