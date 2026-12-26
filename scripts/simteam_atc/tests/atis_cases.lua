-- Called by ford_atc_test.lua with timings from the release archive.
local test,prepare,L,F,base,vec,final,exchange,recover,checkPreset,durations=...
local testOptions={}
local function setup(...)
  local opts=testOptions
  testOptions={}
  return prepare(opts,...)
end
local function clean(s)
 assert(#s.problems==0,table.concat(s.problems,'; '))
end
local function alpha(s)
 clean(s)
 assert(#s.history==1 and #s.broadcasts==1 and s.atis=='l10n/DEFAULT/NellisAlpha.ogg' and s.atisName=='NELLIS_ALPHA','Alpha missing or extra transmitter')
 assert(s.broadcasts[1].t==1,'Alpha did not start at T+1')
end
test('Alpha only while cold on Nellis ramp',function()
 local s=setup(true,1,2,3,4)
 alpha(s)
 s:run(1800)
 alpha(s)
 assert(#s.weather==0)
end)
local fence,peak,leave=vec(-241841,-52851,5029),vec(-250990,-110767,5029),vec(-232593,-32733,4877)
local nuget,plaza,flex=vec(-298267,-5982,4572),vec(-343758,-4972,4572),vec(-389819,-17700,1219)
local function at(s,t)
 assert(t>=s.t,'clock regression')
 s:run(t-s.t)
end
local function field(s,id)
 return id==F and s.ford or s.lancer
end
local function bravo(s,from,to,instant)
 clean(s)
 assert(#s.history==3 and #s.broadcasts==2,'observed '..#s.broadcasts..' start(s), '..#s.history..' events / '..table.concat(s.log,' / '))
 local a,stop,b=unpack(s.history)
 assert(a.name=='NELLIS_ALPHA' and a.file=='l10n/DEFAULT/NellisAlpha.ogg' and a.t==1,'wrong launch broadcast')
 assert(stop.action=='stop' and stop.name==a.name and stop.t<=b.t,'missed Alpha stop')
 assert(b.name=='NELLIS_BRAVO' and b.file=='l10n/DEFAULT/NellisBravo.ogg' and s.atisName==b.name,'wrong Bravo identity')
 assert(b.t>=from and b.t<=to,'Bravo at '..b.t..', expected '..from..' to '..to)
 assert(b.t-stop.t<=1,'unexpected ATIS silence')
 assert(a.pos.x==b.pos.x and a.pos.z==b.pos.z and a.pos.y==b.pos.y,'moved ATIS location')
 if instant then
  assert(s.thickness==1500 and s.visibility==12875,'instant weather mismatch')
 else
  assert(#s.weather==1,'expected a single haze sequence')
  local w=s.weather[1]
  local first,last=unpack(w.keys)
  assert(#w.keys==2 and first[1]==0 and first[2]==80000 and first[3]==1500,'wrong start weather')
  assert(last[1]>0 and last[2]==12875 and last[3]==1500,'wrong Bravo weather')
  assert(math.abs(w.t+last[1]-b.t)<=2,'haze and Bravo clocks disagree')
 end
end
local function cross(s,u,p,when)
 at(s,when or 800)
 u:move(p or peak,true,165)
 s:run(5)
end
local function readyBravo(s,u,p)
 cross(s,u,p)
 at(s,1199.75);alpha(s)
 at(s,1204);bravo(s,1200,1203)
end
local function checkin(s,id,p)
 local u=field(s,id)
 u:move(p or nuget,true,152)
 s:run(4)
 assert(s:find(id,'^1 check') and s.flags[base[id]+10]==1,'not joined / '..table.concat(s.log,' / '))
end
local function keyed(s,id,command,stem,hz,letter,flag,requireCaption,replay)
 local n,mm=#s.audio,#s.messages
 s:press(id,command)
 s:run(.5)
 local tx=assert(s.audio[n+1],'expected '..stem..', got no call / '..table.concat(s.log,' / '))
 local file='l10n/DEFAULT/'..stem..(letter=='Bravo' and '_Bravo' or '')..'.ogg'
 assert(tx.file==file and tx.hz==hz,'expected '..file..' at '..hz..', got '..tx.file..' on '..tx.hz)
 if hz==279700000 then
  local pt=field(s,id):getPoint()
  assert(pt.x==tx.pos.x and pt.z==tx.pos.z and tx.pos.y==pt.y+200,'Approach relay displaced')
 end
 assert(#s.audio==n+1,'stepped call')
 if requireCaption then
  local ok=false
  for i=mm+1,#s.messages do
   local msg=s.messages[i]
   if msg.id==id and msg.text:lower():find('with '..letter:lower()) then
    assert(not msg.text:lower():find(letter=='Bravo' and 'alpha' or 'bravo'),'mixed ATIS letters')
    ok=true
   end
  end
  assert(ok,'caption missing '..letter..' / '..s.notes[id])
 end
 local len=durations[file]
 assert(len and len>0,'missing clip duration '..file)
 local elapsed=tx.start+len-s.t
 s:run(elapsed-.25)
 if flag and not replay then assert(s.flags[base[id]+flag]~=1,'stage advanced during readback') end
 s:run(1.5)
 if flag then assert(s.flags[base[id]+flag]==1,'readback never completed') end
 clean(s)
end
local function approach(s,id,letter,captions,replay)
 keyed(s,id,replay and 'say again' or '^1',id==L and 'REC_Approach' or 'Ford_Approach',279700000,letter,11,captions,replay)
end
test('No range crossing means both flights receive the original Alpha on an early recovery',function()
 testOptions={captions=true}
 local s=setup(true,2)
 for _,id in ipairs({L,F})do field(s,id):move(flex,true,160) end
 s:run(12)
 for _,id in ipairs({L,F})do checkin(s,id);approach(s,id,'Alpha',true) end
 alpha(s)
end)
test('An empty host, a grounded aircraft in the range box and an outbound flight outside it keep Alpha',function()
 local s=setup(false)
 at(s,1210)
 s.ford=s:join(F,4)
 s.ford:move(peak,false,0)
 s:run(90)
 for _,p in ipairs({vec(-271000,-90000),vec(-204000,-90000),vec(-250000,-141000),vec(-250000,-25000)})do
  s.ford:move(p,true,160)
  s:run(90)
 end
 alpha(s);assert(#s.weather==0)
end)
test('Alpha still needs the visual report outside 10 NM for both flights',function()
 local s=setup(true,1)
 s.lancer:move(flex,true,165)
 s.ford:move(flex,true,165)
 s:run(10)
 for _,id in ipairs({L,F})do
  checkin(s,id)
  approach(s,id,'Alpha')
  field(s,id):move(final(6),true,85);s:run(2)
  assert(not s:find(id,'^2'))
 end
 alpha(s)
end)
local function status(s,id,letter)
 s:press(id,'radio settings and status')
 local msg=s.notes[id]
 assert(msg:find('270.100',1,true) and msg:find('CH 11',1,true) and msg:find('Information '..letter,1,true),'stale status '..msg)
 assert(not msg:lower():find(letter=='Bravo' and 'alpha' or 'bravo'),'incorrect extra letter '..msg)
end
test('At first detection T+1199 the weather is scheduled for just one second',function()
 local s=setup(false,2)
 at(s,1198.75)
 s.ford:move(peak,true,178);at(s,1199.75);alpha(s)
 at(s,1201);bravo(s,1200,1201)
 assert(s.weather[1].keys[2][1]==1)
end)
test('First detection exactly T+1200 uses the late-entry minute rule',function()
 local s=setup(false,1)
 at(s,1199.75)
 s.ford:move(peak,true,178);at(s,1259.75);alpha(s)
 at(s,1261);bravo(s,1260,1261)
 assert(s.weather[1].keys[2][1]==60)
end)
test('A dead or transiently invalid aircraft cannot arm Bravo or block another aircraft',function()
 local s=setup(true,3)
 s.lancer:move(peak,true,145)
 s.wing:move(peak,true,145)
 function s.lancer:getLife()return 0 end
 function s.wing:getPoint()error('intentional invalid unit')end
 at(s,1230);alpha(s)
 s.ford:move(fence,true,161)
 at(s,1294);bravo(s,1290,1294)
end)
test('A missing radio stop function keeps Alpha and the original weather',function()
 testOptions={noStop=true}
 local s=setup(false,4)
 cross(s,s.ford,peak);at(s,1250);alpha(s)
 assert(#s.weather==0)
 checkin(s,F);status(s,F,'Alpha');approach(s,F,'Alpha')
end)
test('A failing weather function retains Alpha and its Approach calls',function()
 testOptions={failWeather=true}
 local s=setup(true)
 cross(s,s.lancer,peak);at(s,1250);alpha(s)
 assert(#s.weather==1)
 checkin(s,L);status(s,L,'Alpha');approach(s,L,'Alpha')
end)
test('If Bravo fails to transmit, Alpha is restarted and haze is cleared',function()
 testOptions={failBravo=true}
 local s=setup(false,3)
 cross(s,s.ford,peak);at(s,1500)
 assert(s.atisName=='NELLIS_ALPHA' and #s.history==3 and #s.broadcasts==2)
 assert(s.history[2].action=='stop' and s.history[2].name=='NELLIS_ALPHA')
 assert(s.atis=='l10n/DEFAULT/NellisAlpha.ogg')
 assert(#s.weather==2 and s.weather[2].keys[1][3]==0)
 checkin(s,F);status(s,F,'Alpha');approach(s,F,'Alpha')
end)
for _,id in ipairs({L,F}) do
 local tag=id==L and 'Lancer' or 'Ford'
 test(tag..' F10 reports Bravo after an Alpha prompt before the user keys Approach',function()
  local s=setup(true,3)
  local u=field(s,id)
  u:move(flex,true,146)
  cross(s,id==L and s.ford or s.lancer)
  at(s,1188);checkin(s,id);status(s,id,'Alpha')
  at(s,1205);bravo(s,1200,1203)
  status(s,id,'Bravo');approach(s,id,'Bravo')
 end)
 test(tag..' Bravo Visual closes inside 4.5 NM and Tower closes inside 3 NM',function()
  local s=id==L and setup(true) or setup(false,2)
  local u=field(s,id)
  readyBravo(s,u,peak)
  checkin(s,id);status(s,id,'Bravo');approach(s,id,'Bravo')
  u:move(final(4.25),true,89);s:run(2);assert(not s:find(id,'^2'))
  u:move(final(4.75),true,89);s:run(2);assert(s:find(id,'^2'))
  exchange(s,id,'Visual',2,12)
  u:move(final(3.25),true,82);s:run(2);assert(s:find(id,'^3'))
  u:move(final(2.75),true,82);s:run(2);assert(not s:find(id,'^3'))
  bravo(s,1200,1203)
 end)
end
test('The launch letter starts over on a fresh server run',function()
 local s=setup(true,3)
 readyBravo(s,s.ford,peak)
 status(s,L,'Bravo')
 local new=setup(true,3)
 status(new,L,'Alpha')
 status(new,F,'Alpha')
 at(new,1250);alpha(new)
end)
for _,v in ipairs({{L,1,fence},{L,2,leave},{F,1,fence},{F,2,peak},{F,3,leave},{F,4,peak}}) do
 local id,slot,p=unpack(v)
 test((id==L and 'Lancer' or 'Ford')..' slot '..slot..' independently triggers Bravo at 1620Z',function()
  local s= id==L and setup(true) or setup(false,slot)
  local u=id==L and (slot==1 and s.lancer or s.wing) or s.ford
  readyBravo(s,u,p)
  u:move(flex,true,145)
  s:run(10)
  u:move(peak,true,155)
  s:run(300)
  bravo(s,1200,1203)
 end)
end
test('First entry T+1190 latches even after range departure before T+1200',function()
 local s=setup(false,3)
 cross(s,s.ford,fence,1190)
 s.ford:move(nuget,true,165)
 at(s,1199.75);alpha(s);at(s,1205);bravo(s,1200,1203)
end)
test('Late first entry starts a 60-second weather transition and retains Alpha until complete',function()
 local s=setup(true)
 cross(s,s.lancer,peak,1690)
 at(s,1749.5);alpha(s)
 at(s,1755);bravo(s,1750,1754)
end)
test('Both flights at once, disconnects, two-hour pause in arrivals and late Ford rejoin retain one Bravo',function()
 local s=setup(true,1,2,3,4)
 at(s,850)
 for _,u in pairs(s.units) do u:move(fence,true,165)end
 s:run(15)
 local leaving={}
 for _,u in pairs(s.units) do table.insert(leaving,u) end
 for _,u in ipairs(leaving) do s:leave(u) end
 at(s,1204);bravo(s,1200,1203)
 s:run(7200)
 s.ford=s:join(F,4,140)
 s.ford:move(plaza,true,150);s:run(6)
 checkin(s,F,plaza);approach(s,F,'Bravo')
 bravo(s,1200,1203);checkPreset(6,279.7);checkPreset(11,270.1)
end)
for _,id in ipairs({L,F}) do
 for _,miles in ipairs({12,6}) do
  test((id==L and 'Lancer' or 'Ford 1-4 only')..' Bravo call, repeat, Visual at '..miles..' NM and Tower on final',function()
   testOptions={captions=true}
   local s=id==L and setup(true) or setup(false,4)
   local u=field(s,id)
   readyBravo(s,u,peak)
   checkin(s,id,miles==12 and nuget or plaza)
   approach(s,id,'Bravo',true);approach(s,id,'Bravo',true,true)
   u:move(final(miles),true,85);s:run(2)
   assert(s:find(id,'^2'),'missing Field in sight at '..miles..' NM')
   exchange(s,id,'Visual',2,12)
   if miles==12 then assert(not s:find(id,'^3'),'premature Tower before 10 NM') end
   u:move(final(5),true,83);s:run(2)
   recover(s,id,id==F and 4 or 1)
   bravo(s,1200,1203)
  end)
 end
end
test('Equal-time Approach requests deconflict before both Bravo readbacks',function()
 local s=setup(true,3)
 s.ford:move(flex,true,165)
 readyBravo(s,s.lancer,fence)
 checkin(s,L);checkin(s,F,plaza)
 local count=#s.audio
 s:press(L,'^1');s:press(F,'^1');s:run(1)
 assert(#s.audio==count+1 and s.audio[#s.audio].file=='l10n/DEFAULT/REC_Approach_Bravo.ogg')
 s:run(durations['l10n/DEFAULT/REC_Approach_Bravo.ogg']+1)
 assert(s.flags[4821]==1 and s.flags[4851]~=1)
 approach(s,F,'Bravo')
 bravo(s,1200,1203)
end)
test('A late Ford departure after Lancer crosses requests Bravo on Delivery and Ground',function()
 testOptions={captions=true}
 local s=setup(true)
 readyBravo(s,s.lancer,fence)
 s.ford=s:join(F,3,143);s:run(3)
 keyed(s,F,'^1','Ford_Delivery',289400000,'Bravo',nil,true)
 exchange(s,F,'startup',2,1)
 s:fire(18,s.ford);s:run(61)
 keyed(s,F,'^3','Ford_Taxi',275800000,'Bravo',2,true)
 bravo(s,1200,1203)
end)
test('A late Lancer departure after Ford crosses uses Bravo for Lancer and Eagle',function()
 testOptions={captions=true}
 local s=setup(false,4)
 readyBravo(s,s.ford,leave)
 s.lancer=s:join(L,1);s.wing=s:join(L,2)
 s:run(60)
 keyed(s,L,'^1','ATC_Delivery',289400000,'Bravo',nil,true)
 exchange(s,L,'startup',2,1)
 s:fire(18,s.lancer);s:run(60)
 local n=#s.audio
 s:press(L,'^3');s:run(3)
 assert(s.eagle and s.flags[4830]==1,'no Eagle on late Lancer taxi')
 assert(s.audio[n+1] and s.audio[n+1].file=='l10n/DEFAULT/EagleGround_Bravo.ogg')
 s:run(durations['l10n/DEFAULT/EagleGround_Bravo.ogg']+1)
 for _,u in ipairs(s.eagle:getUnits())do u:move(vec(-397355,u.point.z),false,5)end
 s:run(durations['l10n/DEFAULT/ATC_Taxi_Bravo.ogg']+5)
 assert(s.flags[4812]==1 and s.flags[4830]==2 and s.audio[n+2].file=='l10n/DEFAULT/ATC_Taxi_Bravo.ogg')
 bravo(s,1200,1203)
end)
test('Alpha is retained for a missing weather API and early return',function()
 testOptions={noWeather=true}
 local s=setup(false,4)
 cross(s,s.ford,peak);at(s,1600);alpha(s)
 checkin(s,F,plaza);approach(s,F,'Alpha')
end)
test('If animation is unavailable but direct setters exist, Bravo uses the matching final weather',function()
 testOptions={instantWeather=true}
 local s=setup(true)
 cross(s,s.lancer,peak);at(s,1205)
 bravo(s,1200,1203,true)
end)
test('An in-progress Alpha check-in finishes once and Say Again picks up the new Bravo',function()
 testOptions={captions=true}
 local s=setup(true,1)
 s.ford:move(flex,true,165)
 cross(s,s.lancer,fence)
 at(s,1191);checkin(s,F);alpha(s)
 approach(s,F,'Alpha',true)
 bravo(s,1200,1203)
 approach(s,F,'Bravo',true,true)
end)
