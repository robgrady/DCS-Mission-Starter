-- Small, deterministic test double for the DCS mission script surface.
-- Nothing here simulates flight physics, radar acquisition or reception.
local Sim={}; Sim.__index=Sim
local E={SHOT=1,HIT=2,TAKEOFF=3,LAND=4,CRASH=5,EJECTION=6,DEAD=8,PILOT_DEAD=9,
   MISSION_START=11,MISSION_END=12,BIRTH=15,PLAYER_ENTER_UNIT=19,PLAYER_LEAVE_UNIT=20,
   KILL=28,UNIT_LOST=30,RUNWAY_TAKEOFF=54,RUNWAY_TOUCH=55}
local function copy(t) local a={} for k,v in pairs(t) do a[k]=v end return a end
local function controller(s,g)
   local c={on=true,opts={},tasks={}}
   local function log(kind,a,b)
      table.insert(s.ctrl,{at=s.t,g=g.name,kind=kind,a=a,b=b})
   end
   function c:setOption(k,v) self.opts[k]=v;log('option',k,v) end
   function c:setOnOff(b) self.on=b;log('power',b) end
   function c:pushTask(t) table.insert(self.tasks,t);log('push',t) end
   function c:setTask(t) self.tasks={t};log('task',t) end
   function c:resetTask() self.tasks={};log('reset') end
   function c:popTask() table.remove(self.tasks);log('pop') end
   function c:setCommand(t) log('cmd',t) end
   return c
end
local function asUnit(s,g,def,slot)
   local u={name=def.name,id=def.unitId,kind=def.type,life=100,active=g.active,
      p={x=def.x,y=def.alt or 0,z=def.y},v={x=0,y=0,z=0},air=false,
      slot=slot, emission=true,exists=def.skill~='Client'}
   function u:getName() return self.name end
   function u:getTypeName() return self.kind end
   function u:getID() return self.id end
   function u:getNumber() return self.slot end
   function u:getPoint() return copy(self.p) end
   function u:getVelocity() return copy(self.v) end
   function u:getGroup() return g end
   function u:isExist() return self.exists end
   function u:isActive() return self.active and self.exists end
   function u:getLife() return self.life end
   function u:getLife0() return 100 end
   function u:getCoalition() return g.side end
   function u:getPlayerName() return self.player end
   function u:inAir() return self.air end
   function u:getController() return g.c end
   function u:enableEmission(on) self.emission=on;table.insert(s.ctrl,{at=s.t,g=g.name,kind='emit',a=on}) end
   function u:getRadar() return self.emission and self:isActive(),nil end
   function u:destroy() self.life=0;self.exists=false end
   s.units[u.name]=u
   return u
