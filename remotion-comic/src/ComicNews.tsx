import React from 'react';
import {
  AbsoluteFill,
  Img,
  cancelRender,
  continueRender,
  delayRender,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

export type ComicProps = {
  medio: string;
  etiqueta: string;
  titular: string;
  bajada: string;
  fuente: string;
  cintillo: string;
  imagen?: string;
  estilo?: string;
  puntos?: string[];
  cta?: string;
  transiciones?: string[];
};

const INK = '#14121F';
const YELLOW = '#FFD400';
const RED = '#E5213B';
const BLUE = '#2A56FF';
const PAPER = '#FFFFFF';

// Fuentes libres (licencia OFL) guardadas en public/fonts
const handle = delayRender('Cargando fuentes');
const faces = [
  new FontFace('Bangers', `url(${staticFile('fonts/bangers-latin-400-normal.woff2')})`, {weight: '400'}),
  new FontFace('Oswald', `url(${staticFile('fonts/oswald-latin-500-normal.woff2')})`, {weight: '500'}),
  new FontFace('Oswald', `url(${staticFile('fonts/oswald-latin-700-normal.woff2')})`, {weight: '700'}),
];
Promise.all(faces.map((f) => f.load()))
  .then((loaded) => {
    loaded.forEach((f) => (document.fonts as unknown as {add: (x: FontFace) => void}).add(f));
    continueRender(handle);
  })
  .catch((err) => cancelRender(err));

export const usePop = (start: number, damping = 9, stiffness = 140) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return spring({
    frame: Math.max(0, frame - start),
    fps,
    config: {damping, stiffness, mass: 0.8},
  });
};

const star = (points: number, inner: number) => {
  const pts: string[] = [];
  for (let i = 0; i < points * 2; i++) {
    const r = i % 2 === 0 ? 50 : inner;
    const a = (Math.PI * i) / points - Math.PI / 2;
    pts.push(`${50 + r * Math.cos(a)}% ${50 + r * Math.sin(a)}%`);
  }
  return `polygon(${pts.join(',')})`;
};

const BUILDINGS = [
  {x: 0, w: 130, h: 330},
  {x: 120, w: 160, h: 470},
  {x: 270, w: 120, h: 290},
  {x: 380, w: 180, h: 560},
  {x: 550, w: 140, h: 380},
  {x: 680, w: 150, h: 480},
  {x: 820, w: 92, h: 320},
];

// Ilustración de reemplazo cuando no hay imagen de la noticia
export const Skyline: React.FC = () => (
  <svg viewBox="0 0 912 792" width="100%" height="100%" preserveAspectRatio="xMidYMid slice">
    <rect width="912" height="792" fill="#8FD3FF" />
    <circle cx="700" cy="190" r="110" fill={YELLOW} stroke={INK} strokeWidth="10" />
    {BUILDINGS.map((b, i) => (
      <g key={i}>
        <rect
          x={b.x}
          y={792 - b.h}
          width={b.w}
          height={b.h + 10}
          fill={i % 2 ? '#2B2A4C' : '#3D3B6B'}
          stroke={INK}
          strokeWidth="8"
        />
        {Array.from({length: Math.floor((b.h - 40) / 46)}).map((_, r) =>
          Array.from({length: Math.floor((b.w - 20) / 38)}).map((__, c) => (
            <rect
              key={`${r}-${c}`}
              x={b.x + 14 + c * 38}
              y={792 - b.h + 24 + r * 46}
              width="20"
              height="26"
              fill={(r * 3 + c + i) % 4 === 0 ? YELLOW : '#1B1A33'}
            />
          )),
        )}
      </g>
    ))}
  </svg>
);

const titularSize = (texto: string) => (texto.length <= 40 ? 112 : texto.length <= 70 ? 92 : 74);

