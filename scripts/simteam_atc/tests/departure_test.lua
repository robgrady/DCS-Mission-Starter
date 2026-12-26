-- Run in this directory: luajit departure_test.lua [engine.lua] [Nellis.lua]
-- Use "-" as the second argument for the independent minimal adapter.
-- Public DCS scripting API model for the single-player F-4E + AI exercise.
-- This does not start DCS, play audio, or prove reception or AI pathfinding.
local engineFile = arg[1] or '../src/SimTeamATC.lua'
local adapterFile = arg[2] or '../src/Nellis.lua'
local function fixture()
  local function exchange(name,ch,mhz)
    return {file='l10n/DEFAULT/'..name..'.ogg',duration=6.25,channel=ch,mhz=mhz,text=name}
  end
  return {
    unit='Lancer 1-1-1', groupId=1,menu='Lancer ATC',airbase='Nellis',airbaseId=4,
    tx={x=-397550,y=605,z=-17710},
    runway={name='21R',x=-397988.8,z=-17462.4,course=.70058,length=3076,width=46},
    hold={x=-396915,z=-16728,radius=100}, captions=true,
    calls={
      delivery=exchange('delivery',2,289.4),startup=exchange('startup',3,275.8),
      taxi=exchange('taxi',3,275.8),takeoff=exchange('takeoff',4,327),
      busy=exchange('busy',4,327)
    }
  }
end
local function vec(x,z,y) return {x=x,z=z,y=y or 566} end
local function distance(a,b)
  return math.sqrt((a.x-b.x)^2+(a.z-b.z)^2+((a.y or 0)-(b.y or 0))^2)
end
local function vehicle(name,id,gid,x,z)
  local group={getID=function()return gid end,getName=function()return gid==1 and 'Lancer 1-1' or 'Other traffic' end}
  local v={p=vec(x,z),speed=0,airborne=false,alive=true}
  function v:getName()return name end
  function v:getID()return id end
  function v:getGroup()return group end
  function v:getCategory()return 1 end
  function v:getDesc()return {category=0,typeName='F-4E-45MC'} end
  function v:isExist()return self.alive end
  function v:isActive()return self.alive end
  function v:getLife()return self.alive and 100 or 0 end
  function v:inAir()return self.airborne end
  function v:getPoint()return self.p end
  function v:getVelocity()return vec(self.speed,0,0) end
  return v
