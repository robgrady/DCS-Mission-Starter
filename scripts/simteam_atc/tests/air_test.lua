-- LuaJIT sandbox. Run from tests, or supply NellisAir.lua and optional mission file.
-- A composed LancerGround.lua can be supplied in place of the standalone module.
local path=arg[1] or '../src/NellisAir.lua'
local f=assert(io.open(path));local source=f:read('*a');f:close()
if source:find('%-%- NellisAir%.lua') then
  source=assert(source:match('%-%- NellisAir%.lua\ndo\n(.-)\nend%s*$'),'expected NellisAir last')
end
local zones={}
local points
if arg[2] then
  local E={}
  setfenv(assert(loadfile(arg[2])),E)()
  local m=E.mission
  assert(m.theatre=='Nevada')
  local function has(t,id) for _,v in pairs(t)do if v==id then return true end end end
  assert(has(m.coalitions.red,68) and has(m.coalitions.blue,2))
  for _,country in pairs(m.coalition.blue.country)do
    for _,g in pairs(country.plane and country.plane.group or {})do
      if g.name=='Lancer 1-1' then
        assert(g.groupId==1 and g.units[1].name=='Lancer 1-1-1')
        points=g.route.points
      end
    end
  end
  assert(points and points[4].name:find('FENCE IN') and points[6].name=='NORTH EXIT')
  for _,z in pairs(m.triggers.zones) do
    zones[z.name]={point={x=z.x,z=z.y},radius=z.radius}
  end
  assert(zones['FENCE IN'] and zones['FENCE OUT'])
end
local function unit(x,z)
  local u={p={x=x,z=z},live=true,air=true}
  function u:getName() return self.name end
  function u:isExist()return self.live end
  function u:getLife()return self.live and 90 or 0 end
  function u:getPoint()return self.p end
  function u:inAir()return self.air end
  return u
