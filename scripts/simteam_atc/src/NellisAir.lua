-- SimTeam 1.3.0 | Lancer range exercise, Nevada. Single player and AI.
-- Load once after ATC. Flags 4832 requests Eagle, 4831 cancels and 4833
-- reports this module loaded. Status 4830 is 0 waiting, 1 on ramp, 2 clear
-- of the row, 3 airborne, 4 complete/unavailable. No native ATC changes.
-- DCS map coordinates are (x,y). Runtime Vec3 positions use (x,z).
local nm, T = 1852, timer
local cap, red, entered, started, contactsReported
local requestTime,launchTime,gateTime,station,wasFlying
local origins,joined={},{}
local west,status=-155000,0
local stands={
  {parking='135',parking_id='F24',x=-397278.96875,z=-17160.373046875},
  {parking='136',parking_id='F22',x=-397278.84375,z=-17186.236328125}
}
local function flag(n) return tonumber(trigger.misc.getUserFlag(tostring(n)))==1 end
local function signal(value)
  status=value
  trigger.action.setUserFlag('4830',value)
end
local function dist2(a,b)
  return (a.x-b.x)^2+(a.z-b.z)^2
end
local function note(text)
  trigger.action.outTextForGroup(1,'AIR PICTURE | '..text,8,false)
end
local function remove(g)
  if g and g:isExist() then g:destroy() end
end
local function finish(text)
  pcall(remove,red)
  pcall(remove,cap)
  signal(4)
  if text then note(text) end
  -- A nil return cancels this single scheduled occurrence, including on re-entry.
end

local function payload(blue)
  if blue then
    return {fuel=6103,flare=60,chaff=120,gun=100,pylons={
      [1]={CLSID='{AIM-9L}'},[11]={CLSID='{AIM-9L}'},
      [4]={CLSID='{AIM-7F}'},[8]={CLSID='{AIM-7F}'}}}
  end
  return {fuel=1900,flare=15,chaff=30,gun=100,pylons={
    [1]={CLSID='{9BFD8C90-F7AE-4e90-833B-BFD0CED0E536}'},
    [7]={CLSID='{9BFD8C90-F7AE-4e90-833B-BFD0CED0E536}'}}}
end
local function checkStands()
  local field=Airbase.getByName and Airbase.getByName('Nellis')
  if not field and world and world.getAirbases then
    for _,v in pairs(world.getAirbases()) do if v:getID()==4 then field=v break end end
  end
  assert(field and field:getID()==4,'Nellis unavailable')
  local open={}
  for _,v in pairs(field:getParking(true)) do
    if not v.TO_AC then open[tostring(v.Term_Index)]=v.vTerminalPos end
  end
  for _,v in ipairs(stands) do
    assert(open[v.parking] and dist2(open[v.parking],v)<100,'Unavailable stand '..v.parking_id)
  end
