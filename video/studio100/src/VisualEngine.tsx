
import React from "react";
import {
  AbsoluteFill,
  Img,
  OffthreadVideo,
  staticFile,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
  Easing
} from "remotion";

export type Scene = {
  id: number;
  start: number;
  duration: number;
  family: string;
  style: string;
  title: string;
  narration: string;
  visualDirection: string;
  media: string | null;
  mediaType: string;
  audio: string | null;
  credit: string;
  treatment: {
    layout: string;
    camera: string;
    transition: string;
    typography: string;
    palette: string[];
  };
  editorialReview: string;
};

const W = 1080;
const H = 1920;

const clamp = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const
};

const ease = (
  f: number,
  a: number,
  b: number
) =>
  interpolate(f, [a, b], [0, 1], {
    ...clamp,
    easing: Easing.inOut(Easing.cubic)
  });

const Media: React.FC<{
  scene: Scene;
  style?: React.CSSProperties;
}> = ({ scene, style }) => {
  if (!scene.media) return null;

  const css: React.CSSProperties = {
    width: "100%",
    height: "100%",
    objectFit: "cover",
    ...style
  };

  if (scene.mediaType === "video") {
    return (
      <OffthreadVideo
        src={staticFile(scene.media)}
        muted
        style={css}
      />
    );
  }

  return (
    <Img
      src={staticFile(scene.media)}
      style={css}
    />
  );
};

const Brand: React.FC<{
  color?: string;
}> = ({ color = "white" }) => (
  <div style={{
    position: "absolute",
    top: 76,
    left: 70,
    display: "flex",
    alignItems: "center",
    gap: 16,
    color,
    fontFamily: "Arial, sans-serif",
    fontSize: 25,
    fontWeight: 800,
    letterSpacing: 5,
    zIndex: 20
  }}>
    <div style={{
      background: "#B9FF46",
      color: "#101410",
      width: 54,
      height: 54,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      fontSize: 38,
      borderRadius: 8,
      letterSpacing: 0
    }}>N</div>
    NOVA NEWS
  </div>
);

const Title: React.FC<{
  scene: Scene;
  size?: number;
  color?: string;
  font?: string;
  stagger?: number;
}> = ({
  scene,
  size = 104,
  color = "white",
  font = "Arial, sans-serif",
  stagger = 5
}) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();

  const words = scene.title.split(/\s+/);

  const actualSize = Math.min(
    size,
    scene.title.length > 85 ? 54 :
    scene.title.length > 60 ? 68 :
    scene.title.length > 40 ? 86 : size
  );

  return (
    <div style={{
      display: "flex",
      flexWrap: "wrap",
      gap: "0 20px",
      fontFamily: font,
      fontSize: actualSize,
      fontWeight: 900,
      lineHeight: 1.02,
      letterSpacing: -2,
      color,
      overflowWrap: "anywhere"
    }}>
      {words.map((word, i) => {
        const p = spring({
          frame: Math.max(0, f - i * stagger),
          fps,
          config: {
            damping: 20,
            stiffness: 110
          }
        });

        return (
          <span key={i} style={{
            display: "inline-block",
            opacity: Math.min(1, p),
            transform:
              `translateY(${(1 - p) * 90}px)`
          }}>
            {word}
          </span>
        );
      })}
    </div>
  );
};

const Caption: React.FC<{
  scene: Scene;
}> = ({ scene }) => {
  const f = useCurrentFrame();

  const words = scene.narration
    .trim().split(/\s+/).filter(Boolean);

  const groups: string[][] = [];

  for (let i = 0; i < words.length; i += 5) {
    groups.push(words.slice(i, i + 5));
  }

  if (!groups.length) return null;

  const index = Math.min(
    groups.length - 1,
    Math.floor(
      f / scene.duration * groups.length
    )
  );

  return (
    <div style={{
      position: "absolute",
      bottom: 200,
      left: 75,
      right: 115,
      display: "flex",
      justifyContent: "center",
      zIndex: 30
    }}>
      <div style={{
        background: "#080B0BE8",
        color: "white",
        padding: "20px 30px",
        borderRadius: 10,
        fontSize: 43,
        fontWeight: 700,
        textAlign: "center",
        lineHeight: 1.2
      }}>
        {groups[index].join(" ")}
      </div>
    </div>
  );
};

