import React from 'react';
import {AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame} from 'remotion';
import {ComicNews, ComicProps, Skyline, usePop} from './ComicNews';

const OSW = 'Oswald';
const BNG = 'Bangers';

const Photo: React.FC<{imagen?: string; filter?: string}> = ({imagen, filter}) => {
  const frame = useCurrentFrame();
  const z = interpolate(frame, [0, 270], [1, 1.12]);
  return (
    <div style={{width: '100%', height: '100%', overflow: 'hidden', filter}}>
      <div style={{width: '100%', height: '100%', transform: `scale(${z})`}}>
        {imagen ? <Img src={staticFile(imagen)} style={{width: '100%', height: '100%', objectFit: 'cover'}} /> : <Skyline />}
      </div>
    </div>
  );
};

const Words: React.FC<{texto: string; start: number; style: React.CSSProperties}> = ({texto, start, style}) => {
  const frame = useCurrentFrame();
  return (
    <div style={style}>
      {texto.split(' ').map((w, i) => {
        const p = spring({frame: Math.max(0, frame - (start + i * 4)), fps: 30, config: {damping: 10, stiffness: 160, mass: 0.7}});
        return (
          <span
            key={i}
            style={{
              display: 'inline-block',
              marginRight: '0.28em',
              opacity: p > 0.01 ? 1 : 0,
              transform: `translateY(${interpolate(p, [0, 1], [50, 0])}px) scale(${interpolate(p, [0, 1], [0.6, 1])})`,
            }}
          >
            {w}
          </span>
        );
      })}
    </div>
  );
};

const size = (t: string, base: number) => (t.length <= 40 ? base : t.length <= 70 ? Math.round(base * 0.82) : Math.round(base * 0.66));

const Ticker: React.FC<{texto: string; bg: string; color: string; h?: number}> = ({texto, bg, color, h = 96}) => {
  const frame = useCurrentFrame();
  const t = Array.from({length: 8}).map(() => texto.toUpperCase()).join('   •   ');
  return (
    <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, height: h, background: bg, overflow: 'hidden', display: 'flex', alignItems: 'center'}}>
      <div style={{whiteSpace: 'nowrap', fontFamily: OSW, fontWeight: 700, fontSize: h * 0.42, letterSpacing: 3, color, transform: `translateX(${-frame * 7}px)`}}>{t}</div>
    </div>
  );
};

const flashOf = (frame: number) => interpolate(frame, [0, 2, 8], [1, 1, 0], {extrapolateRight: 'clamp'});