end
local function spawn(blue)
  -- The exported mission assigns country 2 to BLUE and 68 to RED.
  -- USAF Aggressors (7) is neutral in this design. 68 is a DCS side proxy.
  local nation,side = blue and 2 or 68,blue and 2 or 1
  if coalition.getCountryCoalition then
    assert(coalition.getCountryCoalition(nation)==side,'Verify country assignment '..nation)
  end
  local name = blue and 'RF83 Eagle CAP' or 'RF83 Tiger Aggressors'
  local x = blue and stands[1].x or -243000
  local y = blue and stands[1].z or -136000
  local alt = (blue and 24000 or 18000)*0.3048
  local speed = blue and 230 or 215
  local heading = blue and 3.1730085801 or 0.5*math.pi
  local function wp(px,z,h,v,label,tasks)
    return {x=px,y=z,alt=h,alt_type='BARO',speed=v,speed_locked=true,name=label,
      ETA_locked=false,type='Turning Point',action='Turning Point',
      task={id='ComboTask',params={tasks=tasks or {}}}}
  end
  -- OPEN_FIRE limits the AI to its assigned contacts. The CAP searches
  -- the northern range. Red can engage only the Lancer and Eagle groups.
  local tasks = {{number=1,enabled=true,auto=false,id='WrappedAction',
    params={action={id='Option',params={name=0,value=2}}}}}
  if blue then
    tasks[2]={number=2,enabled=true,auto=false,id='EngageTargetsInZone',
      params={x=-235000,y=-101000,point={x=-235000,y=-101000},zoneRadius=57000,targetTypes={'Planes'},
        value='Planes',priority=0}}
  else
    tasks[2]={number=2,enabled=true,auto=false,id='EngageGroup',
      params={groupId=1,priority=0}}
    tasks[3]={number=3,enabled=true,auto=false,id='EngageGroup',
      params={groupId=cap:getID(),priority=1}}
  end
  local orbit={{number=1,enabled=true,auto=false,id='Orbit',
    params={pattern='Race-Track',altitude=alt,speed=speed}}}
  local points
  if blue then
    checkStands()
    -- DCS owns taxi and runway selection. The same two jets fly north on
    -- Lancer's side of the Container. Engage only on reaching East Gate.
    points={
      wp(x,y,566,0,''),
      wp(-389819,-17700,1219.2,150,'FLEX'),
      wp(-362667,-27882,3962.4,220,'CLIMB'),
      wp(-241841,-52851,alt,speed,'EAST GATE',tasks),
      wp(-230000,-107000,alt,speed,'CAP WEST',orbit),
      wp(-230000,-73000,alt,speed,'CAP EAST')
    }
    points[1].type='TakeOffParkingHot'
    points[1].action='From Parking Area Hot'
    points[1].airdromeId=4
  else
    points={
      wp(x,y,alt,speed,'',tasks),
      wp(x,-68000,alt,speed,'',orbit),
      wp(x,-127000,alt,speed,'')
    }
  end
  points[1].ETA,points[1].ETA_locked=0,true
  local units = {}
  assert(not Group.getByName(name),'Group name already used '..name)
  for i=1,2 do
    local label=name..'-'..i
    assert(not Unit.getByName(label),'Unit name already used '..label)
    local stand=blue and stands[i]
    units[i]={name=label,type=blue and 'F-15C' or 'F-5E-3',
      skill=blue and 'High' or 'Good',speed=blue and 0 or speed,
      alt=blue and 566 or alt,alt_type='BARO',heading=heading,psi=-heading,
      x=blue and stand.x or x+350*(i-1),y=blue and stand.z or y-300*(i-1),
      onboard_num=(blue and '04' or '05')..i,payload=payload(blue),
      callsign=blue and {3,2,i,name='Uzi2'..i} or (530+i)}
    if blue then units[i].parking,units[i].parking_id=stand.parking,stand.parking_id end
  end
  return assert(coalition.addGroup(nation,Group.Category.AIRPLANE,{
    name=name,task='CAP',taskSelected=true,tasks={},route={points=points},
    units=units,start_time=0,lateActivation=false,uncontrolled=false,
    communication=false,frequency=blue and 254 or 264,modulation=0,
    radioSet=true,x=x,y=y}),'Cannot create '..name)
end

-- Until each Eagle arrives in the northern exercise area it must stay
-- east of the Container. Once inside it cannot pursue beyond the box.
local function inside(p)
  return p.x>=-256000 and p.x<=-195000 and p.z>=west and p.z<=-47000
end
local registered=false
local function monitorEagle(now)
  -- Hold for asynchronous registration of both units at their intended stands.
  local registering=not registered and status==0 and now-requestTime<5
  if not cap or not cap:isExist() then return registering end
  local count,moved,air,inRange=0,0,0,0
  for _,u in pairs(cap:getUnits() or {}) do
    if u:isExist() and u:getLife()>0 then
      count=count+1
      local p,name,flying=u:getPoint(),u:getName(),u:inAir()
      if not origins[name] then
        local i=tonumber(name:match('%-(%d)$'))
        assert(stands[i] and not flying and dist2(p,stands[i])<=12^2,'Unexpected Eagle start '..name)
        origins[name]={x=p.x,z=p.z}
      end
      if flying or dist2(p,origins[name])>=65^2 then moved=moved+1 end
      if flying then air=air+1 end
      if inside(p) then
        if not flying then return false end
        joined[name]=true
        inRange=inRange+1
      elseif joined[name] or p.z < -60000 or p.z>0 or p.x> -195000 then
        return false
      end
    end
  end
  -- ATC can address this pair only after both stand positions are verified.
  if count==2 and not registered then registered=true signal(1) end
  if count==0 or (not entered and count<2) then return registering end
  if status==1 and moved==2 then signal(2) end
  if status==2 and air==2 then signal(3) launchTime=now end
  if status==3 and air<count then return false end
  if inRange==2 then station=true end
  return true
