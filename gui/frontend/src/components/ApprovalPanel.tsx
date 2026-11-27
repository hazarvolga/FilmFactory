import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../api';
import type { Approvals } from '../types';

interface Props {
  slug: string;
  /** Gate name as the skill reports it: 'storyboard' or 'tema A'. */
  gate: string;
  title: string;
  notify: (msg: string) => void;
  /** Change this value to make the panel re-read the approval record. */
  refreshKey?: unknown;
  showGrammar?: boolean;
  onChange?: (approvals: Approvals) => void;
}

/**
 * Director approval for one gate, recorded in <film>/onaylar.json through `sinema.py onay`.
 * Renders nothing for films started before sinema-studyo 2.4.0: their gates only warn.
 */
/** Gate messages come from the CLI; drop the command hints in parentheses and say it in plain words. */
export function plainIssue(sorun: string): string {
  if (/tahtasi yok/.test(sorun)) return 'Henuz storyboard paftasi yok. Once kareleri tamamlayip "Pafta olustur" deyin.';
  if (/once niyet onayi/.test(sorun)) return 'Once her planin niyetini onaylayin: karta tiklayin, "Niyeti onayla".';
  if (/keyframe/.test(sorun) && /goz|denetim/.test(sorun)) return 'Once her karede uc maddelik goz denetimini isaretleyin.';
  if (/onay yok|onayi yok/.test(sorun)) return 'Bu adim sizin onayinizi bekliyor: asagiya kendi notunuzu yazip onaylayin.';
  if (/bayat/.test(sorun)) return 'Onaydan sonra icerik degisti; yeniden bakip onaylayin.';
  return sorun.replace(/\s*\('[^)]*\)/g, '').replace(/\s*\("[^)]*\)/g, '');
}

export function ApprovalPanel({ slug, gate, title, notify, refreshKey, showGrammar, onChange }: Props) {
  const [approvals, setApprovals] = useState<Approvals | null>(null);
  const [note, setNote] = useState('');
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      setApprovals(await apiFetch<Approvals>(`/api/projects/${slug}/approvals`));
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Onay durumu okunamadi');
    }
  }, [slug, notify]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  if (!approvals || !approvals.zorunlu) return null;

  const entry = approvals.kapilar.find((k) => k.ad === gate);
  const open = Boolean(entry) && !entry?.sorun;
  const grammar = showGrammar ? approvals.gramer : [];
  const gateKaynak = gate.startsWith('tema ')
    ? approvals.kaynak?.tema?.[gate.slice(5)]
    : approvals.kaynak?.storyboard;
  const isAutoApproved = open && gateKaynak === 'otomatik';

  const handleApprove = async () => {
    setSaving(true);
    try {
      const isTheme = gate.startsWith('tema ');
      const next = await apiFetch<Approvals>(
        `/api/projects/${slug}/approvals/${isTheme ? 'tema' : 'storyboard'}`,
        {
          method: 'POST',
          body: JSON.stringify(isTheme ? { tema: gate.slice(5), note } : { note }),
        },
      );
      setApprovals(next);
      setNote('');
      onChange?.(next);
      notify(`${title}: onay kaydedildi.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Onay kaydedilemedi');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="panel" style={{ marginBottom: 16 }}>
      <div className="panel-title">
        <span>{title}</span>
        <span className="actions-row" style={{ gap: 6 }}>
          {isAutoApproved && <span className="cast-chip oto-badge">Otomatik Onay</span>}
          <span className={`gate-badge ${open ? 'pass' : 'flag'}`}>{open ? 'Onaylı' : 'Onay bekliyor'}</span>
        </span>
      </div>
      {open ? (
        <div className="banner-safe">
          <span>Kapı açık. Onaylanan içerik değişirse onay bayatlar ve yeniden istenir.</span>
        </div>
      ) : (
        <>
          <div className="banner-warn">
            <span title={entry?.sorun}>{entry?.sorun ? plainIssue(entry.sorun) : 'Bu kapı için kayıt bulunamadı.'}</span>
          </div>
          <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
            <input
              className="input-field"
              style={{ flex: 1 }}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Onay notunuz (kayda sizin sözünüzle geçer)"
              aria-label={`${title} onay notu`}
            />
            <button className="btn btn-primary" onClick={handleApprove} disabled={saving || !note.trim()}>
              {saving ? 'Kaydediliyor...' : 'Onayla'}
            </button>
          </div>
        </>
      )}
      {grammar.length > 0 && (
        <div style={{ marginTop: 12 }}>
          <div className="sidebar-label" style={{ marginBottom: 6 }}>
            Yaratici gramer uyarilari ({grammar.length}) · engellemez
          </div>
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12, color: 'var(--text-secondary)' }}>
            {grammar.map((g) => (
              <li key={g} style={{ marginBottom: 4 }}>{g}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