end
local function trial(opts)
  opts=opts or {}
  local S={now=0,jobs={},events={},menu={},flags={[4808]=0},captions={},log={},
    broadcasts={},radio={},tones={},changes={},parked={},flyby={},silence=opts.silent or false}
  local lead=vehicle('Lancer 1-1-1',1,1,-397229.875,-17159.551)
  local two=vehicle('Lancer 1-1-2',2,1,-397229.469,-17185.434)
  S.lead,S.two=lead,two
  local aircraft={lead,two}
  function S:run(duration)
    local finish=self.now+duration
    while self.now<finish-.0001 do
      self.now=math.min(finish,self.now+.25)
      for i=1,#self.jobs do
        local j=self.jobs[i]
        if j.t and j.t<=self.now+.00001 then
          j.t=j.fn(j.arg,self.now)
          assert(j.t==nil or (type(j.t)=='number' and j.t>self.now),'timer failed to advance')
        end
      end
    end
  end
  function S:fire(event,u)
    local bag={}
    for h in pairs(self.events)do bag[#bag+1]=h end
    for _,h in ipairs(bag)do h:onEvent({id=event,initiator=u or lead,time=self.now}) end
  end
  function S:move(x,z,speed,air)
    lead.p=vec(x,z,air and 820 or 566)
    lead.speed,lead.airborne=speed or 0,air or false
  end
  local function record(t,x) t[#t+1]=x end
  local function add(id,name,parent,fn,param)
    assert(id==1 and type(name)=='string','menu addressed to another flight')
    local path={unpack(parent or {})}
    path[#path+1]=name
    S.menu[table.concat(path,'/')]={path=path,name=name,fn=fn,param=param}
    return path
  end
  local function remove(id,path)
    assert(id==1 and path,'do not erase unrelated F10 menus')
    local key=table.concat(path,'/')
    for item in pairs(S.menu)do
      if item==key or item:sub(1,#key+1)==key..'/' then S.menu[item]=nil end
    end
  end
  function S:labels()
    local a={};for _,m in pairs(self.menu)do record(a,m.name)end
    table.sort(a);return table.concat(a,' / ')
  end
  function S:find(pattern)
    for _,m in pairs(self.menu)do
      if m.fn and m.name:lower():find(pattern) then return m end
    end
  end
  function S:press(pattern)
    local m=assert(self:find(pattern),'missing '..pattern..' in '..self:labels())
    m.fn(m.param)
  end
  local timer={
    getTime=function()return S.now end,
    getAbsTime=function()return S.now+28800 end,
    scheduleFunction=function(f,a,t)
      record(S.jobs,{fn=f,arg=a,t=t});return #S.jobs
    end,
    removeFunction=function(i)S.jobs[i].t=nil end
  }
  local field={
    getID=function()return 4 end,getName=function()return 'Nellis' end,
    isExist=function()return true end,
    getPoint=function()return vec(-398195,-17233) end,
    getParking=function(_,available)
      assert(available)
      return {{Term_Index=135,vTerminalPos=vec(-397278.97,-17160.37)},
              {Term_Index=136,vTerminalPos=vec(-397278.84,-17186.24)}}
    end,
    getRadioSilentMode=function()return S.silence end,
    setRadioSilentMode=function(_,val)
      assert(type(val)=='boolean');S.silence=val;record(S.changes,val)
    end
  }
  if opts.noSilent then field.setRadioSilentMode=nil end
  local W={
    VolumeType={SPHERE=0,BOX=1},event={S_EVENT_ENGINE_STARTUP=18,S_EVENT_ENGINE_SHUTDOWN=19,
      S_EVENT_TAKEOFF=3,S_EVENT_LAND=4,S_EVENT_DEAD=8,S_EVENT_CRASH=5,S_EVENT_BIRTH=15,
      S_EVENT_EJECTION=6,S_EVENT_MISSION_END=12,S_EVENT_PLAYER_LEAVE_UNIT=20,
      S_EVENT_RUNWAY_TAKEOFF=54,S_EVENT_RUNWAY_TOUCH=55},
    addEventHandler=function(h)S.events[h]=true end,
    removeEventHandler=function(h)S.events[h]=nil end,
    getAirbases=function()return {field} end,
    searchObjects=function(cat,volume,handler,data)
      if opts.scanFault then error('injected runway search failure') end
      local p=volume.params
      local candidates={unpack(aircraft)}
      if S.other then record(candidates,S.other) end
      for _,u in ipairs(candidates)do
        if not p.radius or distance(u.p,p.point)<=p.radius then
          if handler(u,data)==false then break end
        end
      end
    end
  }
  local A={
    setUserFlag=function(k,v)S.flags[tonumber(k)]=v end,
    outTextForGroup=function(id,txt,t)assert(id==1);record(S.captions,txt)end,
    outSoundForGroup=function(id,path)assert(id==1);record(S.tones,path)end,
    radioTransmission=function(file,pos,mod,loop,hz,watts,name)
      if opts.radioFault and not loop then error('injected transmitter failure') end
      local m={file=file,pos=pos,mode=mod,loop=loop,hz=hz,power=watts,name=name,t=S.now}
      record(loop and S.broadcasts or S.radio,m)
    end,
    stopRadioTransmission=function(name)assert(name~="NELLIS_ALPHA");S.cancelled=name end
  }
  local function log(m)record(S.log,tostring(m)) end
  local E=setmetatable({
    env={mission={start_time=28800,theatre='Nevada'},info=log,error=log,warning=log},
    timer=timer, world=W, missionCommands={addCommandForGroup=add,addSubMenuForGroup=add,removeItemForGroup=remove},
    trigger={action=A,misc={getUserFlag=function(k)return S.flags[tonumber(k)] or 0 end}},
    radio={modulation={AM=0,FM=1}},
    Group={Category={HELICOPTER=1,AIRPLANE=0},getByName=function(n)if n=='Lancer 1-1' then return lead:getGroup()end end},
    Unit={Category={AIRPLANE=0,HELICOPTER=1,GROUND_UNIT=2},getByName=function(name)
      for _,u in ipairs(aircraft)do if u:getName()==name and u.alive then return u end end
    end},
    Object={Category={UNIT=1,STATIC=3}},
    Airbase={getByName=function(k)if k=='Nellis' and not opts.byId then return field end end},
    country={id={USA=2}},
    coalition={
      addGroup=function(nation,category,d)
        if category==0 then
          if opts.noEagle then return nil end
          local wing={data=d,jets={},live=true}
          local gid=nation==2 and 801 or 802
          function wing:isExist() return self.live end
          function wing:getID() return gid end
          function wing:getUnits() return self.jets end
          function wing:destroy()
            self.live=false
            for _,u in ipairs(self.jets)do u.alive=false end
          end
          for i,jet in ipairs(d.units) do
            local u=vehicle(jet.name,gid*10+i,gid,jet.x,jet.y)
            u.airborne=nation~=2
            record(wing.jets,u)
            record(aircraft,u)
          end
          if nation==2 then
            assert(not S.eagle,'CAP spawned twice')
            S.eagle=wing
          else S.red=wing end
          return wing
        end
        record(S.flyby,d);return {isExist=function()return true end,destroy=function()d.removed=true end}
      end,
      addStaticObject=function(_,v) record(S.parked,v);return v end
    }
  },{__index=_G})
  E._G=E
  local function execute(name)return setfenv(assert(loadfile(name)),E)()end
  -- Capture the profile as it is registered, including in a complete exported
  -- DO SCRIPT FILE. Leave the actual runtime and mission script unchanged.
  E.SimTeamATC=setmetatable({}, {__newindex=function(t,k,v)
    if k=='start' then
      rawset(t,k,function(c)
        S.cfg=c
        S.state=v(c)
        return S.state
      end)
    else rawset(t,k,v) end
  end})
  execute(engineFile)
  if adapterFile=='-' then E.SimTeamATC.start(fixture())
  elseif adapterFile~='--bundle' then execute(adapterFile) end
  S:run(6)
  assert(S.cfg,'adapter has not initialized SimTeamATC')
  return S
end

local function unset(s,k) return s.flags[k]~=1 end
local keys={delivery='1',startup='2',taxi='3',takeoff='4',busy='4'}
local frequencies={precedingTaxi=275800000,precedingTower=327000000,delivery=289400000,startup=275800000,taxi=275800000,takeoff=327000000,busy=327000000,interrupt=327000000}
local function label(s,k)
  local call=s.cfg.calls[k]
  if call and call.label then
    local name=call.label:lower():gsub('([^%w])','%%%1')
    if s:find(name) then return name end
  end
  return '^'..keys[k]
end
local function checkRadio(s,k,before)
  local m=s.radio[#s.radio]
  assert(#s.radio==before+1 and m.file==s.cfg.calls[k].file,
    k..' transmission missing or incorrect. F10 '..s:labels()..' Log '..table.concat(s.log,' | '))
  assert(m.hz==frequencies[k] and m.mode==0 and not m.loop and m.power>0,k..' radio plan mismatch')
end
local function request(s,k,flag,repeatLast)
  local c=s.cfg.calls[k]
  -- Normal requests are made on a quiet channel. The collision case below
  -- deliberately keys the menu over traffic without using this helper.
  local last=s.radio[#s.radio]
  local advisory=s.cfg.calls.traffic
  if advisory and last and last.file==advisory.file and s.now<last.t+advisory.duration+.6 then
    s:run(last.t+advisory.duration+.6-s.now)
  end
  local before=#s.radio
  s:press(repeatLast and 'say again' or label(s,k))
  if k=='taxi' and not repeatLast and s.flags[4832]==1 and not s.eagle then
    s:run(3)
    if s.cfg.calls.precedingTaxi then
      checkRadio(s,'precedingTaxi',before)
      before=before+1
      s:run(s.cfg.calls.precedingTaxi.duration+1)
      assert(unset(s,4812))
    end
    assert(s.flags[4830]==1 and s.eagle and #s.radio==before,'Eagle release failed / '..table.concat(s.log,'|'))
    for _,u in ipairs(s.eagle.jets) do u.p=vec(-397355,u.p.z) end
    s:run(2)
    assert(s.flags[4830]==2,'Eagle taxi movement not detected')
    for _,u in ipairs(s.eagle.jets) do u.airborne=true;u.p=vec(-394000,-18000,1300) end
    s:run(2)
    assert(s.flags[4830]==3)
  end
  s:run(.5)
  checkRadio(s,k,before)
  if flag then assert(unset(s,flag),'clearance committed before transmission ended') end
  s:run(c.duration+1)
  if flag then assert(s.flags[flag]==1,k..' flag missing') end
end
local function ready(opts)
  local s=trial(opts)
  assert(s.silence,'native ATC did not go silent. '..table.concat(s.log,' / '))
  assert(s:find('say again'),'repeat missing '..s:labels())
  assert(not s:find('^4'),'premature tower menu')
  request(s,'delivery')
  request(s,'startup',4811)
  s:fire(18);s:fire(18);s:run(90)  -- allow time for the engine start and ramp call
  request(s,'taxi',4812)
  assert(unset(s,4810),'taxi flag on stationary jet')
  s:move(-397245,-17160,3);s:run(1)
  assert(s.flags[4810]==1,'taxi movement did not arm FLEX')
  return s
end
local function hold(s)
  local h=s.cfg.hold[1] or s.cfg.hold
  s:move(h.x,h.z,4);s:run(1)
  s:move(h.x,h.z,0);s:run(2.5)
  assert(unset(s,4814),'premature stop')
  s:run(1.5)
  assert(s.flags[4814]==1,'hold not recognized. '..s:labels())
end
local function depart(s,success)
  local r=s.cfg.runway
  s:move(r.x,r.z,45);s:run(1)
  s:move(r.x,r.z,90,true);s:run(12)
  assert(s.flags[4815]==(success and 1 or 2),'unexpected departure grade '..tostring(s.flags[4815]))
  assert(not s.silence,'native ATC still muted on recovery')
  assert(not s:find('^4'),'stale takeoff action')
  assert(s.flags[4808]==0,'departure changed Groom Lake guard')
end
local results={}
local function test(name,fn)
  local ok,err=pcall(fn)
  print(ok and 'PASS' or 'FAIL',name,err or '')
  if not ok then results[#results+1]=name end
end
if adapterFile=='--bundle' then
  test('single ATIS independent loop after two hours, traffic, departure and disconnect',function()
    local s=ready()
    hold(s);request(s,'takeoff',4813);depart(s,true)
    s:fire(18)
    s:run(7200)
    local a=s.broadcasts[1]
    assert(#s.broadcasts==1 and a.loop and a.mode==0 and a.hz==270100000 and a.t==1)
    assert(a.name=='NELLIS_ALPHA' and s.cancelled~='NELLIS_ALPHA')
  end)
  test('Nellis ramp and Alpha are live in the exported bundle',function()
    local s=trial()
    assert(#s.parked==5 and #s.flyby==2)
    local counts={}
    for _,item in ipairs(s.parked)do counts[item.type]=(counts[item.type] or 0)+1 end
    assert(counts['C-130']==1 and counts['F-5E-3']==4)
    assert(#s.broadcasts==1 and s.broadcasts[1].file=='l10n/DEFAULT/NellisAlpha.ogg')
    assert(s.broadcasts[1].hz==270100000 and s.broadcasts[1].mode==0)
    s:run(5)
    assert(#s.tones==1 and s.tones[1]=='l10n/DEFAULT/LancerRamp.ogg')
    s:run(330)
    assert(#s.tones==1 and s.flyby[1].removed and s.flyby[2].removed)
  end)
end
test('nominal F01 start to clear of 21R',function()
  local s=ready();hold(s);request(s,'takeoff',4813);depart(s,true)
end)
test('repeat is idempotent and does not skip startup',function()
  local s=trial({byId=true})
  s:press('say again');assert(#s.radio==0)
  request(s,'delivery')
  request(s,'delivery',nil,true)
  assert(unset(s,4811))
  request(s,'startup',4811)
end)
test('transmit lock and out-of-order requests',function()
  local s=trial()
  assert(not s:find('^2') and not s:find('^3') and not s:find('^4'))
  local action=assert(s:find(label(s,'delivery')))
  action.fn(action.param);action.fn(action.param)
  local repeatAction=s:find('say again')
  if repeatAction then repeatAction.fn(repeatAction.param) end
  s:run(.5);assert(#s.radio==1,'overlapping exchange')
  s:run(s.cfg.calls.delivery.duration+1)
  action.fn(action.param);s:run(1)
  assert(unset(s,4811) and unset(s,4813),'stale callback advanced state')
end)
test('wingman engine event cannot release lead taxi',function()
  local s=trial()
  request(s,'delivery');request(s,'startup',4811)
  s:fire(18,s.two);s:run(1)
  local m=s:find(label(s,'taxi'));if m then m.fn(m.param)end
  s:run(s.cfg.calls.taxi.duration+2)
  assert(unset(s,4812),'taxi cleared on wingman start')
  s:fire(18);s:run(1);request(s,'taxi',4812)
end)
test('wrong stop and rolling reset cannot clear takeoff',function()
  local s=ready();local h=s.cfg.hold[1] or s.cfg.hold
  s:move(-397260,-17165,0);s:run(5)
  assert(unset(s,4814))
  s:move(h.x,h.z,0);s:run(2.5)
  s:move(h.x,h.z,3);s:run(1)
  s:move(h.x,h.z,0);s:run(2)
  local m=s:find(label(s,'takeoff'))
  if m then m.fn(m.param)end
  assert(unset(s,4814) and unset(s,4813))
  for _,v in ipairs(s.radio)do assert(v.file~=s.cfg.calls.takeoff.file)end
end)
test('occupied runway holds, retry clears only once clear',function()
  local s=ready();hold(s)
  local r=s.cfg.runway
  s.other=vehicle('Crossing',14,12,r.x,r.z)
  request(s,'busy')
  assert(unset(s,4813))
  s.other=nil
  request(s,'takeoff',4813)
end)
test('late runway incursion revokes pending exchange',function()
  local s=ready();hold(s)
  local r=s.cfg.runway
  s:press(label(s,'takeoff'));s:run(1)
  s.other=vehicle('Crossing',14,12,r.x,r.z)
  s:run(s.cfg.calls.takeoff.duration+2)
  assert(unset(s,4813),'takeoff flag set after conflict')
  if s.cfg.calls.interrupt then assert(s.radio[#s.radio].file==s.cfg.calls.interrupt.file) end
end)
test('missed steps keep FLEX, do not award departure',function()
  local s=trial();s:fire(18)
  s:move(-397255,-17160,4);s:run(1)
  assert(s.flags[4810]==1)
  assert(unset(s,4811) and unset(s,4812) and unset(s,4813))
  depart(s,false)
end)
test('leave hold during transmission',function()
  local s=ready();hold(s)
  s:press(label(s,'takeoff'));s:run(1)
  local r=s.cfg.runway
  s:move(r.x,r.z,14);s:run(s.cfg.calls.takeoff.duration+3)
  assert(unset(s,4813),'premature runway entry counted')
  depart(s,false)
end)
test('explicit native fallback restores field and menu',function()
  local s=trial()
  s:press('native');s:run(2)
  assert(not s.silence and not s:find('^1') and not s:find('^4'))
end)
test('transmission error fails open',function()
  local s=trial({radioFault=true})
  s:press(label(s,'delivery'));s:run(3)
  assert(not s.silence and unset(s,4811))
end)
test('pilot away, field reset and fresh F10 callbacks',function()
  local s=trial();local stale=s:find(label(s,'delivery'))
  s.lead.alive=false;s:run(1)
  assert(not s.silence and not s:find('say again'))
  s.lead.alive=true;s:run(1)
  assert(s.silence and s:find(label(s,'delivery')))
  stale.fn(stale.param)
  assert(#s.radio==0,'stale menu from prior slot')
  request(s,'delivery')
end)
test('prior field silence respected on cancellation',function()
  local s=trial({silent=true})
  s:press('native');s:run(2)
  assert(s.silence,'original mission mute state violated')
end)
test('missing ATC silent method fails open',function()
  local s=trial({noSilent=true})
  assert(not s.silence and not s:find('say again'))
end)
test('runway scan failure fails open',function()
  local s=ready({scanFault=true});hold(s)
  s:press(label(s,'takeoff'));s:run(2)
  assert(not s.silence and unset(s,4813),'failure generated false clearance')
end)
test('airborne passing traffic does not block runway',function()
  local s=ready();hold(s)
  local r=s.cfg.runway
  s.other=vehicle('Transit',14,12,r.x,r.z);s.other.airborne=true
  s.other.p.y=850
  request(s,'takeoff',4813)
end)
test('late startup approval is not retroactive',function()
  local s=trial();s:fire(18)
  request(s,'delivery');request(s,'startup',4811)
  s:run(90)
  request(s,'taxi',4812)
  s:move(-397247,-17160,3);s:run(1)
  hold(s);request(s,'takeoff',4813)
  depart(s,false)
end)
test('preflight status and timed traffic advisory',function()
  local s=trial()
  s:press('status')
  assert(#s.captions>0)
  s:run(45)
  if s.cfg.calls.traffic then
    local r=s.radio[1]
    assert(#s.radio==1 and r.file==s.cfg.calls.traffic.file and r.t>=39 and r.t<40)
    assert(r.hz==275800000 and not r.loop)
  else assert(#s.radio==0) end
  assert(s:find(label(s,'delivery')) and unset(s,4811),'advisory advanced the clearance')
end)
test('occupied after approval stops replay, requires re-clearance',function()
  local s=ready();hold(s);request(s,'takeoff',4813)
  s:press('say again');s:run(.75)
  local n=#s.radio
  local r=s.cfg.runway
  s.other=vehicle('New crossing',15,12,r.x,r.z)
  s:run(1)
  checkRadio(s,s.cfg.calls.interrupt and 'interrupt' or 'busy',n)
  assert(s.cancelled and unset(s,4813),'runway approval survived a traffic conflict')
  s:run(s.cfg.calls.busy.duration+1)
  s.other=nil
  request(s,'takeoff',4813)
  depart(s,true)
end)
test('no replay after beginning roll',function()
  local s=ready();hold(s);request(s,'takeoff',4813)
  s:press('say again');s:run(.5)
  local n=#s.radio
  local h=s.cfg.hold[1] or s.cfg.hold
  s:move(h.x,h.z,3)
  s:run(1)
  assert(s.cancelled,'active replay not cancelled')
  s:move(h.x,h.z,0)
  s:run(4)
  s:press('say again');s:run(.5)
  assert(#s.radio==n,'obsolete approval replayed')
end)
test('F10 status covers the dispatch channel, no clearance granted',function()
  local s=trial()
  s:press('status')
  assert(s.captions[#s.captions]:find('289.400',1,true))
  assert(#s.radio==0 and unset(s,4811) and unset(s,4812))
end)
test('Nellis profile and runway exclusion for stop detection',function()
  local s=trial()
  assert(s.cfg.unit=='Lancer 1-1-1' and s.cfg.groupId==1)
  assert(s.cfg.airbaseId==4 and s.cfg.runway.name=='21R')
  assert(s.cfg.calls.delivery.channel==2 and s.cfg.calls.startup.channel==3)
  assert(s.cfg.calls.taxi.channel==3 and s.cfg.calls.takeoff.channel==4)
  local r=s.cfg.runway
  for _,h in ipairs(s.cfg.hold.radius and {s.cfg.hold} or s.cfg.hold)do
    local dx,dz=h.x-r.x,h.z-r.z
    local ax=dx*math.cos(r.course)+dz*math.sin(r.course)
    local perp=dz*math.cos(r.course)-dx*math.sin(r.course)
    assert(math.abs(ax)>r.length/2 or math.abs(perp)>r.width/2,'center of hold area on pavement')
    assert(math.abs(ax)>r.length/4,'midfield entry configured as end hold')
    assert(distance(vec(h.x,h.z),s.lead.p)>h.radius,'parking within hold area')
  end
  local a=ready()
  a:move(r.x,r.z,0);a:run(5)
  assert(unset(a,4814) and unset(a,4813),'stop on runway counted as hold')
end)
test('cancel during readback does not resume or consume clearance',function()
  local s=trial()
  s:press(label(s,'delivery'));s:run(.5)
  s:press('native');s:run(s.cfg.calls.delivery.duration+4)
  assert(s.cancelled and not s.silence and not s:find('say again'))
  assert(unset(s,4811) and unset(s,4812) and unset(s,4813))
end)
test('other parallel does not block 21R',function()
  local s=ready();hold(s)
  s.other=vehicle('Parallel traffic',15,12,-398201.1,-17241)
  request(s,'takeoff',4813)
end)
test('FLEX flag and runway entry review do not touch unrelated guard',function()
  local s=ready()
  s.flags[4808]=1
  local r=s.cfg.runway
  s:move(r.x,r.z,6);s:run(1)
  s:move(r.x,r.z,115,true);s:run(2)
  assert(s.flags[4808]==1 and s.flags[4810]==1 and s.flags[4815]==2)
end)
test('request during Huey advisory is deferred until pilot retries',function()
  local s=trial()
  if not s.cfg.calls.traffic then return end
  s:run(34)
  assert(s.radio[1].file==s.cfg.calls.traffic.file)
  s:press(label(s,'delivery'));s:run(.5)
  assert(#s.radio==1 and s:find(label(s,'delivery')))
  s:run(s.cfg.calls.traffic.duration+1)
  request(s,'delivery')
end)
if adapterFile~='-' then
  test('T+39 conflict queues Hueys in the gap after Delivery',function()
    local s=trial()
    local d=s.cfg.calls.delivery
    local a=s.cfg.calls.traffic
    s:run(47-d.duration-s.now)
    request(s,'delivery')
    s:run(1)
    assert(#s.radio==2 and s.radio[2].file==a.file)
    assert(s.radio[2].t>=s.radio[1].t+d.duration and s.radio[2].t<=53)
    request(s,'startup',4811)
    assert(#s.radio==3 and s.radio[3].t>=s.radio[2].t+a.duration)
  end)
  test('Hueys expire when the channel stays busy past T+53',function()
    local s=trial()
    s:run(32)
    request(s,'delivery')
    s:run(12)
    assert(#s.radio==1 and s.radio[1].file==s.cfg.calls.delivery.file)
  end)
end
test('missing engine event requires delayed pilot confirmation',function()
  local s=trial()
  local delay=s.cfg.engineConfirmDelay or 100
  s:run(58)
  assert(not s:find('confirm engines'))
  request(s,'delivery')
  assert(not s:find('confirm engines'))
  request(s,'startup',4811)
  s:run(delay-5)
  assert(not s:find('confirm engines'),'fallback appeared before configured delay')
  local taxi=s:find(label(s,'taxi'))
  if taxi then taxi.fn(taxi.param);s:run(.5)end
  assert(unset(s,4812))
  s:run(6)
  s:press('confirm engines')
  s:run(1)
  assert(unset(s,4812),'pilot report bypassed taxi request')
  request(s,'taxi',4812)
end)
test('native engine event does not require confirmation',function()
  local s=trial()
  s:run(54)
  request(s,'delivery');request(s,'startup',4811)
  s:fire(18)
  s:run((s.cfg.engineConfirmDelay or 100)+2)
  assert(not s:find('confirm engines'))
  request(s,'taxi',4812)
end)
if adapterFile=='--bundle' and trial().flags[4833]==1 then
  local function lineup(opts)
    local s=trial(opts)
    request(s,'delivery');request(s,'startup',4811)
    s:fire(18);s:run(180)
    assert(not s.eagle and unset(s,4832),'Long cold start released CAP early')
    local before=#s.radio
    s:press('^3');s:run(3)
    assert(s.flags[4832]==1)
    if s.eagle then
      checkRadio(s,'precedingTaxi',before)
      assert(s.flags[4834]==1 and unset(s,4812))
      before=before+1
    end
    return s,before
  end
  local function roll(s)
    for _,u in ipairs(s.eagle.jets)do u.p=vec(-397355,u.p.z) end
    s:run(s.cfg.calls.precedingTaxi.duration+s.cfg.calls.taxi.duration+4)
    assert(s.flags[4830]==2 and s.flags[4812]==1)
    s:move(-397245,-17160,3);s:run(1)
    hold(s)
  end
  test('both F-15s must taxi, one clearance, both airborne before Lancer',function()
    local s,n=lineup()
    assert(s.flags[4830]==1 and #s.radio==n and #s.eagle.jets==2)
    local e=s.eagle.jets
    e[1].p=vec(-397355,e[1].p.z)
    s:run(8)
    s:press('^3');s:press('say again');s:press('status');s:run(8)
    assert(s.flags[4830]==1 and #s.radio==n and unset(s,4812))
    roll(s)
    checkRadio(s,'taxi',n)
    e[1].airborne=true;e[1].p=vec(-394000,-18000,1300)
    s:press('^4');s:run(20)
    assert(#s.radio==n+1 and unset(s,4813),'Tower released in the gap')
    e[2].airborne=true;e[2].p=vec(-394100,-18100,1300)
    s:run(3)
    assert(s.flags[4830]==3 and #s.radio==n+1)
    request(s,'takeoff',4813);depart(s,true)
    assert(s.eagle.live)
  end)
  test('stalled CAP on ramp releases queued taxi after cleanup',function()
    local s,n=lineup()
    s:run(140)
    assert(#s.radio==n and s.eagle.live)
    s:run(34)
    assert(s.flags[4831]==1 and not s.eagle.live and s.flags[4830]==4 and s.flags[4812]==1)
    checkRadio(s,'taxi',n)
  end)
  test('stalled Eagle at runway requires fresh request and runway check',function()
    local s,n=lineup()
    roll(s)
    s:press('^4');s:run(302)
    assert(s.flags[4830]==4 and not s.eagle.live and unset(s,4813))
    local r=s.cfg.runway
    s.other=vehicle('Crossing',21,8,r.x,r.z)
    request(s,'busy')
    s.other=nil;request(s,'takeoff',4813)
  end)
  test('failed Eagle spawn never blocks normal taxi',function()
    local s,n=lineup({noEagle=true})
    s:run(22)
    assert(s.flags[4830]==4 and not s.eagle and s.flags[4812]==1)
    checkRadio(s,'taxi',n)
  end)
  test('return to native while queued stops the deferred clearance',function()
    local s,n=lineup()
    s:press('native');s:run(20)
    assert(not s.silence and #s.radio==n and unset(s,4812) and unset(s,4834) and s.cancelled)
  end)
  local function lineUpAtEcho(s)
    local h=s.cfg.hold
    local e=s.eagle.jets
    e[1].p=vec(h.x-65,h.z-55)
    e[2].p=vec(h.x-133,h.z-114)
  end
  local function clearRamp(s)
    for _,u in ipairs(s.eagle.jets) do u.p=vec(-397355,u.p.z) end
  end
  test('CAP taxi readback and both 65 m gates precede Lancer taxi even on fast AI',function()
    local s,n=lineup()
    clearRamp(s)
    s:run(4);s:press('^3');s:press('say again')
    assert(s.flags[4830]==2 and #s.radio==n and unset(s,4812))
    s:run(math.max(2,s.cfg.calls.precedingTaxi.duration-1))
    checkRadio(s,'taxi',n)
    assert(s.radio[n+1].t-s.radio[n].t>=s.cfg.calls.precedingTaxi.duration+.75)
    assert(unset(s,4834) and unset(s,4812))
    s:run(s.cfg.calls.taxi.duration+1);assert(s.flags[4812]==1)
    assert(table.concat(s.captions,' '):find('Monitor Tower CH 4 / 327.000',1,true))
  end)
  test('two radios, one pass, Lancer request still needed after both F-15Cs depart',function()
    local s,n=lineup()
    clearRamp(s)
    local deadline=s.now+s.cfg.calls.precedingTaxi.duration+s.cfg.calls.taxi.duration+4
    while unset(s,4812) and s.now<deadline do s:run(.25) end
    assert(s.flags[4812]==1 and s.now>=s.radio[n+1].t+s.cfg.calls.taxi.duration)
    checkRadio(s,'taxi',n)
    s:move(-397245,-17160,3);s:run(1)
    lineUpAtEcho(s);s:run(3)
    assert(#s.radio==n+1,'did not leave room for FLEX and the channel change')
    s:run(4)
    checkRadio(s,'precedingTower',n+1)
    assert(s.flags[4834]==1 and unset(s,4813))
    s:press('say again');s:run(14)
    assert(#s.radio==n+2 and unset(s,4834) and unset(s,4813))
    request(s,'taxi',nil,true)
    hold(s);s:press('^4');s:run(5);assert(#s.radio==n+3)
    for i,u in ipairs(s.eagle.jets) do
      u.airborne=true;u.p=vec(-394000,-18000,1300);s:run(3)
      assert(unset(s,4813) and #s.radio==n+3)
    end
    request(s,'takeoff',4813);depart(s,true)
    checkRadio(s,'takeoff',n+3)
  end)
  test('standstill, wrong end, parallel and on-strip positions never trigger CAP Tower',function()
    local s,n=lineup();roll(s)
    local r=s.cfg.runway
    for _,m in ipairs({{0,0},{-1380,-93},{1410,200},{650,-120},{1310,0}}) do
      s.eagle.jets[1].p=vec(r.x+m[1]*math.cos(r.course)-m[2]*math.sin(r.course),
                            r.z+m[1]*math.sin(r.course)+m[2]*math.cos(r.course))
      s:run(12);assert(#s.radio==n+1 and unset(s,4813))
    end
    s.eagle.jets[1].airborne=true;lineUpAtEcho(s);s:run(12)
    assert(#s.radio==n+1 and unset(s,4813))
  end)
  test('CAP Tower waits for runway traffic and cancels on incursion',function()
    local s,n=lineup();roll(s);lineUpAtEcho(s)
    local r=s.cfg.runway
    local block=vehicle('Airfield truck',21,8,r.x,r.z)
    s.other=block;s:run(12);assert(#s.radio==n+1)
    s.other=nil;s:run(1);checkRadio(s,'precedingTower',n+1)
    s.other=block;s:run(1);assert(s.cancelled and unset(s,4834))
    s.other=nil;s:run(11);assert(#s.radio==n+2 and unset(s,4813))
  end)
  test('early liftoff, native ATC, aircraft loss and cancellation silence CAP Tower',function()
    for _,mode in ipairs({'air','handoff','lost','cancel'})do
      local s,n=lineup();roll(s);lineUpAtEcho(s);s:run(1)
      checkRadio(s,'precedingTower',n+1)
      if mode=='air' then s.eagle.jets[1].airborne=true
      elseif mode=='handoff' then s:press('native')
      elseif mode=='lost' then s.eagle.jets[2].alive=false
      else s.flags[4831]=1 end
      s:run(16)
      assert(s.cancelled and unset(s,4834) and #s.radio==n+2 and unset(s,4813),mode)
    end
  end)
  test('lost wingman during Ground cuts CAP then releases Lancer once',function()
    local s,n=lineup()
    s.eagle.jets[2].alive=false;s:run(24)
    assert(s.cancelled and unset(s,4834) and s.flags[4830]==4 and s.flags[4812]==1)
    checkRadio(s,'taxi',n)
  end)
end
assert(#results==0,'failures: '..table.concat(results,', '))
