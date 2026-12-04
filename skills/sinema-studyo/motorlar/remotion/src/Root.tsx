import React from 'react';
import {CalculateMetadataFunction, Composition} from 'remotion';
import {Baslik} from './Baslik';
import {Jenerik} from './Jenerik';
import {KodProps, ornekProps} from './props';

// Boyut, kare hizi ve sure plan props'undan gelir (21:9 icin 1920x804 dahil).
const olcu: CalculateMetadataFunction<KodProps> = ({props}) => ({
  width: props.width,
  height: props.height,
  fps: props.fps,
  durationInFrames: Math.max(1, Math.round(props.frames)),
});

export const Root: React.FC = () => (
  <>
    <Composition
      id="Baslik"
      component={Baslik}
      defaultProps={ornekProps}
      calculateMetadata={olcu}
      width={1920}
      height={1080}
      fps={24}
      durationInFrames={96}
    />
    <Composition
      id="Jenerik"
      component={Jenerik}
      defaultProps={{...ornekProps, sablon: 'jenerik'}}
      calculateMetadata={olcu}
      width={1920}
      height={1080}
      fps={24}
      durationInFrames={96}
    />
  </>
);