end
local function banditsActive()
  if not red:isExist() then return false end
  local found=false
  for _,u in pairs(red:getUnits() or {}) do
    if u:isExist() and u:getLife()>0 then
      if not inside(u:getPoint()) then remove(red) return false end
      found=true
    end
  end
  return found
end
local function update(now)
  if flag(4808) or flag(4831) then return finish() end
  local jet=Unit.getByName('Lancer 1-1-1')
  if not jet or not jet:isExist() or jet:getLife()<=0 then
    if requestTime or flag(4832) then return finish() end
    return now+1
  end
  local p,flying=jet:getPoint(),jet:inAir()
  if not requestTime then
    -- No late ramp traffic if the player already taxied or took off.
    if flying or flag(4810) or dist2(p,{x=-397230,z=-17160})>30^2 then return finish() end
    if not flag(4832) then return now+0.5 end
    requestTime=now
    cap=spawn(true)
    return now+0.5
  end
  if cap and not monitorEagle(now) then
    if not entered then return finish('Eagle unavailable. Air exercise cancelled.') end
    remove(cap)
    cap=nil
    signal(4)
    note('Eagle off station. No CAP.')
  end
  -- Backstops for a bypassed custom ATC flow. Normal taxi and hold
  -- timeouts are owned by ATC. Never substitute new Eagles in flight.
  if status<3 and now-requestTime>=900 then return finish('Eagle departure cancelled.') end
  if launchTime and not started and now-launchTime>=2400 then
    return finish('Eagle off station. Air exercise cancelled.')
  end
  if not flying then
    if wasFlying then return finish() end
    return now+0.5
  end
  wasFlying=true
  local function near(x,z,r)
    return (p.x-x)^2+(p.z-z)^2 <= (r*nm)^2
  end
  local function zone(name,x,z)
    local v=trigger.misc.getZone and trigger.misc.getZone(name)
    if v and v.point and v.radius then return near(v.point.x,v.point.z,v.radius/nm) end
    return near(x,z,3)
  end
  local gate=zone('FENCE IN',-241841,-52851)
  if zone('FENCE OUT',-232593,-32733) or near(-228010,-93608,3)
      or zone('NUGET ARRIVAL',-298267,-5982) then
    return finish('Air exercise complete. Eagle off station.')
  end
  if not started then
    if not gate and not near(-241841,-52851,9) then return now+0.5 end
    started=now
    note(station and 'Eagle, two F-15Cs on CAP north of Belted Peak.'
      or 'Eagle still inbound. Aggressor release held.')
  end
  if p.x < -260000 or p.x > -190000 or p.z < west or p.z > -31000
      or now-started>=1200 then
    return finish('Exercise terminated. Air cover withdrawn.')
  end
  if not entered then
    if gate and not gateTime then gateTime=now end
    if gateTime then
      if now-gateTime>=90 or near(-250990,-110767,12) then
        return finish('Eagle delayed. Air exercise cancelled.')
      elseif station then
        entered=now
        red=spawn(false)
      end
    elseif now-started>=300 then
      return finish('East Gate missed. Air exercise cancelled.')
    end
  end
  if red and now-entered>=1 then
    if not banditsActive() then
      red=nil
      note('Aggressor flight no longer active.')
    elseif not contactsReported and now-entered>=16 then
      contactsReported=true
      note('Two F-5E bandits entered from west of Belted Peak.')
    end
  end
  if not cap and not red then return nil end
  return now+0.5
end
T.scheduleFunction(function(_,now)
  local ok,nextTime=pcall(update,now)
  if ok then return nextTime end
  if env and env.info then env.info('RF83 air exercise: '..tostring(nextTime)) end
  return finish('Air exercise unavailable. Continue range training.')
end,nil,T.getTime()+0.5)
signal(0)
trigger.action.setUserFlag('4833',1)
