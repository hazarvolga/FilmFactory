# CAPP AI Production & Continuity

## Principle

AI-generated films fail less often from weak individual images than from broken continuity,
unclear action and unplanned editing. Treat generation as production, not prompting.

## 1. Asset hierarchy

Approve assets in this order:

1. Character identity references.
2. Wardrobe states.
3. Location masters and floor logic.
4. Hero props and UI.
5. Look-development frames.
6. Master shots.
7. Coverage.
8. Inserts and recovery shots.

Do not begin close-up coverage before identity and environment are stable.

## 2. Continuity lock paragraph

Create one compact paragraph containing only immutable facts:

- character face, hair, age range and wardrobe;
- location architecture and practical lights;
- time, weather and atmosphere;
- camera, lens family, aspect ratio and grade;
- visual texture.

Repeat it with minimal wording changes across prompts. Put shot-specific action after it.

## 3. One-action rule

A clip should normally contain one dominant physical change. Examples:

Good: “She slowly lowers the photograph and looks toward the empty doorway.”

Risky: “She walks across the room, opens the drawer, finds a photograph, cries, turns toward
an explosion and runs outside.”

Break risky actions into separate shots.

## 4. Start and end states

Define observable clip states:

- Start: pose, gaze, prop position, background activity, camera state.
- End: changed pose, gaze, prop position, background activity, camera state.

This makes clips easier to cut and regenerate.

## 5. Generation order

Recommended order:

1. Establishing and master shots.
2. Medium action coverage.
3. Close-ups and reactions.
4. Inserts.
5. Transitions and atmosphere.
6. Recovery shots.

This exposes continuity problems before expensive hero close-ups are generated.

## 6. Recovery coverage

Always plan neutral footage that can hide discontinuities:

- hands and props;
- screens and documents;
- silhouettes;
- reflections;
- environmental movement;
- reaction close-ups;
- backs of heads / over-shoulders;
- empty-room or location plates;
- sound-led black frames where stylistically valid.

## 7. Failure triage

When a generation fails, identify the layer:

- Identity failure → strengthen face/reference anchors; reduce action.
- Anatomy failure → simplify gesture and framing; use insert or silhouette.
- Camera failure → specify one camera move only.
- Environment drift → repeat location lock and reduce background complexity.
- Wardrobe drift → use explicit garment anchors and reference image.
- Temporal drift → state start/end action and duration.
- Style drift → reinforce capture and grade tokens; remove competing style terms.

Change only the failing layer first.

## 8. Prompt architecture

A production prompt should usually contain:

1. Continuity lock.
2. Shot size and composition.
3. Character or subject state.
4. One dominant action.
5. Camera movement.
6. Lighting and atmosphere.
7. End state.
8. Duration and aspect ratio.
9. Negative constraints when necessary.

Avoid keyword soup and contradictory camera instructions.

## 9. Edit-aware generation

Generate with edit handles. Keep the beginning and end visually stable for roughly half a second
where the engine permits. Avoid placing the only essential action on the first or last frame.

Plan neighboring shots before generation. A shot is not finished merely because it looks good;
it is finished when it cuts successfully.

## 10. Production log

Track:

- shot ID;
- prompt version;
- engine and model version;
- reference assets;
- seed or generation ID where available;
- accepted take;
- continuity issues;
- edit status;
- repair status.

This log is essential for projects longer than a few shots.
