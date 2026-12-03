import type { JSX, ReactNode } from 'react';
import type { OlayAdi, PilotYaniti } from '../api';
import { kararBileseni } from '../kararlar';
import { MasterKarari } from '../kararlar/MasterKarari';
import { OnayKarari } from '../kararlar/OnayKarari';
import { SecimKarari, type SecimKararTuru } from '../kararlar/SecimKarari';
import { SinopsisKarari } from '../kararlar/SinopsisKarari';
import { SagPanel } from './SagPanel';
import { UcKolon } from './UcKolon';
import { YerTutucu } from './YerTutucu';

function KararBileseni({
  slug,
  veri,
  gonderiliyor,
  onGonder,
}: {
  slug: string;
  veri: PilotYaniti;
  gonderiliyor: boolean;
  onGonder: (ad: OlayAdi, veri?: Record<string, unknown>) => void;
}): JSX.Element {
  const { pilot, omurga } = veri;
  const karar = pilot.karar ?? pilot.adim ?? '';
  const tur = kararBileseni(karar);
  const anahtar = `${pilot.karar ?? ''}:${pilot.adim ?? ''}`;
  const kv = veri.karar_verisi ?? {};
  const aktifAdim = omurga.adimlar.find((a) => a.id === pilot.adim);
  const kararVer = (v: Record<string, unknown>) => onGonder('karar_ver', v);

  if (tur === 'sinopsis') {
    return (
      <SinopsisKarari
        key={anahtar}
        veri={{ metin: typeof kv.metin === 'string' ? kv.metin : '' }}
        gonderiliyor={gonderiliyor}
        onKarar={kararVer}
        onYenidenYaz={() => onGonder('geri_sar', { adim: 'sinopsis' })}
      />
    );
  }

  if (tur === 'master') {
    return (
      <MasterKarari
        key={anahtar}
        slug={slug}
        veri={{
          master: typeof kv.master === 'string' ? kv.master : undefined,
          olcum: kv.olcum && typeof kv.olcum === 'object' ? (kv.olcum as Record<string, unknown>) : undefined,
          codecler: Array.isArray(kv.codecler) ? (kv.codecler as string[]) : [],
          boyutlar: Array.isArray(kv.boyutlar) ? (kv.boyutlar as string[]) : [],
        }}
        gonderiliyor={gonderiliyor}
        onKarar={kararVer}
        onKurguyaDon={() => onGonder('geri_sar', { adim: 'kurgu' })}
      />
    );
  }

  if (tur === 'secim') {
    return (
      <SecimKarari
        key={anahtar}
        slug={slug}
        karar={karar as SecimKararTuru}
        veri={kv}
        gonderiliyor={gonderiliyor}
        onKarar={kararVer}
      />
    );
  }

  return (
    <OnayKarari
      key={anahtar}
      karar={karar}
      ad={aktifAdim?.ad ?? karar}
      veri={{ ozet: typeof kv.ozet === 'string' ? kv.ozet : undefined }}
      gonderiliyor={gonderiliyor}
      onKarar={kararVer}
    />
  );
}

/** Bekleyen karar: ortada karar adımının (salt okunur) çalışma alanı, sağ panelde yönetmen kararı. */
export function KararSahnesi({
  slug,
  veri,
  gonderiliyor,
  onGonder,
  calismaAlani,
  onOzetAc,
}: {
  slug: string;
  veri: PilotYaniti;
  gonderiliyor: boolean;
  onGonder: (ad: OlayAdi, veri?: Record<string, unknown>) => void;
  calismaAlani: ReactNode | null;
  onOzetAc: () => void;
}): JSX.Element {
  return (
    <UcKolon
      orta={
        calismaAlani ?? (
          <YerTutucu
            baslik="Bu karar bir ekrana bağlı değil"
            aciklama="Karar sağ panelde. Genel durum için Proje özetine bakın."
            eylem={{ etiket: 'Proje özetine git', onClick: onOzetAc }}
          />
        )
      }
      sag={
        <SagPanel
          baslik="Yönetmen kararı"
          ayrinti={<KararBileseni slug={slug} veri={veri} gonderiliyor={gonderiliyor} onGonder={onGonder} />}
        />
      }
    />
  );
}
