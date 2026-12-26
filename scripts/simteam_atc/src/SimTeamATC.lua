-- SimTeam ATC 1.3.0 | DCS mission environment, Lua 5.1, no hooks.
-- One controller owns one departure field and group at a time. DCS silences
-- the whole field; F10 commands and advisory text are scoped to the group.
-- Load before the field profile, then call SimTeamATC.start(profile).
SimTeamATC = SimTeamATC or {}
local active = {}
local steps = {'delivery','startup','taxi','takeoff'}
local labels = {'1 Request departure','2 Request start-up','3 Request taxi','4 Ready for takeoff'}
local function channel(c)
  return string.format('CH %s / %.3f', tostring(c.channel), c.mhz)
end
local function dist2(a,b)
  return (a.x-b.x)^2 + (a.z-b.z)^2
end
local function field(c)
  local b = Airbase.getByName and Airbase.getByName(c.airbase)
  if b then return b end
  for _,candidate in pairs(world.getAirbases()) do
    if c.airbaseId and candidate:getID()==c.airbaseId then return candidate end
  end
  error('Airbase unavailable: '..c.airbase)
end
local function valid(c)
  assert(c.unit and c.groupId and c.menu and c.airbase and c.tx and c.tx.y,'Incomplete profile')
  local r=c.runway
  assert(r and r.name and r.x and r.z and r.course and r.length>0 and r.width>0,'Invalid runway')
  assert(c.hold and (c.hold.radius or c.hold[1]),'Missing hold point')
  for _,h in ipairs(c.hold.radius and {c.hold} or c.hold) do
    assert(h.x and h.z and h.radius>0,'Invalid hold point')
  end
  local function check(k)
    local clip=c.calls[k]
    assert(clip and clip.file and clip.duration>0 and clip.channel and clip.mhz>0,'Invalid ATC clip: '..k)
  end
  for _,k in ipairs(steps) do check(k) end
  if c.calls.busy then check('busy') end
  if c.calls.interrupt then check('interrupt') end
  if c.calls.traffic then check('traffic') end
  if c.calls.precedingTaxi or c.calls.precedingTower then
    local q=c.preceding
    assert(q and q.units and #q.units==2 and q.towerGate and q.voiceFlag,'Missing traffic profile')
    for k,pilot in pairs({precedingTaxi='taxi',precedingTower='takeoff'}) do
      check(k)
      assert(c.calls[k].mhz==c.calls[pilot].mhz and c.calls[k].channel==c.calls[pilot].channel,
             'Preceding traffic must use the same channel as '..pilot)
    end
  end
end

function SimTeamATC.start(c)
  valid(c)
  local A,M,T = trigger.action,missionCommands,timer
  local id,base = c.groupId,c.baseFlag or 4810
  local r,cs,sn = c.runway,math.cos(c.runway.course),math.sin(c.runway.course)
  local calls=c.calls
  -- In some modules the engine-start event can be missed. The pilot must
  -- explicitly confirm; elapsed time alone never authorizes a taxi request.
  local confirmDelay=c.engineConfirmDelay
  if confirmDelay==nil then confirmDelay=100 end
  assert(confirmDelay==false or (type(confirmDelay)=='number' and confirmDelay>=0),
         'engineConfirmDelay must be seconds or false')
  local circles=c.hold.radius and {c.hold} or c.hold
  local txName='SimTeamATC_'..tostring(id)
  local launched=T.getTime()
  local owner, events = {}, {}
  local b,wasSilent,ownsRadio,ended,menu,item,s,trafficSeen
  local function note(text,ttl)
    A.outTextForGroup(id,c.menu..'  |  '..text,ttl or 10,false)
  end
  local function flag(offset,value)
    A.setUserFlag(base+offset,value)
  end
  -- Optional preceding flight. No dependency for profiles without this module.
  -- The aircraft controller is the sole owner of movement and departure state.
  local q=c.preceding
  local function value(k) return tonumber(trigger.misc.getUserFlag(tostring(k))) or 0 end
  local function enabled()
    return q and trigger.misc and trigger.misc.getUserFlag and value(q.ready)==1
  end
  local function release()
    if enabled() and value(q.request)==0 then A.setUserFlag(q.request,1) end
  end
  local function waitMessage()
    return 'Give way to '..q.name..'. Hold at parking. Stay on '..channel(calls.taxi)..' for your clearance.'
  end
  local function lead()
    local u=Unit.getByName(c.unit)
    if u and u:isExist() and u:getLife()>0 then return u end
  end
  local function onStrip(p)
    local x,z=p.x-r.x,p.z-r.z
    return math.abs(x*cs+z*sn)<=r.length/2 and math.abs(z*cs-x*sn)<=r.width/2
  end
  local function atHold(u)
    local p,v=u:getPoint(),u:getVelocity()
    if u:inAir() or onStrip(p) or v.x*v.x+v.z*v.z>=0.16 then return false end
    for _,h in ipairs(circles) do
      if dist2(h,p)<=h.radius^2 then return true end
    end
    return false
  end
  -- Direct observation of current unit occupancy, not a traffic forecast.
  local function occupied(exclude1,exclude2)
    if c.busy then return c.busy() end
    local occupied=false
    local volume={id=world.VolumeType.SPHERE,params={
      point={x=r.x,y=r.elevation or c.tx.y,z=r.z},radius=r.length/2+150}}
    world.searchObjects(Object.Category.UNIT,volume,function(o)
      if o:isExist() and o:getName()~=exclude1 and o:getName()~=exclude2 and o:getLife()>0 and not o:inAir() and onStrip(o:getPoint()) then
        occupied=true
        return false
      end
      return true
    end)
    return occupied
  end
  local function busy()
    -- A gap between departures is not a clearance for Lancer.
    if enabled() and value(q.request)==1 and value(q.state)<3 then return true end
    return occupied(c.unit)
  end
  local function trafficKey(k) return k=='precedingTaxi' or k=='precedingTower' end
  local function voiceLock(k,on)
    if trafficKey(k) then A.setUserFlag(q.voiceFlag,on and 1 or 0) end
  end
  local function stopAudio()
    if s and s.playing then
      if A.stopRadioTransmission then pcall(A.stopRadioTransmission,txName) end
      voiceLock(s.playing.key,false)
      s.playing=nil
    end
  end
  local function forgetMenu()
    if menu then pcall(M.removeItemForGroup,id,menu) end
    menu,item=nil,nil
  end
  local function restore()
    if ownsRadio then
      local ok=pcall(function() b:setRadioSilentMode(wasSilent) end)
      if not ok then
        ok=pcall(function() field(c):setRadioSilentMode(wasSilent) end)
      end
      if not ok and env and env.error then env.error('SimTeamATC: restore failed at '..c.airbase) end
      ownsRadio=false
    end
  end
  local function reset()
    restore()
    stopAudio()
    forgetMenu()
    s=nil
  end
  local function close()
    if ended then return end
    ended=true
    reset()
    pcall(world.removeEventHandler,events)
    if active[c.airbase]==owner then active[c.airbase]=nil end
  end
  owner.stop=close
  local function fail(e)
    close()
    if env and env.info then env.info('SimTeamATC: '..tostring(e)) end
    pcall(note,'Custom departure unavailable. Use native ATC.',18)
  end
  local function command(name,fn)
    local session=s
    return assert(M.addCommandForGroup(id,name,menu,function()
      if ended or session~=s or s.airborne then return end
      local ok,e=pcall(fn)
      if not ok then fail(e) end
    end),'Cannot install F10 command')
  end
  local function help()
    if s.queued then return waitMessage() end
    local key=steps[s.phase]
    if not key then return 'Follow the last Tower clearance. Flight and recovery frequencies on the kneeboard.' end
    local hint=channel(calls[key])..'  '..(calls[key].label or labels[s.phase])
    if key=='taxi' and not s.engine then
      if s.confirmItem then return 'If both engines are running, select Confirm engines running. '..hint end
      return 'Waiting for engine start. '..hint
    end
    if key=='takeoff' and not s.stopped then
      return 'Stop at the runway '..r.name..' hold line for three seconds. '..hint
    end
    return hint
  end
  local function status()
    local msg=s.playing and 'Transmission in progress. '..channel(calls[s.playing.key]) or help()
    if c.instructions then msg=msg..'\n'..c.instructions end
    note(msg,16)
  end
  -- Only a new request can change phase. Replaying a response never advances.
  local updateMenu
  local function play(key,replay,now)
    local clip=calls[key]
    if not clip then note('Runway occupied. Hold short and request again when clear.') return end
    s.playing={key=key,replay=replay,untilTime=now+clip.duration}
    A.radioTransmission(clip.file,c.tx,0,false,math.floor(clip.mhz*1000000+0.5),c.power or 100,txName)
    voiceLock(key,true)
    if c.captions and clip.text then note(clip.text,math.ceil(clip.duration)) end
  end
  local function holdForTraffic(now,interrupt)
    stopAudio()
    s.last=nil
    if s.phase==5 then
      -- The pilot was still stationary when the strip became occupied.
      s.phase=4
      flag(3,0)
      updateMenu()
      note('Takeoff clearance cancelled. Hold short.')
    end
    play(interrupt and calls.interrupt and 'interrupt' or 'busy',false,now)
  end
  local function request(replay)
    local u=lead()
    if not u or u:inAir() or u:getID()~=s.unitId then return end
    if s.queued then note(waitMessage()) return end
    if s.playing then note('Transmission in progress. '..channel(calls[s.playing.key])) return end
    local key=steps[s.phase]
    if replay then
      key=s.last
      if not key then note('No current exchange to repeat.') return end
    end
    if not key then return end
    if key=='taxi' and not s.engine then note(help()) return end
    if key=='taxi' and not replay and enabled() then
      if s.taxi then
        -- Never put a new flight in front of a player already moving.
        if value(q.request)==0 then A.setUserFlag(q.cancel,1) end
      else
        release()
        if value(q.state)<2 then
          s.queued=T.getTime()
          note(waitMessage(),18)
          return
        end
      end
    end
    if key=='takeoff' or key=='busy' then
      if not s.stopped or not atHold(u) then note('Hold short at '..r.name..' before calling Tower.') return end
      if key=='busy' and not busy() then note('Request Tower again for current instructions.') return end
      if key=='takeoff' and busy() then
        if enabled() and value(q.request)==1 and value(q.state)<3 then
          s.waitingDeparture=s.waitingDeparture or T.getTime()
          note('Hold short. '..q.name..' departing first. Call Tower again when both are airborne.',15)
          return
        end
        holdForTraffic(T.getTime())
        return
      end
    end
    if replay and key=='busy' and calls.interrupt then key='interrupt' end
    play(key,replay,T.getTime())
  end
  updateMenu=function()
    if item then M.removeItemForGroup(id,item) item=nil end
    local phase=s.phase
    local key=steps[phase]
    if key and (key~='takeoff' or s.stopped) then
      local clip=calls[key]
      item=command((clip.label or labels[phase])..'  '..channel(clip),function()
        if s.phase==phase then request(false) end
      end)
    end
  end
  local function arm(u)
    s={phase=1,unitId=u:getID(),origin=u:getPoint(),missed={}}
    for i=0,5 do flag(i,0) end
    b=field(c)
    wasSilent=b.getRadioSilentMode and b:getRadioSilentMode() or false
    menu=assert(M.addSubMenuForGroup(id,c.menu),'Cannot install departure menu')
    updateMenu()
    command('Say again',function()request(true)end)
    command('Radio settings and status',status)
    command('Return to native ATC',function()
      if not s.taxi and lead() and not lead():inAir() then release() end
      close()
      note('Custom departure cancelled. Use native ATC.',14)
    end)
    ownsRadio=true
    b:setRadioSilentMode(true)
    if b.getRadioSilentMode then assert(b:getRadioSilentMode(),'Airbase ATC still active') end
  end
  local function engine()
    if s.engine then return end
    s.engine=true
    if s.confirmItem then
      M.removeItemForGroup(id,s.confirmItem)
      s.confirmItem=nil
    end
    if s.phase<3 then
      s.missed.start=true
      note('Start before Ground approval. Complete the departure requests in sequence.')
    end
  end
  function events:onEvent(e)
    if ended or not s or s.airborne or not e or not e.initiator then return end
    if e.id~=world.event.S_EVENT_ENGINE_STARTUP then return end
    local ok,err=pcall(function()
      if e.initiator:getID()==s.unitId then engine() end
    end)
    if not ok then fail(err) end
  end
  local function offerConfirmation(now)
    if s.phase~=3 or s.engine or s.confirmItem or not s.confirmAfter or now<s.confirmAfter then return end
    s.confirmItem=command('Confirm engines running',function()
      local u=lead()
      if s.engine or not s.confirmItem or s.phase~=3 or not u or u:inAir() or u:getID()~=s.unitId then return end
      engine()
      note('Pilot report logged. Request taxi on '..channel(calls.taxi)..' when ready.')
    end)
    note('No engine-start event. If both engines are running, use F10 > '..c.menu..' > Confirm engines running.',18)
  end
  local function complete(now)
    local p=s.playing
    s.playing=nil
    if trafficKey(p.key) then
      voiceLock(p.key,false)
      s.pauseUntil=now+0.8
      return -- never sets a pilot flag or takes ownership of Say again
    end
    if p.key=='traffic' or p.replay then return end
    s.last=p.key
    if p.key=='busy' or p.key=='interrupt' then s.last='busy' note('Hold short. Request again when clear.') return end
    if p.key~=steps[s.phase] then return end
    s.phase=s.phase+1
    if s.phase>=3 then flag(s.phase-2,1) end
    updateMenu()
    if s.phase==2 then note('Next: '..channel(calls.startup)..' for start-up.')
    elseif s.phase==3 then
      if confirmDelay then s.confirmAfter=now+confirmDelay end
      note('After engine start: '..channel(calls.taxi)..' for taxi.')
    elseif s.phase==4 then
      if s.heardGround and enabled() and value(q.state)==2 then
        s.monitorAfter=now+(q.tuneTime or 6)
        note('Monitor Tower '..channel(calls.takeoff)..' now for '..q.name..'. Hold short of '..r.name..' for your own clearance.',16)
      else
        note('Hold short of '..r.name..'. Tower '..channel(calls.takeoff)..'.')
      end
    end
  end
  local function finish(now)
    s.airborne=now
    stopAudio()
    forgetMenu()
    local missing={}
    if s.missed.start or s.phase<3 then missing[#missing+1]='start' end
    if s.missed.taxi or s.phase<4 then missing[#missing+1]='taxi' end
    if s.missed.entry or s.phase<5 then missing[#missing+1]='hold / takeoff' end
    flag(5,#missing==0 and 1 or 2)
    if #missing>0 then note('Departure review: missed or late '..table.concat(missing,', ')..'.',15) end
  end
  -- The AI taxi route belongs to DCS. Never key a clearance on a countdown
  -- alone. Observe the pair, the actual departure end and other runway traffic.
  local function preceding(now)
    if not calls.precedingTaxi then return end
    local playing=s.playing and s.playing.key
    local function cancel()
      if trafficKey(playing) then stopAudio() s.pauseUntil=now+0.8 end
    end
    if not enabled() or value(q.request)~=1 or value(q.cancel)~=0 then return cancel() end
    local state=value(q.state)
    if state~=1 and state~=2 then return cancel() end
    if not s.queued and not s.monitorAfter and not trafficKey(playing) then return end
    local first
    for i,name in ipairs(q.units) do
      local jet=Unit.getByName(name)
      if not jet or not jet:isExist() or jet:getLife()<=0 or jet:inAir() then return cancel() end
      if i==1 then first=jet:getPoint() end
    end
    if playing=='precedingTower' then
      if occupied(q.units[1],q.units[2]) then cancel() end
      return
    end
    if playing or now<(s.pauseUntil or 0) then return end
    if s.queued and not s.heardGround and not s.taxi and state==1 then
      s.heardGround=true
      play('precedingTaxi',false,now)
      return
    end
    if not s.monitorAfter or state~=2 or s.phase~=4 or now<s.monitorAfter
      or now<(s.flexUntil or 0) then return end
    local x,z=first.x-r.x,first.z-r.z
    local along,side=x*cs+z*sn,z*cs-x*sn
    local g=q.towerGate
    if along>=g.from and along<=g.to and side>=g.left and side<g.right
      and not onStrip(first) and not occupied(q.units[1],q.units[2]) then
      s.monitorAfter=nil
      play('precedingTower',false,now)
    end
  end
  local function serviceTraffic(now)
    if not s.queued and not s.waitingDeparture then return end
    local state=value(q.state)
    local taxi=s.queued~=nil
    if state >= (taxi and 2 or 3) then
      if taxi then
        if s.playing or now<(s.pauseUntil or 0) then return end
        s.queued=nil
        play('taxi',false,now)
      else
        s.waitingDeparture=nil
        if s.stopped then note('Check the runway. Call Tower again when ready.') end
      end
      return
    end
    local limit=taxi and q.taxiWait or q.departureWait
    local elapsed=now-(s.queued or s.waitingDeparture)
    if elapsed>=limit and value(q.cancel)==0 then
      A.setUserFlag(q.cancel,1)
      note(q.name..' delayed. Hold position while Ground checks traffic.')
    elseif elapsed>=limit+10 then
      -- No acknowledgment from the flight controller. Do not infer a clear path.
      close()
      note('Unable to verify traffic. Use native ATC. Check the taxiway and runway.',18)
    end
  end
  local function tick(now)
    local u=lead()
    if s and (not u or u:getID()~=s.unitId) then reset() end
    if not u then return end
    if not s then
      if u:inAir() then return end
      arm(u)
    end
    local p=u:getPoint()
    if s.airborne or u:inAir() then
      if not s.airborne then finish(now) end
      if now-s.airborne>=10 or dist2(p,r)>3704^2 then close() end
      return
    end
    local v=u:getVelocity()
    if not s.taxi and dist2(s.origin,p)>100 and v.x*v.x+v.z*v.z>1 then
      s.taxi=true
      if q and q.flightCueTime then s.flexUntil=now+q.flightCueTime end
      flag(0,1)
      if s.phase<4 then
        s.missed.taxi=true
        note('Taxi before clearance. Stop and contact Ground.')
      end
    end
    if s.taxi and s.phase<5 and onStrip(p) and not s.missed.entry then
      s.missed.entry=true
      note('Runway entry before takeoff clearance. Departure check incomplete.',12)
    end
    if s.phase==4 and s.taxi then
      if atHold(u) then
        s.since=s.since or now
        if not s.stopped and now-s.since>=3 then
          s.stopped=true
          flag(4,1)
          updateMenu()
          note('Holding short '..r.name..'. '..channel(calls.takeoff)..'. Request takeoff when ready.')
        end
      else
        s.since=nil
        if s.stopped then
          s.stopped=false
          flag(4,0)
          if s.playing and (s.playing.key=='takeoff' or s.playing.key=='busy' or s.playing.key=='interrupt') then stopAudio() end
          s.last=nil
          updateMenu()
          note('Tower request reset. Stop at the hold line for three seconds.')
        end
      end
    end
    if s.phase==5 and s.last=='takeoff' then
      if not atHold(u) then
        -- Once rolling, a prior approval must not be replayed or reissued.
        stopAudio()
        s.last=nil
      elseif busy() then
        holdForTraffic(now,true)
      end
    elseif s.playing and s.playing.key=='takeoff' and busy() then
      holdForTraffic(now,true)
    end
    if s.playing and now>=s.playing.untilTime then complete(now) end
    preceding(now)
    serviceTraffic(now)
    if ended then return end
    offerConfirmation(now)
    if not trafficSeen and calls.traffic and now>=launched+39 then
      if now>launched+53 or s.taxi then
        trafficSeen=true
      elseif not s.playing and not s.queued then
        trafficSeen=true
        play('traffic',false,now)
      end
    end
  end
  local function poll(_,now)
    if ended then return nil end
    local ok,e=pcall(tick,now)
    if not ok then fail(e) end
    if not ended then return now+0.5 end
  end
  if active[c.airbase] then active[c.airbase].stop() end
  active[c.airbase]=owner
  local ok,e=pcall(function()
    world.addEventHandler(events)
    T.scheduleFunction(poll,nil,launched+1)
  end)
  if not ok then fail(e) end
  return owner
end