export const ComicNews: React.FC<ComicProps> = ({
  medio,
  etiqueta,
  titular,
  bajada,
  fuente,
  cintillo,
  imagen,
}) => {
  const frame = useCurrentFrame();

  // Golpe de pantalla cuando cae el panel
  const decay = frame >= 12 ? Math.max(0, 1 - (frame - 12) / 14) : 0;
  const shakeX = Math.sin(frame * 2.7) * 14 * decay;
  const shakeY = Math.cos(frame * 3.1) * 10 * decay;

  const panel = usePop(8, 11, 120);
  const brand = usePop(4, 12, 130);
  const burst = usePop(20, 7, 150);
  const caption = usePop(36, 14, 110);
  const bubble = usePop(120, 8, 150);
  const zoom = interpolate(frame, [0, 270], [1, 1.12]);

  const words = titular.split(' ');
  const fontSize = titularSize(titular);
  const etiquetaLines = etiqueta.toUpperCase().split(' ');

  const flash = interpolate(frame, [0, 2, 8], [1, 1, 0], {extrapolateRight: 'clamp'});
  const sourceReveal = interpolate(frame, [150, 168], [100, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  const tickerText = Array.from({length: 8}).map(() => cintillo.toUpperCase()).join('   •   ');

  return (
    <AbsoluteFill style={{backgroundColor: BLUE, overflow: 'hidden'}}>
      {/* Semitono amarillo que se desplaza */}
      <AbsoluteFill
        style={{
          backgroundImage: `radial-gradient(circle, ${YELLOW} 0 6px, transparent 7px)`,
          backgroundSize: '48px 48px',
          backgroundPosition: `${frame * 0.6}px ${frame * 0.6}px`,
          opacity: 0.55,
          WebkitMaskImage: 'radial-gradient(ellipse at 50% 45%, transparent 35%, black 95%)',
          maskImage: 'radial-gradient(ellipse at 50% 45%, transparent 35%, black 95%)',
        }}
      />
      {/* Líneas de velocidad */}
      <AbsoluteFill
        style={{
          background: `repeating-conic-gradient(from ${frame * 0.2}deg at 50% 30%, rgba(255,255,255,0.16) 0deg 3deg, transparent 3deg 10deg)`,
        }}
      />

      <AbsoluteFill style={{transform: `translate(${shakeX}px, ${shakeY}px)`}}>
        {/* Nombre del medio */}
        <div
          style={{
            position: 'absolute',
            left: 56,
            top: 64,
            padding: '6px 28px 10px',
            background: PAPER,
            border: `8px solid ${INK}`,
            boxShadow: `8px 8px 0 ${INK}`,
            fontFamily: 'Bangers',
            fontSize: 58,
            letterSpacing: 2,
            color: INK,
            transform: `rotate(-3deg) translateY(${interpolate(brand, [0, 1], [-160, 0])}px)`,
            opacity: brand > 0.01 ? 1 : 0,
          }}
        >
          {medio}
        </div>

        {/* Panel de la imagen */}
        <div
          style={{
            position: 'absolute',
            left: 70,
            top: 200,
            width: 940,
            height: 820,
            boxSizing: 'border-box',
            border: `14px solid ${INK}`,
            background: PAPER,
            boxShadow: `20px 20px 0 ${INK}`,
            overflow: 'hidden',
            transform: `rotate(${interpolate(panel, [0, 1], [-9, -2])}deg) scale(${interpolate(panel, [0, 1], [0.5, 1])})`,
            opacity: panel > 0.01 ? 1 : 0,
          }}
        >
          <div style={{width: '100%', height: '100%', transform: `scale(${zoom})`}}>
            {imagen ? (
              <Img
                src={staticFile(imagen)}
                style={{width: '100%', height: '100%', objectFit: 'cover'}}
              />
            ) : (
              <Skyline />
            )}
          </div>
          <div
            style={{
              position: 'absolute',
              inset: 0,
              backgroundImage: `radial-gradient(circle, ${INK} 0 4px, transparent 5px)`,
              backgroundSize: '26px 26px',
              opacity: 0.22,
              mixBlendMode: 'multiply',
              WebkitMaskImage: 'linear-gradient(to top, black 0%, transparent 70%)',
              maskImage: 'linear-gradient(to top, black 0%, transparent 70%)',
            }}
          />
        </div>

        {/* Estallido de última hora */}
        <div
          style={{
            position: 'absolute',
            left: 690,
            top: 110,
            width: 390,
            height: 390,
            transform: `rotate(${-8 + (burst > 0.99 ? Math.sin(frame / 5) * 3 : 0)}deg) scale(${
              burst * (1 + 0.04 * Math.sin(frame / 4))
            })`,
            opacity: burst > 0.01 ? 1 : 0,
          }}
        >
          <div style={{position: 'absolute', inset: 0, background: INK, clipPath: star(14, 38)}} />
          <div style={{position: 'absolute', inset: 22, background: RED, clipPath: star(14, 38)}} />
          <div
            style={{
              position: 'absolute',
              inset: 0,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              fontFamily: 'Bangers',
              fontSize: 80,
              lineHeight: 0.9,
              color: PAPER,
              WebkitTextStroke: `8px ${INK}`,
              paintOrder: 'stroke fill',
              textAlign: 'center',
            }}
          >
            {etiquetaLines.map((w, i) => (
              <span key={i}>{w}</span>
            ))}
          </div>
        </div>

        {/* Titular y globo de texto */}
        <div
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            top: 1070,
            display: 'flex',
            flexDirection: 'column',
            gap: 64,
          }}
        >
          <div
            style={{
              marginLeft: 50,
              width: 980,
              boxSizing: 'border-box',
              padding: '30px 40px 38px',
              background: YELLOW,
              border: `10px solid ${INK}`,
              boxShadow: `14px 14px 0 ${INK}`,
              transform: `translateX(${interpolate(caption, [0, 1], [-1200, 0])}px) rotate(1.2deg)`,
            }}
          >
            <div
              style={{
                fontFamily: 'Bangers',
                fontSize,
                lineHeight: 1.04,
                letterSpacing: 2,
                color: INK,
                textTransform: 'uppercase',
              }}
            >
              {words.map((w, i) => {
                const p = spring({
                  frame: Math.max(0, frame - (48 + i * 4)),
                  fps: 30,
                  config: {damping: 10, stiffness: 160, mass: 0.7},
                });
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
          </div>

          <div
            style={{
              position: 'relative',
              marginLeft: 90,
              width: 900,
              boxSizing: 'border-box',
              padding: '34px 44px',
              background: PAPER,
              border: `10px solid ${INK}`,
              borderRadius: 70,
              boxShadow: `12px 12px 0 ${INK}`,
              fontFamily: 'Oswald',
              fontWeight: 500,
              fontSize: 46,
              lineHeight: 1.25,
              color: INK,
              transformOrigin: '12% 0%',
              transform: `scale(${bubble})`,
              opacity: bubble > 0.01 ? 1 : 0,
            }}
          >
            <div
              style={{
                position: 'absolute',
                top: -56,
                left: 110,
                width: 0,
                height: 0,
                borderLeft: '36px solid transparent',
                borderRight: '36px solid transparent',
                borderBottom: `56px solid ${INK}`,
              }}
            />
            <div
              style={{
                position: 'absolute',
                top: -36,
                left: 120,
                width: 0,
                height: 0,
                borderLeft: '26px solid transparent',
                borderRight: '26px solid transparent',
                borderBottom: `40px solid ${PAPER}`,
              }}
            />
            {bajada}
          </div>
        </div>

        {/* Fuente */}
        <div
          style={{
            position: 'absolute',
            left: 60,
            bottom: 118,
            padding: '8px 28px',
            background: INK,
            color: PAPER,
            fontFamily: 'Oswald',
            fontWeight: 500,
            fontSize: 36,
            clipPath: `inset(0 ${sourceReveal}% 0 0)`,
          }}
        >
          Fuente: {fuente}
        </div>
      </AbsoluteFill>

      {/* Cintillo inferior */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          bottom: 0,
          height: 96,
          background: INK,
          overflow: 'hidden',
          display: 'flex',
          alignItems: 'center',
        }}
      >
        <div
          style={{
            whiteSpace: 'nowrap',
            fontFamily: 'Oswald',
            fontWeight: 700,
            fontSize: 40,
            letterSpacing: 3,
            color: YELLOW,
            transform: `translateX(${-frame * 7}px)`,
          }}
        >
          {tickerText}
        </div>
      </div>

      {/* Destello inicial */}
      <AbsoluteFill style={{background: PAPER, opacity: flash, pointerEvents: 'none'}} />
    </AbsoluteFill>
  );
};
