-- Run with LuaJIT: luajit recovery_test.lua path/to/LancerGround.lua
-- For development only, separate modules can follow the first file in load order.
-- Simulation test bed for the Nellis SP lead and AI. It executes actual Lua, not
-- the DCS radio receiver, flight model, pathfinding, or terrain. No hooks in DCS.
local files={...}
if #files==0 then files[1]='../src/LancerGround.lua' end
local NM,cs,sn=1852,math.cos(.70058),math.sin(.70058)
local cx,cz=-397988.8,-17462.4
local function vec(x,z,y)return{x=x,y=y or 566,z=z}end
local function strip(along,cross,height)
  return vec(cx+along*cs-cross*sn,cz+along*sn+cross*cs,height)
end
local function traffic(name,id,groupID,point)
  local gp={getID=function()return groupID end,getName=function()return groupID==1 and 'Lancer 1-1' or 'Traffic' end}
  local u={point=point,v=vec(0,0,0),air=false,live=true}
  function u:isExist()return self.live end
  function u:isActive()return self.live end
  function u:getLife()return self.live and 100 or 0 end
  function u:getID()return id end
  function u:getGroup()return gp end
  function u:getName()return name end
  function u:getPoint()return self.point end
  function u:getVelocity()return self.v end
  function u:inAir()return self.air end
  function u:getCategory()return 1 end
  function u:getDesc()return {category=0,typeName='F-4E-45MC'} end
  function u:place(point,air,speed)
    self.point,self.air=point,air
    self.v=vec(-cs*(speed or 0),-sn*(speed or 0),0)
  end
  return u