const Label: React.FC<{
  text: string;
  color: string;
}> = ({ text, color }) => (
  <div style={{
    fontSize: 24,
    fontWeight: 800,
    letterSpacing: 6,
    color,
    marginBottom: 24
  }}>
    {text}
  </div>
);

const Cinema: React.FC<{scene: Scene}> =
({ scene }) => {
  const f = useCurrentFrame();
  const [bg, fg, accent] =
    scene.treatment.palette;

  const p = f / scene.duration;

  return (
    <AbsoluteFill style={{
      background: bg,
      overflow: "hidden"
    }}>
      <AbsoluteFill>
        <Media scene={scene} style={{
          transform:
            `scale(${1.05 + p * .20}) ` +
            `translateX(${p * 30 - 15}px)`,
          filter: "contrast(1.15) saturate(.85)"
        }}/>
      </AbsoluteFill>

      <AbsoluteFill style={{
        background:
          "linear-gradient(180deg,#0005," +
          "transparent 35%,#0002 45%,#000E)"
      }}/>

      <div style={{
        position: "absolute",
        left: 75,
        top: 290,
        height: 480 * ease(f, 0, 40),
        width: 3,
        background: accent
      }}/>

      <Brand/>

      <div style={{
        position: "absolute",
        left: 75,
        right: 85,
        bottom: 420
      }}>
        <Label
          text="NOVA DOCUMENTA"
          color={accent}
        />
        <Title
          scene={scene}
          color={fg}
          size={122}
          font="Georgia, serif"
        />
      </div>
    </AbsoluteFill>
  );
};

const Kinetic: React.FC<{scene: Scene}> =
({ scene }) => {
  const f = useCurrentFrame();
  const [bg, fg, accent] =
    scene.treatment.palette;

  const words = scene.title
    .split(/\s+/).filter(Boolean);

  const index = Math.min(
    words.length - 1,
    Math.floor(
      f / scene.duration * words.length
    )
  );

  const phase =
    (f / scene.duration * words.length) % 1;

  return (
    <AbsoluteFill style={{
      background: bg,
      overflow: "hidden"
    }}>
      <AbsoluteFill style={{
        opacity: .18
      }}>
        <Media scene={scene}/>
      </AbsoluteFill>

      <div style={{
        position: "absolute",
        top: 350,
        left: -100,
        width: 1400,
        height: 380,
        background: accent,
        transform:
          `rotate(-12deg) translateX(${f * 2}px)`
      }}/>

      <Brand/>

      <div style={{
        position: "absolute",
        left: 55,
        right: 65,
        top: 730,
        color: fg,
        fontWeight: 900,
        fontSize: Math.min(
          210,
          1250 / Math.max(
            5,
            words[index]?.length || 5
          )
        ),
        overflowWrap: "anywhere",
        textAlign: "center",
        transform:
          `scale(${1.08 - phase * .08})`
      }}>
        {words[index]?.toUpperCase()}
      </div>

      <div style={{
        position: "absolute",
        left: 80,
        right: 80,
        top: 1110
      }}>
        <Title
          scene={scene}
          size={65}
          color={fg}
        />
      </div>
    </AbsoluteFill>
  );
};

const Spatial: React.FC<{scene: Scene}> =
({ scene }) => {
  const f = useCurrentFrame();
  const [bg, fg, accent] =
    scene.treatment.palette;

  return (
    <AbsoluteFill style={{
      background:
        `radial-gradient(circle,${accent}55,${bg} 70%)`,
      perspective: 1400,
      overflow: "hidden"
    }}>
      <Brand/>

      <div style={{
        position: "absolute",
        left: 140,
        top: 360,
        width: 800,
        height: 800,
        transformStyle: "preserve-3d",
        transform:
          `rotateX(${12 + Math.sin(f / 45) * 8}deg)` +
          ` rotateY(${f * .45}deg)`
      }}>
        {[0, 1, 2, 3].map(i => (
          <div key={i} style={{
            position: "absolute",
            inset: 0,
            border: `3px solid ${accent}`,
            borderRadius: "50%",
            transform:
              `rotateY(${i * 45}deg)`,
            boxShadow: `0 0 45px ${accent}55`
          }}/>
        ))}

        <div style={{
          position: "absolute",
          inset: 130,
          background: `${accent}33`,
          borderRadius: "50%",
          border: `2px solid ${accent}`,
          overflow: "hidden",
          boxShadow: `0 0 90px ${accent}66`
        }}>
          <Media scene={scene}/>
        </div>
      </div>

      <div style={{
        position: "absolute",
        left: 75,
        right: 80,
        top: 1200
      }}>
        <Label
          text="NOVA / CONTEXTO"
          color={accent}
        />
        <Title scene={scene} color={fg}/>
      </div>
    </AbsoluteFill>
  );
};

