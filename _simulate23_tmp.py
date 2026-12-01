from unittest.mock import patch,Mock
from stage_map import StageMap
from stage_progress import stage_path
from main_character import MainCharacter
from echo_character import EchoCharacter
from game_commands import PlayerCommand
with patch('stage_map.load_image',return_value=Mock(w=1024,h=1024)):s=StageMap(stage_path(2,3))
p=MainCharacter(165,41,collision_map=s,sprite_images=(None,)*3);e=EchoCharacter(p.capture_pose(),(),s,(None,)*3,recording=True)
for t in range(600):
 has=s.item_system.owner is e
 if not has:
  move=1 if e.x<1175 else 0;jump=e.grounded and ((165<=e.x<195 and e.y<80) or (1050<=e.x<1090 and e.y<100));pick=e.x>=1125 and e.grounded
 else:
  move=-1;jump=e.grounded and 395<e.x<440 and e.y<80;pick=False
 drop=has and e.x<180
 MainCharacter.update(e,1/60,PlayerCommand(move_x=move,jump_pressed=jump,interact_held=pick,item_drop_pressed=drop));s.update_mechanisms([e])
 if t%60==0: print(t,round(e.x),round(e.y),e.grounded,has,pick,s.item_system.items[0].rect if s.item_system.items else None)
 if drop:print('RETURNED',t,e.x,e.y);break
else: print('FAILED')
