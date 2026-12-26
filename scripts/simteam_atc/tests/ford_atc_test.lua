-- luajit ford_atc_test.lua LancerGround.lua [extracted/mission] [durations.lua]
-- Executes the mission Lua against simulated server APIs. No client, cockpit,
-- RF propagation, AI pathfinding or multi-seat network behaviour is simulated.
local bundle=assert(arg[1],'supply the combined Lancer and Ford ATC script')
local L,F=1,5
local base={[L]=4810,[F]=4840}
local function vec(x,z,y) return {x=x,z=z,y=y or 566} end
local cs,sn=math.cos(.70058),math.sin(.70058)
local function strip(a,b,y) return vec(-397988.8+a*cs-b*sn,-17462.4+a*sn+b*cs,y) end
local function final(nm) return strip(1538+nm*1852,0,566+100*nm) end
local stands={
  [L]={vec(-397229.875,-17159.55),vec(-397229.469,-17185.43)},
  [F]={vec(-397559.28,-17439.67),vec(-397615.31,-17489.38),
       vec(-397667.31,-17531.38),vec(-397716.38,-17577.10)}}
-- Optional archive check links every Ford transmission to the channel numbers
-- written into the mission, including the second radio in every Tomcat.
local ford
if arg[2] then
  local env={}
  setfenv(assert(loadfile(arg[2])),env)()
  for _,c in pairs(env.mission.coalition.blue.country)do
    for _,g in pairs((c.plane or {}).group or {})do if g.name=='Ford 1' then ford=g end end
  end
  assert(ford and ford.groupId==F and #ford.units==4,'wrong Ford group in archive')
end
local function checkPreset(channel,freq)
  if not ford then return end
  for _,jet in ipairs(ford.units)do
    assert(jet.skill=='Client' and jet.type=='F-14BU')
    for n=1,2 do
      local r=jet.Radio[n]
      assert(r.channels[channel]==freq and ((r.modulations or {})[channel] or 0)==0,
        jet.name..' radio '..n..' CH '..channel..' does not match '..freq..' AM')
    end
  end
end
local durations=arg[3] and dofile(arg[3]) or {}
local function prepare(mode,lancer,...)
  local s={t=0,jobs={},events={},flags={},log={},menu={[F]={},[L]={}},quiet=false,
           units={},audio={},stops={},notes={},dep={},rec={},airframes={}}
  s.broadcasts,s.history,s.weather,s.problems,s.messages={},{},{},{},{}
  local groups={[L]='Lancer 1-1',[F]='Ford 1'}
  local function log(msg) table.insert(s.log,tostring(msg)) end
  local function unit(n) return s.units[n] end
  local function aircraft(name,id,g,p,player)
    local u={name=name,id=id,group=g,point=p,air=false,v=vec(0,0,0)}
    function u:isExist() return unit(name)==self end
    function u:isActive() return self:isExist() end
    function u:getLife() return self:isExist() and 100 or 0 end
    function u:getID() return id end
    function u:getName() return name end
    function u:getPlayerName() if player and not self.vacant then return 'Pilot-'..id end end
    function u:getGroup() return g end
    function u:getPoint() return self.point end
    function u:getVelocity() return self.v end
    function u:inAir() return self.air end
    function u:getCategory() return 1 end
    function u:getDesc() return {category=0,typeName=g.id==F and 'F-14BU' or 'F-4E-45MC'} end
    function u:move(loc,flying,speed)
      self.point,self.air=loc,flying
      self.v=vec(-cs*(speed or 0),-sn*(speed or 0),0)
    end
    s.units[name]=u
    return u
  end
  local function group(id,name)
    local g={id=id}
    function g:getID() return id end
    function g:getName() return name end
    function g:getUnits()
      local a={}
      for _,u in pairs(s.units)do if u.group==self then a[#a+1]=u end end
      table.sort(a,function(a,b)return a.name<b.name end)
      return a
    end
    function g:isExist() return #self:getUnits()>0 end
    function g:destroy() for _,u in ipairs(self:getUnits())do s.units[u.name]=nil end end
    s.airframes[name]=g
    return g
  end
  for id,n in pairs(groups) do group(id,n) end
  function s:fire(e,u)
    for h in pairs(self.events)do h:onEvent({id=e,initiator=u,time=self.t}) end
  end
  function s:join(id,slot,newID)
    local n=groups[id]
    local u=aircraft(n..'-'..slot,newID or (id==L and slot or 8+slot),self.airframes[n],
                     stands[id][slot],id==F or slot==1)
    self:fire(15,u)
    return u
  end
  function s:leave(u)
    self:fire(20,u)
    self.units[u.name]=nil
  end
  if lancer then s.lancer=s:join(L,1);s.wing=s:join(L,2) end
  for _,slot in ipairs({...})do local u=s:join(F,slot);s.ford=s.ford or u end
  function s:run(dt)
    local stop=self.t+dt
    while self.t<stop-.00001 do
      self.t=math.min(stop,self.t+.25)
      for i=1,#self.jobs do
        local j=self.jobs[i]
        if j.t and j.t<=self.t+.00001 then
          j.t=j.fn(j.arg,self.t)
          assert(not j.t or j.t>self.t,'timer did not advance')
        end
      end
    end
  end
  local function add(id,name,parent,fn,arg)
    local path={unpack(parent or {})}
    path[#path+1]=name
    local key=table.concat(path,'/')
    assert(not s.menu[id][key],'duplicate F10 item '..key)
    s.menu[id][key]={name=name,fn=fn,arg=arg}
    return path
  end
  local function remove(id,path)
    local key=table.concat(assert(path,'broad F10 deletion'),'/')
    for k in pairs(s.menu[id])do
      if k==key or k:sub(1,#key+1)==key..'/' then s.menu[id][k]=nil end
    end
  end
  function s:find(id,key)
    for _,m in pairs(self.menu[id])do if m.fn and m.name:lower():find(key) then return m end end
  end
  function s:press(id,key)
    local m=assert(self:find(id,key),groups[id]..' missing '..key..' / '..table.concat(self.log,' / '))
    m.fn(m.arg)
    return m
  end
  local timer={getTime=function()return s.t end,getAbsTime=function()return 28800+s.t end,
    scheduleFunction=function(fn,a,t)table.insert(s.jobs,{fn=fn,arg=a,t=t});return #s.jobs end,
    removeFunction=function(k)s.jobs[k].t=nil end}
  local field={getName=function()return 'Nellis' end,getID=function()return 4 end,
    getPoint=function()return vec(-398195,-17233)end,isExist=function()return true end,
    getParking=function()return {{Term_Index=135,vTerminalPos=vec(-397278.97,-17160.37)},
      {Term_Index=136,vTerminalPos=vec(-397278.84,-17186.24)}} end,
    getRadioSilentMode=function()return s.quiet end,
    setRadioSilentMode=function(_,q)assert(type(q)=='boolean');s.quiet=q end}
  local world={VolumeType={SPHERE=0,BOX=1},event={S_EVENT_ENGINE_STARTUP=18,S_EVENT_ENGINE_SHUTDOWN=19,
    S_EVENT_PLAYER_LEAVE_UNIT=20,S_EVENT_BIRTH=15,S_EVENT_TAKEOFF=3,S_EVENT_LAND=4,
    S_EVENT_DEAD=8,S_EVENT_CRASH=5,S_EVENT_EJECTION=6,S_EVENT_MISSION_END=12,
    S_EVENT_RUNWAY_TAKEOFF=54,S_EVENT_RUNWAY_TOUCH=55},
    addEventHandler=function(h)s.events[h]=true end,removeEventHandler=function(h)s.events[h]=nil end,
    getAirbases=function()return {field}end,
    searchObjects=function(_,volume,fn,data)
      local v=volume.params
      for _,u in pairs(s.units)do
        local a,b=u.point,v.point
        if (a.x-b.x)^2+(a.y-b.y)^2+(a.z-b.z)^2<=v.radius^2 and fn(u,data)==false then break end
      end
    end}
  local calls={}
  local function capture(registry)
    return setmetatable({}, {__newindex=function(t,k,fn)
      if k~='start' then rawset(t,k,fn);return end
      rawset(t,k,function(c)
        if mode.captions then c.captions=true end
        registry[c.groupId]=c.calls
        for _,clip in pairs(c.calls)do calls[clip.file]=clip end
        return fn(c)
      end)
    end})
  end
  local function issue(cond,msg)
    if not cond then table.insert(s.problems,msg) end
  end
  if mode.instantWeather then
    world.weather={
     setFogThickness=function(x) s.thickness=x end,
     setFogVisibilityDistance=function(x) s.visibility=x end}
  elseif not mode.noWeather then
    world.weather={setFogAnimation=function(keys)
      table.insert(s.weather,{t=s.t,keys=keys})
      if mode.failWeather then error('intentional weather failure') end
    end}
  end
  local function lookup(file)
    for _,reg in ipairs({s.dep,s.rec}) do
      for _,r in pairs(reg) do
        for _,clip in pairs(r)do
          if clip.file==file then return clip end
        end
      end
    end
    return calls[file]
  end
  local actions={
    setUserFlag=function(k,v)s.flags[tonumber(k)]=v end,
    outTextForGroup=function(id,text)assert(groups[id]);s.notes[id]=text;table.insert(s.messages,{id=id,t=s.t,text=text}) end,
    outSoundForGroup=function(id)assert(groups[id])end,
    radioTransmission=function(file,pos,mod,loop,hz,power,name)
      assert(mod==0 and power>0 and pos.y>0)
      if loop then
        issue(hz==270100000 and mod==0 and power==100,'ATIS UHF configuration')
        issue(s.atis==nil,'two live broadcasts on 270.100')
        if mode.failBravo and file:find('Bravo') then error('intentional Bravo failure') end
        s.atis=file
        s.atisName=name
        local station={action='start',file=file,t=s.t,name=name,pos=pos}
        table.insert(s.broadcasts,station);table.insert(s.history,station)
        return
      end
      local clip=lookup(file)
      local length=durations[file] or (not arg[3] and clip and clip.duration)
      assert(length,'unregistered clip '..file)
      issue(hz~=270100000,'non-ATIS stepped on ATIS')
      for _,tx in ipairs(s.audio)do
        assert(tx.hz~=hz or tx.stop<=s.t,'overlapping '..tx.file..' and '..file)
      end
      table.insert(s.audio,{file=file,name=name,hz=hz,stop=s.t+length,start=s.t,pos=pos})
    end,
    stopRadioTransmission=function(name)
      if name==s.atisName then
        table.insert(s.history,{action='stop',name=name,t=s.t})
        s.atis,s.atisName=nil,nil
      elseif name and name:find('NELLIS_') then issue(false,'stop without matching transmitter '..name) end
      for _,tx in ipairs(s.audio)do if tx.name==name then tx.stop=math.min(tx.stop,s.t) end end
      table.insert(s.stops,name)
    end}
  local E=setmetatable({
    SimTeamATC=capture(s.dep),SimTeamRecovery=capture(s.rec),
    env={mission={start_time=28800,theatre='Nevada'},info=log,error=log,warning=log},
    world=world,timer=timer,radio={modulation={AM=0,FM=1}},
    trigger={action=actions,misc={getUserFlag=function(k)return s.flags[tonumber(k)] or 0 end}},
    missionCommands={addCommandForGroup=add,addSubMenuForGroup=add,removeItemForGroup=remove},
    Unit={Category={AIRPLANE=0,HELICOPTER=1,GROUND_UNIT=2},getByName=unit},
    Group={Category={AIRPLANE=0,HELICOPTER=1},getByName=function(n)
      local g=s.airframes[n];if g and g:isExist() then return g end end},
    Object={Category={UNIT=1,STATIC=3}},country={id={USA=2}},
    Airbase={getByName=function(n)if n=='Nellis' then return field end end},
    coalition={addStaticObject=function(_,v)return v end,addGroup=function(nation,kind,d)
      if kind~=0 then return {isExist=function()return true end,destroy=function()end} end
      local g=group(nation==2 and 801 or 802,d.name)
      for i,v in ipairs(d.units)do aircraft(v.name,g.id*10+i,g,vec(v.x,v.y),false)end
      if nation==2 then assert(not s.eagle);s.eagle=g end
      return g
    end}}, {__index=_G})
  s.env=E
  if mode.noStop then actions.stopRadioTransmission=nil end
  E._G=E
  setfenv(assert(loadfile(bundle)),E)()
  s:run(60) -- allow the helicopter exchange to finish
  return s
end

local mhz={delivery=289.4,startup=275.8,taxi=275.8,takeoff=327,busy=327,interrupt=327,
           Approach=279.7,Visual=279.7,Tower=327,GoAround=327,Exit=327,Ground=275.8,Ramp=275.8}
local function check(s,id,key,index)
  local registry=key:match('^%u') and s.rec or s.dep
  local clip=assert(registry[id][key])
  local tx=assert(s.audio[index],'missing '..key..' / '..table.concat(s.log,' / '))
  assert(tx.file==clip.file,'expected '..clip.file..', got '..tx.file)
  assert(tx.file~=registry[id==F and L or F][key].file,'callsign mix-up on '..key)
  if id==F then checkPreset(clip.channel,mhz[key]) end
  assert(tx.hz==math.floor(mhz[key]*1000000+.5),'wrong frequency for '..key)
  return clip.duration
end
local function exchange(s,id,key,command,offset)
  local n=#s.audio
  s:press(id,'^'..command)
  s:run(.5)
  local length=check(s,id,key,n+1)
  if offset then assert(s.flags[base[id]+offset]~=1,key..' advanced during readback') end
  s:run(length+1)
  assert(#s.audio==n+1,key..' overlapped or repeated')
  if offset then assert(s.flags[base[id]+offset]==1,key..' failed to complete') end
end
local function start(s,id)
  exchange(s,id,'delivery',1)
  exchange(s,id,'startup',2,1)
  s:fire(18,id==F and s.ford or s.lancer)
  s:run(60)
end
local function hold(s,id)
  local u=id==F and s.ford or s.lancer
  local h=vec(-396856,-16642+(id==L and -45 or 0))
  u:move(vec(u.point.x-25,u.point.z),false,3);s:run(1)
  assert(s.flags[base[id]]==1)
  u:move(h,false,4);s:run(1)
  u:move(h,false,0);s:run(2.5)
  assert(not s:find(id,'^4') and s.flags[base[id]+4]~=1,'early stop')
  s:run(2)
  assert(s:find(id,'^4') and s.flags[base[id]+4]==1,'hold not detected')
end
local function roll(s,id)
  local u=id==F and s.ford or s.lancer
  u:move(strip(1200,0),false,25);s:run(1)
  u:move(strip(900,0,600),true,98);s:run(12)
  u:move(vec(-389819,-17700,1219),true,165);s:run(3)
  assert(s.flags[base[id]+5]==1 and not next(s.menu[id]),'departure not released')
end
local function ready(s)
  start(s,F)
  exchange(s,F,'taxi',3,2)
  hold(s,F)
end
local function inbound(s,id)
  local u=id==F and s.ford or s.lancer
  u:move(vec(-298267,-5982,4572),true,152);s:run(3)
  assert(s.flags[base[id]+10]==1 and s.quiet,'recovery not armed')
  exchange(s,id,'Approach',1,11)
  u:move(vec(-343758,-4972,4572),true,152);s:run(3)
  assert(not s:find(id,'^2'),'premature visual')
  u:move(vec(-355836,8152,4572),true,144);s:run(3)
  u:move(vec(-361302,15549,4572),true,140);s:run(3)
  exchange(s,id,'Visual',2,12)
  u:move(final(5),true,84);s:run(2)
end
local function land(s,id,slot)
  local u=id==F and s.ford or s.lancer
  assert(s.flags[base[id]+13]==1,'landing not cleared')
  local n=#s.audio
  u:move(strip(1100,0),false,60);s:run(1)
  assert(#s.audio==n,'premature handoff')
  u:move(strip(700,0),false,33);s:run(3)
  s:run(check(s,id,'Exit',n+1)+1)
  assert(s.flags[base[id]+14]==1 and not s:find(id,'^4'),'Ground offered on runway')
  u:move(strip(0,-115),false,7);s:run(2)
  exchange(s,id,'Ground',4,15)
  n=#s.audio
  if id==F then
    u:move(stands[L][1],false,0);s:run(7)
    assert(#s.audio==n,'Ford signed off at Lancer parking')
  end
  u:move(stands[id][slot],false,0);s:run(4)
  assert(#s.audio==n,'sign-off before stop confirmed')
  s:run(3);s:run(check(s,id,'Ramp',n+1)+2)
  assert(s.flags[base[id]+16]==1 and not next(s.menu[id]),'no sign-off')
end

local function recover(s,id,slot)
  exchange(s,id,'Tower',3,13)
  land(s,id,slot)
end

local failures=0
local function test(name,fn)
  local ok,err=xpcall(fn,debug.traceback)
  print(ok and 'PASS' or 'FAIL',name,err or '')
  if not ok then failures=failures+1 end
end

-- Use the same server and flight mocks for both the framework and ATIS cases.
if arg[3] then
  assert(loadfile('atis_cases.lua'))(test,prepare,L,F,base,vec,final,exchange,recover,checkPreset,durations)
  assert(failures==0,failures..' ATIS scenarios failed')
  return
end
local function setup(...) return prepare({},...) end
if ford then
  test('eight Tomcat radio banks, CH 2 Clearance and CH 11 ATIS',function()
    checkPreset(2,289.4);checkPreset(11,270.1)
  end)
end
for i=1,4 do
  test('Ford 1-'..i..' alone, cold departure through Fox Row recovery',function()
    local s=setup(false,i)
    assert(s.atis and s.quiet and not next(s.menu[L]),'absent Lancer or ATIS error')
    ready(s);exchange(s,F,'takeoff',4,3);roll(s,F)
    assert(not s.quiet and not s.eagle and s.flags[4810]~=1,'Ford changed Lancer')
    inbound(s,F);recover(s,F,i)
    local n=#s.audio
    s:run(90)
    assert(not s.quiet and n==#s.audio and s.flags[4808]~=1,'stale audio or flags')
  end)
end
test('four Ford clients share one menu, one lead and one response per exchange',function()
  local s=setup(false,3,4)
  local m=s:press(F,'^1')
  m.fn(m.arg) -- second crew clicks before menu refresh
  s:run(s.dep[F].delivery.duration+2)
  m.fn(m.arg);s:run(1)
  assert(#s.audio==1 and s:find(F,'^2'),'duplicate or stale request')
  local late=s:join(F,1);s:join(F,2);s:run(2)
  exchange(s,F,'startup',2,1)
  s:fire(18,late);s:run(1)
  if s:find(F,'^3') then s:press(F,'^3') end
  s:run(s.dep[F].taxi.duration+2)
  assert(s.flags[4842]~=1,'late join stole lead')
  s:fire(18,s.ford);s:run(3)
  exchange(s,F,'taxi',3,2)
  hold(s,F)
end)
test('radio contention, native ATC lock, Eagle and the shared 21R reservation',function()
  local s=setup(true,1)
  assert(s:find(F,'^1') and s:find(L,'^1'),'missing flight')
  s:press(F,'native')
  assert(s.quiet and s:find(F,'^1') and s:find(L,'^1'),'field unmuted during other session')
  local n=#s.audio
  s:press(F,'^1');s:press(L,'^1');s:run(1)
  s:run(check(s,F,'delivery',n+1)+1)
  assert(#s.audio==n+1 and s:find(L,'^1'),'busy channel lost request state')
  start(s,L)
  exchange(s,F,'startup',2,1)
  s:fire(18,s.ford);s:run(60)
  exchange(s,F,'taxi',3,2);hold(s,F)
  s:press(L,'^3');s:run(3)
  assert(s.eagle and s.flags[4830]==1,'no Eagle on Lancer request')
  s:run(s.dep[L].precedingTaxi.duration+1)
  for _,jet in ipairs(s.eagle:getUnits())do jet:move(vec(-397355,jet.point.z),false,5)end
  s:run(s.dep[L].taxi.duration+5)
  assert(s.flags[4812]==1 and s.flags[4830]==2,'CAP or Lancer not released')
  hold(s,L)
  s:press(F,'^4');s:run(s.dep[F].busy.duration+1)
  assert(s.flags[4843]~=1,'Ford cleared ahead of Eagle')
  for _,jet in ipairs(s.eagle:getUnits())do jet:move(vec(-394000,-18000,1300),true,165)end
  s:run(3)
  assert(s.flags[4830]==3)
  exchange(s,L,'takeoff',4,3)
  exchange(s,F,'busy',4)
  assert(s.flags[4843]~=1,'double clearance')
  roll(s,L)
  assert(s.quiet,'Lancer released Ford silence')
  exchange(s,F,'takeoff',4,3);roll(s,F)
  assert(not s.quiet)
  inbound(s,F);inbound(s,L)
  recover(s,F,1);assert(s.quiet,'Ford released Lancer silence')
  recover(s,L,1);assert(not s.quiet)
end)
test('incursion interrupts Tower and landing requires a fresh final',function()
  local s=setup(false,2,4)
  local crossing=s.units['Ford 1-4']
  ready(s)
  s:press(F,'^4');s:run(1)
  local n=#s.audio
  crossing:move(strip(0,0),false,6);s:run(2)
  s:run(check(s,F,'interrupt',n+1)+1)
  assert(#s.stops>0 and s.flags[4843]~=1,'interrupted takeoff still active')
  crossing:move(stands[F][4],false,0);s:run(1)
  exchange(s,F,'takeoff',4,3);roll(s,F);inbound(s,F)
  crossing=s:join(F,1) -- late Ford 1-1 is traffic, not the current reference aircraft
  crossing:move(strip(0,0),false,6)
  exchange(s,F,'GoAround',3)
  assert(s.flags[4853]~=1 and s.flags[4857]==1)
  crossing:move(stands[F][1],false,0);s:run(5)
  assert(not s:find(F,'^3'),'stale final')
  s.ford:move(final(12),true,110);s:run(2)
  s.ford:move(final(6),true,85);s:run(2)
  recover(s,F,2)
end)
test('empty host, late join, departure disconnect, new ID and native abort',function()
  local s=setup(false)
  assert(not s.quiet and not next(s.menu[F]) and not next(s.menu[L]))
  s.ford=s:join(F,4);s:run(4)
  local m=s:press(F,'^1');s:run(1)
  s:leave(s.ford);s:run(6)
  assert(#s.stops>0 and not s.quiet and not next(s.menu[F]),'orphaned session')
  s.ford=s:join(F,4,104);s:run(4)
  local n=#s.audio
  m.fn(m.arg);s:run(1)
  assert(#s.audio==n,'stale request from first connection')
  exchange(s,F,'delivery',1)
  s:press(F,'native');s:run(5)
  assert(not s.quiet and not next(s.menu[F]),'abort left menu or mute')
end)
test('unused 21R clearance times out and cannot be replayed or reused',function()
  local s=setup(false,2)
  ready(s)
  local old=s:find(F,'^4')
  exchange(s,F,'takeoff',4,3)
  s:run(115)
  local count=#s.audio
  s:press(F,'say again')
  assert(#s.audio==count,'replay extends past clearance expiry')
  s:run(6)
  assert(s.flags[4843]~=1 and s:find(F,'^4'),'stale departure authorization')
  local n=#s.audio
  s:press(F,'say again');s:run(1)
  assert(#s.audio==n,'expired clearance replayed')
  old.fn(old.arg);s:run(1)
  assert(#s.audio==n,'expired F10 command reused')
  exchange(s,F,'takeoff',4,3);roll(s,F)
end)
test('simultaneous finals, queued wave-off on Tower, rejoin after runway vacated',function()
  local s=setup(true,4)
  -- Arrival-only scenario. Fly both clients out of the departure controller.
  s.ford:move(vec(-389819,-17700,1219),true,165)
  s.lancer:move(vec(-389819,-18500,1219),true,165)
  s:run(20)
  inbound(s,F);inbound(s,L)
  s.lancer:move(final(8),true,84);s:run(2)
  local n=#s.audio
  s:press(F,'^3')
  local old=s:press(L,'^3')
  assert(s.flags[4827]==1 and s.flags[4823]~=1,'second flight not sent around')
  assert(#s.audio==n+1,'stepped on Tower')
  s:run(check(s,F,'Tower',n+1)+1)
  s:run(check(s,L,'GoAround',n+2)+1)
  assert(s.flags[4853]==1 and not s:find(L,'^3'),'conflicting Tower approvals')
  s.lancer:move(final(12),true,96);s:run(2)
  land(s,F,4)
  s.lancer:move(final(6),true,84);s:run(2)
  n=#s.audio
  old.fn(old.arg);s:run(1)
  assert(#s.audio==n,'previous approach revived')
  recover(s,L,1)
  assert(not s.quiet)
end)
test('Ford loss on final releases Tower, fresh crew joins at PLAZA',function()
  local s=setup(false,3)
  ready(s);exchange(s,F,'takeoff',4,3);roll(s,F)
  inbound(s,F)
  local old=s:press(F,'^3');s:run(1)
  s:leave(s.ford);s:run(4)
  assert(s.flags[4853]~=1 and not next(s.menu[F]) and not s.quiet,'orphaned approach')
  s.ford=s:join(F,1,121)
  s.ford:move(vec(-343758,-4972,4572),true,152);s:run(4)
  local n=#s.audio
  old.fn(old.arg);s:run(1)
  assert(#s.audio==n,'stale arrival command')
  exchange(s,F,'Approach',1,11)
  s:press(F,'native');s:run(3)
  assert(not s.quiet and not next(s.menu[F]),'arrival abort left menu or mute')
end)
test('departing Ford lead leaves an empty aircraft while another pilot remains',function()
  local s=setup(true,1,3)
  local m=s:press(F,'^1');s:run(2)
  s:fire(20,s.ford)
  s.ford.vacant=true -- retained unit object is no longer crewed
  s:run(3)
  local n=#s.audio
  assert(s.quiet and #s.stops>0 and s:find(F,'^1') and s:find(L,'^1'),'lead loss orphaned ATC')
  m.fn(m.arg);s:run(1)
  assert(#s.audio==n,'lost pilot still controls radio')
  s.ford=s.units['Ford 1-3']
  start(s,F)
  exchange(s,F,'taxi',3,2);hold(s,F)
  assert(s:find(L,'^1') and s.flags[4811]~=1,'Ford took Lancer ATC')
end)
test('moving out of Echo cancels Tower, return requires a fresh stop and request',function()
  local s=setup(false,4)
  ready(s)
  local old=s:press(F,'^4');s:run(1)
  s.ford:move(vec(-396960,-16740),false,4);s:run(2)
  assert(#s.stops>0 and not s:find(F,'^4') and s.flags[4843]~=1)
  s.ford:move(vec(-396856,-16642),false,0);s:run(2.5)
  assert(s.flags[4844]~=1)
  s:run(2)
  local n=#s.audio
  old.fn(old.arg);s:run(1)
  assert(#s.audio==n,'withdrawn Echo clearance reused')
  exchange(s,F,'takeoff',4,3);roll(s,F)
end)
test('missing Ford engine event requires explicit fallback confirmation',function()
  local s=setup(true,3)
  exchange(s,F,'delivery',1);exchange(s,F,'startup',2,1)
  s:fire(18,s.lancer);s:run(105)
  local n=#s.audio
  if s:find(F,'^3') then s:press(F,'^3') end
  s:run(3)
  assert(#s.audio==n and s.flags[4842]~=1,'Lancer start or timer authorized Ford taxi')
  s:press(F,'confirm engines')
  exchange(s,F,'taxi',3,2)
end)
test('split Ford flight cannot install two group menus during a late recovery',function()
  local s=setup(false,1,2)
  local wing=s.units['Ford 1-2']
  wing:move(vec(-298267,-5982,4572),true,152);s:run(3)
  assert(s:find(F,'^1 request') and not s:find(F,'^1 check'),'wingman replaced departure')
  assert(s.flags[4850]~=1 and s.quiet,'mixed Ford controllers')
  wing:move(vec(-320000,-5200,4572),true,152)
  ready(s);exchange(s,F,'takeoff',4,3);roll(s,F)
  wing:move(vec(-343758,-4972,4572),true,152);s:run(3)
  assert(s:find(F,'^1 check') and s.quiet,'recovery lost after departure / '..table.concat(s.log,' / '))
  exchange(s,F,'Approach',1,11)
end)
assert(failures==0,failures..' failed Ford ATC tests')