const Collage: React.FC<{scene: Scene}> =
({ scene }) => {
  const f = useCurrentFrame();
  const [bg, fg, accent] =
    scene.treatment.palette;

  return (
    <AbsoluteFill style={{
      background: bg,
      overflow: "hidden"
    }}>
      <Brand color={fg}/>

      <div style={{
        position: "absolute",
        top: 200,
        left: 70,
        fontSize: 280,
        fontFamily: "Georgia, serif",
        color: `${fg}15`
      }}>
        {String(scene.id).padStart(2, "0")}
      </div>

      {[0, 1, 2].map(i => {
        const p = ease(f, i * 9, i * 9 + 32);

        return (
          <div key={i} style={{
            position: "absolute",
            left: 80 + i * 130,
            top: 350 + i * 145,
            width: 660 - i * 60,
            height: 640 - i * 40,
            background: "#FFFFFF",
            padding: 14,
            boxShadow: "0 30px 55px #0004",
            transform:
              `translateY(${(1 - p) * 300}px)` +
              ` rotate(${[-9, 7, -3][i]}deg)`,
            opacity: p,
            overflow: "hidden"
          }}>
            <Media scene={scene} style={{
              filter:
                i === 1 ? "grayscale(1)" :
                i === 2 ? "sepia(.25)" : "none",
              transform:
                `scale(${1.05 + f * .0005})`
            }}/>
          </div>
        );
      })}

      <div style={{
        position: "absolute",
        left: 65,
        right: 85,
        bottom: 400,
        background: accent,
        padding: 38,
        transform:
          `rotate(-2deg) translateX(${(1-ease(f,20,55))*-1200}px)`
      }}>
        <Title
          scene={scene}
          color="#FFFFFF"
          size={88}
        />
      </div>
    </AbsoluteFill>
  );
};

