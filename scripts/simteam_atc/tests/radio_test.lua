-- Run with the extracted mission table and exact exported route trigger source.
dofile(arg[1] or "mission")
local poly={}
for _,layer in pairs(mission.drawings.layers)do
 for _,obj in pairs(layer.objects or {})do
  if obj.name=='GROOM LAKE - NO ENTRY' then
   for i,p in ipairs(obj.points)do poly[i]={x=obj.mapX+p.x,y=obj.mapY+p.y} end
  end
 end
end
assert(poly[12])
local P
for _,c in pairs(mission.coalition.blue.country)do
 for _,g in pairs(c.plane and c.plane.group or {})do if g.name=='Lancer 1-1' then P=g end end
end
local rt=P.route.points
local function at(i)return rt[i+1].x,rt[i+1].y end
local f=assert(io.open(arg[2] or "monitor.lua"));local code=f:read("*a");f:close()
-- Every route clip in the shipped trigger must be exercised, including both guard calls.
local declared, played = {}, {}
for path in code:gmatch('l10n/DEFAULT/Lancer%d%d%.ogg') do declared[path]=true end
local durations={}
for n in code:match("local duration = {(.-)}"):gmatch("[%d.]+")do durations[#durations+1]=tonumber(n)end
local inAir,cb,active,now,units,flags,sounds,extra,failedAudio,errors,texts
local function reset(nozone,fault,voiceEnd)
 inAir=false;now=0;flags=0;sounds={};units={};extra={};errors={};texts={};failedAudio=0
 local g={getUnits=function()return units end,getID=function()return P.groupId end}
 local E=setmetatable({env={mission=mission},Group={getByName=function(n) if n=='Ford 1' then return nil end;assert(n==P.name)return g end},timer={getTime=function()return now end,scheduleFunction=function(fn,a,t) if not active then cb=fn;active=true else extra[#extra+1]={func=fn,t=t}end; return 1 end},
 trigger={action={outTextForGroup=function(id,msg,t)assert(id==1);texts[#texts+1]=msg end,setUserFlag=function(n,v)assert(n==4808 and v==1);flags=flags+1 end,
 outSoundForGroup=function(id,s)
   if fault then failedAudio=failedAudio+1;error('mock unavailable audio') end
   assert(id==1)
   local num=tonumber(assert(s:match('^l10n/DEFAULT/Lancer(%d%d)%.ogg$')))
   played[s]=true
   sounds[#sounds+1]={num=num,t=now}
 end},misc={getUserFlag=function(k) if tonumber(k)==4834 then return voiceEnd and now<voiceEnd and 1 or 0 end;assert(tonumber(k)==4810);return now>=55 and 1 or 0 end,getZone=function(name) if nozone then return nil end
 for _,z in ipairs(mission.triggers.zones)do if z.name==name then return {point={x=z.x,z=z.y},radius=z.radius} end end
 end}},pcall=function(fn,...)local ok,err=pcall(fn,...);if not ok then errors[#errors+1]=err end;return ok,err end},{__index=_G})
 active=false;setfenv(assert(loadstring(code)),E)();assert(cb)
end
local function jet(id,x,z,dead)
 return {isExist=function()return true end,getLife=function()return dead and 0 or 100 end,getID=function()return id end,getName=function()return P.units[id].name end,getPoint=function()return {x=x,z=z,y=4000}end,inAir=function()return inAir end}
end
local function step(t)
 now=now+(t or 0.5);if active then active=cb(nil,now)~=nil end
 for _,item in ipairs(extra)do if now>=item.t and item.func then item.func();item.func=nil end end
end
local function seq()
 local a={};for i,m in ipairs(sounds)do a[i]=m.num end;return table.concat(a,',')
end
local function normal(skip,solo)
 reset(skip)
 local x,z=at(0)
 units={jet(1,x,z),jet(2,x,z,true)}
 for i=1,100 do step() end;assert(seq()==''); for i=1,22 do step() end;assert(seq()=='1')
 inAir=true
 for i=2,#rt do
  local a,b=rt[i-1],rt[i];local ns=math.ceil(2*(b.ETA-a.ETA))
  for j=1,ns do
   local x=a.x+(b.x-a.x)*j/ns; local z=a.y+(b.y-a.y)*j/ns
   units={jet(1,x,z),jet(2,x-55,z+40,solo)}
   step()
  end
  if i==5 then for k=1,1800 do step() end;assert(seq():sub(-3)=='5,6') end
 end
 assert(#errors==0,errors[1]);assert(flags==0 and seq()==(solo and '1,2,3,5,6,7,8,9' or '1,2,3,4,5,6,7,8,9,10'),seq())
 for i=2,#sounds do local a,b=sounds[i-1],sounds[i];assert(b.t-a.t>=durations[a.num]+.44)end
 print('PASS continuous route, 15 min range delay, no overlap. Solo',solo,'Fallback',skip,seq())
end
for _,a in ipairs({false,true})do for _,b in ipairs({false,true})do normal(a,b)end end
local x,z=at(3);local a,b=poly[11],poly[12];local X,Z=(a.x+b.x)*0.5,(a.y+b.y)*0.5
reset();inAir=true;units={jet(1,x,z),jet(2,X+5500,Z)}
for i=1,25 do step()end;assert(seq()=='13' and flags==0)
units={jet(1,x,z),jet(2,X+6300,Z)};step();units={jet(1,x,z),jet(2,X+5280,Z)};step();assert(seq()=='13')
units={jet(1,x,z),jet(2,X+9600,Z)};for i=1,18 do step()end;assert(seq()=='13,3,4',seq())
units={jet(1,x,z),jet(2,X+5500,Z)};step();assert(seq()=='13,3,4,13')
for i=1,17 do step()end;units={jet(1,x,z),jet(2,X-100,Z)};step()
assert(flags==1 and not active and seq()=='13,3,4,13,14' and #errors==0,seq())
print('PASS Two-only warning, rearm, routine suppression, immediate fail and no repeat')
reset();inAir=true;units={jet(1,x,z),jet(2,X+9500,Z)};step()
units={jet(1,x,z),jet(2,X+5100,Z)};for i=1,12 do step()end
units={jet(1,x,z),jet(2,X+9200,Z)};for i=1,16 do step()end
assert(seq()=='3,13' and #errors==0,seq());print('PASS warning clears queued reply')
for _,fault in ipairs({false,true})do
 reset(false,fault);inAir=true;units={jet(1,X+5200,Z)};step()
 units={jet(1,X-5,Z)};step();local entry=now;assert(flags==1 and not active and #texts==2)
 for i=1,20 do step() end
 if fault then assert(failedAudio==2) else assert(seq()=='13,14' and sounds[2].t>=sounds[1].t+durations[13]+.149 and sounds[2].t-entry+durations[14]<mission.trigrules[2].actions[1].start_delay)end
 print('PASS rapid entry and failure deadline. Audio fault injected',fault)
end
reset();inAir=true;units={jet(1,X-10,Z)};step();assert(flags==1 and seq()=='14')
print('PASS direct entrance without previous warning')

reset(false,false,66)
local ax,az=at(0)
units={jet(1,ax,az),jet(2,ax,az,true)}
for i=1,131 do step() end
assert(#sounds==0,'FLEX talked over Eagle')
for i=1,22 do step() end
assert(seq()=='1' and sounds[1].t>=66 and sounds[1].t<67)
print('PASS FLEX waits for Eagle radio and plays once')
for path in pairs(declared) do assert(played[path], 'Unused route clip: '..path) end
for path in pairs(played) do assert(declared[path], 'Unexpected route clip: '..path) end
print('PASS all route recordings exercised')
