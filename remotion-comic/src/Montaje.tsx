import React, {createContext, useContext} from 'react';
import {AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame} from 'remotion';
import {TransitionSeries, linearTiming} from '@remotion/transitions';
import {fade} from '@remotion/transitions/fade';
import {slide} from '@remotion/transitions/slide';
import {wipe} from '@remotion/transitions/wipe';
import {flip} from '@remotion/transitions/flip';
import {clockWipe} from '@remotion/transitions/clock-wipe';
import {iris} from '@remotion/transitions/iris';
import {ComicProps} from './ComicNews';
import {TEMAS, Tema} from './temas';
import './fuentes';

const TR = 14;
const W = 1080;
const H = 1920;
const TemaCtx = createContext<Tema>(TEMAS['neo-brutalism']);
const useTema = () => useContext(TemaCtx);

const onColor = (hex: string) => {
  const m = hex.replace('#', '');
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(m.slice(i, i + 2), 16));
  return 0.299 * r + 0.587 * g + 0.114 * b > 150 ? '#111111' : '#FFFFFF';
};

const pop = (frame: number, start: number, damping = 10, stiffness = 140) =>
  spring({frame: Math.max(0, frame - start), fps: 30, config: {damping, stiffness, mass: 0.8}});

const ARCILLA = 'inset -10px -10px 20px rgba(0,0,0,0.12), inset 10px 10px 20px rgba(255,255,255,0.8), 14px 14px 28px rgba(0,0,0,0.18)';
const SUAVE = '16px 16px 32px #a3b1c6, -16px -16px 32px #ffffff';

const caja = (t: Tema, extra: React.CSSProperties = {}): React.CSSProperties => ({
  boxSizing: 'border-box',
  background: t.panel,
  border: t.borde ? `${t.borde}px solid ${t.bordeCol ?? t.fg}` : 'none',
  borderRadius: t.radio,
  boxShadow: t.arcilla ? ARCILLA : t.suave ? SUAVE : t.sombra ? `${t.sombra}px ${t.sombra}px 0 ${t.bordeCol ?? t.fg}` : 'none',
  ...(t.vidrio ? {backdropFilter: 'blur(14px)', border: '2px solid rgba(255,255,255,0.45)'} : {}),
  ...extra,
});

const tit = (t: Tema, size: number): React.CSSProperties => ({
  fontFamily: t.ft,
  fontWeight: t.ftw ?? 400,
  fontSize: Math.round(size * (t.esc ?? 1)),
  textTransform: t.mayus ? 'uppercase' : 'none',
  color: t.fg,
  lineHeight: 1.04,
  letterSpacing: t.ft.includes('Press Start') ? 0 : 1,
});

const Fondo: React.FC = () => {
  const t = useTema();
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{background: t.bg}}>
      {t.patron === 'puntos' && (
        <AbsoluteFill style={{backgroundImage: `radial-gradient(circle, ${t.ac} 0 5px, transparent 6px)`, backgroundSize: '46px 46px', backgroundPosition: `${frame * 0.6}px ${frame * 0.6}px`, opacity: 0.28}} />
      )}
      {t.patron === 'grid' && (
        <AbsoluteFill style={{backgroundImage: `linear-gradient(${t.fg}22 2px, transparent 2px), linear-gradient(90deg, ${t.fg}22 2px, transparent 2px)`, backgroundSize: '90px 90px', backgroundPosition: `0 ${frame * 1.5}px`}} />
      )}
      {t.patron === 'lineas' && (
        <AbsoluteFill style={{backgroundImage: `repeating-linear-gradient(0deg, transparent 0 62px, ${t.fg}1A 62px 64px)`}} />
      )}
      {t.patron === 'escaneo' && (
        <AbsoluteFill style={{backgroundImage: 'repeating-linear-gradient(0deg, rgba(255,255,255,0.05) 0 2px, transparent 2px 7px)', backgroundPosition: `0 ${frame}px`}} />
      )}
      {t.brillo && <AbsoluteFill style={{background: `radial-gradient(circle at 50% 18%, ${t.ac}55, transparent 60%)`}} />}
    </AbsoluteFill>
  );
};

