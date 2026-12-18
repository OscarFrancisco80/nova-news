
import React from "react";
import {
  AbsoluteFill,
  Audio,
  Composition,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
  CalculateMetadataFunction
} from "remotion";

import {
  VisualEngine,
  Scene
} from "./VisualEngine";

type Credit = {
  escena: number;
  titulo: string;
  autor: string | null;
  licencia: string | null;
  licencia_url: string | null;
  fuente: string | null;
  archivo: string;
  modificaciones: string;
  revision_editorial: string;
};

type Production = {
  title: string;
  fps: number;
  width: number;
  height: number;
  durationInFrames: number;
  scenes: Scene[];
  credits: Credit[];
  sources: string[];
  publicationAuthorized: boolean;
};

type NovaProps = {
  production: Production | null;
};

const CLOSING_FRAMES = 120;

const ProgressBar: React.FC = () => {
  const frame = useCurrentFrame();

  const { durationInFrames } =
    useVideoConfig();

  const progress = Math.min(
    1,
    frame / Math.max(
      1,
      durationInFrames - 1
    )
  );

  return (
    <div style={{
      position: "absolute",
      bottom: 0,
      left: 0,
      height: 5,
      width: `${progress * 100}%`,
      background: "#B9FF46"
    }}/>
  );
};

const Closing: React.FC<{
  production: Production;
}> = ({ production }) => {

  const frame = useCurrentFrame();

  const opacity = Math.min(
    1,
    frame / 20
  );

  return (
    <AbsoluteFill style={{
      background: "#0A100D",
      color: "#FFFFFF",
      fontFamily: "Arial, sans-serif",
      padding: 80,
      opacity
    }}>

      <div style={{
        marginTop: 220,
        display: "flex",
        alignItems: "center",
        gap: 24
      }}>

        <div style={{
          background: "#B9FF46",
          color: "#0A100D",
          width: 105,
          height: 105,
          borderRadius: 18,
          fontSize: 76,
          fontWeight: 900,
          display: "flex",
          alignItems: "center",
          justifyContent: "center"
        }}>
          N
        </div>

        <div style={{
          fontSize: 58,
          fontWeight: 900,
          letterSpacing: 4
        }}>
          NOVA NEWS
        </div>

      </div>

      <div style={{
        marginTop: 65,
        fontSize: 104,
        fontWeight: 900,
        lineHeight: 1.02
      }}>
        Vemos<br/>noticias.
      </div>

      <div style={{
        width: 150,
        height: 7,
        background: "#B9FF46",
        margin: "55px 0"
      }}/>

      <div style={{
        fontSize: 28,
        color: "#B9FF46",
        letterSpacing: 5,
        fontWeight: 700
      }}>
        FUENTES Y RECURSOS
      </div>

      <div style={{
        marginTop: 28,
        fontSize: 29,
        lineHeight: 1.4,
        color: "#DFE6E0",
        overflowWrap: "anywhere"
      }}>

        {production.sources.slice(0, 3)
          .map((source, i) => (
            <div key={i} style={{
              marginBottom: 18
            }}>
              {source}
            </div>
          ))}

        {!production.sources.length && (
          <div>
            Fuentes pendientes de revisión.
          </div>
        )}

      </div>

      <div style={{
        marginTop: 35,
        fontSize: 25,
        color: "#A8B6AC",
        lineHeight: 1.4
      }}>
        {production.credits.length > 0
          ? "Créditos audiovisuales completos en el registro de producción."
          : "Producción con grafismos editoriales."}
      </div>

      <div style={{
        position: "absolute",
        bottom: 260,
        left: 80,
        right: 80,
        fontSize: 26,
        lineHeight: 1.5,
        color: "#A8B6AC"
      }}>

        {production.scenes.some(
          scene => Boolean(scene.audio)
        ) && (
          <div>Narración mediante voz sintética.</div>
        )}

        <div>
          Pendiente de aprobación editorial.
        </div>

      </div>

      <div style={{
        position: "absolute",
        bottom: 110,
        left: 80,
        fontSize: 37,
        color: "#B9FF46",
        fontWeight: 800
      }}>
        novanews.cl
      </div>

    </AbsoluteFill>
  );
};

const NovaStudio: React.FC<NovaProps> =
({ production }) => {

  if (!production) {

    return (
      <AbsoluteFill style={{
        background: "#0A100D",
        color: "#B9FF46",
        alignItems: "center",
        justifyContent: "center",
        fontFamily: "Arial, sans-serif",
        fontSize: 55
      }}>
        NOVA STUDIO 100
      </AbsoluteFill>
    );

  }

  return (
    <AbsoluteFill style={{
      background: "#080C0B"
    }}>

      {production.scenes.map(scene => (

        <Sequence
          key={scene.id}
          from={scene.start}
          durationInFrames={scene.duration}
          name={`Escena ${scene.id} - ${scene.family}`}
        >

          <VisualEngine scene={scene}/>

          {scene.audio && (
            <Audio
              src={staticFile(scene.audio)}
              volume={1}
            />
          )}

        </Sequence>

      ))}

      <Sequence
        from={production.durationInFrames}
        durationInFrames={CLOSING_FRAMES}
        name="Cierre editorial"
      >

        <Closing production={production}/>

      </Sequence>

      <ProgressBar/>

      <div style={{
        position: "absolute",
        right: 30,
        bottom: 25,
        padding: "8px 12px",
        background: "#000000B0",
        color: "#FFFFFF",
        fontFamily: "Arial, sans-serif",
        fontSize: 17,
        letterSpacing: 2
      }}>
        REVISIÓN INTERNA / NO PUBLICAR
      </div>

    </AbsoluteFill>
  );
};

const calculateMetadata:
  CalculateMetadataFunction<NovaProps> =
  async ({ props }) => {

    let production = props.production;

    if (!production) {

      const respuesta = await fetch(
        staticFile("produccion.json")
      );

      if (!respuesta.ok) {
        throw new Error(
          "No se encontro produccion.json"
        );
      }

      production =
        await respuesta.json() as Production;

    }

    if (
      !production.scenes ||
      production.scenes.length === 0
    ) {
      throw new Error(
        "La produccion no contiene escenas"
      );
    }

    let inicio = 0;

    for (const scene of production.scenes) {

      if (
        !Number.isInteger(scene.duration) ||
        scene.duration <= 0 ||
        scene.start !== inicio
      ) {
        throw new Error(
          `Duracion o inicio incorrecto en escena ${scene.id}`
        );
      }

      inicio += scene.duration;

    }

    if (
      inicio !== production.durationInFrames
    ) {
      throw new Error(
        "Duracion total inconsistente"
      );
    }

    if (
      production.width !== 1080 ||
      production.height !== 1920 ||
      production.fps !== 30
    ) {
      throw new Error(
        "Formato audiovisual incompatible"
      );
    }

    return {
      durationInFrames:
        inicio + CLOSING_FRAMES,
      fps: production.fps,
      width: production.width,
      height: production.height,
      props: {
        production
      }
    };
  };

export const NovaRoot: React.FC = () => {

  return (
    <Composition
      id="NovaStudio"
      component={NovaStudio}
      durationInFrames={120}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={{
        production: null
      }}
      calculateMetadata={calculateMetadata}
    />
  );

};
