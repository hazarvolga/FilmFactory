import { useCallback, useEffect, useMemo, useState } from 'react';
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
  /** Onayın tek yazım yeri başka bir adımdaysa (ör. KİLİT 1): panel durumu ve uyarıları gösterir, onay formu yerine bunu söyler. */
  yazmaYeri?: string;
}

/** Gate messages come from the CLI; drop the command hints in parentheses and say it in plain words. */
export function plainIssue(sorun: string): string {
  if (/tahtasi yok/.test(sorun)) return 'Henuz storyboard paftasi yok. Once kareleri tamamlayip "Pafta olustur" deyin.';
  if (/once niyet onayi/.test(sorun)) return 'Once her planin niyetini onaylayin: karta tiklayin, "Niyeti onayla".';
  if (/keyframe/.test(sorun) && /goz|denetim/.test(sorun)) return 'Once her karede uc maddelik goz denetimini isaretleyin.';
  if (/onay yok|onayi yok/.test(sorun)) return 'Bu adim sizin onayinizi bekliyor: asagiya kendi notunuzu yazip onaylayin.';
  if (/bayat/.test(sorun)) return 'Onaydan sonra icerik degisti; yeniden bakip onaylayin.';
  return sorun.replace(/\s*\('[^)]*\)/g, '').replace(/\s*\("[^)]*\)/g, '');
}

function cleanGrammarLine(text: string): string {
  return text
    .replace(/\s*\('[^)]*'\)/g, '')
    .replace(/\s*\("[^)]*"\)/g, '')
    .replace(/\s*\(ses klibin[^)]*\)/gi, '')
    .trim();
}

function groupGrammarWarnings(lines: string[]): { key: string; label: string; items: string[] }[] {
  const map = new Map<string, { key: string; label: string; items: string[] }>();
  for (const raw of lines) {
    const m = raw.match(/^([^:]{2,24}):\s*(.+)$/);
    const rawKey = m ? m[1].trim().toLowerCase() : 'diger';
    const body = cleanGrammarLine(m ? m[2] : raw);
    const label =
      rawKey === 'ses' ? 'Ses'
        : rawKey === 'stres testi' ? 'Stres Testi'
          : rawKey === 'diger' ? 'Diğer'
            : rawKey.charAt(0).toUpperCase() + rawKey.slice(1);
    const bucket = map.get(rawKey) || { key: rawKey, label, items: [] };
    bucket.items.push(body);
    map.set(rawKey, bucket);
  }
  return Array.from(map.values());
}

export function ApprovalPanel({ slug, gate, title, notify, refreshKey, showGrammar, onChange, yazmaYeri }: Props) {
  const [approvals, setApprovals] = useState<Approvals | null>(null);
  const [note, setNote] = useState('');
  const [saving, setSaving] = useState(false);
  const [openGroup, setOpenGroup] = useState<string | null>(null);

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

  const grammar = useMemo(
    () => (approvals?.zorunlu && showGrammar ? approvals.gramer || [] : []),
    [approvals, showGrammar],
  );
  const grammarGroups = useMemo(() => groupGrammarWarnings(grammar), [grammar]);

  if (!approvals || !approvals.zorunlu) return null;

  const entry = approvals.kapilar.find((k) => k.ad === gate);
  const open = Boolean(entry) && !entry?.sorun;
  const gateKaynak = gate.startsWith('tema ')
    ? approvals.kaynak?.tema?.[gate.slice(5)]
    : approvals.kaynak?.storyboard;
  const isAutoApproved = open && gateKaynak === 'otomatik';
  const activeBucket = openGroup ? grammarGroups.find((g) => g.key === openGroup) || null : null;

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
    <div className="panel approval-compact">
      <div className="approval-compact-row">
        <div className="approval-compact-status">
          <strong className="approval-compact-title">{title}</strong>
          {isAutoApproved && <span className="cast-chip oto-badge">Otomatik Onay</span>}
          <span className={`gate-badge ${open ? 'pass' : 'flag'}`}>{open ? 'Onaylı' : 'Onay bekliyor'}</span>
          <span className="approval-compact-msg" title={entry?.sorun}>
            {open
              ? 'Kapı açık (içerik değişirse yeniden istenir).'
              : entry?.sorun
                ? plainIssue(entry.sorun)
                : 'Bu kapı için kayıt bulunamadı.'}
          </span>
        </div>

        {grammarGroups.length > 0 && (
          <div className="approval-grammar-pills" aria-label="Engellemeyen uyarı grupları">
            <span className="approval-grammar-hint" title="Bu uyarılar onay veya çekimi engellemez">
              Uyarılar:
            </span>
            {grammarGroups.map((g) => {
              const active = openGroup === g.key;
              return (
                <button
                  key={g.key}
                  type="button"
                  className={`approval-warn-chip ${active ? 'active' : ''}`}
                  aria-expanded={active}
                  onClick={() => setOpenGroup(active ? null : g.key)}
                >
                  {g.label}: {g.items.length} {active ? '▴' : '▾'}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {!open && yazmaYeri && (
        <p className="hint approval-yazma-yeri">Bu onay {yazmaYeri} adımında verilir; burada yalnız durum ve uyarılar görünür.</p>
      )}
      {!open && !yazmaYeri && (
        <div className="approval-compact-form">
          <input
            className="input-field"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Onay notunuz (kayda sizin sözünüzle geçer)"
            aria-label={`${title} onay notu`}
          />
          <button className="btn btn-sm btn-primary" onClick={handleApprove} disabled={saving || !note.trim()}>
            {saving ? 'Kaydediliyor...' : 'Onayla'}
          </button>
        </div>
      )}

      {activeBucket && (
        <div className="approval-grammar-drawer">
          <div className="approval-grammar-drawer-head">
            <span>
              {activeBucket.label} ({activeBucket.items.length}) · engellemez
            </span>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setOpenGroup(null)}>
              Kapat
            </button>
          </div>
          <ul className="approval-grammar-list">
            {activeBucket.items.map((item, i) => (
              <li key={`${activeBucket.key}-${i}`}>{item}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
