import React from 'react';
import {Composition} from 'remotion';
import {ComicNews, ComicProps} from './ComicNews';
import {Noticia} from './estilos';
import noticia from '../noticia.json';

export const RemotionRoot: React.FC = () => {
  return (
    <>
    <Composition
      id="Noticia"
      component={Noticia}
      durationInFrames={270}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={noticia as ComicProps}
    />
    <Composition
      id="ComicNews"
      component={ComicNews}
      durationInFrames={270}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={noticia as ComicProps}
    />
    </>
  );
};