// Cámara: pequeño golpe de zoom al entrar y avance lento durante la escena
const Esc: React.FC<{children: React.ReactNode}> = ({children}) => {
  const frame = useCurrentFrame();
  const punch = pop(frame, 0, 16, 160);
  const z = interpolate(punch, [0, 1], [1.06, 1]) + frame * 0.0004;
  return <AbsoluteFill style={{transform: `scale(${z})`}}>{children}</AbsoluteFill>;
};

const Arte: React.FC = () => {
  const t = useTema();
  const frame = useCurrentFrame();
  return (
    <svg viewBox="0 0 940 1000" width="100%" height="100%" preserveAspectRatio="xMidYMid slice">
      <rect width="940" height="1000" fill={t.ac2} />
      <circle cx="640" cy={360 + Math.sin(frame / 20) * 14} r="230" fill={t.ac} stroke={t.fg} strokeWidth="8" />
      <rect x="150" y="520" width="420" height="420" fill={t.fg} opacity="0.92" transform={`rotate(${-8 + frame * 0.25} 360 730)`} />
      <polygon points="560,980 940,980 940,600" fill={t.ac} stroke={t.fg} strokeWidth="8" />
      {[0, 1, 2, 3, 4].map((i) => (
        <rect key={i} x={60 + i * 60} y={90 + (i % 2) * 40} width="34" height={180 - i * 18} fill={t.fg} />
      ))}
    </svg>
  );
};

const Palabras: React.FC<{texto: string; size: number; start: number}> = ({texto, size, start}) => {
  const t = useTema();
  const frame = useCurrentFrame();
  const g = t.glitch && frame % 40 < 5;
  return (
    <div style={{...tit(t, size), textShadow: g ? `-8px 0 ${t.ac2}, 8px 0 ${t.ac}` : t.brillo ? `0 0 28px ${t.ac}` : 'none'}}>
      {texto.split(' ').map((w, i) => {
        const p = pop(frame, start + i * 5, 9, 150);
        return (
          <span key={i} style={{display: 'inline-block', marginRight: '0.28em', opacity: p > 0.02 ? 1 : 0, transform: `scale(${interpolate(p, [0, 1], [2.4, 1])}) rotate(${interpolate(p, [0, 1], [-6, 0])}deg)`}}>
            {w}
          </span>
        );
      })}
    </div>
  );
};

const Chip: React.FC<{texto: string; start: number}> = ({texto, start}) => {
  const t = useTema();
  const p = pop(useCurrentFrame(), start, 8, 150);
  return (
    <div style={{...caja(t, {background: t.ac, padding: '8px 30px 12px', transform: `scale(${p}) rotate(${(t.giro ?? -2)}deg)`, opacity: p > 0.02 ? 1 : 0, border: 'none'}), color: onColor(t.ac), fontFamily: t.fx, fontWeight: 700, fontSize: 52, textTransform: 'uppercase', letterSpacing: 3}}>
      {texto}
    </div>
  );
};

const Gancho: React.FC<{p: ComicProps}> = ({p}) => {
  const t = useTema();
  const frame = useCurrentFrame();
  const base = p.titular.length <= 40 ? 150 : p.titular.length <= 70 ? 124 : 98;
  return (
    <Esc>
      <Fondo />
      <div style={{position: 'absolute', left: 70, top: 110}}>
        <Chip texto={p.etiqueta.replace(/[¡!]/g, '')} start={4} />
      </div>
      <div style={{position: 'absolute', left: 70, right: 70, top: '50%', transform: 'translateY(-55%)'}}>
        <Palabras texto={p.titular} size={base} start={10} />
        <div style={{height: 18, width: interpolate(frame, [30, 55], [0, 360], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}), background: t.ac, marginTop: 44}} />
      </div>
      <div style={{position: 'absolute', left: 70, bottom: 150, fontFamily: t.fx, fontWeight: 500, fontSize: 44, letterSpacing: 4, color: t.fg, opacity: 0.8, textTransform: 'uppercase'}}>{p.medio}</div>
    </Esc>
  );
};

