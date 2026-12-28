-- LuaJIT test for the trusted, extracted Syria Carrier Strike build only.
-- Run alongside runmission.lua, runlogic.lua and dcs_stub.lua. Optional arguments
-- supply mission, controller and stub paths for local development.
-- All flight motion and world events are synthetic. No DCS audio device is tested.
local missionFile,script,stub=arg[1] or 'runmission.lua',arg[2] or 'runlogic.lua',arg[3] or 'dcs_stub.lua'
local box={}
setfenv(assert(loadfile(missionFile)),box)()
local M=box.mission
local Sim=dofile(stub)
local f=assert(io.open(script))
local C=assert(loadstring(f:read('*l')..';return C'))()
local P=assert(loadstring(f:read('*l')..';return P'))()
f:close()
local wp
for _,c in pairs(M.coalition.blue.country) do
  for _,g in pairs((c.plane or {}).group or {}) do
    if g.name=='Uzi 1' then wp=g.route.points end
  end
end
assert(wp and wp[15] and wp[15].name=='ROOSEVELT')
local function fresh(seats)
  local input=M
  if seats then local container={};setfenv(assert(loadfile('seats'..seats..'.lua')),container)();input=container.mission end
  local s=Sim:new(input,script)
  s.direct={}
  s.track={}
  s.nextSample=0
  s.env.trigger.action.outSoundForGroup=function(id,path)
    assert(id==s.groups['Uzi 1']:getID(),'wrong playback group')
    assert(path:match('^l10n/DEFAULT/S[%w_]+%.ogg$'),'bad resource '..tostring(path))
    table.insert(s.direct,{t=s.t,file=path})
  end
  s.press=function() error('automatic test cannot issue an F10 command') end
  return s
end
local function count(s,id,n)
  local file='l10n/DEFAULT/'..assert(C[id].asset)
  local total,first=0,nil
  for _,call in ipairs(s.direct) do
    if call.file==file then total=total+1;first=first or call.t end
  end
  assert(total==n,string.format('%s direct requests expected %d, observed %d',id,n,total))
  return first
end
local function checkOverlap(s)
  local lengths={}
  for _,row in pairs(C) do
    if row.asset then lengths['l10n/DEFAULT/'..row.asset]=row.duration end
  end
  local previous=0
  for _,r in ipairs(s.direct) do
    assert(r.t>=previous-.001,'overlap at '..r.file)
    previous=r.t+assert(lengths[r.file],r.file)
  end
end
-- Persist only actual mission output and explicitly labeled simulated inputs.
-- No JSON library required by the LuaJIT runner.
local traces,tracks={},{}
local function quote(v)
  return '"'..tostring(v):gsub('[%z\001-\031\\"]',function(ch)
     if ch=='"' or ch=='\\' then return '\\'..ch end
     return string.format('\\u%04x',ch:byte())
  end)..'"'