/* ---------------- MANGA ---------------- */
export const Manga: React.FC<ComicProps> = (p) => {
  const frame = useCurrentFrame();
  const INK = '#111111';
  const PAPER = '#F5F5F5';
  const RED = '#E5213B';
  const panel = usePop(6, 12, 120);
  const tag = usePop(18, 9, 140);
  const sfx = usePop(34, 6, 160);
  const bub = usePop(120, 8, 150);
  const decay = frame >= 10 ? Math.max(0, 1 - (frame - 10) / 14) : 0;
  const slash = interpolate(frame, [90, 110], [0, 70], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const cut = 'polygon(0 0, 100% 0, 100% 90%, 0 100%)';
  return (
    <AbsoluteFill style={{background: PAPER, overflow: 'hidden'}}>
      <AbsoluteFill
        style={{
          background: `repeating-conic-gradient(from ${frame * 0.15}deg at 50% 33%, ${INK} 0deg 1.1deg, transparent 1.1deg 6deg)`,
          WebkitMaskImage: 'radial-gradient(circle at 50% 33%, transparent 40%, black 80%)',
          maskImage: 'radial-gradient(circle at 50% 33%, transparent 40%, black 80%)',
          opacity: 0.8,
        }}
      />
      <AbsoluteFill
        style={{
          backgroundImage: `radial-gradient(circle, ${INK} 0 3px, transparent 4px)`,
          backgroundSize: '16px 16px',
          opacity: 0.22,
          WebkitMaskImage: 'linear-gradient(to top, black, transparent 55%)',
          maskImage: 'linear-gradient(to top, black, transparent 55%)',
        }}
      />
      <AbsoluteFill style={{transform: `translate(${Math.sin(frame * 2.7) * 14 * decay}px, ${Math.cos(frame * 3.1) * 10 * decay}px)`}}>
        <div style={{position: 'absolute', left: 60, top: 150, width: 960, height: 860, transform: `scale(${interpolate(panel, [0, 1], [0.5, 1])}) rotate(${interpolate(panel, [0, 1], [6, 0])}deg)`, opacity: panel > 0.01 ? 1 : 0}}>
          <div style={{position: 'absolute', inset: 0, background: INK, clipPath: cut}} />
          <div style={{position: 'absolute', inset: 14, clipPath: cut}}>
            <Photo imagen={p.imagen} filter="grayscale(1) contrast(1.5)" />
          </div>
        </div>
        <div
          style={{
            position: 'absolute', left: 36, top: 110, padding: '22px 16px', background: INK, color: PAPER,
            writingMode: 'vertical-rl', fontFamily: BNG, fontSize: 80, letterSpacing: 4, textTransform: 'uppercase',
            transform: `rotate(-4deg) scale(${tag})`, opacity: tag > 0.01 ? 1 : 0,
          }}
        >
          {p.etiqueta}
        </div>
        <div
          style={{
            position: 'absolute', left: 700, top: 640, fontFamily: BNG, fontSize: 300, color: RED, WebkitTextStroke: `16px ${INK}`,
            paintOrder: 'stroke fill', transform: `rotate(8deg) scale(${sfx})`, opacity: sfx > 0.01 ? 1 : 0,
          }}
        >
          ¡!
        </div>
        <div style={{position: 'absolute', left: 0, right: 0, top: 1070, display: 'flex', flexDirection: 'column', gap: 70}}>
          <div style={{position: 'relative', marginLeft: 60, width: 960, boxSizing: 'border-box', padding: '28px 44px 36px', background: PAPER, border: `10px solid ${INK}`, boxShadow: `14px 14px 0 ${INK}`, transform: 'skewX(-5deg)'}}>
            <Words texto={p.titular} start={44} style={{fontFamily: BNG, fontSize: size(p.titular, 104), lineHeight: 1.04, letterSpacing: 2, color: INK, textTransform: 'uppercase'}} />
            <div style={{position: 'absolute', left: 30, bottom: -26, height: 16, width: `${slash}%`, background: RED}} />
          </div>
          <div style={{position: 'relative', marginLeft: 100, width: 860, boxSizing: 'border-box', padding: '36px 64px', background: PAPER, border: `8px solid ${INK}`, borderRadius: 120, fontFamily: OSW, fontWeight: 500, fontSize: 44, lineHeight: 1.25, textAlign: 'center', color: INK, transform: `scale(${bub})`, opacity: bub > 0.01 ? 1 : 0}}>
            {[34, 22, 12].map((d, i) => (
              <div key={i} style={{position: 'absolute', left: 90 - i * 26, top: -30 - i * 34, width: d, height: d, borderRadius: '50%', background: PAPER, border: `6px solid ${INK}`}} />
            ))}
            {p.bajada}
          </div>
        </div>
        <div style={{position: 'absolute', left: 60, bottom: 118, padding: '8px 28px', background: INK, color: PAPER, fontFamily: OSW, fontWeight: 500, fontSize: 36}}>Fuente: {p.fuente}</div>
      </AbsoluteFill>
      <Ticker texto={p.cintillo} bg={INK} color={PAPER} />
      <AbsoluteFill style={{background: '#fff', opacity: flashOf(frame), pointerEvents: 'none'}} />
    </AbsoluteFill>
  );
};

/* ---------------- NOTICIERO ---------------- */
export const Noticiero: React.FC<ComicProps> = (p) => {
  const frame = useCurrentFrame();
  const NAVY = '#0A1A3A';
  const BLUE = '#1E5BD7';
  const RED = '#D7192D';
  const head = usePop(30, 16, 100);
  const baj = usePop(90, 16, 100);
  const pill = usePop(14, 10, 140);
  const photoIn = interpolate(frame, [0, 20], [100, 0], {extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{background: `linear-gradient(160deg, ${NAVY}, #12388a)`, overflow: 'hidden'}}>
      <AbsoluteFill style={{backgroundImage: 'repeating-linear-gradient(115deg, rgba(255,255,255,0.05) 0 60px, transparent 60px 120px)', backgroundPosition: `${frame * 2}px 0`}} />
      <div style={{position: 'absolute', left: 0, top: 0, width: 1080, height: 980, clipPath: `polygon(0 0, 100% 0, 100% 88%, 0 100%)`, transform: `translateY(${-photoIn * 9.8}px)`}}>
        <Photo imagen={p.imagen} />
        <div style={{position: 'absolute', inset: 0, background: 'linear-gradient(to bottom, rgba(10,26,58,0.55), transparent 30%, rgba(10,26,58,0.5))'}} />
      </div>
      <div style={{position: 'absolute', left: 50, top: 60, display: 'flex', alignItems: 'center', gap: 18, fontFamily: OSW, fontWeight: 700, fontSize: 54, color: '#fff', textTransform: 'uppercase', letterSpacing: 4}}>
        <div style={{width: 30, height: 54, background: RED}} />
        {p.medio}
      </div>
      <div style={{position: 'absolute', right: 50, top: 62, display: 'flex', alignItems: 'center', gap: 14, background: RED, color: '#fff', padding: '8px 26px', fontFamily: OSW, fontWeight: 700, fontSize: 44, textTransform: 'uppercase', letterSpacing: 3, transform: `scale(${pill})`, transformOrigin: 'right center'}}>
        <div style={{width: 16, height: 16, borderRadius: '50%', background: '#fff', opacity: 0.55 + 0.45 * Math.sin(frame / 4)}} />
        {p.etiqueta.replace(/[¡!]/g, '')}
      </div>
      <div style={{position: 'absolute', left: 0, right: 0, top: 1030, display: 'flex', flexDirection: 'column', gap: 26}}>
        <div style={{width: 1020, boxSizing: 'border-box', background: '#fff', borderLeft: `26px solid ${RED}`, padding: '32px 44px', transform: `translateX(${interpolate(head, [0, 1], [-1200, 0])}px)`}}>
          <Words texto={p.titular} start={44} style={{fontFamily: OSW, fontWeight: 700, fontSize: size(p.titular, 88), lineHeight: 1.05, color: NAVY, textTransform: 'uppercase'}} />
        </div>
        <div style={{marginLeft: 50, width: 980, boxSizing: 'border-box', background: BLUE, padding: '28px 40px', fontFamily: OSW, fontWeight: 500, fontSize: 44, lineHeight: 1.25, color: '#fff', transform: `translateX(${interpolate(baj, [0, 1], [1300, 0])}px)`}}>
          {p.bajada}
        </div>
        <div style={{marginLeft: 50, fontFamily: OSW, fontWeight: 500, fontSize: 36, color: '#9FC2FF', opacity: interpolate(frame, [140, 160], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}}>Fuente: {p.fuente}</div>
      </div>
      <Ticker texto={p.cintillo} bg={RED} color="#fff" h={100} />
      <AbsoluteFill style={{background: '#fff', opacity: flashOf(frame) * 0.8, pointerEvents: 'none'}} />
    </AbsoluteFill>
  );
};

/* ---------------- 3D ---------------- */
const Cube: React.FC<{x: number; y: number; s: number; c: string; sp: number}> = ({x, y, s, c, sp}) => {
  const frame = useCurrentFrame();
  const face = (t: string): React.CSSProperties => ({position: 'absolute', width: s, height: s, background: `${c}55`, border: `5px solid ${c}`, boxShadow: `0 0 24px ${c}`, transform: `${t} translateZ(${s / 2}px)`});
  return (
    <div style={{position: 'absolute', left: x, top: y + Math.sin(frame / 18 + x) * 18, width: s, height: s, perspective: 800}}>
      <div style={{width: s, height: s, position: 'relative', transformStyle: 'preserve-3d', transform: `rotateX(${frame * 1.3 * sp}deg) rotateY(${frame * 1.9 * sp}deg)`}}>
        {['rotateY(0deg)', 'rotateY(90deg)', 'rotateY(180deg)', 'rotateY(270deg)', 'rotateX(90deg)', 'rotateX(-90deg)'].map((t) => (
          <div key={t} style={face(t)} />
        ))}
      </div>
    </div>
  );
};

export const Tres: React.FC<ComicProps> = (p) => {
  const frame = useCurrentFrame();
  const BG = '#12062B';
  const MAG = '#FF2D95';
  const CYAN = '#19E3FF';
  const card = usePop(8, 12, 110);
  const badge = usePop(26, 8, 150);
  const head = usePop(40, 12, 120);
  const baj = usePop(110, 10, 130);
  const ext = (a: string, b: string, n: number) => Array.from({length: n}).map((_, i) => `${i}px ${i}px 0 ${i % 2 ? a : b}`).join(',');
  return (
    <AbsoluteFill style={{background: `radial-gradient(circle at 50% 25%, #3B1A7A, ${BG} 70%)`, overflow: 'hidden'}}>
      <div
        style={{
          position: 'absolute', left: -500, right: -500, top: 1000, height: 900,
          transform: 'perspective(500px) rotateX(62deg)', transformOrigin: 'top center',
          backgroundImage: `linear-gradient(${MAG} 3px, transparent 3px), linear-gradient(90deg, ${MAG} 3px, transparent 3px)`,
          backgroundSize: '100px 100px', backgroundPosition: `0 ${frame * 4}px`, opacity: 0.4,
          WebkitMaskImage: 'linear-gradient(to bottom, transparent, black 40%)', maskImage: 'linear-gradient(to bottom, transparent, black 40%)',
        }}
      />
      <Cube x={880} y={90} s={110} c={CYAN} sp={1} />
      <Cube x={40} y={900} s={90} c={MAG} sp={1.3} />
      <Cube x={900} y={1000} s={70} c={CYAN} sp={0.8} />
      <div
        style={{
          position: 'absolute', left: 90, top: 190, width: 900, height: 740, boxSizing: 'border-box', border: `8px solid ${CYAN}`,
          transformStyle: 'preserve-3d', overflow: 'hidden',
          boxShadow: `${ext('#7A1FD1', '#5B14A6', 16)}, 0 0 70px rgba(25,227,255,0.55)`,
          transform: `perspective(1600px) rotateY(${Math.sin(frame / 22) * 10}deg) rotateX(${4 + Math.sin(frame / 30) * 2}deg) scale(${interpolate(card, [0, 1], [0.4, 1])})`,
          opacity: card > 0.01 ? 1 : 0,
        }}
      >
        <Photo imagen={p.imagen} />
      </div>
      <div style={{position: 'absolute', left: 70, top: 120, padding: '6px 34px 10px', borderRadius: 60, background: MAG, color: '#fff', fontFamily: BNG, fontSize: 64, letterSpacing: 3, textTransform: 'uppercase', boxShadow: `0 0 34px ${MAG}`, transform: `scale(${badge})`, opacity: badge > 0.01 ? 1 : 0}}>
        {p.etiqueta}
      </div>
      <div style={{position: 'absolute', left: 60, right: 60, top: 1000, display: 'flex', flexDirection: 'column', gap: 50}}>
        <div style={{transform: `perspective(900px) rotateX(${interpolate(head, [0, 1], [60, 16])}deg)`, transformOrigin: 'center bottom', opacity: head > 0.01 ? 1 : 0}}>
          <Words texto={p.titular} start={50} style={{fontFamily: BNG, fontSize: size(p.titular, 112), lineHeight: 1.06, letterSpacing: 2, color: '#fff', textTransform: 'uppercase', textShadow: `${ext(MAG, '#B3126A', 12)}, 0 0 40px ${MAG}`}} />
        </div>
        <div style={{boxSizing: 'border-box', padding: '32px 44px', background: 'rgba(255,255,255,0.1)', border: `4px solid ${CYAN}`, borderRadius: 36, boxShadow: `0 0 40px rgba(25,227,255,0.45)`, fontFamily: OSW, fontWeight: 500, fontSize: 44, lineHeight: 1.25, color: '#fff', transform: `scale(${baj})`, opacity: baj > 0.01 ? 1 : 0}}>
          {p.bajada}
        </div>
        <div style={{fontFamily: OSW, fontWeight: 500, fontSize: 36, color: CYAN}}>Fuente: {p.fuente}</div>
      </div>
      <Ticker texto={p.cintillo} bg={MAG} color="#fff" />
      <AbsoluteFill style={{background: '#fff', opacity: flashOf(frame), pointerEvents: 'none'}} />
    </AbsoluteFill>
  );
};

/* ---------------- MINIMAL ---------------- */
export const Minimal: React.FC<ComicProps> = (p) => {
  const frame = useCurrentFrame();
  const INK = '#111111';
  const RED = '#D7192D';
  const reveal = interpolate(frame, [4, 30], [100, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const line = interpolate(frame, [20, 40], [0, 260], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const rule = interpolate(frame, [80, 100], [0, 220], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const baj = interpolate(frame, [100, 120], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{background: '#fff', overflow: 'hidden'}}>
      <div style={{position: 'absolute', left: 70, top: 80, display: 'flex', alignItems: 'center', gap: 16, fontFamily: OSW, fontWeight: 700, fontSize: 44, color: INK, textTransform: 'uppercase', letterSpacing: 5}}>
        <div style={{width: 26, height: 26, background: RED}} />
        {p.medio}
      </div>
      <div style={{position: 'absolute', left: 70, top: 170, fontFamily: OSW, fontWeight: 700, fontSize: 40, color: RED, textTransform: 'uppercase', letterSpacing: 6}}>
        {p.etiqueta.replace(/[¡!]/g, '')}
        <div style={{height: 6, width: line, background: RED, marginTop: 8}} />
      </div>
      <div style={{position: 'absolute', left: 70, top: 270, width: 940, height: 600, clipPath: `inset(0 ${reveal}% 0 0)`}}>
        <Photo imagen={p.imagen} />
      </div>
      <div style={{position: 'absolute', left: 70, right: 70, top: 930, display: 'flex', flexDirection: 'column', gap: 36}}>
        <Words texto={p.titular} start={40} style={{fontFamily: OSW, fontWeight: 700, fontSize: size(p.titular, 120), lineHeight: 1.0, letterSpacing: -1, color: INK, textTransform: 'uppercase'}} />
        <div style={{height: 12, width: rule, background: RED}} />
        <div style={{fontFamily: OSW, fontWeight: 500, fontSize: 46, lineHeight: 1.3, color: '#444', opacity: baj, transform: `translateY(${(1 - baj) * 30}px)`}}>{p.bajada}</div>
        <div style={{fontFamily: OSW, fontWeight: 500, fontSize: 34, color: '#888', opacity: baj}}>Fuente: {p.fuente}</div>
      </div>
      <Ticker texto={p.cintillo} bg={INK} color="#fff" h={80} />
    </AbsoluteFill>
  );
};

export const ESTILOS = ['comic', 'manga', 'noticiero', '3d', 'minimal'] as const;

export const Noticia: React.FC<ComicProps> = (p) => {
  switch ((p.estilo || 'comic').toLowerCase()) {
    case 'manga': return <Manga {...p} />;
    case 'noticiero': return <Noticiero {...p} />;
    case '3d': return <Tres {...p} />;
    case 'minimal': return <Minimal {...p} />;
    default: return <ComicNews {...p} />;
  }
};
