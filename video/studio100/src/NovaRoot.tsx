
import React from "react";
import {
  AbsoluteFill,
  Composition,
  Img,
  Audio,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
  Easing
} from "remotion";

const GREEN = "#B9FF46";
const BLACK = "#080C0B";

const W = 1080;
const H = 1920;
const FPS = 30;

type Scene = {
  image: string;
  title: string;
  subtitle: string;
  label: string;
};

const scenes: Scene[] = [
  {
    image: "foto_1.jpg",
    title: "ENTRE DOS MUNDOS",
    subtitle: "Donde el desierto encuentra el mar.",
    label: "NOVA DOCUMENTA"
  },
  {
    image: "foto_2.jpg",
    title: "MEMORIA VIVA",
    subtitle: "El paisaje también cuenta nuestra historia.",
    label: "TERRITORIO / IDENTIDAD"
  },
  {
    image: "foto_3.jpg",
    title: "OTRA MIRADA",
    subtitle: "Arica, una historia que sigue en movimiento.",
    label: "NOVA / VEMOS NOTICIAS"
  }
];

const clamp = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const
};

const progress = (
  frame: number,
  start: number,
  end: number
) =>
  interpolate(
    frame,
    [start, end],
    [0, 1],
    {
      ...clamp,
      easing: Easing.inOut(Easing.cubic)
    }
  );

const Photo: React.FC<{
  file: string;
  style?: React.CSSProperties;
}> = ({ file, style }) => (
  <Img
    src={staticFile(file)}
    style={{
      width: "100%",
      height: "100%",
      objectFit: "cover",
      ...style
    }}
  />
);

const Brand: React.FC<{
  dark?: boolean;
}> = ({ dark = false }) => (
  <div
    style={{
      position: "absolute",
      top: 90,
      left: 76,
      display: "flex",
      alignItems: "center",
      gap: 18,
      color: dark ? BLACK : "white",
      fontFamily: "Arial, sans-serif",
      fontWeight: 800,
      fontSize: 30,
      letterSpacing: 5
    }}
  >
    <div
      style={{
        width: 65,
        height: 65,
        background: GREEN,
        color: BLACK,
        borderRadius: 12,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontSize: 44,
        letterSpacing: 0
      }}
    >
      N
    </div>
    NOVA NEWS
  </div>
);

const AnimatedTitle: React.FC<{
  text: string;
  size?: number;
  color?: string;
  delay?: number;
}> = ({
  text,
  size = 116,
  color = "white",
  delay = 0
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <div
      style={{
        fontFamily: "Arial, sans-serif",
        fontSize: size,
        fontWeight: 900,
        lineHeight: 0.94,
        letterSpacing: -4,
        color
      }}
    >
      {text.split(" ").map((word, i) => {
        const p = spring({
          frame: frame - delay - i * 7,
          fps,
          config: {
            damping: 19,
            stiffness: 95,
            mass: 0.8
          }
        });

        return (
          <div
            key={`${word}-${i}`}
            style={{ overflow: "hidden" }}
          >
            <div
              style={{
                transform: `translateY(${(1 - p) * 130}%)`,
                opacity: Math.max(0, Math.min(1, p))
              }}
            >
              {word}
            </div>
          </div>
        );
      })}
    </div>
  );
};

const FilmGrain: React.FC = () => {
  const frame = useCurrentFrame();

  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        opacity: 0.045,
        mixBlendMode: "screen"
      }}
    >
      <svg width={W} height={H}>
        <filter id="nova-grain">
          <feTurbulence
            type="fractalNoise"
            baseFrequency="0.85"
            numOctaves={3}
            seed={Math.floor(frame / 3) % 17}
            stitchTiles="stitch"
          />
        </filter>
        <rect
          width="100%"
          height="100%"
          filter="url(#nova-grain)"
        />
      </svg>
    </AbsoluteFill>
  );
};