end
local function save(key,s)
  if not s.rf then assert(#s.sounds==0,'RF played alongside direct dispatch') end
  checkOverlap(s)
  -- The warning and hot mic are audio only. No occurrence leaks in a
  -- miss, unobserved exit or early abort, and only one ending is valid.
  local seen,t0,ending={},nil,nil
  for _,ev in ipairs(s.timeline) do
    if ev.kind=='flag' and ev.id=='7101' then t0=ev.t end
    if ev.kind=='cue' and ev.id:match('^400') then
      local id=ev.id
      assert(t0 and ev.t>=t0+90-1e-5,key..' early Guard cue '..id)
      assert(not seen[id] and not ending,key..' duplicate or contradictory Guard cue '..id)
      seen[id]=ev.t
      if id:match('^400[D-H]$') then ending=id end
      local row=C[id]
      assert(#row.mhz==1 and row.mhz[1]==(id=='400C' and 255 or 243),id..' wrong frequency')
      if id~='400C' then
        for _,m in ipairs(s.messages) do
          assert(not m.text:find(row.caption,1,true),key..' leaked caption '..id)
        end
      end
    end
  end
  if seen['400'] then
    assert(ending,key..' missing final Guard call')
    assert(C['400A'].duration>=4.99 and math.abs(seen['400B']-seen['400A']-C['400A'].duration)<.01,'open mic seam')
    for _,pair in ipairs({{'400','400A',6},{'400A','400B',0},{'400B','400C',5}}) do
      local a,b,gap=unpack(pair)
      if b~='400C' or seen[b] then
        assert(seen[b] and seen[b]>=seen[a]+C[a].duration+gap-1e-5,key..' premature '..b)
      end
    end
  else assert(not next(seen),key..' reply without warning') end

  local last,idx,rows=0,0,{}
  for _,r in ipairs(s.timeline) do
    assert(r.t>=last);last=r.t
    if r.kind=='cue' then
      idx=idx+1
      local d=assert(s.direct[idx], 'no group audio for '..r.id)
      assert(d.t==r.t and d.file=='l10n/DEFAULT/'..C[r.id].asset, 'dispatch mismatch '..r.id)
      r.text=C[r.id].caption
    end
    rows[#rows+1]=string.format('{"t":%.3f,"kind":%s,"id":%s,"text":%s}',r.t,quote(r.kind),quote(r.id),quote(r.text))
  end
  assert(idx==#s.direct and idx>0, 'wrong logged cue count in '..key)
  traces[#traces+1]=quote(key)..':['..table.concat(rows,',')..']'
  local frames={}
  for _,p in ipairs(s.track) do
    frames[#frames+1]=string.format('[%.3f,%.3f,%.3f,%.3f]',p[1],p[2],p[3],p[4])
  end
  assert(#frames>0, 'no positions '..key)
  tracks[#tracks+1]=quote(key)..':['..table.concat(frames,',')..']'
end
local function result(s,score,allThree)
  local function number(k) return s.env.trigger.misc.getUserFlag(k) end
  assert(number(7221)==score,'expected '..score..' points, got '..number(7221))
  assert(number(7220)==(score>0 and 1 or 0),'recovery mismatch')
  assert(number(7109)==(allThree and 1 or 0),'three trap mismatch')
  local total=40*number(7220)
  for i=1,12 do
    local tier=number(7200+i)
    assert(tier==(score>=40+5*i and 1 or 0),'reward tier '..i)
    total=total+5*tier
  end
  assert(total==score,'inconsistent goal flags')
end
local stands={25,26,27,28,17,20,24,5,9,10,12,14}
local function kills(s,n,weapon)
  for i=1,n do
    local aircraft=s.uzi[1+math.floor((i-1)/4)]
    local target=s.units['Stand '..stands[i]]
    s:event('HIT',aircraft,{target=target,weapon=weapon[i]})
    s:event('KILL',aircraft,{target=target,weapon=weapon[i]})
    s:event('DEAD',target)
  end
  s:act('effects',n..' distinct assigned objects destroyed in the test.')
end
local function trapAll(s,n)
  for i=1,n do
    s:trap(i)
    s:advance(4);result(s,0)
    s:advance(41)
  end
end

-- The complete pass interpolates mission fixes, deck motion, release and trap
-- timestamps. Other cases jump between test points to isolate individual branches.
local ship
for _,c in pairs(M.coalition.blue.country) do
  for _,g in pairs((c.ship or {}).group or {}) do
    if g.name=='Roosevelt' then ship=g.route.points end
  end
end
assert(ship and ship[1] and ship[2] and ship[2].ETA>ship[1].ETA)
local function deck(t)
  local a,b=ship[1],ship[2]
  local k=math.min(1,math.max(0,(t-a.ETA)/(b.ETA-a.ETA)))
  return {x=a.x+(b.x-a.x)*k,y=20,z=a.y+(b.y-a.y)*k}
end
local launchAt={1200,1210,1270}
local recoverAt={5150,5195,5240}
local function flying(s,t)
  s.boat.p=deck(t)
  local i=1
  while i<14 and wp[i+1].ETA<t do i=i+1 end
  for j,u in ipairs(s.uzi) do
    if not u:inAir() then u.p=deck(t)
    else
      local a,b=wp[i],wp[i+1]
      local start=i==1 and launchAt[j] or i==2 and 1800 or a.ETA
      local stop=i==14 and recoverAt[j] or b.ETA
      local dt=stop-start
      local k=math.max(0,math.min(1,(t-start)/dt))
      local origin=i==1 and deck(start) or {x=a.x,y=a.alt,z=a.y}
      local finish=i==14 and deck(stop) or {x=b.x,y=b.alt,z=b.y}
      for _,key in ipairs({'x','y','z'}) do
        local delta=finish[key]-origin[key]
        u.p[key]=origin[key]+k*delta
        u.v[key]=delta/dt
      end
    end
  end
end
local function normal()
  local s=fresh()
  for i=1,3 do s:join(i) end
  local weapon
  for t=1,5300 do
    flying(s,t)
    s:run(t)
    if t==400 then s:move('Overlord 1',P[1],7620) end
    if t==580 then s:move('Arco 1',P[1],3050) end
    if t==905 then s:move('Colt 1',P[2],2500) end
    if t==60 then s:move('Plane Guard',s.boat.p,100) end
    if t==1200 then s:takeoff(1) elseif t==1210 then s:takeoff(2) elseif t==1270 then s:takeoff(3) end
    if t==1250 then
      s:move('Colt 1',P[1],3050);s:move('Arco 1',P[1],3050)
    end
    if t==1749 then s:shot(s.units.Cruiser,'BGM_109B',1) end
    if t==2030 then s:move('Kartal 1',P[4],3500) end
    if t==2200 then s:move('Colt 1',P.cap,9150) end
    if t==3020 then
      s:act('release','Simulated releases by all three Uzi aircraft.')
      weapon={}
      for i=1,12 do weapon[i]=s:shot(s.uzi[math.ceil(i/4)],'GBU_38',3) end
    end
    if t==3052 then
      for i=1,12 do weapon[i].p={x=P[7].x,y=342,z=P[7].z} end
      kills(s,12,weapon)
    end
    if t==3200 then s:move('South',{x=P.rock.x-50*1852,z=P.rock.z},4450,140,20) end
    if t==3300 then s:move('South',{x=P.rock.x-35*1852,z=P.rock.z},4450,140,20) end
    if t==3350 then s.groups.South:destroy() end
    if t==3860 then s:shot(s.units['Dodge 1-1'],'AGM_88',1) end
    if t==4020 and s.flags['7106']==1 then s:shot(s.units['Hill-2'],'SA6',1) end
    if t==5149 then result(s,0) end
    if t==5150 or t==5195 or t==5240 then s:trap(1+(t-5150)/45) end
  end
  result(s,100,true)
  save('normal',s)
  local trace={}
  for _,call in ipairs(s.direct) do trace[#trace+1]=string.format('%s@%.1f',call.file:match('/S(.-)%.ogg'),call.t) end
  print('Group playback '..table.concat(trace,' '))
  assert(#s.sounds==0,'unexpected additional RF transmissions in group mode')
  checkOverlap(s)
  local seen,cued={},0
  for _,record in ipairs(s.trace) do
    local id=record.text and record.text:match('cue ([%w_]+)')
    if id and C[id] then
      assert(not seen[id],'duplicate cue '..id)
      seen[id]=record.t
      cued=cued+1
    end
  end
  local observed={}
  for _,call in ipairs(s.direct) do observed[call.file]=true end
  local expected={}
  for _,cue in pairs(C) do
    if cue.asset then expected['l10n/DEFAULT/'..cue.asset]=true end
  end
  local assets,missing=0,{}
  for file in pairs(expected) do
    assets=assets+1
    if not observed[file] then missing[#missing+1]=file end
  end

  local previous=0
  for _,id in ipairs({'105_101','105_102','105_103','110','202','204','206','208','212','302','309','311','501','503','505','602'}) do
    local t=count(s,id,1)
    assert(t>previous,'sequence error at '..id)
    if id=='208' then assert(t>=1800,'PUSH before 0610') end
    if id=='602' then assert(t>=5245,'completion before all traps') end
    previous=t
  end
  assert(s.flags['7109']==1 and s.flags['7101']==1,'missing recovery or impact state')
  print('PASS three occupied slots from deck to recovery with no menu input and no overlapping requests')
  for _,id in ipairs({'100','101','102','103','111','112','206A','214','215','400','401','404','405','406','411A','412','413A','413C'}) do
    count(s,id,1)
  end
  assert(s.flags['7103']==1 and count(s,'404',1)>=3204,'automatic declaration missing or premature')
  count(s,'213',3) -- picture clean is reused at two route checks and after South exits
  for _,id in ipairs({'091','092','093','094','209','210','506','507','508','602','400A','400B','400C','400F'}) do assert(seen[id],'missing new cue '..id) end
  assert(cued==59 and assets-#missing==57, ('unexpected mixed coverage %d %d'):format(cued,assets))
  print(('PASS all %d full-score cue IDs logged exactly once'):format(cued))
  print(('PASS %d full-score assets via %d group playback calls, including world events, automatic declaration and shared-file replays'):format(assets-#missing,#s.direct))
end
normal()
local s=fresh()
s:run(1000)
assert(#s.direct==0 and #s.sounds==0,'empty server playback')
s:join(2);s:run(1050);s:takeoff(2);s:advance(60)
count(s,'105_102',1);count(s,'105_101',0);count(s,'105_103',0)
s:leave(2);s:advance(15);s:join(2);s:advance(10);s:takeoff(2);s:advance(60)
count(s,'105_102',1)
print('PASS fresh restart, empty server, wing-only late join and reconnect without duplicate departure')

-- Independent post-launch paths. Only abort and replay exercise an F10 request.
local function outbound()
  local r=fresh()
  for i=1,3 do r:join(i) end
  r:run(1200)
  for i=1,3 do r:takeoff(i) end
  r:move('Uzi 1',P[1],7620,0,190)
  r:run(1860)
  for _,id in ipairs({'105_101','105_102','105_103','110','202','204','206','208'}) do count(r,id,1) end
  r:move('Uzi 1',P[4],7620,0,190)
  r:advance(60)
  count(r,'212',1)
  return r
end
local function noStrike(r)
  for _,id in ipairs({'309','311','400','404','405','406'}) do count(r,id,0) end
  assert((not r.activations.South or r:said('Dry pass')) and r.env.trigger.misc.getUserFlag(7101)==0 and r.env.trigger.misc.getUserFlag(7111)==0)
  checkOverlap(r)
end
local function returning(r,abort)
  r:move('Uzi 1',P[9],7620,0,-190)
  r:advance(90)
  r:move('Uzi 1',P[12],6096,0,-190)
  r:advance(160)
  count(r,'501',abort and 0 or 1)
  assert(count(r,'503',1)<count(r,'505',1),'return calls out of order')
end
do
  local r=outbound()
  r:move('Uzi 1',P[7],6096,0,190)
  r:advance(55)
  count(r,'302',1)
  returning(r,false)
  noStrike(r)
  assert(r.env.trigger.misc.getUserFlag(7110)==0)
  trapAll(r,3);result(r,40,true);save('miss',r)
  print('PASS simultaneous launches, skipped fixes, no release and automatic return without fabricated impact')
end
do
  local r=outbound()
  local confirm=Sim.press(r,'ALAMO .*abort')
  assert(r.env.trigger.misc.getUserFlag(7110)==0)
  Sim.press(r,'Confirm ALAMO')
  confirm()
  assert(r.flags['7110']==1)
  r:move('Uzi 1',P[7],6096,0,190)
  r:shot(r.uzi[1],'GBU_38',3,{x=P[7].x,y=340,z=P[7].z})
  r:advance(180)
  count(r,'302',0)
  returning(r,true)
  noStrike(r)
  print('PASS confirmed ALAMO suppresses strike timeline, retains Red Crown and Strike recovery')
end
do
  local r=outbound()
  r:move('Uzi 1',P[6],6096,0,190)
  r:advance(20)
  count(r,'302',1)
  Sim.press(r,'Say again')
  r:advance(30)
  count(r,'302',2)
  r:move('Uzi 1',P[7],6096,0,190)
  r:shot(r.uzi[3],'GBU_38',3,{x=P[7].x,y=340,z=P[7].z})
  r:advance(160)
  r:move('South',{x=P.rock.x-49*1852,z=P.rock.z},4400,120,0)
  r:advance(3)
  Sim.press(r,'ALAMO .*abort')
  Sim.press(r,'Confirm ALAMO')
  r:advance(75)
  assert(r.flags['7110']==1 and r.env.trigger.misc.getUserFlag(7103)==0)
  count(r,'404',0);count(r,'405',0);count(r,'406',0)
  returning(r,true)
  checkOverlap(r)
  print('PASS replay is isolated and abort before declaration cancels pending reply and follow-ups')
end

-- Mutations of pilot timing, occupancy and state. Input times are synthetic.
local function join(n)
  local r=fresh()
  for i=1,n do r:join(i) end
  return r
end
local function launch(s,n)
  for i=1,n do s:takeoff(i) end
end
local function abort(s)
  local stale=Sim.press(s,'ALAMO .*abort')
  assert(s.env.trigger.misc.getUserFlag(7110)==0)
  local confirm=Sim.press(s,'Confirm ALAMO')
  stale();confirm()
  assert(s.flags['7110']==1)
end
local function noClock(s)
  for _,id in ipairs({'101','102','206A','208'}) do count(s,id,0) end
  assert(not s:said('06:10%s*/%s*PUSH'),'PUSH without eligible flight')
  assert(#s.groups.Cruiser.c.tasks==0,'cruiser tasked despite invalid push')
end
local function approach(s)
  s:move('Uzi 1',P[6],6096,0,190);s:advance(40)
  s:move('Uzi 1',P[7],6096,0,190);s:advance(15)
end
local function effects(s,n,wait)
  local weapons={}
  for i=1,n do weapons[i]=s:shot(s.uzi[math.ceil(i/4)],'GBU_38',3) end
  s:advance(10)
  kills(s,n,weapons)
  s:advance(wait or 90)
  result(s,0)
end
local function dryPass(s,n)
  s:move('Uzi 1',P[4],7620,0,190);s:advance(60)
  approach(s);returning(s,false)
  trapAll(s,n);result(s,40,n==3);noStrike(s)
end
do
  local r=join(3);r:run(1200);launch(r,3)
  r:move('Uzi 1',P[1],7620,0,190)
  r:run(1350);abort(r)
  r:move('Uzi 1',P[1],7620,0,-190)
  r:run(1820)
  noClock(r)
  assert(count(r,'503',1)<count(r,'505',1))
  trapAll(r,3);count(r,'512',0);result(r,40,true)
  save('abort',r)
  print('PASS ALAMO at 06:02:30 suppresses delayed PUSH, cruiser and congratulation. Recovery earns 40.')
end
do
  local r=join(3);r:run(1920);result(r,0);noClock(r)
  assert(r:said('Window missed'),'missing late-deck guidance')
  launch(r,3);r:advance(135);noClock(r)
  r:move('Uzi 1',P[1],7620,0,160);r:advance(90)
  assert(count(r,'208',1)>=2055,'release before rendezvous')
  dryPass(r,3);save('delayed',r)
  print('PASS delay on deck gives missed-window guidance. Late launch unlocks at the fix only.')
end
do
  local r=join(0);r:run(1980);noClock(r)
  assert(#r.direct==0)
  r:join(1);r:join(2);r:advance(70);noClock(r)
  count(r,'100',0);count(r,'103',0)
  launch(r,2);r:advance(100);noClock(r)
  r:move('Uzi 1',P[2],7620,0,180);r:advance(75)
  count(r,'208',1);dryPass(r,2);save('late',r)
  print('PASS late two-ship join after 06:10 skips opening and catches up beyond WP 01.')
end
do
  local r=outbound();approach(r);effects(r,3)
  assert(r.flags['7112']==3)
  returning(r,false);trapAll(r,3);result(r,55,true)
  save('partial',r)
  print('PASS three unique stands plus safe recovery score 55. Duplicate HIT, KILL and DEAD cannot inflate it.')
end
do
  local r=outbound();approach(r);effects(r,2,30)
  abort(r)
  r:advance(180);count(r,'400',0);assert(not r.activations.South)
  returning(r,true);trapAll(r,3);result(r,40,true);count(r,'512',0)
  print('PASS abort after observed effects cancels objective points and all remaining branches.')
end
do
  local r=join(1);r:run(1200);r:takeoff(1)
  r:move('Uzi 1',P[1],7620,0,190);r:run(1860)
  count(r,'105_101',1);count(r,'105_102',0);count(r,'105_103',0)
  r.groups['Colt 1']:destroy();r.groups['Arco 1']:destroy()
  dryPass(r,1);count(r,'606',1);save('unsupported',r)
  print('PASS single occupied client can recover with no support or other clients.')
end
do
  local r=outbound()
  approach(r);returning(r,false)
  r:trap(1);r:advance(45);r:trap(2);r:advance(45)
  r:trap(3);r:advance(4);r:takeoff(3)
  r:act('bolter','Third jet boltered. Recovery still open.')
  r:advance(100);result(r,0);count(r,'512',0)
  r:trap(3);r:advance(30);result(r,40,true);count(r,'606',1)
  save('bolter',r)
  print('PASS touch-and-go resets the landing check. Only a fresh trap completes the flight.')
end
do
  local r=outbound();approach(r);returning(r,false)
  r:trap(1);r:advance(40);r:trap(2);r:advance(45)
  r:trap(3);r:advance(2);r:leave(3);r:advance(60)
  result(r,0);r:join(3);r:advance(45);result(r,0)
  Sim.press(r,'Current instructions')
  r:takeoff(3);r:advance(200)
  count(r,'105_103',1);count(r,'110',1)
  r:trap(3);r:advance(25);result(r,40,true)
  save('reconnect',r)
  print('PASS unverified landing invalidated by disconnect. Rejoining on deck cannot finish the flight.')
end
do
  local r=outbound();approach(r);effects(r,3)
  r:act('loss','Uzi 103 lost. A replacement seat cannot erase the loss.')
  r:event('CRASH',r.uzi[3]);r.uzi[3]:destroy();r:leave(3)
  returning(r,false)
  trapAll(r,2);r:join(3);r:advance(60);r:takeoff(3);r:advance(200);r:trap(3)
  r:advance(50);result(r,0);count(r,'512',0)
  Sim.press(r,'Current instructions')
  save('loss',r)
  print('PASS explicit aircraft loss with replacement does not award full recovery or objective points.')
end
do
  local r=join(3);r:run(1200);launch(r,3)
  r:move('Uzi 1',P[1],7620,0,190);r:run(1600)
  local old=Sim.press(r,'ALAMO .*abort')
  local stale=assert(r:find('Confirm ALAMO'))
  r:advance(22);stale.fn(stale.arg)
  assert(not r:find('Confirm ALAMO') and r.env.trigger.misc.getUserFlag(7110)==0)
  old()
  abort(r);r:run(1815);noClock(r)
  print('PASS expired abort confirmation ignored. A fresh confirmation cancels the mission.')
end
do
  local r=join(3);r:run(1200);launch(r,3);r:advance(1)
  abort(r);r:advance(120)
  count(r,'105_101',1);count(r,'105_102',0);count(r,'105_103',0)
  count(r,'110',0);count(r,'202',0);count(r,'204',0);count(r,'206',0)
  checkOverlap(r)
  print('PASS concurrent launch abort drops pending departure calls while active words finish.')
end
do
  local r=join(2);r:run(1200);launch(r,2);r:advance(60)
  r:move('Uzi 1',P[1],7620,0,190)
  r:run(1742);assert(#r.groups.Cruiser.c.tasks==1)
  abort(r);r:advance(10)
  r:shot(r.units.Cruiser,'BGM_109B',1);r:run(1830)
  count(r,'102',0);count(r,'208',0)
  assert(#r.groups.Cruiser.c.tasks==0)
  print('PASS ALAMO cancels a previously scheduled cruiser task. No late shot acknowledgement.')
end
do
  local r=join(1)
  r:run(10);Sim.press(r,'Radio settings')
  assert(r:said('Awaiting aircraft'))
  r:move('Overlord 1',P[1],3500);Sim.press(r,'Radio settings')
  assert(r:said('Airborne'))
  r:run(1200);launch(r,1);r:move('Uzi 1',P[1],7620,0,190);r:advance(180);assert(r.t-count(r,'206',1)>35)
  local turns=#r.direct
  Sim.press(r,'Say again');r:advance(10)
  assert(turns==#r.direct,'stale check-in replayed')
  Sim.press(r,'Current instructions')
  assert(#r.messages>0)
  print('PASS radio status follows simulated aircraft. Expired replay returns instructions only.')
end
do
  for credited=1,12 do
    local r=outbound();approach(r);effects(r,credited)
    assert(r.flags['7112']==credited,'incorrect number of verified objectives')
    assert(r.flags['7111']==(credited==12 and 3 or 2),'inconsistent crew report')
    returning(r,false);trapAll(r,3);result(r,40+credited*5,true)
    r:event('DEAD',r.units['Stand 14'])
    r:advance(15);result(r,40+credited*5,true)
  end
  print('PASS all 12 score increments, final result locked against post-recovery changes.')
end
do
  local r=outbound();approach(r)
  local qa=r.units
  r:event('DEAD',qa['Stand 9'])
  local w=r:shot(r.uzi[1],'GBU_38',3)
  r:advance(8)
  r:event('HIT',r.uzi[1],{target=qa['Stand 25'],weapon=w})
  r:event('DEAD',qa['Stand 25'])
  r:event('KILL',qa['Colt 1-1'],{target=qa['Stand 25']})
  r:event('DEAD',qa['Stand 26'])
  r:event('KILL',r.uzi[1],{target=qa['Stand 26']})
  r:event('DEAD',qa['Stand 26'])
  r:event('KILL',r.uzi[2],{target=qa['Stand 17']})
  r:advance(25);r:event('DEAD',qa['Stand 20'])
  r:advance(200);r:event('KILL',r.uzi[1],{target=qa['Stand 27']})
  r:advance(6)
  assert(r.flags['7112']==1,'assigned-object evidence incorrectly attributed')
  result(r,0)
  returning(r,false);trapAll(r,3);result(r,45,true)
  print('PASS pre-existing damage, third-party attribution, non-releasing clients and late damage excluded.')
end
do
  local r=join(3)
  r:run(1200)
  r:takeoff(1);r:takeoff(2);r:advance(100)
  r:move('Overlord 1',P[1],3500)
  r:trap(1);r:advance(60);result(r,0)
  r:trap(2);r:advance(60);result(r,40,false)
  count(r,'105_103',0)
  print('PASS never-launched crew neither counted as recovered nor required to land.')
end
do
  local r=join(1);r:run(1200);r:takeoff(1);r:advance(130)
  r.boat:destroy();r:advance(10)
  Sim.press(r,'Current instructions')
  assert(r:said('divert'))
  result(r,0);count(r,'512',0)
  print('PASS missing carrier leaves recovery open and provides divert guidance.')
end
-- Full clock scenarios. The simulator supplies seat presence, movement and world events.
-- Tuned radio test observes actual RF function dispatches, without claiming human reception.
-- In the two position-driven branches give the pilot a real track.
-- Hold draws a 200 s circuit. Turn-back reverses course, then resumes west.
local function scenarioFlight(s,t,key)
  flying(s,t)
  if t<3052 or t>=4640 or (key~='guard_turn' and key~='guard_hold') then return end
  local u=s.uzi[1]
  local function posAt(t)
    if key=='guard_hold' and t<3252 then
      local a=(t-3052)*2*math.pi/200
      return P[7].x+5000*(1-math.cos(a)),P[7].z-5000*math.sin(a)
    end
    local t0
    if key=='guard_turn' and t<3220 then
      t0=t<=3160 and t or 3160-(t-3160)
    else
      local delay=key=='guard_turn' and 120 or 200
      t0=t-delay*(4640-t)/(4640-(key=='guard_turn' and 3220 or 3252))
    end
    for i=8,14 do
      local a,b=wp[i],wp[i+1]
      if t0<b.ETA then
        local k=math.max(0,(t0-a.ETA)/(b.ETA-a.ETA))
        return a.x+k*(b.x-a.x),a.y+k*(b.y-a.y)
      end
    end
    return u.p.x,u.p.z
  end
  u.p.x,u.p.z=posAt(t)
  local x,z=posAt(t+1)
  u.v.x=x-u.p.x;u.v.z=z-u.p.z
  if key=='guard_hold' and t==3052 then s:act('circuit','Rehearsal only. Uzi remains near WP 07 in a local circuit.') end
  if key=='guard_turn' and t==3160 then s:act('turn','Rehearsal only. Uzi turns back toward WP 07 after a westward exit.') end
end

local function sortie(key,seats,profile,hits,net)
  local r=fresh(seats)
  for i=1,seats do r:join(i) end
  for i=seats+1,3 do
    assert(r.uzi[i].exists and not r.uzi[i]:getPlayerName())
    r:act("ai","Uzi "..(100+i).." AI wingman. Native movement and orders require DCS.")
  end
  r:run(6)
  if profile==1 then Sim.press(r,'^Mixed$')
  elseif profile==2 then Sim.press(r,'^Air only$')
  elseif profile==3 then Sim.press(r,'^Coast only$') end
  if net then
    Sim.press(r,'Use tuned radio');r.rf=true
    local tx=r.env.trigger.action.radioTransmission
    r.env.trigger.action.radioTransmission=function(file,origin,mod,loop,hz,power,name)
      tx(file,origin,mod,loop,hz,power,name)
      local id
      id=name:match('^UZI_(.+)_%d+_%d+$')
      local q=assert(C[id]);assert(file=='l10n/DEFAULT/'..q.asset)
      local allowed=false
      for _,f in ipairs(q.mhz) do if f*1e6==hz then allowed=true end end
      assert(allowed)
      if hz==q.mhz[1]*1e6 then table.insert(r.direct,{t=r.t,file=file}) end
    end
    r.env.trigger.action.outSoundForGroup=function() error('direct leak in tuned mode') end
  end
  local expected={3,4,5,4,3,16}
  local ix,at,weapon=1,nil,{}
  for t=7,5300 do
    scenarioFlight(r,t,key)
    r:run(t)
    if t==60 then r:move('Plane Guard',r.boat.p,100) end
    if t==400 then r:move('Overlord 1',P[1],7620) end
    if t==580 then r:move('Arco 1',P[1],3050) end
    if t==905 then r:move('Colt 1',P[2],2500) end
    for i=1,seats do if t==launchAt[i] then r:takeoff(i) end end
    for i=seats+1,3 do
      if t==launchAt[i] then
        r.uzi[i].air=true;r:event('TAKEOFF',r.uzi[i],{place=r.boat})
      end
    end
    if t==1250 then r:move('Colt 1',P[1],3050);r:move('Arco 1',P[1],3050) end
    if t==1749 then r:shot(r.units.Cruiser,'BGM_109B',1) end
    if t==2030 then r:move('Kartal 1',P[4],3500) end
    if t==2200 then r:move('Colt 1',P.cap,9150) end
    if t==3020 and hits~=-2 then
      r:act('release','Simulated release.')
      for i=1,math.max(1,hits) do weapon[i]=r:shot(r.uzi[math.ceil(i/4)],'GBU_38',3) end
    end
    if t==3052 and hits>=0 then
      for i=1,math.max(hits,1) do weapon[i].p={x=P[7].x,y=342,z=P[7].z} end
      if hits>0 then kills(r,hits,weapon) end
    end
    if t==3052 and hits==-1 then weapon[1].exists=false end
    if t==3070 and hits==-2 then Sim.press(r,'Current instructions');assert(r:said('No second pass')) end
    if t==3200 and r.activations.South then r:move('South',{x=P.rock.x-50*1852,z=P.rock.z},4450,140,20) end
    if key=="guard_falcon" and (t==3270 or t==3274) then
      local target=r.units[t==3270 and "South-1" or "South-2"]
      r:act("air-loss","Simulated Uzi kill event for "..target:getName()..".")
      r:event("KILL",r.uzi[1],{target=target})
      target:destroy()
    end
    if t==3300 and r.activations.South then r:move('South',{x=P.rock.x-35*1852,z=P.rock.z},4450,140,20) end
    if t==3350 and r.activations.South then r.groups.South:destroy() end
    if t==3860 and r.flags['7104']==1 then r:shot(r.units['Dodge 1-1'],'AGM_88',1) end
    if t==4020 and r.flags['7106']==1 then r:shot(r.units['Hill-2'],'SA6',1) end
    if net and r:find('^03 Strike') then
      if not at then
        at=t
        if ix==1 then Sim.press(r,'^04 Red Crown');assert(r:said('Check preset')) end
      elseif t>=at+8 then
        if ix==1 then count(r,'202',0) end
        Sim.press(r,('^%02d '):format(assert(expected[ix])))
        ix=ix+1;at=nil
      end
    end
    for i=1,seats do if t==recoverAt[i] then r:trap(i) end end
  end
  assert(r.flags['7120']==profile)
  if net then assert(ix==7 and #r.sounds==#r.direct+4 and r.flags['7121']==1) end
  if profile==3 then assert(not r.activations.South);count(r,'401',1);count(r,'402',0)
  else assert(r.activations.South);count(r,'402',1) end
  if profile==2 then assert(not r.flags['7104']);count(r,'413B',0) end
  if hits<0 then
    assert(not r.flags['7101'] and not r.flags['7111']);count(r,'400',0);count(r,'323',1)
    count(r,hits==-1 and '320' or '321',1)
  else
    local expected=({guard_hold="400D",guard_turn="400E",guard_falcon="400G",duo="400H"})[key] or "400F"
    local n=0
    for _,id in ipairs({"400","400A","400B","400C",expected}) do
      local at=count(r,id,1);assert(at>=n,key.." invalid Guard order "..id)
      n=at+C[id].duration
    end
    if key=="guard_falcon" then count(r,"411A",0) end
  end
  if hits==0 then count(r,'322',1);assert(r.flags['7111']==1) end
  local endCall=({[4]='601',[8]='609',[0]='604',[-1]='605',[-2]='606'})[hits]
  count(r,endCall,1)
  for i=seats+1,3 do count(r,'105_'..(100+i),0) end
  result(r,40+math.max(hits,0)*5,seats==3)
  save(key,r)
  print('PASS '..key..' / '..#r.direct..' dispatches / '..endCall..' debrief, score '..r.flags['7221'])
end
sortie('solo',1,1,4)
sortie('duo',2,3,8)
sortie('tuned',1,1,4,true)
sortie('unknown',1,2,-1)
sortie('dry',1,3,-2)
sortie('zero',3,1,0)
sortie('guard_hold',1,3,4)
sortie('guard_turn',1,3,4)
sortie('guard_falcon',1,2,4)

-- Counterfactual checks on the actual controller. No new Studio runs.
local function observed(dt)
  local r=outbound()
  approach(r)
  r:move("Overlord 1",P[1],7620)
  effects(r,1,dt)
  return r
end
do
  local r=observed(101)
  count(r,"400",1);count(r,"400A",1)
  abort(r);r:advance(400)
  for id in pairs(C) do if id:match("^400[B-H]$") then count(r,id,0) end end
  returning(r,true)
  trapAll(r,3);result(r,40,true)
  print('PASS ALAMO during the acknowledgment cancels the open mic, reply and every ending. Recovery remains available.')
end
do
  local r=observed(106)
  count(r,"400B",1)
  Sim.press(r,"Say again")
  r.groups["Overlord 1"]:destroy()
  r:advance(76)
  count(r,"400B",1);count(r,"400C",0);count(r,"400D",1)
  assert(not r:said("We copied Guard"))
  assert(not r:said("وينن"))
  print('PASS No open-mic replay or caption. Removing Overlord after the Arabic transmission suppresses the E-2 reply only.')
end
do
  local r=observed(97)
  for i=1,3 do r:leave(i) end
  r:advance(25);r:join(1);r:takeoff(1)
  r:move('Uzi 1',P[7],6000);r:advance(75)
  count(r,"400",1)
  for id in pairs(C) do if id:match("^400[A-H]$") then count(r,id,0) end end
  print('PASS Rejoining after a complete disconnect cannot reopen the expired Guard sequence.')
end
do
  local r=observed(105)
  r:move('Uzi 1',P[8],6000,0,-150)
  r:advance(12)
  local wing=r.uzi[2]
  wing.p={x=P[7].x,y=6000,z=P[7].z-12*1852};wing.v={x=0,y=0,z=188}
  r:advance(3);wing.v.z=-188;r:advance(12)
  count(r,"400E",0)
  -- Remove westbound history on the leader. Only the wingman's real reversal can trigger the call.
  r.uzi[1].v.z=-188
  wing.p.z=P[7].z-10*1852;wing.v.z=188
  r:advance(12);count(r,"400E",1)
  r:move('Uzi 1',P[9],6000,0,-188);r:advance(90)
  count(r,"400H",0)
  print('PASS A transient reversal stays quiet. A sustained wingman turn warns the whole flight once and precludes the westbound call.')
end
local function southCase()
  local r=observed(130)
  r:move('Uzi 1',P[8],6100,0,-190)
  r:move('South',{x=P.rock.x-50*1852,z=P.rock.z},4450,140,20)
  r:advance(40);count(r,'404',1)
  return r
end
for _,kind in ipairs({'despawn','one','duplicate','other','ai'}) do
  local r=southCase()
  local one,two=r.units['South-1'],r.units['South-2']
  if kind~='despawn' then r:event('KILL',r.uzi[1],{target=one}) end
  if kind=='duplicate' then r:event('KILL',r.uzi[1],{target=one}) end
  if kind=='other' then r:event('KILL',r.units['Colt 1-1'],{target=two}) end
  if kind=='ai' then
    r.uzi[3].player=nil
    r:event('KILL',r.uzi[3],{target=two})
  end
  one:destroy()
  if kind=='one' then r:advance(20);count(r,'400G',0) end
  two:destroy()
  r:advance(25);count(r,'400G',0);count(r,'400F',0)
  r:move('Uzi 1',P[9],6100,0,-190);r:advance(25);count(r,'400H',1)
end
print('PASS Despawn, one loss, duplicate events, third-party and non-human events never imply two Uzi kills. Westbound handoff survives.')
do
  local r=southCase()
  local close={x=P.rock.x-35*1852,z=P.rock.z}
  r:move('South',close,4450,140,20)
  r:advance(12);count(r,'408',1);count(r,"400F",0)
  r:move('Uzi 1',P[9],6100,0,-190)
  r:move('South',close,4450,-350,-220)
  r:advance(20);count(r,"400F",0)
  r:move('South',close,4450,140,20)
  r:advance(10);count(r,"400F",1)
  for i=1,2 do
    local target=r.units['South-'..i]
    r:event('KILL',r.uzi[1],{target=target});target:destroy()
  end
  r:advance(50)
  count(r,"400G",0);count(r,"400H",0)
  print('PASS A distant or receding MiG cannot challenge. A closing MiG can, and subsequent loss of both jets cannot add a second ending.')
end
do
  local r=southCase()
  for i=1,2 do r:event('KILL',r.uzi[1],{target=r.units['South-'..i]}) end
  r:advance(14);count(r,"400G",0)
  r.groups.South:destroy();r:advance(20)
  count(r,"400G",1);count(r,"411A",0)
  print('PASS Two attributed kill events wait for both aircraft to disappear. No Colt joke interrupts the unanswered call.')
end
do
  for i=1,3 do
    local r=observed(96)
    r:leave(i);r:advance(1);r:join(i);r:advance(1);r:takeoff(i);r:advance(90)
    for _,id in ipairs({"400","400A","400B","400C","400D"}) do count(r,id,1) end
    for _,id in ipairs({"400E","400F","400G","400H","501","503","505"}) do count(r,id,0) end
    r:move('Uzi 1',P[11],6500,0,-175);r:advance(50+2*(15-6)) -- Two transfers now each allow nine extra seconds.
    count(r,'503',1);count(r,'505',0)
    r:move('Uzi 1',P[12],6500,0,-175);r:advance(85)
    local a,b,c=count(r,'501',1),count(r,'503',1),count(r,'505',1)
    assert(b>=a+C["501"].duration+15 and c>=count(r,"503H",1)+C["503H"].duration+15 and count(r,"505H",1)>=c+C["505"].duration+15)
  end
  print('PASS Relaunching any seat offshore keeps the other crews in the Guard scene through their actual return.')
end

-- Negative controls do not alter the published Studio traces.
local function tunedLaunch()
  local s=fresh(1);s:join(1);s:run(20);Sim.press(s,'Use tuned radio')
  s:run(1200);s:takeoff(1);s:move('Uzi 1',P[1],7500,0,150)
  s:run(1211);assert(s:count('105_101')==0 and s:said('Switch 02 Departure'))
  s:run(1227);local n,first=s:count('105_101');assert(n==1 and first>=1212)
  assert(s:count('110')==1)
  return s
end
do
  local r=tunedLaunch()
  Sim.press(r,'ALAMO .*abort')
  r:advance(12)
  assert(r:find('Confirm ALAMO'))
  Sim.press(r,'Confirm ALAMO')
  r:advance(4)
  assert(r.flags['7110']==1 and r:count('202')==0)
  print('PASS tuned liftoff allows 12 seconds, ALAMO confirmation survives handoff and suppresses replies.')
end
do
  local r=tunedLaunch();r:advance(15)
  Sim.press(r,'^04 Red Crown')
  r:move('Uzi 1',P[3],7500,0,180);r:advance(10)
  assert(r:count('212')==0 and r:said('Skip old handoffs') and r:find('^05 Overlord'))
  Sim.press(r,'^03 Strike');r:advance(10);assert(r:count('212')==0)
  Sim.press(r,'^05 Overlord');r:advance(15);assert(r:count('212')==1 and r:count('202')==0 and r:count('204')==0)
  Sim.press(r,'Use automatic audio')
  r:move('Uzi 1',P[4],7500,0,150);r:advance(25)
  count(r,'213',1);assert(r.flags['7121']==0)
  print('PASS missed handoff requires 05 at coast, wrong input held, correct 05 and fallback work.')
end
do
  local r=join(1);r:run(1210);launch(r,1);r:advance(85);r:trap(1);r:advance(20)
  count(r,'606',1);Sim.press(r,'Replay debrief');r:advance(10);count(r,'606',2)
  result(r,40,false)
  print('PASS post-trap replay neither repeats scoring nor starts stale dialogue.')
end
for i=1,3 do
  local r=join(1);r.draw=i;r:run(1200);r:takeoff(1);r:advance(50)
  assert(r.flags['7120']==i and not r:find('^Surprise$'))
  r:advance(50);assert(r.flags['7120']==i)
end
print('PASS all three host draws lock at first human launch.')

for name,rows in pairs({['traces.json']=traces,['tracks.json']=tracks}) do
  assert(#rows>=10)
  local out=assert(io.open(name,'wb'))
  assert(out:write('{',table.concat(rows,',\n'),'}\n'));assert(out:close())
end

-- Exercise the supporting text separately from the hands-off timeline.
do
  local r=outbound()
  r:move('Uzi 1',P[6],6096,0,190)
  r:advance(25)
  Sim.press(r,'Current instructions')
  assert(r.messages[#r.messages].text:find('WP 07'), 'Premature egress instruction')
  r:move('Uzi 1',P[7],6096,0,190)
  r:shot(r.uzi[1],'GBU_38',3,{x=P[7].x,y=340,z=P[7].z})
  Sim.press(r,'Current instructions')
  assert(r.messages[#r.messages].text:find('WP 08'), 'Missing post-release instruction')
  print('PASS Current instructions keep WP 07 until release, then give WP 08.')
end
do
  local r=join(0)
  r:run(1980);r:join(2);r:advance(6)
  local n=0
  for _,m in ipairs(r.messages) do if m.text:find('Window missed') then n=n+1 end end
  assert(n==1, 'Repeated window notice')
  Sim.press(r,'ALAMO .*abort')
  assert(r.messages[#r.messages].text:find('20 seconds'))
  r:advance(21)
  assert(r.messages[#r.messages].text:find('expired') and not r.flags['7110'])
  print('PASS Late join receives one reminder, pending abort deadline and explicit expiration.')
end
do
  local r=outbound();approach(r)
  local w=r:shot(r.uzi[1],'GBU_38',3)
  r:advance(8)
  r:event('HIT',r.uzi[1],{target=r.units['Stand 25'],weapon=w})
  r:event('DEAD',r.units['Stand 25'])
  r:event('DEAD',r.units['Stand 26'])
  r:advance(1)
  assert(r.flags['7112']==1,'unrelated death incorrectly credited')
  print('PASS Require a matching hit and loss without an attributed kill.')
end

-- Fast crews, delayed crews and non-responses. No impact on the saved traces.
do
  local s=tunedLaunch()
  local _,at=s:count("110")
  local tail=at+C["110"].duration
  s:run(tail+2.99);assert(not s:find("^03 Strike"))
  s:run(tail+4);assert(s:find("^03 Strike"))
  Sim.press(s,"^03 Strike")
  s:run(tail+14.99);assert(s:count("202")==0)
  s:run(tail+16);assert(s:count("202")==1)
  print("PASS Earliest correct check-in permits 15 seconds from the end of the handoff, prompt after 3 seconds.")
  s:advance(60)
  assert(s:count("202H")==1 and s:count("204")==0)
  Sim.press(s,"^03 Strike");s:advance(4);assert(s:count("204")==0)
  Sim.press(s,"^04 Red Crown");s:advance(1.99);assert(s:count("204")==0)
  s:advance(1.1);assert(s:count("204")==1)
  print("PASS Late confirmation has a two-second response floor. No reply on timeout or wrong preset.")
end
