// Los 29 estilos de diseño como "temas": colores, tipografía y forma.
// Son aproximaciones visuales por paleta, fuente y forma (no ilustraciones).
export type Tema = {
  bg: string; fg: string; ac: string; ac2: string; panel: string;
  ft: string; ftw?: number; fx: string; esc?: number;
  borde: number; bordeCol?: string; sombra: number; radio: number;
  patron: 'puntos' | 'grid' | 'lineas' | 'escaneo' | 'ninguno';
  mayus: boolean; tr: 'slide' | 'wipe' | 'flip' | 'clock' | 'fade' | 'iris';
  vidrio?: boolean; suave?: boolean; arcilla?: boolean; glitch?: boolean;
  grano?: boolean; brillo?: boolean; giro?: number;
};
const O = 'Oswald', SG = 'Space Grotesk', PF = 'Playfair Display', CV = 'Caveat';
const t = (x: Tema) => x;

export const TEMAS: Record<string, Tema> = {
  'minimalism': t({bg: '#FFFFFF', fg: '#111111', ac: '#D7192D', ac2: '#EDEDED', panel: '#FFFFFF', ft: O, ftw: 700, fx: O, borde: 0, sombra: 0, radio: 0, patron: 'ninguno', mayus: true, tr: 'wipe'}),
  'maximalism': t({bg: '#FF2E88', fg: '#14121F', ac: '#FFE600', ac2: '#19E3FF', panel: '#FFFFFF', ft: 'Bangers', fx: O, borde: 8, sombra: 12, radio: 24, patron: 'puntos', mayus: true, tr: 'flip'}),
  'swiss': t({bg: '#F2F2F2', fg: '#111111', ac: '#E10600', ac2: '#111111', panel: '#FFFFFF', ft: SG, fx: O, borde: 0, sombra: 0, radio: 0, patron: 'grid', mayus: false, tr: 'slide'}),
  'brutalism': t({bg: '#C9C9C9', fg: '#000000', ac: '#FF3B00', ac2: '#FFFFFF', panel: '#E6E6E6', ft: 'Archivo Black', esc: 0.9, fx: O, borde: 10, sombra: 0, radio: 0, patron: 'lineas', mayus: true, tr: 'wipe'}),
  'surrealism': t({bg: 'linear-gradient(160deg,#2B1B5E,#6B2D8F 60%,#FF7A59)', fg: '#FFF1D6', ac: '#FF7A59', ac2: '#7DE0E6', panel: 'rgba(255,255,255,0.12)', ft: PF, fx: O, borde: 3, sombra: 0, radio: 40, patron: 'ninguno', mayus: false, tr: 'fade', vidrio: true, brillo: true, grano: true}),
  'neo-brutalism': t({bg: '#FFD84D', fg: '#111111', ac: '#7C4DFF', ac2: '#FF6B9D', panel: '#FFFFFF', ft: SG, fx: O, borde: 6, sombra: 10, radio: 18, patron: 'puntos', mayus: true, tr: 'slide'}),
  'neoclassical': t({bg: '#EDE6D6', fg: '#2A2A2A', ac: '#8C1C13', ac2: '#B89B5E', panel: '#F7F2E7', ft: PF, fx: PF, borde: 4, sombra: 0, radio: 0, patron: 'ninguno', mayus: false, tr: 'fade', grano: true}),
  'neumorphism': t({bg: '#E0E5EC', fg: '#3D4852', ac: '#6C7BFF', ac2: '#FFFFFF', panel: '#E0E5EC', ft: SG, fx: O, borde: 0, sombra: 0, radio: 40, patron: 'ninguno', mayus: false, tr: 'fade', suave: true}),
  'scrapbook': t({bg: '#E8D9B5', fg: '#2B2118', ac: '#E4572E', ac2: '#76B041', panel: '#FFFDF5', ft: CV, esc: 1.2, fx: CV, borde: 3, sombra: 6, radio: 4, patron: 'ninguno', mayus: false, tr: 'slide', grano: true, giro: -2}),
  'glassmorphism': t({bg: 'linear-gradient(135deg,#5B2A86,#1F4B99)', fg: '#FFFFFF', ac: '#7EF3FF', ac2: '#FF9DE2', panel: 'rgba(255,255,255,0.16)', ft: SG, fx: O, borde: 2, sombra: 0, radio: 40, patron: 'ninguno', mayus: false, tr: 'fade', vidrio: true, brillo: true}),
  'claymorphism': t({bg: '#FFE8D6', fg: '#3A2E5C', ac: '#FF8FAB', ac2: '#8EC5FF', panel: '#FFD6E0', ft: SG, fx: O, borde: 0, sombra: 0, radio: 60, patron: 'ninguno', mayus: false, tr: 'slide', arcilla: true}),
  'bento': t({bg: '#0F0F14', fg: '#FFFFFF', ac: '#7C5CFF', ac2: '#2EE6A6', panel: '#1B1B24', ft: SG, fx: O, borde: 2, bordeCol: '#34343F', sombra: 0, radio: 36, patron: 'ninguno', mayus: false, tr: 'wipe'}),
  'pixel': t({bg: '#1A1C2C', fg: '#F4F4F4', ac: '#FFCD75', ac2: '#41A6F6', panel: '#29366F', ft: "'Press Start 2P'", esc: 0.5, fx: O, borde: 8, sombra: 8, radio: 0, patron: 'grid', mayus: true, tr: 'wipe'}),
  'sketch': t({bg: '#F7F3E8', fg: '#1F1F1F', ac: '#2F6FED', ac2: '#F2C94C', panel: '#FFFFFF', ft: CV, esc: 1.25, fx: CV, borde: 3, sombra: 0, radio: 10, patron: 'lineas', mayus: false, tr: 'slide'}),
  'luxury': t({bg: '#0B0B0B', fg: '#F1E4C3', ac: '#C9A227', ac2: '#8A6E2F', panel: '#141414', ft: PF, fx: PF, borde: 2, bordeCol: '#C9A227', sombra: 0, radio: 0, patron: 'ninguno', mayus: true, tr: 'fade', brillo: true}),
  'editorial': t({bg: '#FFFFFF', fg: '#111111', ac: '#D7192D', ac2: '#111111', panel: '#F4F4F4', ft: PF, fx: O, borde: 0, sombra: 0, radio: 0, patron: 'ninguno', mayus: false, tr: 'wipe'}),
  'y2k': t({bg: 'linear-gradient(160deg,#C9B6FF,#8FE3FF 60%,#FFD1F3)', fg: '#1B1464', ac: '#FF4FD8', ac2: '#2DE2E6', panel: 'rgba(255,255,255,0.55)', ft: 'Orbitron', esc: 0.8, fx: O, borde: 4, sombra: 8, radio: 30, patron: 'puntos', mayus: true, tr: 'flip', vidrio: true, glitch: true}),
  'ethereal': t({bg: 'linear-gradient(180deg,#EAF3FF,#F6E8FF)', fg: '#3A3F6B', ac: '#B79CFF', ac2: '#9FE8E0', panel: 'rgba(255,255,255,0.6)', ft: PF, fx: O, borde: 1, sombra: 0, radio: 60, patron: 'ninguno', mayus: false, tr: 'fade', vidrio: true, brillo: true}),
  'bohemian': t({bg: '#F1E3CF', fg: '#4A2C2A', ac: '#C8553D', ac2: '#588B8B', panel: '#FFF6E5', ft: CV, esc: 1.2, fx: CV, borde: 3, sombra: 0, radio: 30, patron: 'ninguno', mayus: false, tr: 'slide', grano: true}),
  'darkui': t({bg: '#0D1117', fg: '#E6EDF3', ac: '#2F81F7', ac2: '#3FB950', panel: '#161B22', ft: SG, fx: O, borde: 2, bordeCol: '#30363D', sombra: 0, radio: 24, patron: 'grid', mayus: false, tr: 'slide'}),
  'cyberpunk': t({bg: '#0A0A12', fg: '#F3F3FF', ac: '#FCEE0A', ac2: '#FF2A6D', panel: '#14142B', ft: 'Orbitron', esc: 0.85, fx: O, borde: 3, bordeCol: '#FCEE0A', sombra: 8, radio: 0, patron: 'escaneo', mayus: true, tr: 'flip', glitch: true, brillo: true}),
  'anthropomorphic': t({bg: '#FFB703', fg: '#2B1B0E', ac: '#E63946', ac2: '#2A9D8F', panel: '#FFF3D6', ft: 'Bangers', fx: O, borde: 6, sombra: 8, radio: 28, patron: 'puntos', mayus: true, tr: 'slide'}),
  'victorian': t({bg: '#E3D3B0', fg: '#2B1A10', ac: '#7A1F1F', ac2: '#3F5B3C', panel: '#F3E8CE', ft: PF, fx: PF, borde: 6, sombra: 0, radio: 0, patron: 'ninguno', mayus: true, tr: 'fade', grano: true}),
  'cybercore': t({bg: '#050B08', fg: '#D6FFE8', ac: '#00FF9C', ac2: '#00B3FF', panel: '#0B1812', ft: 'Orbitron', esc: 0.85, fx: O, borde: 2, bordeCol: '#00FF9C', sombra: 0, radio: 6, patron: 'escaneo', mayus: true, tr: 'wipe', glitch: true, brillo: true}),
  'synthwave': t({bg: 'linear-gradient(180deg,#12062B,#3B1A7A 60%,#FF2D95)', fg: '#FFFFFF', ac: '#FF2D95', ac2: '#19E3FF', panel: 'rgba(18,6,43,0.7)', ft: 'Orbitron', esc: 0.85, fx: O, borde: 4, bordeCol: '#19E3FF', sombra: 0, radio: 12, patron: 'grid', mayus: true, tr: 'clock', brillo: true, glitch: true}),
  'graffiti': t({bg: '#2A2A2E', fg: '#FFFFFF', ac: '#B4FF39', ac2: '#FF3D81', panel: '#38383E', ft: 'Permanent Marker', esc: 0.9, fx: O, borde: 0, sombra: 8, radio: 8, patron: 'ninguno', mayus: false, tr: 'slide', grano: true, giro: -2}),
  'gothic': t({bg: '#0B0507', fg: '#EADDD7', ac: '#B3122B', ac2: '#5C0A17', panel: '#150A0D', ft: 'UnifrakturCook', fx: PF, borde: 3, bordeCol: '#B3122B', sombra: 0, radio: 0, patron: 'ninguno', mayus: false, tr: 'iris', grano: true}),
  'mixed': t({bg: '#D9D4C7', fg: '#111111', ac: '#E4572E', ac2: '#2E86AB', panel: '#FFFFFF', ft: 'Archivo Black', esc: 0.85, fx: O, borde: 4, sombra: 6, radio: 0, patron: 'ninguno', mayus: false, tr: 'wipe', grano: true, giro: 1.5}),
  'wabisabi': t({bg: '#D8D3C8', fg: '#3B3A36', ac: '#8C5A3C', ac2: '#A8A290', panel: '#E7E2D7', ft: PF, fx: PF, borde: 0, sombra: 0, radio: 0, patron: 'ninguno', mayus: false, tr: 'fade', grano: true}),
};
