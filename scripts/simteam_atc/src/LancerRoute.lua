-- Lancer / Groom Lake. Flight-wide, all altitudes. Flag 4808 = violation.
local nm, flight = 1852, 'Lancer 1-1'
local warn, reset = 3*nm, 3.5*nm
-- DCS horizontal plane (x,z). Follow the Common F10 polygon if available.
local function boundary()
  local draw = env.mission.drawings or {}
  for _, layer in pairs(draw.layers or {}) do
    for _, obj in pairs(layer.objects or {}) do
      if obj.name == 'GROOM LAKE - NO ENTRY' and obj.mapX and obj.mapY then
        local p = {}
        for i,v in ipairs(obj.points or {}) do
          p[i] = {obj.mapX+v.x, obj.mapY+v.y}
        end
        if #p >= 3 then return p end
      end
    end
  end
  -- Same drawing, in metres, if drawings are omitted from the runtime table.
  return {
    {-350001.031,-98370.665},{-350272.681,-126998.200},
    {-341462.482,-144567.834},{-332117.935,-144621.945},
    {-332173.048,-155280.759},{-323686.858,-155319.364},
    {-323636.605,-145523.035},{-299919.857,-145658.708},
    {-285162.431,-151679.498},{-284797.484,-105040.105},
    {-262450.501,-105277.647},{-261977.236,-68487.299},
    {-303346.255,-67866.368},{-303752.869,-98889.303}
  }
