import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {KodProps} from './props';

const SANS = 'Helvetica Neue, Arial, sans-serif';

// Asagidan yukari kayan jenerik: baslik, ardindan aciklamanin satirlari.
export const Jenerik: React.FC<KodProps> = ({film, baslik, aciklama, colors}) => {
  const frame = useCurrentFrame();
  const {width, height, durationInFrames} = useVideoConfig();
  const S = Math.min(width / 1920, height / 1080);
  const satirlar = aciklama.split(/\n|\s·\s|;\s*/).map((s) => s.trim()).filter(Boolean);
  const y = interpolate(frame, [0, durationInFrames], [height, -height * 0.6], {extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{background: colors.bg, alignItems: 'center', overflow: 'hidden'}}>
      <div style={{transform: `translateY(${y}px)`, textAlign: 'center', fontFamily: SANS}}>
        <div style={{color: colors.accent, fontSize: 30 * S, letterSpacing: 6 * S, marginBottom: 40 * S}}>{film}</div>
        <div style={{color: colors.fg, fontSize: 64 * S, fontWeight: 700, marginBottom: 48 * S}}>{baslik}</div>
        {satirlar.map((s, i) => (
          <div key={i} style={{color: colors.muted, fontSize: 30 * S, lineHeight: 1.7}}>
            {s}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};