const Imagen: React.FC<{p: ComicProps}> = ({p}) => {
  const t = useTema();
  const frame = useCurrentFrame();
  const c = pop(frame, 2, 12, 110);
  const kb = interpolate(frame, [0, 85], [1, 1.16]);
  const n = Math.floor(interpolate(frame, [18, 62], [0, p.bajada.length], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}));
  return (
    <Esc>
      <Fondo />
      <div style={caja(t, {position: 'absolute', left: 70, top: 130, width: 940, height: 1000, overflow: 'hidden', transform: `scale(${interpolate(c, [0, 1], [0.7, 1])}) rotate(${(t.giro ?? 0) * c}deg)`, opacity: c > 0.02 ? 1 : 0})}>
        <div style={{width: '100%', height: '100%', transform: `scale(${kb}) translateX(${interpolate(frame, [0, 85], [30, -30])}px)`}}>
          {p.imagen ? <Img src={staticFile(p.imagen)} style={{width: '100%', height: '100%', objectFit: 'cover'}} /> : <Arte />}
        </div>
      </div>
      <div style={caja(t, {position: 'absolute', left: 70, right: 70, top: 1180, padding: '34px 44px', borderLeft: `18px solid ${t.ac}`, fontFamily: t.fx, fontWeight: 500, fontSize: 50, lineHeight: 1.25, color: t.fg, minHeight: 200})}>
        {p.bajada.slice(0, n)}
        <span style={{opacity: frame % 12 < 6 ? 1 : 0, color: t.ac}}>|</span>
      </div>
    </Esc>
  );
};

// Lista que se arma línea por línea, con cartel que aparece (como en tu video de referencia)
const Puntos: React.FC<{p: ComicProps}> = ({p}) => {
  const t = useTema();
  const frame = useCurrentFrame();
  const card = pop(frame, 20, 8, 150);
  const items = (p.puntos ?? []).slice(0, 4);
  return (
    <Esc>
      <Fondo />
      <div style={{position: 'absolute', left: 70, top: 150, ...tit(t, 84)}}>Lo esencial</div>
      <div style={caja(t, {position: 'absolute', left: 690, top: 90, width: 320, height: 400, overflow: 'hidden', transform: `scale(${card}) rotate(${6 + (t.giro ?? 0)}deg)`, opacity: card > 0.02 ? 1 : 0})}>
        {p.imagen ? <Img src={staticFile(p.imagen)} style={{width: '100%', height: '100%', objectFit: 'cover'}} /> : <Arte />}
      </div>
      <div style={{position: 'absolute', left: 70, right: 70, top: 560, display: 'flex', flexDirection: 'column', gap: 26}}>
        {items.map((it, i) => {
          const q = pop(frame, 12 + i * 16, 12, 120);
          return (
            <div key={i} style={caja(t, {display: 'flex', alignItems: 'center', gap: 28, padding: '26px 34px', transform: `translateX(${interpolate(q, [0, 1], [-900, 0])}px)`, opacity: q > 0.02 ? 1 : 0})}>
              <div style={{flex: 'none', width: 84, height: 84, borderRadius: t.radio > 30 ? 42 : t.radio, background: t.ac, color: onColor(t.ac), display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: t.ft, fontWeight: t.ftw ?? 400, fontSize: 48 * Math.min(1, (t.esc ?? 1) + 0.2)}}>{i + 1}</div>
              <div style={{fontFamily: t.fx, fontWeight: 500, fontSize: 48, lineHeight: 1.2, color: t.fg}}>{it}</div>
            </div>
          );
        })}
      </div>
    </Esc>
  );
};

const Cierre: React.FC<{p: ComicProps}> = ({p}) => {
  const t = useTema();
  const frame = useCurrentFrame();
  const a = pop(frame, 4, 10, 130);
  const b = pop(frame, 22, 9, 150);
  return (
    <Esc>
      <Fondo />
      <div style={{position: 'absolute', left: 70, right: 70, top: '40%', transform: `translateY(-50%) scale(${interpolate(a, [0, 1], [0.6, 1])})`, opacity: a > 0.02 ? 1 : 0, textAlign: 'center'}}>
        <div style={{fontFamily: t.fx, fontWeight: 500, fontSize: 40, letterSpacing: 6, color: t.fg, opacity: 0.7, textTransform: 'uppercase'}}>Fuente</div>
        <div style={{...tit(t, 78), marginTop: 18}}>{p.fuente}</div>
        <div style={{height: 14, width: 260, background: t.ac, margin: '44px auto 0'}} />
      </div>
      <div style={{position: 'absolute', left: 0, right: 0, top: '62%', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 36}}>
        <div style={{...tit(t, 120), textAlign: 'center'}}>{p.medio}</div>
        <div style={caja(t, {background: t.ac, border: 'none', padding: '14px 44px', transform: `scale(${b * (1 + 0.03 * Math.sin(frame / 4))})`, opacity: b > 0.02 ? 1 : 0})}>
          <span style={{fontFamily: t.fx, fontWeight: 700, fontSize: 50, color: onColor(t.ac), textTransform: 'uppercase', letterSpacing: 3}}>{p.cta || 'Sigue para más'}</span>
        </div>
      </div>
    </Esc>
  );
};