end
local poly = boundary()
local last, warned = {}, false
local function check(x,z,old)
  local inside, best = false, math.huge
  local a = poly[#poly]
  for _,b in ipairs(poly) do
    local dx,dz = b[1]-a[1],b[2]-a[2]
    local len2 = dx*dx + dz*dz
    if len2 > 0 then
      local rx,rz = x-a[1],z-a[2]
      if (a[2]>z) ~= (b[2]>z) and rx < dx*rz/dz then inside = not inside end
      local t = math.max(0, math.min(1, (rx*dx+rz*dz)/len2))
      best = math.min(best, (rx-t*dx)^2 + (rz-t*dz)^2)
      -- Detect a clipped corner even when both samples are outside.
      if old then
        local u,v = old.x-x,old.z-z
        local det = u*dz-v*dx
        if det ~= 0 then
          local s = (rz*dx-rx*dz)/det
          local f = (u*rz-v*rx)/det
          if s>=0 and s<=1 and f>=0 and f<=1 then return 0 end
        end
      end
    end
    a = b
  end
  if inside then return 0 end
  return math.sqrt(best)
end
-- LANCER / group audio. Keep all sound assets on export.
-- 01-02 departure, 03-04 fence in, 05-08 Range, 09-10 fence out,
-- 11-12 unused, 13-14 guard. Recovery handled by SimTeam ATC.
local tracks = {
  'l10n/DEFAULT/Lancer01.ogg',
  'l10n/DEFAULT/Lancer02.ogg',
  'l10n/DEFAULT/Lancer03.ogg',
  'l10n/DEFAULT/Lancer04.ogg',
  'l10n/DEFAULT/Lancer05.ogg',
  'l10n/DEFAULT/Lancer06.ogg',
  'l10n/DEFAULT/Lancer07.ogg',
  'l10n/DEFAULT/Lancer08.ogg',
  'l10n/DEFAULT/Lancer09.ogg',
  'l10n/DEFAULT/Lancer10.ogg',
  nil, nil, -- Retain the guard call IDs.
  'l10n/DEFAULT/Lancer13.ogg',
  'l10n/DEFAULT/Lancer14.ogg'
}
local duration = {3.46,2.87,2.58,1.46,3.52,4.55,2.97,4.15,3.41,1.71,0,0,2.67,2.70}
local stage, nextFree, pending, warnEnd = 0,0,{},0
-- Flag 4810 is set on first taxi motion by LancerGround.lua
-- Existing native messages cover the other phases and both guard calls.
local caption={
 [1]="LANCER LEAD  |  Lancer, Flex departure, cross Flex at or below four thousand.   |   LSV 12X 338/4. See card 1.",
 [2]="LANCER LEAD  |  Lancer, rejoin left, climbing to one three thousand.",
 [5]="LANCER LEAD  |  Range Control, Lancer One, east of Belted Peak, request the range.",
 [6]="RANGE CONTROL  |  Lancer One, Range Control, cleared onto Belted Peak. Keep your turns north of the Container.",
 [7]='LANCER ONE | Off Belted Peak, northbound.',
 [8]="RANGE CONTROL  |  Lancer, roger, proceed east. Hold your turn south until East Return."
}
local function play(id,n)
  trigger.action.outSoundForGroup(id,tracks[n])
end
local function priority(id,n,now)
  pending = {}
  if n==14 and warnEnd>now then
    -- Retain enough time for the violation call before the 6-second end.
    timer.scheduleFunction(function() pcall(play,id,14) end,nil,math.min(warnEnd,now+2.6))
    return
  end
  if n==13 then warnEnd=now+duration[13]+0.15 end
  nextFree=now+duration[n]+0.6
  play(id,n)
end
local function comms(g,now,lead,two,nearest)
  if not lead or warned or nearest<4*nm then pending={} return end
  local p=lead:getPoint()
  local function near(x,z,r) return (p.x-x)^2+(p.z-z)^2 <= (r*nm)^2 end
  local function zone(name,x,z)
    local v = trigger.misc and trigger.misc.getZone and trigger.misc.getZone(name)
    if v and v.point and v.point.z and v.radius then return near(v.point.x,v.point.z,v.radius/nm) end
    return near(x,z,3)
  end
  local function cue(k,a,b)
    stage=k
    pending={a,b}
  end
  if not lead:inAir() then
    pending={}
    if stage==0 and near(-397230,-17160,2) and trigger.misc and trigger.misc.getUserFlag
       and tonumber(trigger.misc.getUserFlag('4810'))==1
       and tonumber(trigger.misc.getUserFlag('4834'))~=1 then cue(1,1) end
  elseif stage<8 and stage>=5 and near(-398195,-17233,6) then
    stage=8 pending={}
  elseif stage<7 and zone('NUGET ARRIVAL',-298267,-5982) then
    stage=7 pending={}
  elseif stage<6 and zone('FENCE OUT',-232593,-32733) then
    cue(6,9,10)
  elseif stage<5 and stage>=4 and near(-228010,-93608,3) then
    cue(5,7,8)
  elseif stage==3 and p.z>-110767 and near(-250990,-110767,12) then
    cue(4,5,6)
  elseif stage<3 and zone('FENCE IN',-241841,-52851) then
    cue(3,3,4)
  elseif stage<2 and p.x>=-389819 and near(-389819,-17700,1.5) then
    cue(2,2)
  end
  if pending[1] and now>=nextFree then
    local n=table.remove(pending,1)
    if (n==4 or n==10) and (not two or not two:inAir()) then return end
    if n==6 and (not near(-250990,-110767,13) or p.z<=-110767) then return end
    nextFree=now+duration[n]+0.45
    if caption[n] then trigger.action.outTextForGroup(g:getID(),caption[n],math.ceil(duration[n])) end
    play(g:getID(),n)
  end
end
-- Ford shares the Container limit, never the Lancer radio sequence.
local fordLast, fordWarned = {}, {}
local function fordGuard(now)
  local g=Group.getByName('Ford 1')
  local seen,alerted={},{}
  if g and g:isExist() then
    for _,jet in pairs(g:getUnits() or {}) do
      if jet:isExist() and jet:getLife()>0 then
        local id,p=jet:getID(),jet:getPoint()
        local old=fordLast[id]
        local distance=check(p.x,p.z,old and now-old.time<=1 and old.point or nil)
        seen[id]={time=now,point=p}
        if distance<=0.01 then
          trigger.action.setUserFlag(4808,1)
          trigger.action.outTextForGroup(g:getID(),'MISSION FAILED - '..jet:getName()..' entered the Groom Lake Container.',10,true)
          return true
        end
        if distance<=warn and not fordWarned[id] then
          trigger.action.outTextForGroup(g:getID(),'RANGE CONTROL | '..jet:getName()..' within 3 NM of the Groom Lake Container. Turn away now. Entry fails the mission.',10)
        end
        alerted[id]=distance<=warn or (fordWarned[id] and distance<=reset)
      end
    end
  end
  fordLast,fordWarned=seen,alerted
end
local function watch(_, now)
  local ok,failed=pcall(fordGuard,now)
  if ok and failed then return nil end
  if not ok and env and env.info then env.info('Ford guard: '..tostring(failed)) end
  local lead,two
  local g = Group.getByName(flight)
  local nearest, who, seen = math.huge, '', {}
  if g then
    for _,jet in pairs(g:getUnits() or {}) do
      if jet:isExist() and jet:getLife()>0 then
        local id,p = jet:getID(),jet:getPoint()
        local distance = check(p.x,p.z,last[id])
        seen[id] = p
        if id==1 then lead=jet elseif id==2 then two=jet end
        if distance < nearest then nearest,who = distance,jet:getName() end
      end
    end
    if nearest <= 0.01 then
      trigger.action.setUserFlag(4808,1)
      trigger.action.outTextForGroup(g:getID(),'MISSION FAILED - '..who..' entered the Groom Lake Container.',10,true)
      pcall(priority,g:getID(),14,now)
      return nil
    elseif nearest <= warn and not warned then
      warned = true
      pcall(priority,g:getID(),13,now)
      trigger.action.outTextForGroup(g:getID(),'RANGE CONTROL | '..who..' within 3 NM of the Groom Lake Container. Turn away now. Entry fails the mission.',10)
    elseif nearest > reset then
      warned = false
    end
    pcall(comms,g,now,lead,two,nearest)
  else
    warned = false
    pending={}
  end
  last = seen
  return now+0.5
end
timer.scheduleFunction(watch, nil, timer.getTime()+1)