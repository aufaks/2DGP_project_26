const pptxgen = require('pptxgenjs');
const fs = require('fs');
const path = require('path');
const root = __dirname;
const stats = JSON.parse(fs.readFileSync(path.join(root, 'git_stats_data.json'), 'utf8'));
const pptx = new pptxgen();
pptx.layout = 'LAYOUT_WIDE';
pptx.author = '이충원';
pptx.subject = '2D 게임 프로그래밍 3차 발표';
pptx.title = 'RE:PLAY 3차 발표';
pptx.lang = 'ko-KR';
pptx.theme = {headFontFace:'맑은 고딕', bodyFontFace:'맑은 고딕', lang:'ko-KR'};
const C = {navy:'101E38', navy2:'1A2D4C', text:'F3F7FC', muted:'B8C9D9', cyan:'77DDE6', blue:'8AB9E8', line:'49617A'};
function rect(slide,x,y,w,h,fill,extra={}){slide.addShape(pptx.ShapeType.roundRect,{x,y,w,h,rectRadius:0.13,line:{color:fill,transparency:100},fill:{color:fill},radius:0.1,...extra});}
function text(slide,s,x,y,w,h,opt={}){slide.addText(s,{x,y,w,h,fontFace:'맑은 고딕',fontSize:16,color:C.text,margin:0,breakLine:false,fit:'shrink',...opt});}
function head(slide,eyebrow,title,index){
  slide.background={color:C.navy};
  text(slide,eyebrow,0.68,0.43,9,0.25,{fontSize:10.5,bold:true,color:C.cyan,charSpacing:1.1});
  text(slide,title,0.68,0.77,11.8,0.53,{fontSize:27,bold:true});
  slide.addShape(pptx.ShapeType.line,{x:0.68,y:1.45,w:11.98,h:0,line:{color:C.line,width:1}});
  text(slide,'RE:PLAY  ·  3차 프로젝트 발표',0.68,7.16,8,0.18,{fontSize:9,color:C.muted});
  text(slide,String(index).padStart(2,'0'),12.25,7.13,.4,.22,{fontSize:10,color:C.muted,align:'right'});
}
let slide=pptx.addSlide();head(slide,'01   GAME INTRODUCTION','기록한 나와 함께 푸는 퍼즐',1);
text(slide,'RE:PLAY',0.72,1.78,5.1,.66,{fontSize:35,bold:true,color:'FFFFFF',charSpacing:1});
text(slide,'2D 싱글 플레이 협동 퍼즐 플랫폼',0.75,2.47,5.2,.36,{fontSize:15,color:C.cyan,bold:true});
text(slide,'자신의 행동을 기록하고 재생한 분신과\n서로 다른 위치에서 협력해 길을 연다.',0.75,2.98,5.1,.76,{fontSize:19,bold:true,breakLine:false});
rect(slide,.72,4.03,5.04,1.97,C.navy2);
text(slide,'기록  →  재생  →  협력',1.02,4.30,4.4,.34,{fontSize:18,bold:true,color:C.cyan});
text(slide,'분신은 기록한 행동을 한 번 재생한 뒤 사라짐\n움직임과 점프, 상호작용을 기록',1.02,4.84,4.4,.76,{fontSize:14,color:C.text,breakLine:false});
text(slide,'A / D  이동     SPACE  점프     E  상호작용\nI  기록     J  재생     C / Z  저장 · 복구',.78,6.26,5.05,.55,{fontSize:12.5,color:C.muted,breakLine:false});
rect(slide,6.02,1.79,6.62,4.43,'2B425D');
slide.addImage({path:path.join(root,'stage06_capture.png'),x:6.12,y:1.89,w:6.42,h:3.61});
text(slide,'1-6 장면 구성 예시  |  분신의 손잡이 조작으로 발판 이동',6.18,5.71,6.25,.26,{fontSize:11.5,color:C.muted});
text(slide,'2025184021  이충원',6.18,6.28,5,.24,{fontSize:11,color:C.muted});
slide.addNotes('안녕하세요. 혼자서 협동하는 퍼즐 플랫폼 게임 RE:PLAY를 개발한 이충원입니다. 자신의 행동을 기록하면 분신이 그 행동을 재생하고, 플레이어는 분신과 함께 서로 다른 위치에서 퍼즐을 해결합니다. I와 J로 기록과 재생, E로 상호작용합니다.');

slide=pptx.addSlide();head(slide,'02   DEVELOPMENT','Git 개발 통계',2);
const cards=[['시작일',stats.first.replaceAll('-','.' )],['개발 기간',stats.days+'일'],['총 커밋',stats.total+'회']];
cards.forEach((c,i)=>{let x=.7+i*4.03;rect(slide,x,1.72,3.78,1.08,C.navy2);text(slide,c[0],x+.22,1.9,3,.23,{fontSize:12,color:C.muted});text(slide,c[1],x+.22,2.20,3.3,.39,{fontSize:22,bold:true,color:i===2?C.cyan:C.text});});
text(slide,'일별 커밋 수',.73,3.14,4,.32,{fontSize:17,bold:true});
text(slide,'11월 2일 – 11월 30일',9.6,3.19,2.9,.25,{fontSize:11,color:C.muted,align:'right'});
const gx=.93,gy=3.78,gw=11.5,gh=2.25;
[0,2,4,6,8].forEach(n=>{const y=gy+gh-(n/8)*gh;slide.addShape(pptx.ShapeType.line,{x:gx,y,w:gw,h:0,line:{color:C.line,transparency:n===0?20:65,width:.6}});text(slide,String(n),.55,y-.10,.25,.2,{fontSize:9,color:C.muted,align:'right'});});
const bw=.235, step=gw/stats.daily.length;
stats.daily.forEach((d,i)=>{if(!d.count)return;let h=(d.count/8)*gh;slide.addShape(pptx.ShapeType.rect,{x:gx+i*step+.075,y:gy+gh-h,w:bw,h,line:{transparency:100,color:C.cyan},fill:{color:i>=22?'77DDE6':'6D9CC7'}});});
for(const i of [0,6,13,20,28]) {let d=stats.daily[i].date.slice(5).replace('-','.');text(slide,d,gx+i*step-.09,6.14,.60,.22,{fontSize:9,color:C.muted,align:'center'});}
text(slide,'audit.py 보고서 기준 · 2026.11.30 생성 · 시작일과 집계일 포함',.75,6.64,10,.25,{fontSize:10,color:C.muted});
text(slide,'현재 브랜치 기준 · 관찰 기간 29일 · 활동일 20일',.75,6.91,10,.20,{fontSize:9,color:C.muted});
slide.addNotes('audit.py 보고서에 따르면 개발은 11월 2일에 시작했습니다. 11월 30일까지 시작일을 포함해 29일 동안 총 50번 커밋했습니다. 그래프는 날짜별 커밋 수이며, 커밋이 있는 활동일은 20일입니다.');
pptx.writeFile({fileName:path.join(root,'..','REPLAY_3rd_Presentation.pptx')});
