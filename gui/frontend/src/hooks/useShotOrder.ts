import { useCallback, useState } from 'react';
import type { DragEvent } from 'react';
import { apiFetch } from '../api';
import type { StoryboardData } from '../types';

export function moveId(order: string[], id: string, targetIndex: number): string[] {
  const without = order.filter((x) => x !== id);
  const at = Math.max(0, Math.min(without.length, targetIndex));
  return [...without.slice(0, at), id, ...without.slice(at)];
}

/** Drag-and-drop and button reordering of shots; saves through PUT /shots/order (ids never change). */
export function useShotOrder(slug: string, data: StoryboardData | null, onData: (d: StoryboardData) => void,
  notify: (m: string) => void) {
  const [dragId, setDragId] = useState<string | null>(null);
  const [dropIndex, setDropIndex] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const order = (data?.shots || []).map((s) => s.id);

  const save = useCallback(async (next: string[], msg: string) => {
    if (next.join() === order.join()) return;
    setSaving(true);
    try {
      onData(await apiFetch<StoryboardData>(`/api/projects/${slug}/shots/order`, {
        method: 'PUT', body: JSON.stringify({ order: next }),
      }));
      notify(msg);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Sira kaydedilemedi');
    } finally {
      setSaving(false);
    }
  }, [slug, order, onData, notify]);

  const undo = useCallback(async () => {
    setSaving(true);
    try {
      onData(await apiFetch<StoryboardData>(`/api/projects/${slug}/shots/order/undo`, { method: 'POST' }));
      notify('Onceki sira geri yuklendi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Sira geri alinamadi');
    } finally {
      setSaving(false);
    }
  }, [slug, onData, notify]);

  const move = (id: string, delta: number) => {
    const i = order.indexOf(id);
    if (i < 0 || i + delta < 0 || i + delta >= order.length) return;
    save(moveId(order, id, i + delta), `${id} ${delta < 0 ? 'one' : 'arkaya'} tasindi.`);
  };

  const cardProps = (id: string, index: number) => ({
    draggable: !saving,
    onDragStart: (e: DragEvent) => {
      setDragId(id);
      e.dataTransfer.effectAllowed = 'move';
      e.dataTransfer.setData('text/plain', id);
    },
    onDragOver: (e: DragEvent<HTMLElement>) => {
      if (!dragId) return;
      e.preventDefault();
      const rect = e.currentTarget.getBoundingClientRect();
      setDropIndex(e.clientX < rect.left + rect.width / 2 ? index : index + 1);
    },
    onDrop: (e: DragEvent) => {
      e.preventDefault();
      if (dragId !== null && dropIndex !== null) {
        const from = order.indexOf(dragId);
        const target = dropIndex > from ? dropIndex - 1 : dropIndex;
        save(moveId(order, dragId, target), `${dragId} yeni yerine tasindi.`);
      }
      setDragId(null);
      setDropIndex(null);
    },
    onDragEnd: () => {
      setDragId(null);
      setDropIndex(null);
    },
  });

  return { dragId, dropIndex, saving, cardProps, move, undo };
}
