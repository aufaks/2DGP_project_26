# 월드 3 기계 유적 스프라이트

크레인 조종, 화물 이동, 동력 연결과 보안 장치 퍼즐에 사용할 PNG 원화다. 전경 파일은 투명 배경이며 각 부품을 독립적으로 배치할 수 있다.

| 용도 | 파일 |
|---|---|
| 크레인 | `crane_gantry.png`, `crane_carriage.png`, `crane_grabber.png`, `crane_console.png` |
| 화물 | `freight_crate.png`, `ballast_crate.png`, `battery_cell.png`, `cargo_trolley.png` |
| 동력 | `power_generator.png`, `battery_socket.png`, `junction_cabinet.png`, `hand_crank.png` |
| 지형 | `machinery_floor.png`, `support_column.png`, `lift_deck.png`, `service_catwalk.png` |
| 실내 바닥과 낙사 지형 | `floor_continuous.png`, `pit_edge_drop_right.png`, `pit_edge_drop_left.png` |
| 착지용 기둥 | `pillar_low.png`, `pillar_tall.png` |
| 보안 | `sentry_head.png`, `sentry_mount.png`, `warning_lamp.png`, `beam_emitter.png` |
| 출입구와 연결 | `door_frame.png`, `door_shutter.png`, `pressure_pad.png`, `power_conduit.png` |
| 배경 | `maintenance_bg.png`, `reactor_bg.png` |

크레인 레일은 고정하고, 이동부와 집게는 별도 좌표에서 움직이도록 배치한다. 문틀은 고정하고 셔터를 개별 이미지로 처리한다. 감시 장치의 머리와 받침도 각각 배치한다. 플랫폼은 가로·세로 배율을 동일하게 유지하고, 실제로 보이는 윗선을 착지 경계와 맞춘다. 긴 구간에는 전용 이미지를 사용하거나 끝부분이 자연스럽게 이어지도록 배치한다. 배경은 장치와 위험물이 잘 읽히도록 명암과 대비를 실제 화면에서 확인한다.

내장 ImageGen에 청회색 석재와 금속, 청록 표시등을 쓰는 정면형 2D 기계 유적을 지정했다. 크레인 부품, 화물, 동력 장치, 평면형 발판, 보안 장치, 출입구 부품은 각각 투명 아틀라스로 생성했다. 정비 격납고와 동력실은 플레이 공간을 가리지 않는 16:9 배경으로 별도 생성했다.

실내의 끊김 없는 바닥은 `floor_continuous.png`를 같은 비율로 이어 놓고 착지선 아래를 맵 하단까지 채운다. 낙사 구간은 왼쪽 바닥에 `pit_edge_drop_right.png`, 오른쪽 바닥에 `pit_edge_drop_left.png`를 배치한다. 빈 구간에는 지면 충돌을 두지 않는다. 기둥은 받침을 바닥에 닿게 놓고 상단의 돌 마감선에 착지 높이를 맞춘다.