end
local F01,F03=vec(-397229.875,-17159.551),vec(-397229.469,-17185.434)
local east=vec(-232593,-32733,4877)
local nuget,plaza,arc,craps=vec(-298267,-5982,4572),vec(-343758,-4972,4572),vec(-355836,8152,4572),vec(-361302,15549,4572)
local function setup()
  local s={t=0,events={},jobs={},menu={},audio={},tones={},atis={},flags={[4808]=0},
    quiet=false,log={},captions={},stops={},fault={},changes={}}
  local one=traffic('Lancer 1-1-1',1,1,F01)
  local two=traffic('Lancer 1-1-2',2,1,F03)
  s.one,s.two=one,two
  local function record(t,x)t[#t+1]=x end
  function s:run(sec)
    local untilTime=self.t+sec
    while self.t<untilTime-.0001 do
      self.t=math.min(untilTime,self.t+.25)
      for k=1,#self.jobs do
        local j=self.jobs[k]
        if j.t and j.t<=self.t+.00001 then
          j.t=j.fn(j.arg,self.t)
          assert(j.t==nil or j.t>self.t,'nonadvancing timer')
        end
      end
    end
  end
  function s:fire(id,u)
    for h in pairs(s.events)do h:onEvent({id=id,initiator=u or one,time=s.t})end
  end
  local function add(g,name,parent,fn,arg)
    assert(g==1 and type(name)=='string','incorrect F10 group or label')
    local path={unpack(parent or {})}
    path[#path+1]=name
    local key=table.concat(path,'/')
    assert(not s.menu[key],'duplicate F10 command '..key)
    s.menu[key]={fn=fn,arg=arg,name=name}
    return path
  end
  local function remove(g,path)
    assert(g==1 and path,'broad F10 deletion')
    local key=table.concat(path,'/')
    for k in pairs(s.menu)do if k==key or k:sub(1,#key+1)==key..'/' then s.menu[k]=nil end end
  end
  function s:find(pattern)
    for _,m in pairs(s.menu)do if m.fn and m.name:lower():find(pattern) then return m end end
  end
  function s:press(pattern)
    local m=s:find(pattern)
    if not m then
      local items={}
      for k in pairs(s.menu)do record(items,k) end
      error('No command '..pattern..' / '..table.concat(items,' / ')..' / '..table.concat(s.log,' / '),2)
    end
    m.fn(m.arg)
  end
  local timer={getTime=function()return s.t end,getAbsTime=function()return s.t+28800 end,
    scheduleFunction=function(f,a,t)record(s.jobs,{fn=f,arg=a,t=t})return #s.jobs end,
    removeFunction=function(i)s.jobs[i].t=nil end}
  local field={getName=function()return 'Nellis'end,getID=function()return 4 end,
    getPoint=function()return vec(-398195,-17233)end,isExist=function()return true end,
    getRadioSilentMode=function()return s.quiet end,
    setRadioSilentMode=function(_,q)
      assert(type(q)=='boolean')
      s.quiet=q
      record(s.changes,q)
    end}
  s.field=field
  local world={VolumeType={SPHERE=0,BOX=1},event={S_EVENT_ENGINE_STARTUP=18,S_EVENT_ENGINE_SHUTDOWN=19,
      S_EVENT_TAKEOFF=3,S_EVENT_LAND=4,S_EVENT_DEAD=8,S_EVENT_CRASH=5,S_EVENT_BIRTH=15,
      S_EVENT_EJECTION=6,S_EVENT_MISSION_END=12,S_EVENT_PLAYER_LEAVE_UNIT=20,
      S_EVENT_RUNWAY_TAKEOFF=54,S_EVENT_RUNWAY_TOUCH=55},
    addEventHandler=function(h)s.events[h]=true end,removeEventHandler=function(h)s.events[h]=nil end,
    getAirbases=function()return {field}end,
    searchObjects=function(_,volume,fn,data)
      assert(not s.fault.scan,'injected traffic search error')
      local v=volume.params
      for _,u in ipairs({one,two,s.other})do
        local p=u:getPoint()
        if not v.radius or (p.x-v.point.x)^2+(p.y-v.point.y)^2+(p.z-v.point.z)^2<=v.radius^2 then
          if fn(u,data)==false then break end
        end
      end
    end}
  local actions={
    setUserFlag=function(k,v)s.flags[tonumber(k)]=v end,
    outTextForGroup=function(id,text)assert(id==1);record(s.captions,text)end,
    outSoundForGroup=function(id,file)assert(id==1);record(s.tones,file)end,
    radioTransmission=function(file,pos,mod,loop,hz,power,name)
      assert(not s.fault.radio,'injected audio failure')
      record(loop and s.atis or s.audio,{file=file,t=s.t,mod=mod,hz=hz,power=power,name=name})
    end,
    stopRadioTransmission=function(name)record(s.stops,name)end}
  local function log(msg)record(s.log,tostring(msg))end
  local E=setmetatable({
    env={mission={start_time=28800,theatre='Nevada'},info=log,error=log,warning=log},
    timer=timer,world=world,missionCommands={addCommandForGroup=add,addSubMenuForGroup=add,removeItemForGroup=remove},
    trigger={action=actions,misc={getUserFlag=function(k)return s.flags[tonumber(k)] or 0 end}},
    radio={modulation={AM=0,FM=1}},
    Group={Category={HELICOPTER=1,AIRPLANE=0},getByName=function(n)if n=='Lancer 1-1' then return one:getGroup()end end},
    Unit={Category={AIRPLANE=0,HELICOPTER=1,GROUND_UNIT=2},getByName=function(name)
      for _,u in ipairs({one,two})do if u:getName()==name and u.live then return u end end
    end},
    Object={Category={UNIT=1,STATIC=3}},
    Airbase={getByName=function(k)if k=='Nellis' then return field end end},
    country={id={USA=2}},
    coalition={
      addGroup=function()return {isExist=function()return true end,destroy=function()end}end,
      addStaticObject=function(_,v)return v end}
  },{__index=_G})
  E._G=E
  for _,path in ipairs(files)do setfenv(assert(loadfile(path)),E)() end
  s.calls=assert(E.LancerRecoveryCalls,'recovery call table unavailable')
  s:run(6)
  return s
end

local frequencies={Approach=279700000,Visual=279700000,Tower=327000000,GoAround=327000000,
  Exit=327000000,Ground=275800000,Ramp=275800000}
local function expectClip(s,key,idx)
  local call=assert(s.calls[key],key..' missing profile')
  local tx=assert(s.audio[idx],key..' did not transmit / '..table.concat(s.log,' / '))
  assert(tx.file==call.file and tx.file=='l10n/DEFAULT/REC_'..key..'.ogg','wrong sound '..tx.file)
  assert(tx.hz==frequencies[key] and tx.mod==0 and tx.power>0,'frequency mismatch for '..key)
  return call.duration
end
local function exchange(s,key,command,flag)
  local count=#s.audio
  s:press(command)
  s:run(.5)
  local length=expectClip(s,key,count+1)
  if flag then assert(s.flags[flag]~=1,key..' advanced before readback')end
  s:run(length+1)
  assert(#s.audio==count+1,key..' played multiple times')
  if flag then assert(s.flags[flag]==1,key..' failed to complete')end
end
local function final(s,nm,cross,speed)
  s.one:place(strip(1538+nm*NM,cross or 0,566+nm*100),true,speed or 84)
  s:run(1.5)
end
local function outbound()
  local s=setup()
  assert(s.quiet and s:find('^1 request') and not s:find('check in'),'departure menu overlap')
  s:run(50) -- allow the helicopter call to finish
  for n=1,4 do
    if n==3 then s:fire(18);s:run(60)end
    if n==4 then
      s.one:place(vec(-397250,-17160),false,3);s:run(1)
      s.one:place(vec(-396856,-16642),false,0);s:run(5)
    end
    s:press('^'..n);s:run(23)
  end
  s.one:place(strip(1200,0),false,25);s:run(1)
  s.one:place(strip(900,0,600),true,98);s:run(12)
  assert(not s.quiet and not next(s.menu) and s.flags[4815]==1,'departure did not release field')
  for _,p in ipairs({vec(-389819,-17700,1219),vec(-362667,-27882,3962),
    vec(-241841,-52851,5029),vec(-250990,-110767,5029),vec(-228010,-93608,5029),east})do
    s.one:place(p,true,165);s:run(4)
    assert(not s.quiet and not next(s.menu) and s.flags[4820]~=1,'recovery armed outbound')
  end
  s.two:place(east,true,161)
  assert(#s.atis==1 and #s.tones==1,'ramp scene changed')
  return s
end
local function contact(s,loc)
  s.one:place(loc or nuget,true,152);s:run(3)
  assert(s.flags[4820]==1 and s.quiet and s:find('^1 check'),'check-in not offered / '..table.concat(s.log,' / '))
  assert(not s:find('^2') and not s:find('^3') and not s:find('^4'),'out-of-order F10')
end
local function approach()
  local s=outbound();contact(s)
  exchange(s,'Approach','^1',4821)
  s.one:place(plaza,true,152);s:run(4)
  assert(not s:find('^2'),'field in sight offered before the arc')
  s.one:place(arc,true,144);s:run(4)
  s.one:place(craps,true,140);s:run(2)
  return s
end
local function inbound()
  local s=approach()
  exchange(s,'Visual','^2',4822)
  final(s,5)
  return s
end
local function cleared()
  local s=inbound()
  exchange(s,'Tower','^3',4823)
  return s
end
local function roll(s)
  local count=#s.audio
  s.one:place(strip(1100,0),false,60);s:run(1)
  assert(#s.audio==count and not s:find('^4'),'immediate exit on first contact')
  s.one:place(strip(700,0),false,33);s:run(3)
  local d=expectClip(s,'Exit',count+1)
  s:run(d+1)
  assert(s.flags[4824]==1 and not s:find('^4'),'no rollout or premature taxi')
end
local function ground(s)
  s.one:place(strip(0,-115),false,7);s:run(2)
  exchange(s,'Ground','^4',4825)
end
local function park(s,p)
  local n=#s.audio
  s.one:place(p,false,0);s:run(4)
  assert(#s.audio==n and s.flags[4826]~=1,'early parking')
  s:run(3)
  s:run(expectClip(s,'Ramp',n+1)+2)
  assert(s.flags[4826]==1 and not s.quiet and not next(s.menu),'parking did not restore native ATC')
  s:run(90)
  assert(#s.audio==n+1 and s.flags[4815]==1 and s.flags[4808]==0,'duplicate or flags modified')
end
local failures,passed={},0
local function test(name,fn)
  local ok,e=pcall(fn)
  if not ok then failures[#failures+1]=name else passed=passed+1 end
  print(ok and 'PASS' or 'FAIL',name,e or '')
end
test('cold start, approved departure, original outbound path and no recovery leakage',function()
  local s=outbound()
  for _,tx in ipairs(s.audio)do assert(not tx.file:find('REC_'))end
end)
test('NUGET, R018, CRAPS, aligned 21R, right exit, Ground and Fox F01',function()
  local s=cleared();roll(s);ground(s);park(s,F01)
  local t=0
  for _,a in ipairs(s.audio)do
    local key=a.file:match('REC_(%w+)%.ogg')
    if key then
      assert(a.t>=t,'recovery exchanges overlap')
      t=a.t+s.calls[key].duration
    end
  end
end)
test('wingman alone at NUGET cannot initiate check-in',function()
  local s=outbound();s.two:place(nuget,true,150);s:run(12)
  assert(not s.quiet and not next(s.menu))
end)
test('late pickup at PLAZA with wingman absent',function()
  local s=outbound();s.two.live=false;contact(s,plaza)
  exchange(s,'Approach','^1',4821)
end)
test('status, repeat and double activation do not skip visual report',function()
  local s=outbound();contact(s)
  local n=#s.audio
  s:press('status');s:press('say again');s:run(1)
  assert(#s.audio==n and s.flags[4821]~=1)
  local m=s:find('^1');m.fn(m.arg);m.fn(m.arg)
  s:press('say again');s:run(s.calls.Approach.duration+2)
  assert(#s.audio==n+1 and s.flags[4821]==1)
  m.fn(m.arg);s:run(1)
  assert(#s.audio==n+1,'stale F10 callback replayed')
  exchange(s,'Approach','say again')
  assert(s.flags[4822]~=1,'repeat advanced visual phase')
end)
test('cancel during readback releases field and remains cancelled via PLAZA',function()
  local s=outbound();contact(s)
  local m=s:find('^1');s:press('^1');s:run(1);s:press('native')
  local n=#s.audio;m.fn(m.arg)
  s.one:place(plaza,true,150);s:run(s.calls.Approach.duration+5)
  assert(not s.quiet and not next(s.menu) and #s.stops>0 and #s.audio==n and s.flags[4821]~=1)
end)
test('field mute state retained if already silent at check-in',function()
  local s=outbound();s.quiet=true;contact(s);s:press('native');s:run(3)
  assert(s.quiet and not next(s.menu))
end)
test('player loss cannot leave native field muted',function()
  local s=outbound();contact(s);s:press('^1');s:run(1);s.one.live=false;s:run(4)
  assert(not next(s.menu) and not s.quiet and #s.stops>0)
end)
test('native mute API unavailable at activation fails back to native',function()
  local s=outbound();s.field.setRadioSilentMode=nil;s.one:place(nuget,true,150);s:run(6)
  assert(not next(s.menu) and not s.quiet)
end)
test('transmitter error cancels false clearance and unmutes',function()
  local s=outbound();contact(s);s.fault.radio=true;s:press('^1');s:run(3)
  assert(not next(s.menu) and not s.quiet and s.flags[4821]~=1)
end)
test('receding, distant, lateral and too-close jets cannot request Tower',function()
  local s=approach();exchange(s,'Visual','^2',4822)
  for _,p in ipairs({{13},{6,2500},{5,0,-80},{1}})do final(s,unpack(p));assert(not s:find('^3'))end
end)
test('crossing runway triggers go-around, no fresh clearance until new final',function()
  local s=inbound()
  s.other=traffic('Crossing',51,21,strip(0,0))
  exchange(s,'GoAround','^3')
  assert(s.flags[4823]~=1 and s.flags[4827]==1)
  s.other=nil;s:run(15)
  assert(not s:find('^3'),'premature repeat final')
  final(s,12);final(s,6);exchange(s,'Tower','^3',4823)
end)
test('late runway entry cancels Tower during readback',function()
  local s=inbound()
  s:press('^3');s:run(1)
  local n=#s.audio
  s.two:place(strip(70,0),false,20);s:run(3)
  expectClip(s,'GoAround',n+1)
  assert(#s.stops>0 and s.flags[4823]~=1)
end)
test('runway conflict after clearance revokes stale approval',function()
  local s=cleared()
  local n=#s.audio
  s.other=traffic('Incursion',72,2,strip(-450,0));s:run(2)
  expectClip(s,'GoAround',n+1)
  assert(s.flags[4823]~=1)
end)
test('parallel traffic off 21R and airborne crossing do not block final',function()
  local s=inbound()
  s.other=traffic('Parallel',74,2,strip(0,350))
  s.two:place(strip(0,0,825),true,70)
  exchange(s,'Tower','^3',4823)
end)
test('runway search exception restores native control',function()
  local s=inbound();s.fault.scan=true;s:press('^3');s:run(3)
  assert(not s.quiet and not next(s.menu) and s.flags[4823]~=1)
end)
test('wrong parallel strip cannot issue exit instructions or Ground',function()
  local s=cleared()
  local n=#s.audio
  s.one:place(strip(0,350),false,43);s:run(9)
  assert(#s.audio==n and s.flags[4824]~=1 and not s:find('^4'))
  assert(not s.quiet,'wrong runway should release field')
end)
test('one-second touchdown bounce cannot arm rollout exchange',function()
  local s=cleared()
  local n=#s.audio
  s.one:place(strip(950,0),false,70);s:run(1)
  s.one:place(strip(850,0,585),true,70);s:run(1)
  assert(#s.audio==n and s.flags[4824]~=1)
end)
test('longitudinally reversed 03L touchdown must not issue right exit',function()
  local s=cleared()
  local n=#s.audio
  s.one:place(strip(-850,0),false,-63);s:run(8)
  assert(#s.audio==n and s.flags[4824]~=1 and not s:find('^4'))
end)
test('left exit, insufficient separation and fast roll cannot reach Ground',function()
  local s=cleared();roll(s)
  for _,p in ipairs({{60,6},{-40,7},{-110,32}})do
    s.one:place(strip(0,p[1]),false,p[2]);s:run(3)
    assert(not s:find('^4') and s.flags[4825]~=1)
  end
end)
test('outside row and rolling through stands cannot finish. F03 stopped can',function()
  local s=cleared();roll(s);ground(s)
  local n=#s.audio
  s.one:place(strip(0,-115),false,0);s:run(9)
  s.one:place(F01,false,2);s:run(12)
  assert(#s.audio==n and s.flags[4826]~=1)
  park(s,F03)
end)
test('Groom Lake failure stops active recovery and preserves failure flag',function()
  local s=outbound();contact(s);s:press('^1');s:run(1)
  s.flags[4808]=1;s:run(2)
  assert(s.flags[4808]==1 and not s.quiet and not next(s.menu) and #s.stops>0)
  s.one:place(plaza,true,150);s:run(10)
  assert(not next(s.menu) and s.flags[4821]~=1)
end)
test('reversed gate crossing and ground presence do not initiate arrival',function()
  local s=outbound()
  s.one:place(nuget,true,-130);s:run(2)
  assert(not next(s.menu) and not s.quiet)
  s.one:place(plaza,false,0);s:run(2)
  assert(not next(s.menu) and not s.quiet)
end)
test('pilot-initiated missed approach invalidates a replay before another final',function()
  local s=cleared()
  local n=#s.audio
  final(s,1,0,-80);s:press('say again');s:run(2)
  assert(s.flags[4823]~=1 and not s:find('^3') and #s.audio==n)
  final(s,6);exchange(s,'Tower','^3',4823)
end)
test('touch and go cancels exit call and does not release Ground',function()
  local s=cleared()
  s.one:place(strip(1100,0),false,78);s:run(3)
  assert(s.flags[4824]==1)
  s.one:place(strip(800,0,590),true,87);s:run(3)
  assert(s.flags[4824]~=1 and s.flags[4825]~=1 and not s:find('^4') and #s.stops>0)
end)
test('departure from Fox Row during signoff cancels completion, repark succeeds',function()
  local s=cleared();roll(s);ground(s)
  local n=#s.audio
  s.one:place(F01,false,0);s:run(6)
  expectClip(s,'Ramp',n+1)
  s.one:place(F01,false,1.2);s:run(2)
  assert(s.flags[4826]~=1 and #s.stops>0 and s.quiet)
  park(s,F01)
end)
test('landing without Tower call gets rollout guidance but no clearance credit',function()
  local s=inbound()
  roll(s)
  assert(s.flags[4823]~=1 and table.concat(s.captions):lower():find('without'))
  ground(s);park(s,F01)
end)
-- Continuous timing follows the r263 planned ETAs from East Return to CRAPS. On
-- final, align with the 21R threshold rather than the editor airbase center.
test('continuous PLAZA ONE, visual after R018, descending final and rollout',function()
  local s=outbound()
  local function leg(to,seconds,each)
    local p=s.one.point
    local v=vec((to.x-p.x)/seconds,(to.z-p.z)/seconds,(to.y-p.y)/seconds)
    for i=1,2*seconds do
      local t=i/2
      s.one.v=v
      s.one.point=vec(p.x+v.x*t,p.z+v.z*t,p.y+v.y*t)
      s:run(.5)
      if each then each(t)end
    end
  end
  local function preRadial()
    assert(not s:find('^2'),'visual report prompted before R018')
    assert(not s:find('^3'),'premature Tower handoff')
  end
  local n=#s.audio
  leg(nuget,417)
  s:press('^1')
  leg(plaza,295,preRadial)
  assert(s.flags[4821]==1)
  leg(vec(-350214,-5753,4572),45,preRadial)
  leg(arc,104,preRadial)
  leg(craps,64)
  s:press('^2')
  leg(strip(1538+8*NM,0,1366),290)
  assert(s.flags[4822]==1)
  s:press('^3')
  leg(strip(1538,0,580),168)
  assert(s.flags[4823]==1)
  assert(#s.audio==n+3)
  roll(s);ground(s);park(s,F01)
end)
test('long diversion releases Nellis native service',function()
  local s=outbound();contact(s)
  s.one:place(vec(cx+76*NM,cz,4572),true,-124);s:run(3)
  assert(not s.quiet and not next(s.menu) and s.flags[4820]==0)
end)
test('late stale F10 command ignored after exiting then rejoining final',function()
  local s=inbound()
  local stale=s:find('^3')
  local n=#s.audio
  final(s,12);final(s,5)
  stale.fn(stale.arg);s:run(2)
  assert(#s.audio==n and s.flags[4823]~=1)
  exchange(s,'Tower','^3',4823)
end)
test('return to runway during Ground call cancels taxi and permits fresh request',function()
  local s=cleared();roll(s)
  s.one:place(strip(0,-115),false,7);s:run(2)
  s:press('^4');s:run(1)
  s.one:place(strip(0,-20),false,7);s:run(s.calls.Ground.duration+3)
  assert(s.flags[4825]~=1 and #s.stops>0)
  ground(s)
end)
test('touchdown during late Tower response cannot produce landing approval',function()
  local s=inbound()
  s:press('^3');s:run(1)
  s.one:place(strip(850,0),false,70);s:run(1)
  assert(s.flags[4823]~=1 and #s.stops>0)
  s:run(3)
  assert(s.flags[4824]==1 and s.flags[4823]~=1)
end)
assert(#failures==0,table.concat(failures,', '))
print('Recovery checks passed',passed)