end
function Sim:group(def,side)
   local g={name=def.name,id=def.groupId,side=side,units={},active=not def.lateActivation,exists=true}
   g.c=controller(self,g)
   function g:getName() return self.name end
   function g:getID() return self.id end
   function g:getCoalition() return self.side end
   function g:isExist() return self.exists end
   function g:getController() return self.c end
   function g:getUnit(i) return self.units[i] and self.units[i].exists and self.units[i] or nil end
   function g:getUnits() local a={} for _,u in ipairs(self.units) do if u.exists then a[#a+1]=u end end return a end
   function g:getSize() return #self:getUnits() end
   function g:activate() self.active=true; for _,u in ipairs(self.units) do u.active=true end end
   function g:destroy() self.exists=false;for _,u in ipairs(self.units) do u:destroy() end end
   function g:enableEmission(b) for _,u in ipairs(self.units) do u:enableEmission(b) end end
   for i,unit in ipairs(def.units) do g.units[i]=asUnit(self,g,unit,i) end
   self.groups[g.name]=g
end
-- Passive event recorder for Studio. It does not inject commands or advance the clock.
function Sim:record(kind,id,text)
   table.insert(self.timeline,{t=self.t,kind=kind,id=tostring(id),text=tostring(text)})
end
function Sim:act(id,text) self:record('action',id,text) end
function Sim:sample()
   if not self.track then return end
   for _,u in ipairs(self.uzi) do
      if u:isExist() and u:getPlayerName() then
         local p=u:getPoint()
         local last=self.track[#self.track]
         self.track[(last and last[1]==self.t) and #self.track or (#self.track+1)]={self.t,p.x,p.z,p.y}
         return
      end
   end
end
function Sim:run(time)
   assert(time>=self.t,'non-monotonic model clock')
   local steps=0
   while true do
      local id,job
      for k,v in pairs(self.jobs) do
         if v.t<=time and (not job or v.t<job.t or (v.t==job.t and k<id)) then id=k;job=v end
      end
      if not id then break end
      steps=steps+1; assert(steps<300000,'unbounded scheduling')
      self.t=job.t
      if self.track and self.t>=self.nextSample then
         self:sample()
         self.nextSample=math.floor(self.t/10+1)*10
      end
      local nextTime=job.fn(job.arg,self.t)
      if nextTime then assert(nextTime>job.t,'schedule must move forward'); job.t=nextTime
      else self.jobs[id]=nil end
   end
   self.t=time
   if #self.errors>0 then error('script logged errors: '..table.concat(self.errors,' // ')) end
end
function Sim:advance(dt) self:run(self.t+dt) end
function Sim:event(kind,u,opts)
   local e=opts or {}
   e.id=assert(E[kind],kind);e.time=self.t;e.initiator=u
   for _,handler in ipairs(self.events) do handler:onEvent(e) end
end
function Sim:join(i)
   self:act('join','Uzi '..(100+i)..' joined on deck.')
   local u=self.uzi[i]
   u.exists=true;u.life=100;u.active=true;u.player='Player'..i
   u.p=self.boat:getPoint();u.p.y=20;u.air=false
   self:sample()
   self:event('BIRTH',u);self:event('PLAYER_ENTER_UNIT',u)
   return u
end
function Sim:leave(i)
   self:act('leave','Uzi '..(100+i)..' disconnected.')
   local u=self.uzi[i]
   self:event('PLAYER_LEAVE_UNIT',u);u.exists=false;u.player=nil;self:sample()
end
function Sim:takeoff(i)
   self:act('launch','Uzi '..(100+i)..' airborne.')
   local u=self.uzi[i];u.air=true;u.p.y=210;u.v={x=0,y=20,z=-150}
   self:sample()
   self:event('RUNWAY_TAKEOFF',u,{place=self.boat});self:event('TAKEOFF',u,{place=self.boat})
end
function Sim:trap(i,place)
   self:act('land','Uzi '..(100+i)..' landed at '..(place and place:getName() or 'Roosevelt')..'.')
   local u=self.uzi[i];place=place or self.boat;u.p=place:getPoint();u.p.y=20
   u.air=false;u.v={x=0,y=0,z=-7.7}
   self:sample()
   self:event('RUNWAY_TOUCH',u,{place=place});self:event('LAND',u,{place=place})
end
function Sim:move(g,p,alt,vx,vz)
   if type(g)=='string' then g=assert(self.groups[g],g) end
   assert(p.x and (p.z or p.y),'missing position')
   for _,u in ipairs(g:getUnits()) do
      u.p={x=p.x,y=alt or 7600,z=p.z or p.y};u.air=true
      u.v={x=vx or 0,y=0,z=vz or 195}
   end
   self:sample()
end
function Sim:shot(u,kind,cat,pt)
   local w={kind=kind,p=pt or u:getPoint(),exists=true}
   function w:getTypeName() return self.kind end
   function w:getDesc() return {category=cat,typeName=kind,displayName=kind} end
   function w:getPoint() return copy(self.p) end
   function w:isExist() return self.exists end
   function w:getVelocity() return {x=0,y=-200,z=100} end
   function w:getLauncher() return u end
   self:event('SHOT',u,{weapon=w})
   return w
end
function Sim:options()
   local a={} for _,item in pairs(self.menu) do if item.fn then a[#a+1]=item.label end end
   table.sort(a);return table.concat(a,' / ')
end
function Sim:find(pattern)
   local result
   for _,v in pairs(self.menu) do
      if v.fn and v.label:lower():find(pattern:lower()) then
         assert(not result,'ambiguous menu '..pattern..' '..self:options());result=v
      end
   end
   return result
end
function Sim:press(pattern)
   local v=assert(self:find(pattern),'missing '..pattern..' menu: '..self:options())
   self:act('F10',v.label)
   v.fn(v.arg);return function() v.fn(v.arg) end
end
function Sim:count(key)
   local n=0;local first,last
   for _,r in ipairs(self.sounds) do if r.file:match('/?S'..key..'%.ogg$') then
     n=n+1;first=first or r.t;last=r.t
   end end
   return n,first,last
end
function Sim:said(key)
   for _,msg in ipairs(self.messages) do if msg.text:lower():find(key:lower()) then return msg.t end end
end
function Sim:new(mission,script,offset,manual)
   local s=setmetatable({timeline={},t=offset or 0,groups={},units={},sounds={},messages={},flags={},jobs={},serial=0,events={},ctrl={},menu={},trace={},errors={},activations={}},self)
   local e={};for k,v in pairs(E) do e['S_EVENT_'..k]=v end
   for color,side in pairs(mission.coalition)do
      for _,c in pairs(side.country) do
         for _,kind in ipairs({'plane','helicopter','ship','vehicle','static'}) do
            for _,g in ipairs((c[kind] or {}).group or {}) do
               s:group(g,color=='blue' and 2 or color=='red' and 1 or 0)
            end
         end
      end
   end
   s.uzi=s.groups['Uzi 1'].units;s.boat=s.units.Roosevelt
   local function getU(n) local u=s.units[n];if u and u.exists then return u end end
   local function getG(n) local g=s.groups[n];if g and g.exists then return g end end
   local function display(id,text,duration)
      assert(id==400,'unexpected message group')
      s:record('message',id,text)
      table.insert(s.messages,{group=id,t=s.t,text=text,duration=duration})
   end
   local function append(path,label)
      local p=copy(path or {});p[#p+1]=label;return p
   end
   local function add(id,label,parent,fn,arg)
      assert(id==400,'unexpected F10 group')
      local p=append(parent,label);local key=table.concat(p,'/')
      assert(not s.menu[key],'duplicate item '..key)
      s.menu[key]={id=id,fn=fn,arg=arg,label=label,path=p}
      return p
   end
   local function remove(id,path)
      assert(id==400,'unexpected F10 group')
      local key=table.concat(path or {},'/')
      for k in pairs(s.menu) do
         if not path or k==key or k:sub(1,#key+1)==key..'/' then s.menu[k]=nil end
      end
   end
   local function schedule(fn,arg,t)
      s.serial=s.serial+1;s.jobs[s.serial]={t=t,fn=fn,arg=arg};return s.serial
   end
   local function transmit(file,origin,modulation,loop,hz,power,name)
      assert(type(file)=='string' and type(origin.x)=='number' and type(origin.y)=='number' and type(origin.z)=='number','radio path/origin')
      assert(modulation==0 and not loop and hz>200e6 and hz<400e6 and power>0,'radio mode')
      table.insert(s.sounds,{file=file,pt=origin,t=s.t,hz=hz,name=name})
   end
   local function activate(g)
     assert(g,'missing activated group')
     g:activate();s.activations[g.name]=s.t
   end
   local function error_log(msg) table.insert(s.errors,msg) end
   local function log(msg)
      table.insert(s.trace,{t=s.t,text=msg})
      local id=msg:match(' | cue ([%w_]+)$')
      if id then s:record('cue',id,'') end
   end
   local function exists(o) return o and o:isExist() end
   local function zone(name)
      for _,z in pairs(mission.triggers.zones) do
         if z.name==name then return {point={x=z.x,y=0,z=z.y},radius=z.radius} end
      end
   end
   local function flag(k) if manual and tonumber(k)==7199 then return 1 end;return s.flags[tostring(k)] or 0 end
   local function set(k,v)
      if s.flags[tostring(k)]~=v then s:record('flag',k,v) end
      s.flags[tostring(k)]=v
   end
   local function roe() return {id={ROE=0,ALARM_STATE=9},val={ROE={WEAPON_FREE=0,OPEN_FIRE=2,RETURN_FIRE=3,WEAPON_HOLD=4},ALARM_STATE={AUTO=0,GREEN=1,RED=2}}} end
   local env=setmetatable({
     env={mission=mission,info=log,error=error_log,warning=log},
     timer={getTime=function()return s.t end,getTime0=function()return mission.start_time end,getAbsTime=function()return s.t+mission.start_time end,scheduleFunction=schedule,removeFunction=function(i)s.jobs[i]=nil end},
     world={event=e,addEventHandler=function(h)table.insert(s.events,h) end},
     Group={getByName=getG,isExist=exists,activate=activate},
     Unit={getByName=getU,isExist=exists},StaticObject={getByName=getU},Object={isExist=exists},
     Weapon={Category={SHELL=0,MISSILE=1,ROCKET=2,BOMB=3},isExist=exists},
     coalition={side={BLUE=2,RED=1,NEUTRAL=0},getPlayers=function() local out={} for _,u in ipairs(s.uzi) do if u.player then out[#out+1]=u end end;return out end},
     AI={Option={Air=roe(),Naval=roe(),Ground=roe()}},radio={modulation={AM=0,FM=1}},
     missionCommands={addCommandForGroup=add,addSubMenuForGroup=add,removeItemForGroup=remove},
     trigger={smokeColor={Black=2},misc={getUserFlag=flag,getZone=zone},action={setUserFlag=set,activateGroup=activate,radioTransmission=transmit,outTextForGroup=display,smoke=function(p,c) assert(p.x and p.y and p.z and c==2) end,explosion=function(p,power) table.insert(s.trace,{t=s.t,explosion=p,power=power}) end}},
     land={getHeight=function() return 335 end},
   },{__index=_G})
   -- Reproducible host draw. A case can select the other two outcomes before launch.
   env.math=setmetatable({random=function(a,b)assert(a==1 and b==3);return s.draw or 1 end},{__index=math})
   env._G=env;s.env=env
   setfenv(assert(loadfile(script)),env)()
   return s
end
return Sim
