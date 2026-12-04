import { useCallback, useEffect, useRef, useState, type JSX } from 'react';
import { apiFetch } from '../../api';
import { CekimKuyrukView } from '../../components/CekimKuyrukView';
import type { ProjectState, TelemetryData } from '../../types';
import { EskiUyum } from '../eskiUyum';

interface Props {
  slug: string;
  onDegisti?: () => void;
}

const TELEMETRI_ARALIGI_MS = 10_000;

/**
 * Eski Studio "Çekim ve Gece GPU Kuyruğu" görünümü olduğu gibi (K7.1, K7.2): seed, öncelik, zorla, yalnız SEÇİLDİ,
 * MLX otomatik kapat/aç, master hedefi, bulut çekim, kuyruk durma saati, MLX boşalt, bellek kartı, kapı rozetleri,
 * kurtarma planı. Eski görünüm kendi verisini kendisi okur; proje durumu ve telemetri burada beslenir.
 */
export function CekimEskiKuyruk({ slug, onDegisti }: Props): JSX.Element {
  const [durum, setDurum] = useState<ProjectState | null>(null);
  const [telemetri, setTelemetri] = useState<TelemetryData | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const onDegistiRef = useRef(onDegisti);
  onDegistiRef.current = onDegisti;

  const durumOku = useCallback(() => {
    apiFetch<ProjectState>(`/api/projects/${encodeURIComponent(slug)}/state`).then((d) => setDurum(d?.aspect_specs ? d : null)).catch(() => undefined);
  }, [slug]);

  // Eski görünümün efektleri `notify` kimliğine bağlı: kararlı kalmalı, yoksa her bildirimde yeniden okur.
  const bildir = useCallback(
    (m: string) => {
      setBildirim(m);
      durumOku();
      onDegistiRef.current?.();
    },
    [durumOku],
  );

  useEffect(() => {
    durumOku();
  }, [durumOku]);

  useEffect(() => {
    const oku = () => {
      apiFetch<TelemetryData>('/api/system/telemetry').then((t) => setTelemetri(t?.ram && t.gpu && t.mlx_serve ? t : null)).catch(() => undefined);
    };
    oku();
    const kimlik = window.setInterval(oku, TELEMETRI_ARALIGI_MS);
    return () => window.clearInterval(kimlik);
  }, []);

  return (
    <>
      {bildirim && (
        <div className="uyari-kutu ok-kutu" role="status">
          {bildirim}
        </div>
      )}
      <EskiUyum>
        <CekimKuyrukView
          slug={slug}
          projectState={durum}
          telemetry={telemetri}
          notify={bildir}
        />
      </EskiUyum>
    </>
  );
}
