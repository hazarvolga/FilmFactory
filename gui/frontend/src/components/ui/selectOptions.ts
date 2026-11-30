import { Children, Fragment, isValidElement, type ReactNode } from 'react';

export interface SelectOption {
  value: string;
  label: ReactNode;
  disabled?: boolean;
  group?: string;
}

/** ReactNode -> duz metin (type-ahead, title ve erisilebilir ad icin). */
export function nodeText(node: ReactNode): string {
  if (node === null || node === undefined || typeof node === 'boolean') return '';
  if (typeof node === 'string' || typeof node === 'number') return String(node);
  if (Array.isArray(node)) return node.map(nodeText).join('');
  if (isValidElement<{ children?: ReactNode }>(node)) return nodeText(node.props.children);
  return '';
}

interface OptionProps { value?: string | number; disabled?: boolean; children?: ReactNode; label?: string }

/** `<option>` / `<optgroup>` cocuklarini secenek listesine cevirir (Fragment ve diziler duzlestirilir). */
export function parseSelectChildren(children: ReactNode, group?: string, groupDisabled = false): SelectOption[] {
  const out: SelectOption[] = [];
  Children.forEach(children, (child) => {
    if (!isValidElement<OptionProps>(child)) return;
    if (child.type === Fragment) {
      out.push(...parseSelectChildren(child.props.children, group, groupDisabled));
      return;
    }
    if (child.type === 'optgroup') {
      out.push(...parseSelectChildren(child.props.children, child.props.label ?? '', groupDisabled || !!child.props.disabled));
      return;
    }
    if (child.type === 'option') {
      const text = nodeText(child.props.children);
      const value = child.props.value !== undefined ? String(child.props.value) : text;
      out.push({
        value,
        label: child.props.label ?? child.props.children ?? text,
        disabled: groupDisabled || !!child.props.disabled,
        ...(group ? { group } : {}),
      });
    }
  });
  return out;
}