end
local function trial(opt)
  local state={lead=unit(-397230,-17160),now=0,spawns={},messages={},errors={}}
  local s=state
  s.lead.air=false
  s.flags={}
  local field={getID=function()return 4 end,
    getParking=function(_,available)
      assert(available==true)
      return {
        {Term_Index=135, vTerminalPos={x=-397278.969,z=-17160.373}},
        {Term_Index=136, TO_AC=opt=='occupied', vTerminalPos={x=-397278.844,z=-17186.236}}
      }
    end}
  local E={
    trigger={misc={
      getUserFlag=function(key)return s.flags[tonumber(key)] or 0 end,
      getZone=function(key)return zones[key]end},
      action={setUserFlag=function(k,v)
        assert(tonumber(k)==4830 or tonumber(k)==4833)
        if tonumber(k)==4830 and v==4 and s.spawns[1] then assert(not s.spawns[1].live) end
        s.flags[tonumber(k)]=v
      end,outTextForGroup=function(id,t,d,clear)
        assert(id==1 and not clear and d==8)
        table.insert(s.messages,t)
      end}},
    env={info=function(t)table.insert(s.errors,t)end},
    timer={getTime=function()return s.now end,
      scheduleFunction=function(fn,_,time)assert(not s.fn);s.fn=fn;s.next=time end},
    Airbase={getByName=function(n)assert(n=='Nellis');return field end},
    Unit={getByName=function(n)
      if n=='Lancer 1-1-1' then return s.lead end
      if opt=='duplicate' and n=='RF83 Tiger Aggressors-2' then return {} end
    end},
    Group={Category={AIRPLANE=0},getByName=function()end},
    coalition={getCountryCoalition=function(id)
      if id==2 then return 2 end
      if id==68 then return opt=='wrong side' and 0 or 1 end
    end,
    addGroup=function(country,cat,definition)
      assert(cat==0)
      if opt=='cap failure' or (opt=='red failure' and country==68) then return nil end
      local g={nation=country,def=definition,units={},live=true,id=77+#s.spawns}
      for _,v in ipairs(definition.units)do
        local u=unit(v.x,v.y)
        u.name=v.name;u.air=country==68
        if opt=='relocated' then u.p.x=u.p.x+500 end
        table.insert(g.units,u)
      end
      function g:isExist()return self.live end
      function g:getUnits()return self.units end
      function g:getID()return self.id end
      function g:destroy()self.live=false end
      table.insert(s.spawns,g)
      return g
    end}
  }
  setfenv(assert(loadstring(source)),setmetatable(E,{__index=_G}))()
  function s:run(sec)
    local stop=self.now+sec
    while self.next and self.next<=stop do
      assert(self.next>self.now)
      self.now=self.next
      self.next=self.fn(nil,self.now)
    end
    self.now=stop
  end
  assert(s.flags[4833]==1 and s.flags[4830]==0)
  function s:request()
    self.flags[4832]=1
    self:run(2)
    return self.spawns[1]
  end
  function s:depart()
    local g=self:request()
    if not g or not g.live then return end
    assert(self.flags[4830]==1)
    for _,u in ipairs(g.units)do u.p.z=u.p.z+80 end
    self:run(1)
    assert(self.flags[4830]==2)
    for _,u in ipairs(g.units)do u.air=true end
    self:run(1)
    assert(self.flags[4830]==3)
    return g
  end
  function s:station()
    local g=self.spawns[1]
    for i,u in ipairs(g.units)do u.p={x=-230000+i*300,z=-95000} end
    self:run(1)
  end
  function s:join()
    if self:depart() then
      self:station()
      self.lead.air=true
    end
  end
  function s:place(x,z,t)self.lead.p={x=x,z=z};self:run(t or 2)end
  function s:gate()self:place(-241841,-52851)end
  function s:stopped()
    assert(not self.next and self.flags[4830]==4)
    for _,g in ipairs(self.spawns) do assert(not g.live) end
  end
  return s
end
local function active()
  local s=trial()
  s:join();s:gate()
  assert(#s.spawns==2 and #s.errors==0)
  return s,s.spawns[1],s.spawns[2]
end
local count=0
local function test(name,fn)
  fn()
  count=count+1
  print('PASS',name)
end
test('brief wingman registration lag keeps the taxi queue',function()
  local s=trial()
  s.flags[4832]=1;s:run(0.5)
  local g=s.spawns[1]
  local wing=table.remove(g.units)
  s:run(3.5)
  assert(s.flags[4830]==0 and g.live,'an unregistered pair must not get Ground clearance')
  table.insert(g.units,wing)
  s:run(3)
  assert(s.flags[4830]==1)
  for _,u in ipairs(g.units) do u.p.x=u.p.x-70 end
  s:run(1)
  assert(s.flags[4830]==2 and #s.spawns==1)
end)
test('missing wingman never releases an incomplete CAP',function()
  local s=trial()
  s.flags[4832]=1;s:run(0.5)
  table.remove(s.spawns[1].units)
  s:run(6);s:stopped()
end)
test('Cold wait, CAP before gate, RED at gate, cue timing, North Exit and no replay',function()
  local s=trial()
  s.lead.air=false;s:run(1800)
  assert(#s.spawns==0)
  s:join();s:place(-360000,-28100)
  assert(#s.spawns==1)
  s:place(-253000,-50700)
  assert(#s.spawns==1 and #s.messages==1)
  s:gate();s:run(12)
  assert(#s.spawns==2 and #s.messages==1)
  s:run(5)
  assert(#s.messages==2 and s.messages[2]:find('F%-5E'))
  s:place(-250990,-110767)
  assert(s.next and #s.spawns==2)
  s:place(-228010,-93608);s:stopped()
  s:gate()
  assert(#s.spawns==2 and #s.messages==3 and #s.errors==0)
end)
test('Two AI pairs, pylon loads, CAP search, assigned targets and bounded tracks',function()
  local s,c,r=active()
  for i,g in ipairs(s.spawns)do
    local d=g.def
    local blue=i==1
    assert(g.nation==(blue and 2 or 68) and d.task=='CAP' and #d.units==2)
    assert(not d.communication and not d.uncontrolled)
    for _,u in ipairs(d.units)do
      assert(u.type==(blue and 'F-15C' or 'F-5E-3') and u.skill==(blue and 'High' or 'Good'))
      local pyl=u.payload.pylons
      if blue then
        assert(pyl[1].CLSID=='{AIM-9L}' and pyl[11].CLSID==pyl[1].CLSID)
        assert(pyl[4].CLSID=='{AIM-7F}' and pyl[8].CLSID==pyl[4].CLSID)
      else
        assert(pyl[1].CLSID=='{9BFD8C90-F7AE-4e90-833B-BFD0CED0E536}' and pyl[7].CLSID==pyl[1].CLSID)
      end
    end
    local p=d.route.points
    local idx=blue and 4 or 1
    if blue then
      assert(#p==6 and p[1].type=='TakeOffParkingHot' and p[1].action=='From Parking Area Hot')
      assert(p[1].airdromeId==4 and p[1].speed==0 and p[1].alt==566)
      assert(p[2].name=='FLEX' and p[3].name=='CLIMB' and p[4].name=='EAST GATE')
      assert(d.units[1].parking_id=='F24' and d.units[1].parking=='135')
      assert(d.units[2].parking_id=='F22' and d.units[2].parking=='136')
      assert(p[1].x==d.units[1].x and p[1].y==d.units[1].y)
      for _,u in ipairs(d.units)do assert(u.speed==0 and u.heading==3.1730085801)end
    end
    for k=idx,#p do
      local pt=p[k]
      assert(pt.x>=-256000 and pt.x<=-195000 and pt.y>=-155000 and pt.y<=-47000)
    end
    assert(p[idx+1].task.params.tasks[1].id=='Orbit' and #p==idx+2)
    local t=p[idx].task.params.tasks
    assert(t[1].params.action.params.value==2)
    if blue then
      assert(t[2].id=='EngageTargetsInZone')
      local q=t[2].params
      for _,pt in pairs(r.def.route.points) do assert((q.x-pt.x)^2+(q.y-pt.y)^2<q.zoneRadius^2)end
    else
      assert(#t==3 and t[2].id=='EngageGroup' and t[2].params.groupId==1 and t[3].params.groupId==c.id)
    end
  end
end)
for _,opt in ipairs({'cap failure','red failure','wrong side','duplicate','occupied','relocated'})do
  test(opt..' cancels safely',function()
    local s=trial(opt);s:join();s:gate();s:stopped()
    assert(#s.errors==1 and s.messages[#s.messages]:find('unavailable'))
  end)
end
for _,p in ipairs({{-256010,-99000},{-230000,-46000},{-230000,-156000},{-194990,-98000}})do
  test('Wingman exits at '..p[1]..' '..p[2]..', no second wave',function()
    local s,c,r=active()
    r.units[2].p={x=p[1],z=p[2]}
    s:run(2)
    assert(not r.live and c.live)
    s:gate();s:run(20);assert(#s.spawns==2 and #s.errors==0)
    c.units[1].p=r.units[2].p
    s:run(1);s:stopped()
  end)
end
test('Bandits persist after CAP loss, end at fence out',function()
  local s,c,r=active()
  c.live=false;s:run(2)
  assert(r.live and s.messages[#s.messages]:find('No CAP'))
  s:place(-232593,-32733);s:stopped()
end)
test('Single survivor and complete bandit attrition',function()
  local s,c,r=active()
  r.units[1].live=false;s:run(3)
  assert(r.live and c.live and #s.messages==1)
  r.units[2].live=false;s:run(6)
  assert(c.live and s.messages[#s.messages]:find('no longer active'))
  s:place(-228010,-93608)
  assert(not c.live)
end)
test('Missed gate timeout',function()
  local s=trial();s:join();s:place(-253000,-50700,310)
  assert(#s.spawns==1);s:stopped()
end)
test('Twenty minute timeout',function()local s=active();s:run(1210);s:stopped()end)
test('Container violation stays authoritative',function()
  local s=active();s.flags[4808]=1;s:run(1);s:stopped();assert(#s.messages==1)
end)
test('Lost lead',function()local s=active();s.lead=nil;s:run(2);s:stopped()end)
test('Divert without gate, no inbound ambush',function()
  local s=trial();s:join();s:place(-298267,-5982);s:gate();s:stopped();assert(#s.spawns==1)
end)
test('Outbound diversion after gate',function()local s=active();s:place(-281000,-42100);s:stopped()end)
test('Wait for taxi request, both jets clear 65 m, both airborne',function()
  local s=trial()
  s.flags[4811]=1;s:run(300)
  assert(#s.spawns==0)
  local g=s:request()
  assert(s.flags[4830]==1 and g.live)
  local a,b=g.units[1],g.units[2]
  a.p.z=a.p.z+90;b.p.z=b.p.z+64
  s:run(3);assert(s.flags[4830]==1)
  b.p.z=b.p.z+1
  s:run(3);assert(s.flags[4830]==2)
  a.air=true
  s:run(3);assert(s.flags[4830]==2)
  b.air=true
  s:run(3);assert(s.flags[4830]==3)
  s:station();s.lead.air=true;s:gate()
  assert(#s.spawns==2 and s.spawns[1]==g and g.live)
end)
for _,mode in ipairs({'parked','rolling'})do
  test('ATC timeout removes pair before acknowledging cancellation '..mode,function()
    local s=trial();local g=s:request()
    if mode=='rolling' then
      for _,u in ipairs(g.units)do u.p.z=u.p.z+100 end
      s:run(2);assert(s.flags[4830]==2)
    end
    s.flags[4831]=1;s:run(0.5);s:stopped()
    s:gate();assert(#s.spawns==1)
  end)
end
for _,mode in ipairs({'taxi','airborne'})do
  test('Bypass never inserts late ramp or air traffic '..mode,function()
    local s=trial()
    if mode=='taxi' then s.flags[4810]=1 else s.lead.air=true end
    s:run(1);s:request();s:stopped();assert(#s.spawns==0)
  end)
end
test('Long ground wait after Eagle launch and no respawn',function()
  local s=trial();s:depart();s:station();s:run(1250)
  assert(s.spawns[1].live and s.flags[4830]==3)
  s.lead.air=true;s:gate()
  assert(#s.spawns==2)
end)
test('Early arrival pauses bandits until both Eagles at range',function()
  local s=trial();s:depart();s.lead.air=true;s:gate();s:run(30)
  assert(#s.spawns==1)
  s:station();assert(#s.spawns==2 and s.flags[4830]==3)
end)
test('Early arrival cannot release unsupported bandits',function()
  local s=trial();s:depart();s.lead.air=true;s:gate();s:run(95)
  s:stopped();assert(#s.spawns==1)
end)
test('Ground and airborne delay backstops',function()
  local s=trial();s:request();s:run(920);s:stopped()
  s=trial();s:depart();s:station();s:run(2420);s:stopped()
end)
test('West deviation before range aborts before Container',function()
  local s=trial();local g=s:depart()
  g.units[2].p={x=-290000,z=-60100}
  s:run(1);s:stopped()
end)
test('Time-sampled F-15 egress east of Container and hold for Lancer',function()
  local s=trial();local g=s:depart()
  local track=g.def.route.points
  for i=2,#track do
    local a,b=track[i-1],track[i]
    local duration=math.ceil(math.sqrt((a.x-b.x)^2+(a.y-b.y)^2)/b.speed)
    for j=1,duration do
      for k,u in ipairs(g.units)do
        u.p={x=a.x+(b.x-a.x)*j/duration+(k-1)*300,z=a.y+(b.y-a.y)*j/duration}
      end
      s:run(1);assert(g.live and s.flags[4830]==3)
    end
  end
  assert(#s.spawns==1)
  s.lead.air=true;s:gate()
  assert(#s.spawns==2 and s.spawns[1]==g)
end)
if points then
  test('Time-sampled mission track, both groups active over target, clear before recovery',function()
    local s=trial();s:join()
    for i=2,#points do
      local a,b=points[i-1],points[i]
      local duration=math.ceil(math.sqrt((a.x-b.x)^2+(a.y-b.y)^2)/b.speed)
      for j=1,duration do s:place(a.x+(b.x-a.x)*j/duration,a.y+(b.y-a.y)*j/duration,1)end
      if i==5 then assert(#s.spawns==2 and s.spawns[1].live and s.spawns[2].live) end
      if i>=6 then s:stopped()end
    end
    assert(#s.errors==0 and #s.spawns==2 and #s.messages==3)
  end)
end
print(count..' air exercise scenarios passed in LuaJIT (AI behavior requires DCS).')
