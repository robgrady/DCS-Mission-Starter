local T,A=timer,trigger.action
local t0=T.getTime()
local function protect(fn,...)
  local ok,err=pcall(fn,...)
  if not ok and env and env.info then env.info('Lancer ramp: '..tostring(err)) end
end
local function once(sec,fn)
  T.scheduleFunction(function() protect(fn) end,nil,t0+sec)
end
local function lead()
  local u=Unit.getByName('Lancer 1-1-1')
  if u and u:isExist() and u:getLife()>0 then return u end
end
local function note(s,d) A.outTextForGroup(1,s,d or 14,false) end

-- Continuous AM recording, not a cockpit sound. Allow the receiver to join mid-report.
once(1,function()
  A.radioTransmission('l10n/DEFAULT/NellisAlpha.ogg',
    {x=-397550,y=605,z=-17710},0,true,270100000,100,'NELLIS_ALPHA')
end)

-- DCS Nevada F-row. Four ramp fighters and one transport on a large stand.
local ramp={
  {'F05',-397229.40625,-17212.08398},
  {'F07',-397228.84375,-17237.78125},
  {'F10',-397228.50000,-17268.95703},
  {'F11',-397228.15625,-17286.42773},
  {'09',-396874.65625,-17426.87695}
}
local function park(v)
  local cargo=v[1]=='09'
  local ac={name='RF83 static '..v[1],category='Planes',type=cargo and 'C-130' or 'F-5E-3',
    x=v[2],y=v[3],heading=cargo and 3.14682864 or 3.17300858,dead=false}
  assert(coalition.addStaticObject(country.id.USA,ac),'Unable to park '..ac.name)
end
for _,v in ipairs(ramp) do protect(park,v) end

-- Two independent VFR tracks prevent formation changes cutting across the runways.
-- Southwest to northeast, 45 m/s, F01 at T+60 and F03 at T+64, then climb away.
local function huey(i)
  local path={}
  local a=0.7005
  local function waypoint(d,h)
    local x=-397229.875+math.cos(a)*d
    local z=(i==1 and -17159.551 or -17185.434)+math.sin(a)*d
    path[#path+1]={x=x,y=z,type='Turning Point',action='Turning Point',
      alt=h,alt_type='BARO',speed=45,speed_locked=true,ETA_locked=false,
      task={id='ComboTask',params={tasks={}}}}
  end
  waypoint(-45*(58+(i-1)*4),665)
  waypoint(1150,665)
  waypoint(5100,975)
  waypoint(17500,1580)
  local start=path[1]
  start.ETA=0
  start.ETA_locked=true
  local name='RF83 Transit '..i
  local ac={name=name..'-1',type='UH-1H',skill='Excellent',speed=45,
    alt=start.alt,alt_type='BARO',x=start.x,y=start.y,heading=a,psi=-a,
    onboard_num='08'..i,callsign={[1]=2,[2]=i,[3]=1,name='Springfield'..i..'1'},
    payload={fuel=505,flare=0,chaff=0,gun=0,pylons={}}}
  local group={name=name,task='Transport',tasks={},route={points=path},units={ac},
    start_time=0,lateActivation=false,uncontrolled=false,communication=false,
    frequency=252,modulation=0,radioSet=true,x=start.x,y=start.y}
  local flight=assert(coalition.addGroup(country.id.USA,Group.Category.HELICOPTER,group),'Missing '..name)
  once(325,function()
    if flight:isExist() then flight:destroy() end
  end)
end
once(2,function() protect(huey,1) protect(huey,2) end)

-- One cockpit cue before the radio is powered. All controller audio is transmitted.
once(9,function()
  local u=lead()
  if u and not u:inAir() then A.outSoundForGroup(1,'l10n/DEFAULT/LancerRamp.ogg') end
end)

-- Preserve FLEX audio even if the pilot returns to native ATC while parked.
T.scheduleFunction(function(_,now)
  if tonumber(trigger.misc.getUserFlag('4810'))==1 then return nil end
  local u=lead()
  if u then
    if u:inAir() then return nil end
    local p,v=u:getPoint(),u:getVelocity()
    if (p.x+397229.875)^2+(p.z+17159.551)^2>100 and v.x*v.x+v.z*v.z>1 then
      A.setUserFlag(4810,1)
      return nil
    end
  end
  return now+1
end,nil,t0+5)