const CinematicScene: React.FC<{
  scene: Scene;
}> = ({ scene }) => {
  const frame = useCurrentFrame();

  const zoom = interpolate(
    frame,
    [0, 240],
    [1.04, 1.23],
    clamp
  );

  const x = interpolate(
    frame,
    [0, 240],
    [-22, 28],
    clamp
  );

  const reveal = progress(frame, 0, 32);

  return (
    <AbsoluteFill
      style={{
        background: BLACK,
        overflow: "hidden"
      }}
    >
      <AbsoluteFill>
        <Photo
          file={scene.image}
          style={{
            transform: `translateX(${x}px) scale(${zoom})`,
            filter:
              "contrast(1.12) saturate(0.82) sepia(0.08)"
          }}
        />
      </AbsoluteFill>

      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(0,0,0,.45), transparent 32%, transparent 45%, rgba(0,0,0,.92) 100%)"
        }}
      />

      <div
        style={{
          position: "absolute",
          top: 260,
          left: 76,
          width: 3,
          height: 560 * reveal,
          background: GREEN
        }}
      />

      <Brand />

      <div
        style={{
          position: "absolute",
          left: 76,
          right: 76,
          bottom: 260
        }}
      >
        <div
          style={{
            color: GREEN,
            fontSize: 26,
            letterSpacing: 8,
            fontWeight: 700,
            marginBottom: 35,
            opacity: reveal
          }}
        >
          {scene.label}
        </div>

        <AnimatedTitle
          text={scene.title}
          size={132}
          delay={12}
        />

        <div
          style={{
            color: "white",
            fontSize: 42,
            lineHeight: 1.25,
            marginTop: 40,
            opacity: progress(frame, 42, 75),
            transform: `translateY(${30 * (1 - progress(frame, 42, 75))}px)`
          }}
        >
          {scene.subtitle}
        </div>
      </div>

      <FilmGrain />
    </AbsoluteFill>
  );
};

const EditorialScene: React.FC<{
  scene: Scene;
}> = ({ scene }) => {
  const frame = useCurrentFrame();

  const p = progress(frame, 0, 40);

  const rotation = interpolate(
    frame,
    [0, 180],
    [-5, -2],
    clamp
  );

  return (
    <AbsoluteFill
      style={{
        background: "#EEE9DE",
        overflow: "hidden",
        color: BLACK
      }}
    >
      <div
        style={{
          position: "absolute",
          top: 210,
          right: -40,
          fontSize: 290,
          fontWeight: 900,
          color: "#DDD7CA",
          fontFamily: "Georgia, serif"
        }}
      >
        02
      </div>

      <Brand dark />

      <div
        style={{
          position: "absolute",
          left: 125,
          top: 360,
          width: 830,
          height: 930,
          padding: 18,
          background: "white",
          boxShadow: "0 45px 80px rgba(0,0,0,.25)",
          transform: `translateY(${(1 - p) * 160}px) rotate(${rotation}deg)`,
          opacity: p
        }}
      >
        <div
          style={{
            width: "100%",
            height: "100%",
            overflow: "hidden"
          }}
        >
          <Photo
            file={scene.image}
            style={{
              transform: `scale(${1 + frame * 0.0006})`,
              filter: "saturate(.8) contrast(1.05)"
            }}
          />
        </div>
      </div>

      <div
        style={{
          position: "absolute",
          left: 76,
          top: 1340,
          right: 76
        }}
      >
        <div
          style={{
            fontFamily: "Georgia, serif",
            fontSize: 105,
            lineHeight: 0.95,
            fontWeight: 700,
            opacity: progress(frame, 20, 55),
            transform: `translateX(${(1 - progress(frame, 20, 55)) * -100}px)`
          }}
        >
          {scene.title}
        </div>

        <div
          style={{
            width: 180 * progress(frame, 35, 80),
            height: 8,
            background: BLACK,
            marginTop: 30
          }}
        />

        <div
          style={{
            fontFamily: "Georgia, serif",
            fontSize: 39,
            lineHeight: 1.2,
            marginTop: 30,
            opacity: progress(frame, 45, 85)
          }}
        >
          {scene.subtitle}
        </div>
      </div>

      <div
        style={{
          position: "absolute",
          bottom: 100,
          left: 76,
          fontSize: 24,
          letterSpacing: 5
        }}
      >
        {scene.label}
      </div>
    </AbsoluteFill>
  );
};