const Data: React.FC<{scene: Scene}> =
({ scene }) => {
  const f = useCurrentFrame();
  const [bg, fg, accent] =
    scene.treatment.palette;

  // Solo reproduce cifras presentes en el guion.
  // No inventa porcentajes ni valores comparativos.
  const figures = scene.narration.match(
    /\d+(?:[.,]\d+)*\s*%?/g
  ) || [];

  return (
    <AbsoluteFill style={{
      background: bg,
      overflow: "hidden"
    }}>
      <AbsoluteFill style={{
        backgroundImage:
          `linear-gradient(${accent}15 1px,transparent 1px),` +
          `linear-gradient(90deg,${accent}15 1px,transparent 1px)`,
        backgroundSize: "65px 65px"
      }}/>

      <Brand/>

      <div style={{
        position: "absolute",
        left: 80,
        right: 100,
        top: 300
      }}>
        <Label
          text="NOVA / CLAVES"
          color={accent}
        />

        <Title
          scene={scene}
          color={fg}
          size={88}
        />

        <div style={{
          height: 3,
          width: `${ease(f, 0, 45) * 100}%`,
          background: accent,
          margin: "40px 0"
        }}/>

        {figures.slice(0, 3).map((value, i) => (
          <div key={i} style={{
            fontFamily: "monospace",
            fontWeight: 900,
            fontSize: 120,
            color: accent,
            padding: "25px 0",
            opacity: ease(f, i * 15, i * 15 + 30),
            borderBottom: `1px solid ${accent}55`
          }}>
            {value}
          </div>
        ))}

        {!figures.length && scene.media && (
          <div style={{
            height: 540,
            overflow: "hidden",
            border: `2px solid ${accent}`
          }}>
            <Media scene={scene}/>
          </div>
        )}

        {!figures.length && !scene.media && (
          <div style={{
            fontSize: 48,
            color: fg,
            lineHeight: 1.4
          }}>
            {scene.narration}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

const Illustration: React.FC<{scene: Scene}> =
({ scene }) => {
  const f = useCurrentFrame();
  const [bg, fg, accent] =
    scene.treatment.palette;

  return (
    <AbsoluteFill style={{
      background: bg,
      overflow: "hidden"
    }}>
      <AbsoluteFill style={{
        backgroundImage:
          `radial-gradient(${fg}30 2px,transparent 2px)`,
        backgroundSize: "14px 14px"
      }}/>

      <Brand color={fg}/>

      <div style={{
        position: "absolute",
        top: 290,
        left: 70,
        right: 85,
        height: 730,
        background: accent,
        border: `12px solid ${fg}`,
        boxShadow: `20px 20px 0 ${fg}`,
        transform:
          `rotate(-3deg) scale(${.9 + ease(f,0,30)*.1})`,
        overflow: "hidden"
      }}>
        <Media scene={scene} style={{
          filter: "contrast(1.8) saturate(.5)"
        }}/>
      </div>

      <div style={{
        position: "absolute",
        top: 1080,
        left: 90,
        right: 100,
        background: "#FFFFFF",
        border: `8px solid ${fg}`,
        padding: 40,
        boxShadow: `15px 15px 0 ${fg}`
      }}>
        <Title
          scene={scene}
          color={fg}
          size={90}
        />
      </div>
    </AbsoluteFill>
  );
};

const Broadcast: React.FC<{scene: Scene}> =
({ scene }) => {
  const f = useCurrentFrame();
  const [bg, fg, accent] =
    scene.treatment.palette;

  return (
    <AbsoluteFill style={{
      background: bg,
      overflow: "hidden"
    }}>
      <div style={{
        position: "absolute",
        top: 240,
        left: 65,
        right: 65,
        height: 950,
        overflow: "hidden",
        borderBottom: `10px solid ${accent}`
      }}>
        <Media scene={scene}/>
      </div>

      <Brand/>

      <div style={{
        position: "absolute",
        top: 1080,
        left: 0,
        right: 80,
        padding: "40px 65px",
        background: accent,
        transform:
          `translateX(${(1-ease(f,0,30))*-1100}px)`
      }}>
        <Label text="ACTUALIDAD" color="#FFFFFF"/>
        <Title
          scene={scene}
          color="#FFFFFF"
          size={85}
        />
      </div>

      <div style={{
        position: "absolute",
        bottom: 110,
        left: 70,
        color: fg,
        fontSize: 24,
        letterSpacing: 5
      }}>
        INFORMACIÓN / NOVA NEWS
      </div>
    </AbsoluteFill>
  );
};

const Documentary: React.FC<{scene: Scene}> =
({ scene }) => {
  const f = useCurrentFrame();
  const [bg, fg, accent] =
    scene.treatment.palette;

  return (
    <AbsoluteFill style={{
      background: bg,
      overflow: "hidden"
    }}>
      <Brand color={fg}/>

      <div style={{
        position: "absolute",
        left: 100,
        right: 100,
        top: 260,
        height: 900,
        padding: 20,
        background: "#FFFFFF",
        boxShadow: "0 25px 60px #0003",
        transform:
          `rotate(${ -2 + ease(f,0,70)*2 }deg)`
      }}>
        <div style={{
          width: "100%",
          height: "100%",
          overflow: "hidden"
        }}>
          <Media scene={scene} style={{
            filter: "sepia(.25) saturate(.7)",
            transform:
              `scale(${1.03 + f * .0005})`
          }}/>
        </div>
      </div>

      <div style={{
        position: "absolute",
        left: 80,
        right: 90,
        top: 1220
      }}>
        <Label
          text="HISTORIAS / CONTEXTO"
          color={accent}
        />

        <Title
          scene={scene}
          font="Georgia, serif"
          color={fg}
          size={95}
        />
      </div>
    </AbsoluteFill>
  );
};

const Digital: React.FC<{scene: Scene}> =
({ scene }) => {
  const f = useCurrentFrame();
  const [bg, fg, accent] =
    scene.treatment.palette;

  return (
    <AbsoluteFill style={{
      background: bg,
      overflow: "hidden"
    }}>
      <AbsoluteFill>
        <Media scene={scene} style={{
          transform:
            `scale(${1.2 - ease(f,0,20)*.12})`,
          filter: "contrast(1.2) saturate(1.15)"
        }}/>
      </AbsoluteFill>

      <AbsoluteFill style={{
        background:
          "linear-gradient(180deg,#0006," +
          "transparent 30%,#000D 85%)"
      }}/>

      {[0, 1, 2].map(i => (
        <div key={i} style={{
          position: "absolute",
          top: 230 + i * 110,
          left: -350,
          width: 1800,
          height: 25,
          background: accent,
          opacity: .7,
          transform:
            `rotate(-28deg) translateX(${f*5+i*80}px)`
        }}/>
      ))}

      <Brand/>

      <div style={{
        position: "absolute",
        bottom: 420,
        left: 55,
        right: 85,
        transform: "rotate(-3deg)"
      }}>
        <Label text="NOVA / EN MOVIMIENTO" color={accent}/>
        <Title scene={scene} size={125} color={fg}/>
      </div>
    </AbsoluteFill>
  );
};

const Experimental: React.FC<{scene: Scene}> =
({ scene }) => {
  const f = useCurrentFrame();
  const [bg, fg, accent] =
    scene.treatment.palette;

  return (
    <AbsoluteFill style={{
      background: bg,
      overflow: "hidden"
    }}>
      {Array.from({length: 12}, (_, i) => (
        <div key={i} style={{
          position: "absolute",
          top: 380 + i * 23,
          left: 90 + i * 15,
          width: 900 - i * 45,
          height: 900 - i * 45,
          border: `2px solid ${accent}`,
          borderRadius: 90 + i * 20,
          transform:
            `rotate(${f*.25+i*12}deg)`,
          opacity: .12 + i * .045
        }}/>
      ))}

      <div style={{
        position: "absolute",
        top: 510,
        left: 220,
        width: 640,
        height: 640,
        borderRadius: "50%",
        overflow: "hidden",
        boxShadow: `0 0 120px ${accent}77`
      }}>
        <Media scene={scene}/>
      </div>

      <Brand/>

      <div style={{
        position: "absolute",
        left: 70,
        right: 90,
        top: 1210
      }}>
        <Label text="NOVA / PERSPECTIVA" color={accent}/>
        <Title scene={scene} color={fg} size={96}/>
      </div>
    </AbsoluteFill>
  );
};

const FAMILIES: Record<
  string,
  React.FC<{scene: Scene}>
> = {
  cinema: Cinema,
  kinetic: Kinetic,
  "3d": Spatial,
  collage: Collage,
  data: Data,
  illustration: Illustration,
  broadcast: Broadcast,
  documentary: Documentary,
  digital: Digital,
  experimental: Experimental
};

export const VisualEngine: React.FC<{
  scene: Scene;
}> = ({ scene }) => {
  const f = useCurrentFrame();

  const Component =
    FAMILIES[scene.family] || Documentary;

  const opacity = Math.min(
    ease(f, 0, 12),
    1 - ease(
      f,
      Math.max(13, scene.duration - 12),
      scene.duration
    )
  );

  return (
    <AbsoluteFill style={{
      background: "#080C0B",
      overflow: "hidden",
      fontFamily: "Arial, sans-serif"
    }}>
      <AbsoluteFill style={{ opacity }}>
        <Component scene={scene}/>
        <Caption scene={scene}/>

        {scene.credit && (
          <div style={{
            position: "absolute",
            left: 70,
            right: 100,
            bottom: 125,
            color: "#FFFFFF",
            background: "#000000B0",
            fontSize: 18,
            padding: "8px 12px",
            lineHeight: 1.2,
            overflowWrap: "anywhere"
          }}>
            {scene.credit}
          </div>
        )}

        {!scene.media && (
          <div style={{
            position: "absolute",
            bottom: 65,
            left: 70,
            color: "#FFFFFF",
            background: "#000000B0",
            padding: 8,
            fontSize: 18
          }}>
            GRAFISMO EDITORIAL
          </div>
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
