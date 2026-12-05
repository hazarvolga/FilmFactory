# Kalite turu, yeni sahne denemesi (2026-12-05)

Sahne örneklerde yok (adil test). Türkçe girdi:
"Reis rıhtımdan gemiye çıkan iskeleye adım atar, ip korkuluğu tutup bir an durur ve omzunun üstünden sise doğru şüpheyle bakar."
Kadraj: medium wide, low angle from the quay, slow lateral truck, 8 sn, 2.39:1.

## A. Kod modeli (Qwen2.5-Coder-14B, L4)
Sorun: eylemi yanlış anlamış ("skiff" yani sandal uydurmuş, gökyüzüne bakıyor; sise ve omzunun üstünden bakış yok).

Continuity lock: character reis: weathered Ottoman sea captain in his fifties, dark wool kaftan with brass clasps, black headwrap, grey-streaked beard, coiled rope over one shoulder; location rihtim: wet stone quay at Galata harbor, a moored dark-hulled Ottoman galleon, a steep wooden gangplank with rope handrail, iron lantern on the hull; time gece_sisli: overcast night, low harbor fog over the water, no moonlight; capture: Shot on a large-format digital cinema camera, natural motion blur, realistic natural light.

Medium-wide shot from a low angle on the wet stone quay, capturing the Ottoman sea captain stepping onto the small skiff moored at the Galata harbor. The 35mm lens at f/8 provides a balanced depth of field: the quay stones and the skiff are sharp in the foreground, the wooden gangplank and rope handrail are clear in the middle ground, and the dark-hulled Ottoman galleon with an iron lantern on the hull is visible in the background, partially obscured by the low harbor fog. The camera is positioned to see the captain's face and the skiff from a slightly elevated viewpoint.

Subject & Action (Ottoman Sea Captain Stepping Onto Skiff): The weathered Ottoman sea captain, in his fifties, wearing a dark wool kaftan with brass clasps, a black headwrap, and a grey-streaked beard, steps onto the small skiff moored at the Galata harbor. He holds the coiled rope over his shoulder with one hand, pausing for a moment to look up at the foggy night sky with a look of uncertainty. His face is partially obscured by the shadow of the lantern, but his eyes are clearly visible, showing a mix of caution and contemplation.

Environment (Galata Harbor at Overcast Night): The wet stone quay is covered in raindrops, creating a slippery surface. The moored dark-hulled Ottoman galleon looms in the background, its iron lantern casting a faint glow through the fog. The steep wooden gangplank with a rope handrail leads up to the ship, and the air is thick with the scent of saltwater and damp earth.

Camera Motion & Dynamics: The camera trucks slowly to the right over one continuous take, following the captain as he steps onto the skiff. The move is smooth and steady, with no shake or abrupt changes in height. End state: The captain has taken a few steps onto the skiff, the rope is still held over his shoulder, and he continues to look up at the foggy night sky with a thoughtful expression. The camera has settled slightly behind him, maintaining the same low angle. Duration: 8 seconds. Aspect ratio 2.39:1, one continuous take.

Lighting & Atmosphere: Overcast night with low harbor fog, casting a soft, grayish light over the scene. The iron lantern on the galleon casts a faint, warm glow through the mist, illuminating the captain's face and the skiff. The overall atmosphere is cool and damp, with no direct moonlight or harsh shadows.

Image Quality: Photorealistic live-action footage with natural high dynamic range. Crisp tactile textures of wet stone, wooden gangplank, rope fibers, and the captain's clothing, with clean highlights in the lantern glow and no halo around the fog. Clean neutral source for a separate color pass: no film grain, no color filter, no LUT look, no color grade.

Avoid / Negative constraints: no people other than the Ottoman sea captain, no modern clothing or accessories, no floating ropes or unintended welding sparks, no clear moonlight, no unrealistic facial expressions, no CGI elements, no watermark, no text, no subtitles, no logos.