const CollageScene: React.FC<{
  scene: Scene;
}> = ({ scene }) => {
  const frame = useCurrentFrame();

  const { fps } = useVideoConfig();

  const card = (
    file: string,
    i: number,
    left: number,
    top: number,
    width: number,
    height: number,
    angle: number
  ) => {
    const p = spring({
      frame: frame - i * 12,
      fps,
      config: {
        damping: 17,
        stiffness: 85
      }
    });

    return (
      <div
        key={file}
        style={{
          position: "absolute",
          left,
          top,
          width,
          height,
          padding: 12,
          background: "#F8F6EF",
          boxShadow: "0 35px 70px rgba(0,0,0,.5)",
          transform: `
            translateY(${(1 - p) * 280}px)
            rotate(${angle + (1 - p) * 14}deg)
            scale(${0.85 + p * 0.15})
          `,
          opacity: Math.max(0, Math.min(1, p))
        }}
      >
        <Photo file={file} />
      </div>
    );
  };

  return (
    <AbsoluteFill
      style={{
        background: "#121A16",
        overflow: "hidden"
      }}
    >
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(#ffffff09 1px, transparent 1px), linear-gradient(90deg,#ffffff09 1px,transparent 1px)",
          backgroundSize: "70px 70px",
          transform: `translateY(${frame * 0.25}px)`
        }}
      />

      <div
        style={{
          position: "absolute",
          top: 180,
          left: -50,
          fontSize: 310,
          fontWeight: 900,
          color: "#FFFFFF09"
        }}
      >
        ARICA
      </div>

      {card("foto_1.jpg", 0, 70, 300, 740, 650, -7)}
      {card("foto_2.jpg", 1, 490, 690, 490, 480, 8)}
      {card("foto_3.jpg", 2, 90, 870, 550, 440, -4)}

      <Brand />

      <div
        style={{
          position: "absolute",
          left: 65,
          right: 65,
          bottom: 150,
          background: GREEN,
          padding: "45px 40px",
          transform: `translateY(${(1 - progress(frame, 28, 60)) * 700}px)`,
          boxShadow: "0 25px 65px rgba(0,0,0,.4)"
        }}
      >
        <AnimatedTitle
          text={scene.title}
          size={100}
          color={BLACK}
          delay={45}
        />

        <div
          style={{
            fontSize: 36,
            color: BLACK,
            marginTop: 30,
            opacity: progress(frame, 60, 95)
          }}
        >
          {scene.subtitle}
        </div>
      </div>

      <FilmGrain />
    </AbsoluteFill>
  );
};

const Transition: React.FC = () => {
  const frame = useCurrentFrame();

  const x = interpolate(
    frame,
    [0, 10, 20],
    [-W, 0, W],
    {
      ...clamp,
      easing: Easing.inOut(Easing.cubic)
    }
  );

  return (
    <AbsoluteFill
      style={{
        background: GREEN,
        transform: `translateX(${x}px)`
      }}
    />
  );
};

const NovaStudio: React.FC<{
  narration: boolean;
}> = ({ narration }) => {
  const frame = useCurrentFrame();

  return (
    <AbsoluteFill
      style={{
        background: BLACK,
        fontFamily: "Arial, sans-serif"
      }}
    >
      {narration && (
        <Audio src={staticFile("narracion.wav")} />
      )}

      <Sequence from={0} durationInFrames={240}>
        <CinematicScene scene={scenes[0]} />
      </Sequence>

      <Sequence from={240} durationInFrames={240}>
        <EditorialScene scene={scenes[1]} />
      </Sequence>

      <Sequence from={480} durationInFrames={240}>
        <CollageScene scene={scenes[2]} />
      </Sequence>

      <Sequence from={230} durationInFrames={20}>
        <Transition />
      </Sequence>

      <Sequence from={470} durationInFrames={20}>
        <Transition />
      </Sequence>

      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          width: `${(frame / 719) * 100}%`,
          height: 6,
          background: GREEN
        }}
      />

      <div
        style={{
          position: "absolute",
          bottom: 25,
          right: 35,
          color: "white",
          background: "#000000A0",
          padding: "8px 14px",
          fontSize: 18,
          letterSpacing: 2
        }}
      >
        PRUEBA INTERNA / NO PUBLICAR
      </div>
    </AbsoluteFill>
  );
};

export const NovaRoot: React.FC = () => {
  return (
    <Composition
      id="NovaStudio"
      component={NovaStudio}
      durationInFrames={720}
      fps={FPS}
      width={W}
      height={H}
      defaultProps={{
        narration: false
      }}
    />
  );
};