const Cintillo: React.FC<{texto: string}> = ({texto}) => {
  const t = useTema();
  const frame = useCurrentFrame();
  const txt = Array.from({length: 10}).map(() => texto.toUpperCase()).join('   •   ');
  return (
    <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, height: 92, background: t.ac, overflow: 'hidden', display: 'flex', alignItems: 'center'}}>
      <div style={{whiteSpace: 'nowrap', fontFamily: 'Oswald', fontWeight: 700, fontSize: 40, letterSpacing: 3, color: onColor(t.ac), transform: `translateX(${-frame * 7}px)`}}>{txt}</div>
    </div>
  );
};

const Grano: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{opacity: 0.12, mixBlendMode: 'multiply', pointerEvents: 'none'}}>
      <svg width="100%" height="100%">
        <filter id="g">
          <feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves="2" seed={frame % 7} />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="100%" height="100%" filter="url(#g)" />
      </svg>
    </AbsoluteFill>
  );
};

const SEC: Record<string, string> = {slide: 'wipe', wipe: 'slide', flip: 'clock', clock: 'flip', fade: 'slide', iris: 'fade'};
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const pres = (n: string): any =>
  n === 'wipe' ? wipe({direction: 'from-left'})
  : n === 'flip' ? flip()
  : n === 'clock' ? clockWipe({width: W, height: H})
  : n === 'iris' ? iris({width: W, height: H})
  : n === 'fade' ? fade()
  : slide({direction: 'from-right'});

export const escenasDe = (p: ComicProps) => [
  {id: 'gancho', d: 75},
  {id: 'imagen', d: 85},
  ...((p.puntos?.length ?? 0) >= 2 ? [{id: 'puntos', d: 95}] : []),
  {id: 'cierre', d: 65},
];
export const duracionMontaje = (p: ComicProps) => {
  const e = escenasDe(p);
  return e.reduce((s, x) => s + x.d, 0) - (e.length - 1) * TR;
};

export const Montaje: React.FC<ComicProps> = (p) => {
  const t = TEMAS[(p.estilo || '').toLowerCase()] ?? TEMAS['neo-brutalism'];
  const escenas = escenasDe(p);
  const lista = p.transiciones && p.transiciones.length ? p.transiciones : [t.tr, SEC[t.tr], t.tr];
  const hijos: React.ReactElement[] = [];
  escenas.forEach((e, i) => {
    if (i > 0) {
      hijos.push(<TransitionSeries.Transition key={`t${i}`} presentation={pres(lista[(i - 1) % lista.length])} timing={linearTiming({durationInFrames: TR})} />);
    }
    const Comp = {gancho: Gancho, imagen: Imagen, puntos: Puntos, cierre: Cierre}[e.id] as React.FC<{p: ComicProps}>;
    hijos.push(
      <TransitionSeries.Sequence key={e.id} durationInFrames={e.d}>
        <Comp p={p} />
      </TransitionSeries.Sequence>,
    );
  });
  return (
    <TemaCtx.Provider value={t}>
      <AbsoluteFill style={{background: t.bg, overflow: 'hidden'}}>
        <TransitionSeries>{hijos}</TransitionSeries>
        <Cintillo texto={p.cintillo} />
        {t.grano && <Grano />}
        {(t.grano || t.brillo) && <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, transparent 55%, rgba(0,0,0,0.3))', pointerEvents: 'none'}} />}
      </AbsoluteFill>
    </TemaCtx.Provider>
  );
};