## B. Genel model (Qwen3-30B-A3B-Instruct, L40S)
Eylem birebir doğru: iskeleye adım, ip korkuluğu tutma, duraklama, omzunun üstünden sise şüpheli bakış. Ayrıntı Gemini düzeyine yakın.

Continuity lock: character reis: weathered Ottoman sea captain in his fifties, dark wool kaftan with brass clasps, black headwrap, grey-streaked beard, coiled rope over one shoulder; location rihtim: wet stone quay at Galata harbor, a moored dark-hulled Ottoman galleon, a steep wooden gangplank with rope handrail, iron lantern on the hull; time gece_sisli: overcast night, low harbor fog over the water, no moonlight; capture: Shot on a large-format digital cinema camera, natural motion blur, realistic natural light.

Medium wide shot from a low angle on the wet stone quay, the camera positioned just behind the edge of the gangplank, looking up at the sea captain as he steps onto the galleon’s deck. A 50mm lens at f/2.8 provides moderate depth of field: the wet stone tiles in the immediate foreground are sharp, the wooden gangplank and rope handrail are crisp in the midground, and the dark hull of the galleon and the iron lantern on its side remain clearly defined in the background, with the fog softening the distant waterline.

Subject & Action (Ottoman Sea Captain on a Foggy Quay): The Ottoman sea captain, a man in his fifties with a weathered face, grey-streaked beard, and a dark wool kaftan fastened with brass clasps, steps forward from the quay onto the galleon’s deck. His right foot lands firmly on the wooden planks, his left foot still on the gangplank, his body slightly leaning forward in a cautious stance. He grips the frayed rope handrail with his right hand, his knuckles whitening slightly, and pauses mid-step. His head turns slowly over his right shoulder, his gaze fixed into the low, thick fog rolling across the harbor water, eyes narrowed with quiet suspicion.

Environment (Galata Harbor at Night with Fog): A narrow, steep wooden gangplank connects the wet stone quay to the dark-hulled galleon, its surface slick with damp and streaked with salt. The iron lantern on the hull casts a faint, uneven amber glow that barely cuts through the fog, illuminating the rope handrail and the captain’s shadowed hand. The quay stones are cracked and mossy, with water pooling in the grooves, and the fog hangs low, curling around the base of the gangplank and blurring the far edge of the harbor.

Camera Motion & Dynamics: A slow, steady lateral truck to the right over one continuous take, tracking the captain’s movement as he steps onto the ship. The camera remains at knee height, gliding smoothly along the quay’s edge, keeping the gangplank and the captain’s profile in consistent alignment. End state: The captain’s right foot is fully on the galleon’s deck, his left foot still on the gangplank, his body balanced in a half-step. His hand remains on the rope handrail, his head turned over his shoulder, eyes fixed into the fog. The camera has moved to the right, now framing the galleon’s hull and the iron lantern in the background, with the fog still thick and the lantern’s glow barely visible. Duration: 8 seconds. Aspect ratio 2.39:1, one continuous take.

Lighting & Atmosphere: Overcast night with no moonlight. The only light comes from a single iron lantern on the galleon’s hull, casting a weak, uneven amber glow that pools around the rope handrail and the base of the gangplank. The fog absorbs most of the light, creating a dense, low-lying haze that diffuses the glow into a soft, muted halo. The rest of the scene remains in deep shadow, with no visible reflections or highlights on the wet stones.

Image Quality: Photorealistic live-action cinematic footage with natural high dynamic range. Crisp textures of wet stone, frayed rope, coarse wool kaftan, and weathered wood, with clean blacks and no digital noise or compression artifacts. Clean neutral source for a separate color pass: no film grain, no color filter, no LUT look, no color grade.

Avoid / Negative constraints: no modern ship or dock structures, no bright or glowing lanterns, no clear moonlight, no visible water reflections, no other people on the quay or on the galleon, no animated fog movement, no floating rope or handrail, no distorted facial features, no anachronistic clothing, no CGI textures on the wood or stone, no watermark, no text, no subtitles, no logos.
