// Post zinciri (Dal F: TSL). Su an yalniz sahne gecisi; bloom/DOF/kontur Gorev 2.1'de.

/**
 * @param {{THREE:object, TSL:object, renderer:object, scene:object, camera:object}} o
 */
export function zincirKur({ TSL, scene, camera }) {
  const gecis = TSL.pass(scene, camera);
  const api = Object.freeze({ bloom() {}, dof() { return { odak() {} }; }, kontur() {} });
  return {
    api,
    cikti: () => gecis.getTextureNode('output'),
    guncelle() {},
  };
}
