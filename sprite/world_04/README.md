# 월드 4 실내 지형 스프라이트

| 파일 | 배치 |
|---|---|
| `floor_continuous.png` | 구멍 없는 실내 지면. 가로세로 비율을 유지하고 필요하면 가로로 이어 붙인다. |
| `pit_edge_drop_right.png` | 오른쪽으로 떨어지는 바닥. 낙사 구간의 왼편에 둔다. |
| `pit_edge_drop_left.png` | 왼쪽으로 떨어지는 바닥. 낙사 구간의 오른편에 둔다. |
| `pillar_low.png` | 바닥에 놓는 넓은 낮은 단. |
| `pillar_tall.png` | 바닥에 닿는 높은 기둥. 상단을 착지할 수 있는 면으로 사용한다. |
| `rune_portal.png` | 같은 문양을 지닌 두 포탈을 짝으로 배치한다. 받침을 바닥에 맞추고 E 입력으로 상대편에 이동한다. |
| `spatial_rift.png` | 낙하 구간 입구, 천장 출구, 좌우를 잇는 벽면 균열. 벽면에서는 90도 회전한다. |
| `sending_bowl.png` | 별수정을 보내고 받는 그릇. 같은 쌍에는 같은 개수의 별을 표시한다. |
| `star_altar.png` | 각 방의 제단. 위쪽에 필요한 봉인 문양을 표시한다. |
| `rift_wand.png`, `star_prism.png` | 휴대하는 지팡이와 별수정. 맵과 소지품 슬롯에서 같은 이미지를 쓴다. |
| `seal_sun.png`, `seal_moon.png`, `seal_star.png`, `seal_orbit.png` | 봉인과 제단에 새기는 표식. 화면 왼쪽 위에서도 같은 문양으로 원격 작동 상태를 표시한다. |
| `drop_q.png` | 별수정을 든 채 송신 그릇에 접근했을 때 표시하는 Q 키. |
| `astral_archive.jpg` | 별자리 스테인드글라스와 천구의가 있는 서고 배경. 넓은 맵에서는 카메라보다 느리게 이동한다. |

바닥과 기둥은 불투명한 돌의 경계를 기준으로 충돌을 잡는다. 낭떠러지 사이에는 바닥 이미지와 충돌을 넣지 않는다. 꽃과 문양 같은 장식은 착지선으로 사용하지 않는다.

내장 ImageGen으로 보라색 유적 석재와 은은한 문양이 있는 정면형 실내 바닥, 좌우 낭떠러지 블록, 낮고 높은 기둥을 생성했다.

포탈 스프라이트도 내장 ImageGen으로 만들었다. 생성 요청은 다음과 같다.

> 정면 2D 픽셀 아트 게임 스프라이트. 보라색 유적 석재로 세운 작은 원형 포탈 하나, 밝은 청록색 소용돌이와 마름모 룬, 바닥에 닿는 평평한 받침. 투명 배경. 글자나 인물 없음.

<details>
<summary>서고와 마법 장치의 내장 ImageGen 생성 요청</summary>

**제단, 전송대, 지팡이, 별수정**

> Single 2 by 2 evenly spaced game sprite sheet on transparent background, four isolated objects, one centered in each quadrant. Crisp detailed side-view pixel art for a purple magical ruin platformer, carved dark amethyst stone, antique gold inlay, lucid mint and orchid light. Upper left: low wide purple offering bowl with a small floating tilted gold ring and inward flowing pink magical sparks, flat base. Upper right: ornate violet stone altar with three candle prongs and an empty circular astrolabe floating above, flat base. Lower left: one diagonal golden tuning fork wand with two prongs embracing a small glowing turquoise opal, bold silhouette. Lower right: one loose faceted gold-and-rose star prism crystal, distinct diamond silhouette. Balanced generous clear space around each; no text, scenery, labels, grid lines, or cast shadows.

**별빛 서고 배경**

> Wide 16:9 background only for a meticulous hand-painted pixel-art side scrolling 2D platform game. The interior of an underground violet astronomical archive, evenly composed across the width, moody indigo vaults, suspended ivory-gold orreries at several depths, distant lilac stained-glass constellations, soft violet magical fog over a deep abyss. Distinct gothic stone ribbing in silhouette. Rich purple and plum, soft silver light. Reserved contrast and low detail in the lower third where foreground gameplay sprites overlay. Straight-on side view, no walkable foreground floor, no characters, no interface, no text. A mysterious quiet nocturnal room deep within an ancient floating ruin.

**공간 균열**

> Transparent game sprite, one hovering magical horizontal spatial tear viewed from the side, as if a slit in the floor opens into the night sky. Very wide thin ellipse, ratio about 5:1. Broken lavender and pearl stone teeth cradle a bright fuchsia-violet rim and a dark starry central opening, small silver particles stream into the center from above. Hand painted detailed pixel art for a gothic amethyst ruin platform game. Floating isolated effect, no base slab, no floor, no text, no scenery. Readable at 160 by 35 pixels.

</details>
