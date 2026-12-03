export function kararBileseni(
  karar: string,
): 'sinopsis' | 'master' | 'secim' | 'onay' {
  if (karar === 'sinopsis') return 'sinopsis';
  if (karar === 'master_teslim') return 'master';
  if (
    karar === 'look_oneri' ||
    karar === 'keyframes' ||
    karar === 'cekim' ||
    karar === 'dailies'
  ) {
    return 'secim';
  }
  return 'onay';
}
