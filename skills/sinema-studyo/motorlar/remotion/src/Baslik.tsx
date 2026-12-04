import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {KodProps} from './props';

const SANS = 'Helvetica Neue, Arial, sans-serif';

export const Baslik: React.FC<KodProps> = ({baslik, aciklama, etiket, colors}) => {
  const frame = useCurrentFrame();
  const {fps, width, height, durationInFrames} = useVideoConfig();
  const S = Math.min(width / 1920, height / 1080);
  const giris = spring({frame, fps, config: {damping: 200}});
  const cikis = interpolate(frame, [durationInFrames - fps * 0.4, durationInFrames], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return (
    <AbsoluteFill style={{background: colors.bg, alignItems: 'center', justifyContent: 'center', opacity: cikis}}>
      <div style={{color: colors.muted, fontFamily: SANS, fontSize: 22 * S, letterSpacing: 4 * S, marginBottom: 24 * S}}>
        {etiket}
      </div>
      <div
        style={{
          color: colors.fg,
          fontFamily: SANS,
          fontWeight: 700,
          fontSize: 88 * S,
          textAlign: 'center',
          maxWidth: width * 0.8,
          transform: `translateY(${(1 - giris) * 30 * S}px)`,
          opacity: giris,
        }}
      >
        {baslik}
      </div>
      <div style={{width: 180 * S * giris, height: 2 * S, background: colors.accent, margin: `${28 * S}px 0`}} />
      {aciklama ? (
        <div style={{color: colors.muted, fontFamily: SANS, fontSize: 28 * S, maxWidth: width * 0.68, textAlign: 'center'}}>
          {aciklama}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
