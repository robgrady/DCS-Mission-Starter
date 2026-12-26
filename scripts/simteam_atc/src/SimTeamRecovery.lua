-- SimTeam ATC 1.5.0 / group-scoped arrival, native mission sandbox, Lua 5.1.
-- Load SimTeamField to share runway, frequencies and field silence.
SimTeamRecovery = SimTeamRecovery or {}
local labels={Approach='1 Check in',Visual='2 Report field in sight',
  Tower='3 Report final - gear down',Ground='4 Contact Ground'}
local function near(p,f) return (p.x-f.x)^2+(p.z-f.z)^2<=f.radius^2 end
local function freq(k) return string.format('CH %d / %.3f',k.channel,k.mhz) end
local function field(c)
  local b=Airbase.getByName and Airbase.getByName(c.airbase)
  if b then return b end
  for _,a in pairs(world.getAirbases()) do
    if c.airbaseId and a:getID()==c.airbaseId then return a end
  end
  error('No airbase '..c.airbase)
end
function SimTeamRecovery.start(c)
  local id,A,M,T=c.groupId,trigger.action,missionCommands,timer
  local r,f,calls=c.runway,c.final,c.calls
  assert(id and c.unit and c.menu and c.airbase and c.tx and c.joins[1] and c.ramp)
  assert(f.max>f.min and f.min>0 and f.lateral>0 and c.clearance>r.width/2)
  for _,key in ipairs({'Approach','Visual','Tower','GoAround','Exit','Ground','Ramp'}) do
    local v=calls[key]
    assert(v and v.file and v.duration>0 and v.mhz>0 and v.channel,'Missing recovery call '..key)
  end
  local cs,sn=math.cos(r.course),math.sin(r.course)
  -- Distance from arrival threshold, signed offset toward the right exit.
  local function project(p)
    local x,z=p.x-r.x,p.z-r.z
    return x*cs+z*sn-r.length/2,x*sn-z*cs
  end
  local function onStrip(p)
    local d,w=project(p)
    return d>=-r.length and d<=0 and math.abs(w)<=r.width/2
  end
  local owner,ended={},false
  local shared=SimTeamField and SimTeamField.forBase(c)
  local function busy()
    if shared and (shared.reserved(owner) or shared.traffic()) then return true end
    if c.busy then return c.busy() end
    local block=false
    local volume={id=world.VolumeType.SPHERE,params={
      point={x=r.x,y=r.elevation or c.tx.y,z=r.z},radius=r.length/2+150}}
    world.searchObjects(Object.Category.UNIT,volume,function(o)
      if o:isExist() and o:getLife()>0 and not o:inAir() and onStrip(o:getPoint()) then
        block=true
        return false
      end
      return true
    end)
    return block
  end
  local session,base,wasSilent,owns,menu,item,display
  local generation=0
  local txName='SimTeamRecovery_'..id
  local s={stage='Approach',rounds=0}
  local function flag(n,v) A.setUserFlag((c.baseFlag or 4820)+n,v) end
  local function note(msg,ttl) A.outTextForGroup(id,c.menu..'  |  '..msg,ttl or 12,false) end
  local function stop()
    if s.audio and A.stopRadioTransmission then pcall(A.stopRadioTransmission,txName) end
    if s.audio and shared then shared.stop(owner,calls[s.audio.key]) end
    s.audio=nil
  end
  local function close(message,reset)
    if ended then return end
    ended=not reset
    stop()
    if shared then
      shared.release(owner)
      if owns then owns,wasSilent=shared.leave(owner) end
    end
    if menu then pcall(M.removeItemForGroup,id,menu) end
    if owns then
      local ok=pcall(function() base:setRadioSilentMode(wasSilent) end)
      if not ok then ok=pcall(function() field(c):setRadioSilentMode(wasSilent) end) end
      if not ok and env and env.error then env.error('SimTeamRecovery: restore failed at '..c.airbase) end
    end
    if session then
      pcall(flag,0,0)
      pcall(flag,3,0)
    end
    if message then
      if shared and shared.other(owner) then
        message=message:gsub('Use native ATC%.','Native ATC unavailable while other traffic uses this field.')
      end
      pcall(note,message,16)
    end
    if reset then
      session,menu,item,display,owns=nil,nil,nil,nil,false
      s={stage='Approach',rounds=0}
    end
  end
  owner.stop=function() close() end
  local function fail(err)
    close('Custom recovery unavailable. Use native ATC.')
    if env and env.info then env.info('SimTeamRecovery: '..tostring(err)) end
  end
  local function joins(u)
    if not u:inAir() then return false end
    local v=u:getVelocity()
    if c.inbound and v.x*c.inbound.x+v.z*c.inbound.z<0 then return false end
    for _,gate in ipairs(c.joins) do if near(u:getPoint(),gate) then return true end end
    return false
  end
  local function lead()
    if c.clients then
      return SimTeamField.client(c.clients,session,function(jet)
        if session then return jet:inAir() and not s.rolled end
        return joins(jet)
      end)
    end
    local u=Unit.getByName(c.unit)
    if u and u:isExist() and u:getLife()>0 and (not session or u:getID()==session) then return u end
  end
  local function geometry(u)
    local p,v=u:getPoint(),u:getVelocity()
    local d,w=project(p)
    local speed2=v.x*v.x+v.z*v.z
    local inbound=-(cs*v.x+sn*v.z)
    local air=u:inAir()
    local line=air and d>=f.min and d<=f.max and math.abs(w)<=f.lateral and
      inbound>0 and inbound*inbound>=speed2*.88
    local radX,radZ=c.visual.x-c.radial.x,c.visual.z-c.radial.z
    local past=(p.x-c.radial.x)*radX+(p.z-c.radial.z)*radZ>0
    local sight=air and past and d>=f.max and (near(p,c.visual) or
      (d<project(c.visual) and math.abs(w)<c.visual.radius and inbound>0))
    return {p=p,d=d,w=w,v=v,air=air,speed2=speed2,inbound=inbound,line=line,sight=sight,
      clear=not air and w*c.exitSide>=c.clearance and speed2<400 and
        d>=-r.length-500 and d<=500}
  end
  local function eligible(g,key)
    if key=='Approach' then return g.air and g.d>f.max end
    if key=='Visual' then return g.sight end
    if key=='Tower' then return g.line and not s.retry end
    if key=='Ground' then return g.clear end
  end
  local function status()
    local text
    if s.audio then text='Transmission in progress. '..freq(calls[s.audio.key])
    elseif s.stage=='Approach' then text=freq(calls.Approach)..' Approach. Check in for '..c.arrivalName..'.'
    elseif s.stage=='Visual' then text=freq(calls.Visual)..' Report field in sight near '..c.visualName..' or inbound before final.'
    elseif s.stage=='Tower' then
      text=freq(calls.Tower)..' Tower. '..(s.retry and 'Go around. Rejoin final and report again.' or
        string.format('Report only with gear down, aligned on %s final, %.0f to %.0f NM.',r.name,f.min/1852,f.max/1852))
    elseif s.stage=='Landing' then text='Monitor Tower '..freq(calls.Exit)..' through landing.'
    elseif s.stage=='Ground' then text='When clear on the ramp side, contact Ground '..freq(calls.Ground)..'.'
    else text='Stay on '..freq(calls.Ramp)..'. Stop at '..c.ramp.name..'.' end
    if s.unitName then text='Reference '..s.unitName..'. '..text end
    note(text)
  end
  local function command(label,callback)
    local current=s
    return assert(M.addCommandForGroup(id,label,menu,function()
      if ended or current~=s then return end
      local ok,err=pcall(callback)
      if not ok then fail(err) end
    end),'Recovery menu unavailable')
  end
  local function transmit(key,g,replay)
    local clip=calls[key]
    if shared then
      if not shared.transmit(owner,clip) then return false end
      if key=='Tower' and not replay then
        assert(shared.reserve(owner,clip.duration+300),'Runway reservation changed')
        s.expires=T.getTime()+clip.duration+300
      end
    end
    local tx=c.tx
    -- Use an airborne relay close to the flight for long-range Approach calls.
    if c.relayApproach and (key=='Approach' or key=='Visual') then
      tx={x=g.p.x,y=g.p.y+200,z=g.p.z}
    end
    s.audio={key=key,replay=replay,finish=T.getTime()+clip.duration}
    A.radioTransmission(clip.file,tx,0,false,math.floor(clip.mhz*1000000+.5),c.power or 100,txName)
    if c.captions and clip.text then note(clip.text,math.ceil(clip.duration)) end
    return true
  end
  local function goAround(g,occupied)
    stop()
    if shared then shared.release(owner) end
    s.last,s.stage,s.retry=nil,'Tower',true
    s.rounds=s.rounds+1
    flag(3,0)
    flag(7,s.rounds)
    if occupied then
      if not transmit('GoAround',g,false) then s.pendingWaveOff=T.getTime()+15 end
      note('Runway occupied. Go around. Report again on a new final.',15)
    else
      note('Landing sequence reset. Report again on a new final.',15)
    end
  end
  local function request(key,replay)
    local u=lead()
    if not u or u:getID()~=session then return end
    local g=geometry(u)
    if s.audio then status() return end
    if not key then note('No current exchange to repeat.') return end
    if key=='Exit' then
      if g.air or s.stage~='Ground' then status() return end
    elseif not eligible(g,key) then status() return end
    if key=='Tower' and busy() then goAround(g,true) return end
    if key=='Tower' and replay and s.expires and T.getTime()+calls[key].duration>=s.expires then
      goAround(g,true)
      return
    end
    if not transmit(key,g,replay) then
      note('Frequency busy. Wait for a break and call again. '..freq(calls[key]))
    end
  end
  local function update(g)
    local key=eligible(g,s.stage) and s.stage or nil
    if key==display then return end
    generation=generation+1
    if item then M.removeItemForGroup(id,item) end
    item,display=nil,key
    if key then
      local offered=generation
      local label=labels[key]..'  '..freq(calls[key])
      item=command(label,function()
        if s.stage==key and offered==generation then request(key,false) end
      end)
      note('F10 > '..c.menu..' > '..label,15)
    end
  end
  local function arm(u)
    session=u:getID()
    if c.clients then s.unitName=u:getName() end
    base=field(c)
    wasSilent=base.getRadioSilentMode and base:getRadioSilentMode() or false
    menu=assert(M.addSubMenuForGroup(id,c.menu),'Cannot install recovery menu')
    command('Say again',function() request(s.last,true) end)
    command('Radio settings and status',status)
    command('Return to native ATC',function()
      if shared and shared.other(owner) then
        note('Native ATC unavailable while another flight is using custom ATC. Stay with this controller.')
        return
      end
      close('Custom recovery cancelled. Use native ATC.')
    end)
    if shared then shared.join(owner,wasSilent,id) end
    owns=true
    base:setRadioSilentMode(true)
    if base.getRadioSilentMode then assert(base:getRadioSilentMode(),'Airbase ATC still active') end
    for n=1,7 do flag(n,0) end
    flag(0,1)
  end
  local function complete(g)
    local clip=s.audio
    s.audio=nil
    if clip.replay or clip.key=='GoAround' then return end
    s.last=clip.key
    if clip.key=='Approach' then
      flag(1,1)
      s.stage='Visual'
    elseif clip.key=='Visual' then
      flag(2,1)
      s.stage='Tower'
    elseif clip.key=='Tower' then
      flag(3,1)
      s.stage='Landing'
    elseif clip.key=='Exit' then
      s.stage='Ground'
    elseif clip.key=='Ground' then
      flag(5,1)
      s.stage='Ramp'
    elseif clip.key=='Ramp' then
      flag(6,1)
      close('Recovery complete. '..c.ramp.name..'.')
      return
    end
    if not eligible(g,s.stage) then status() end
  end
  local function airTick(g)
    if s.rolled then
      -- A touch-and-go must never be followed by a taxi instruction.
      s.rolled=nil
      flag(4,0)
      flag(5,0)
      goAround(g,false)
    end
    s.down,s.parked=nil,nil
    if s.retry and not g.line then s.retry,s.pendingWaveOff=false,nil end
    if s.pendingWaveOff and (T.getTime()>=s.pendingWaveOff or transmit('GoAround',g,false)) then
      s.pendingWaveOff=nil
    end
    if s.stage=='Landing' or (s.audio and s.audio.key=='Tower') then
      if g.inbound<=0 or math.abs(g.w)>f.lateral or g.d < -r.length or g.d > f.max+500 then
        goAround(g,false)
      elseif (s.expires and T.getTime()>=s.expires) or busy() then
        goAround(g,true)
      end
    end
  end
  local function groundTick(g,now)
    if not s.rolled then
      if not s.down then
        -- Never complete an airborne exchange after the wheels are down.
        stop()
        s.down=now
        s.correct=onStrip(g.p) and g.inbound>=0
      end
      if now-s.down<2 then return end
      if not s.correct then
        close('Landing outside '..r.name..'. Use native ATC.')
        return
      end
      if s.stage~='Landing' then note('Landing without a completed Tower exchange.',10) end
      -- A missed call is not retroactive clearance. Still give rollout guidance.
      stop()
      flag(3,0)
      flag(4,1)
      s.rolled,s.stage,s.last=true,'Exit',nil
      transmit('Exit',g,false)
      return
    end
    if s.stage=='Exit' and not s.audio then transmit('Exit',g,false) end
    if shared and g.clear then shared.release(owner) end
    if s.audio and s.audio.key=='Ground' and not g.clear then
      stop()
      note('Ground call reset. Remain clear at taxi speed and call again.')
    end
    if s.stage=='Ramp' then
      local parked=false
      for _,stand in ipairs(c.ramp.stands or {c.ramp}) do
        if near(g.p,stand) then parked=true break end
      end
      if parked and g.speed2<.16 then
        s.parked=s.parked or now
        if not s.audio and now-s.parked>=(c.holdSeconds or 5) then
          transmit('Ramp',g,false)
        end
      else
        s.parked=nil
        if s.audio and s.audio.key=='Ramp' then stop() end
      end
    end
  end
  local function tick(now)
    local u=lead()
    if not u then
      if session then close(nil,c.clients~=nil) end
      return
    end
    if c.failFlag and tonumber(trigger.misc.getUserFlag(tostring(c.failFlag)))==1 then close() return end
    local g=geometry(u)
    if not session then
      if not joins(u) or (shared and shared.serving(id)) then return end
      arm(u)
    elseif c.clients and session~=u:getID() then
      -- On lead loss, abandon a stale clearance and rejoin at a valid gate.
      close(nil,true)
      if not joins(u) then return end
      arm(u)
    end
    if c.serviceRadius and (g.p.x-r.x)^2+(g.p.z-r.z)^2>c.serviceRadius^2 then
      close('Outside recovery area. Use native ATC.')
      return
    end
    if g.air then airTick(g) else groundTick(g,now) end
    if ended then return end
    if s.audio and now>=s.audio.finish then complete(g) end
    if not ended then update(g) end
  end
  local function poll(_,now)
    if ended then return end
    local ok,err=pcall(tick,now)
    if not ok then fail(err) end
    if not ended then return now+.5 end
  end
  T.scheduleFunction(poll,nil,T.getTime()+1)
  return owner
end
