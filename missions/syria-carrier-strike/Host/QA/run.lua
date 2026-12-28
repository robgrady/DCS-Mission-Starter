-- Run via verify.py. Routes, unit names and script come from the saved artifact.
local senv={}
setfenv(assert(loadfile('runmission.lua')),senv)()
local M=senv.mission
local Sim=require('dcs_stub')
local file=assert(io.open('runlogic.lua'))
local sheet=assert(loadstring(file:read('*l')..'; return C'))()
file:close()
local pass,fail=0,0
local worlds={}
local function test(title,fn)
  local ok,err=xpcall(fn,debug.traceback)
  if ok then pass=pass+1;print('PASS '..title)
  else fail=fail+1;print('FAIL '..title..' / '..err) end
end
local function eq(a,b,why) if a~=b then error((why or 'value')..' expected '..tostring(b)..' got '..tostring(a),2) end end
local function called(s,key,count) eq(s:count(key),count or 1,'cue '..key) end
local function flag(s,id,n) eq(s.env.trigger.misc.getUserFlag(id),n or 1,'flag '..id) end
local function new()
  local s=Sim:new(M,'runlogic.lua',0,true);worlds[#worlds+1]=s;return s
end
local function flight()
   local s=new()
   for i=1,3 do s:join(i) end
   s:run(10)
   for i=1,3 do s:takeoff(i) end
   return s
end
local wp
for _,country in pairs(M.coalition.blue.country) do for _,g in pairs((country.plane or {}).group or {}) do
  if g.name=='Uzi 1' then wp=g.route.points end
end end
assert(wp,'missing Uzi 1 group')
local function fix(i) local p=wp[i+1];return {x=p.x,y=p.alt or 7000,z=p.y} end
local function fly(s,i,zspeed)
   s:move('Uzi 1',fix(i),fix(i).y,0,zspeed or 190)
end
local function bomb(s)
   fly(s,7);s:advance(2)
   local w=s:shot(s.uzi[1],'GBU_38',3)
   s:advance(4)
   flag(s,7101,0)
   w.p.y=344
   s:advance(1)
   flag(s,7101)
   w.exists=false
   return w
end
test('cold spawn and empty server do not complete flight',function()
   local s=new()
   s:run(80);flag(s,7109,0)
   for i=1,3 do s:join(i) end
   s:advance(15)
   s:press('Depart 101');s:advance(5)
   called(s,'105_101',0)
   assert(s:said('Wait for 101'))
   assert(s:find('Depart 101'))
   s:run(1020)
   called(s,'100');called(s,'512',0);flag(s,7109,0)
end)
test('late group, wing joins, reconnect and simultaneous duplicate ignored',function()
   local s=new();s:run(1200);s:join(2);s:advance(6);s:takeoff(2)
   local stale=s:press('Depart 102');stale();s:advance(6)
   called(s,'105_102')
   s:join(1);s:join(3);s:advance(4)
   assert(not s:find('Depart 102'))
   s:takeoff(1);s:takeoff(3)
   s:press('Depart 101');s:press('Depart 103');s:advance(10)
   called(s,'105_101');called(s,'105_103')
   s:press('Flight joined');s:advance(7);called(s,'110')
   s:leave(1);s:leave(2);s:leave(3);s:advance(15);s:join(2);s:advance(10)
   assert(s:find('Strike .*outbound'))
   s:press('Strike .*outbound');s:advance(6);called(s,'202')
   s:press('Say again');s:advance(7);called(s,'202',2)
   s:press('Flight status');s:advance(1);assert(s:said('Red Crown'))
end)
test('departure check-ins, fixed PUSH gate, staggered warnings and inbound menus',function()
   local s=flight();fly(s,1);s:run(1200)
   for _,name in ipairs({'Depart 101','Depart 102','Depart 103','Flight joined','Strike .*outbound','Red Crown .*outbound','Overlord .*check'}) do
      s:press(name);s:advance(28)
   end
   for _,id in ipairs({'105_101','105_102','105_103','110','202','204','206'}) do called(s,id) end
   s:run(1739);s:press('Push');s:advance(2);called(s,'208',0)
   assert(s:said('Hold at PUSH'))
   s:run(1748);called(s,'101',3)
   s:run(1749);s:shot(s.units.Cruiser,'BGM_109B',1);s:advance(8)
   called(s,'206A');called(s,'102',3)
   local _,t1=s:count('206A');local _,t2=s:count('102');assert(t2-t1>=2.86)
   s:run(1800);s:press('Push');s:advance(4.8);called(s,'208',0);s:advance(2);called(s,'208')
   fly(s,3);s:press('Lexington');s:advance(5);called(s,'212')
   fly(s,6);s:press('IP inbound');s:advance(6);called(s,'302')
   local stale=s:press('Miller time');s:advance(18);called(s,'309',0);s:advance(7);called(s,'309')
   s:press('BUNKER HILL');stale();s:advance(6);flag(s,7111,2);called(s,'311')
   s:press('Plymouth');s:advance(6);called(s,'501')
   s:press('Red Crown .*inbound');s:advance(28);called(s,'503');called(s,'503H')
   s:press('Strike .*inbound');s:advance(28);called(s,'505');called(s,'505H')
   s:press('Flight status');assert(s:said('Marshal'))
end)
test('ALAMO confirmation and stale buttons prevent strike after abort',function()
   local s=flight()
   local old=s:find('Flight joined')
   s:press('ALAMO .*abort');flag(s,7110,0)
   s:press('Confirm ALAMO');flag(s,7110)
   old.fn(old.arg)
   assert(s:find('Red Crown .*inbound'))
   fly(s,7);s:shot(s.uzi[2],'GBU_38',3,{x=fix(7).x,y=340,z=fix(7).z})
   s:advance(150);flag(s,7101,0);called(s,'400',0);assert(not s.activations.South)
end)
test('concurrent abort selections show one confirmation',function()
   local s=flight()
   local queued=s:press('ALAMO .*abort');queued();s:advance(2)
   assert(s:find('Confirm ALAMO'));flag(s,7110,0)
end)
test('unrelated shots and non-target impacts do not trigger response',function()
   local s=flight()
   fly(s,1);s:shot(s.uzi[1],'GBU_38',3,{x=fix(1).x,y=340,z=fix(1).z})
   fly(s,7);s:shot(s.uzi[2],'AIM_9M',1,{x=fix(7).x,y=340,z=fix(7).z})
   s:advance(160);flag(s,7101,0);called(s,'400',0);assert(not s.activations.South)
end)
test('single near-target event, first timer only, guard is audio-only',function()
   local s=flight();local w=bomb(s);local at=s.t
   s:advance(20);s:event('HIT',s.uzi[2],{weapon=w,target=s.units['Stand 25']})
   s:run(at+87);called(s,'400',0)
   s:run(at+92);called(s,'400')
   for _,r in ipairs(s.sounds) do if r.file:find('S400') then eq(r.hz,243000000) end end
   assert(not s:said('airspace'))
   s:run(at+117);assert(not s.activations.South)
   s:run(at+123);assert(s.activations.South);called(s,'400')
   s:run(at+155);called(s,'400')
end)
test('all three traps required, duplicate events and a bolter cannot finish',function()
   local s=flight()
   s:trap(2);s:trap(2);s:trap(3);s:advance(12);flag(s,7109,0);called(s,'512',0)
   local u=s.uzi[1];u.p=s.boat:getPoint();u.air=false
   s:event('RUNWAY_TOUCH',u,{place=s.boat});s:advance(2);u.air=true;s:advance(10)
   flag(s,7109,0);called(s,'512',0)
   s:trap(1);s:advance(4);flag(s,7109,0)
   s:advance(6);flag(s,7109);called(s,'512')
   s:trap(1);s:advance(20);called(s,'512')
end)
test('divert, disconnect and cold rejoin cannot substitute for a trap',function()
   local s=flight();s:trap(1);s:trap(2)
   s:trap(3,{getPoint=function()return fix(7) end,getName=function()return 'Divert' end})
   s:advance(10);flag(s,7109,0);s:leave(3);s:join(3)
   s:advance(20);flag(s,7109,0);called(s,'512',0)
   s:takeoff(3);s:trap(3);s:advance(10);flag(s,7109)
end)
local hill={x=108819,z=30444}
local rock={x=125577,z=123125}
local cap={x=143045,z=-31506}
local coast={x=58739,z=-2752}
test('Tartus applies to wing and is not repeatedly broadcast',function()
  local s=flight();flag(s,7113,0)
  s.uzi[3].p={x=-13440,y=7600,z=-3213};s:advance(3);flag(s,7113)
  local n=0;for _,msg in ipairs(s.messages) do if msg.text:find('TARTUS') then n=n+1 end end
  eq(n,1,'alerts for wingman')
end)
test('no ARCO exchange when both flights are still on the deck',function()
   local s=flight();s:run(1110)
   called(s,'111',0);called(s,'112',0)
   s:move('Colt 1',fix(1),3050);s:move('Arco 1',fix(1),3050);s:advance(15)
   called(s,'111');called(s,'112')
   s:move('Colt 1',cap,9150);s:advance(15);called(s,'214');called(s,'215')
end)
test('early flight crossing the recovery corridor keeps both groups silent',function()
   local s=flight()
   s:move('Uzi 1',hill,7600,0,-100);s:advance(2)
   s:move('Uzi 1',coast,7600,0,-100);s:advance(100)
   eq(s.groups.Coast.c.on,false);eq(s.groups.Hill.c.on,false)
   called(s,'401',0);called(s,'412',0);flag(s,7106,0)
end)
test('coast is position-triggered, Dodge task held then scoped only to 502',function()
   local s=flight();bomb(s);s:advance(180)
   eq(s.groups.Coast.c.on,false);flag(s,7104,0)
   fly(s,10,100);s:advance(10);eq(s.groups.Coast.c.on,false)
   fly(s,10,-100);s:advance(2);eq(s.groups.Coast.c.on,true);flag(s,7104)
   s:advance(26);called(s,'401',0);s:advance(5);called(s,'401')
   s:advance(20);local c=s.groups['Dodge 1'].c
   eq(#c.tasks,0);s:advance(12);eq(#c.tasks,1)
   eq(c.tasks[1].id,'AttackGroup');eq(c.tasks[1].params.groupId,502)
   s:move('Uzi 1',hill,7620,0,-140);s:advance(15)
   called(s,'413A',0);eq(s.groups.Hill.c.on,false)
   s:shot(s.units['Dodge 1-1'],'AIM_9M',1)
   s:advance(8);called(s,'413A',0);eq(s.groups.Hill.c.on,false)
   s:shot(s.units['Dodge 1-1'],'AGM_88',1);s:advance(5)
   called(s,'413A');eq(s.groups.Hill.c.on,true);flag(s,7106)
   s:move('Uzi 1',coast,7620,0,-140);s:advance(5);called(s,'412')
end)
test('first Hill shot gates late warning and a single shutdown, no re-arm',function()
   local s=flight();bomb(s);s:advance(180);fly(s,10,-130);s:advance(40)
   s.units['Coast-1']:destroy()
   s:move('Uzi 1',hill,7400,0,-160);s:advance(12)
   local g=s.groups.Hill
   eq(g.c.on,true);flag(s,7106);flag(s,7107,0)
   called(s,'413B',0)
   local at=s.t
   s:shot(s.units['Hill-2'],'SA6',1);eq(g.c.opts[0],4);flag(s,7107)
   s:advance(2);s:shot(s.units['Hill-2'],'SA6',1)
   s:advance(2);called(s,'413B',0)
   s:advance(3);called(s,'413B');local _,warning=s:count('413B')
   assert(warning-at>=5 and warning-at<=7);eq(g.c.on,true)
   s:advance(6);eq(g.c.on,false);flag(s,7108)
   s:advance(8);called(s,'413C')
   s:advance(45);called(s,'413C');eq(g.c.on,false)
   for _,u in pairs(g.units) do eq(u.emission,false) end
   called(s,'412',0)
end)
test('Hill silent without a launch once formation leaves',function()
   local s=flight();bomb(s);fly(s,10,-150);s:advance(40);s.units['Coast-1']:destroy()
   s:move('Uzi 1',hill,7600,0,-180);s:advance(3);flag(s,7106)
   fly(s,12,-150);s:advance(8);flag(s,7108);eq(s.groups.Hill.c.on,false)
   called(s,'413C',0)
end)
test('contact requires airborne northbound group, declaration and crew response',function()
   local s=flight();bomb(s);s:advance(130)
   flag(s,7102);assert(not s:find('Declare group'))
   local loc={x=rock.x-50*1852,z=rock.z}
   s:move('South',loc,4420,-100,0);s:advance(7);assert(not s:find('Declare group'))
   s:move('South',loc,4420,100,0);s:advance(6);assert(s:find('Declare group'))
   called(s,'402');flag(s,7103,0)
   s:press('Declare group');s:advance(3)
   called(s,'404');assert(s.groups.South.c.opts[0]~=2)
   s:advance(15);eq(s.groups.South.c.opts[0],2);called(s,'405');called(s,'406')
   s:move('South',{x=rock.x-35*1852,z=rock.z},4300,100,0);s:advance(5)
   called(s,'408')
   s.units['South-1']:destroy();s:advance(8);called(s,'411A',0)
   s.units['South-2']:destroy();s:advance(15);called(s,'411A')
end)
test('destroyed stand counts once across kill and dead events',function()
   local s=flight();bomb(s);local u=s.units['Stand 25']
   s:event('KILL',s.uzi[1],{target=u});s:event('DEAD',u);s:advance(5)
   flag(s,7112,1)
   local n=0;for _,row in ipairs(s.trace) do if row.explosion then n=n+1 end end;eq(n,1)
end)
test('first declaration completes before AI receives permission',function()
   local s=flight();bomb(s);s:advance(130)
   s:move('South',{x=rock.x-50*1852,z=rock.z},4450,140,20)
   s:advance(1);s:press('Declare group')
  local _,heard=s:count('402')
  assert(heard)
  s:run(heard+sheet['402'].duration+.54)
  called(s,'404',0);assert(s.groups.South.c.opts[0]~=2)
  s:advance(1.1)
   local count,start=s:count('404');eq(count,1)
   assert(s.groups.South.c.opts[0]~=2 or s.t-start>=sheet['404'].duration,'permission before 404 playback finished')
end)
test('aborted flights do not trigger strike timeline again after restart',function()
   local s=flight();bomb(s);s:press('ALAMO .*abort');s:press('Confirm ALAMO')
   s:advance(130);flag(s,7110);called(s,'400',0)
   local t=flight();flag(t,7110,0);flag(t,7101,0);assert(t:find('Depart 101'))
end)
test('flight without the lead still receives wing check-in and hold times',function()
  local s=new();s:join(3);s:advance(5);s:takeoff(3)
  s:press('Depart 103');s:advance(6);called(s,'105_103')
  s:press('Flight joined');s:advance(5)
  s:press('Strike .*outbound');s:advance(6)
  s:join(1);s:advance(5);assert(s:find('Red Crown .*outbound'))
  s:leave(3);s:advance(5);s:press('Red Crown .*outbound');s:advance(6)
  called(s,'204');called(s,'105_103')
end)
test('last person leaving suppresses any new playback and rejoin restores stage',function()
  local s=flight()
  s:press('Flight joined');s:advance(6)
  for i=1,3 do s:leave(i) end
  local old=#s.sounds;s:advance(100)
  eq(#s.sounds,old)
  s:join(1);s:advance(5);s:press('Strike .*outbound');s:advance(6);called(s,'202')
end)
test('result selection is once-only across concurrent group callbacks',function()
  for _,pair in ipairs({{'YORKTOWN',3},{'GOLIAD',1}}) do
    local s=flight();bomb(s)
    local old=s:find('BUNKER HILL')
    s:press(pair[1]);old.fn(old.arg);s:advance(8);flag(s,7111,pair[2]);called(s,'311')
    assert(s:find('Plymouth'))
  end
end)
test('direct HIT with expired weapon starts the timeline once',function()
  local s=flight()
  fly(s,7)
  local w=s:shot(s.uzi[2],'GBU_38',3)
  w.exists=false
  s:event('HIT',s.uzi[2],{weapon=w,target=s.units['Stand 25']})
  s:advance(95);flag(s,7101);called(s,'400')
end)
test('on-time launch, three-frequency warning, clock and cruiser task',function()
  local s=flight()
  fly(s,1);s:run(1739);eq(#s.groups.Cruiser.c.tasks,0);called(s,'102',0)
  s:run(1740);called(s,'206A')
  eq(s.groups.Cruiser.c.tasks[1].id,'FireAtPoint')
  s:shot(s.units.Cruiser,'BGM-109B',1);s:advance(3)
  s:shot(s.units.Cruiser,'BGM-109B',1);s:advance(20)
  called(s,'102',3);eq(s.groups.Cruiser.c.opts[0],3)
  for _,id in ipairs({'101','102'}) do
    local freqs={}
    for _,r in ipairs(s.sounds) do if r.file:find('S'..id..'.ogg',1,true) then freqs[r.hz]=true end end
    for _,f in ipairs({255,268,271}) do assert(freqs[f*1e6]) end
  end
  s:run(1800);assert(s:said('06:10   /   PUSH'))
end)
test('captions off still dispatches both new north calls and the routine checks',function()
  local s=flight();s:press('Captions off')
  s:move('Kartal 1',fix(4),3500)
  fly(s,3);s:advance(118);assert(not s:said('Unknown group'))
  s:advance(7);called(s,'212A');local _,t=s:count('212A')
  s:advance(65);called(s,'212B',0)
  s:advance(10);called(s,'212B');local _,t2=s:count('212B')
  assert(math.abs(t2-t-75)<=1,'false alarm exceeds one tick of 75s')
  for _,m in ipairs(s.messages) do
    for _,id in ipairs({'212A','212B'}) do assert(not m.text:find(sheet[id].caption,1,true)) end
  end
  fly(s,4);s:advance(8);fly(s,5);s:advance(8);called(s,'213',2)
  assert(not s:said('picture clean'));assert(s:find('Captions on'))
end)
test('turning off captions leaves guard on the radio and replay disabled for guard',function()
  local s=flight();s:press('Captions off');bomb(s);s:advance(96)
  called(s,'400');s:press('Say again');s:advance(8);called(s,'400')
  assert(not s:said('airspace'))
end)
test('no friendly false alarm if Kartal remains on deck',function()
  local s=flight();fly(s,3);s:advance(220)
  called(s,'212A',0);called(s,'212B',0)
end)
test('abort between declaration and permission suppresses delayed ROE',function()
  local s=flight();bomb(s);s:advance(130)
  s:move('South',{x=rock.x-50*1852,z=rock.z},4450,140,20)
  s:advance(6);s:press('Declare group');s:advance(2)
  s:press('ALAMO .*abort');s:press('Confirm ALAMO');s:advance(10)
  flag(s,7110);assert(s.groups.South.c.opts[0]~=2);called(s,'405',0);called(s,'406',0)
end)
test('wing entering CP4 corridor while lead lags still advances position cues',function()
  local s=flight();bomb(s)
  local u=s.uzi[2];u.p=fix(10);u.v.z=-140;s:advance(3)
  flag(s,7104)
  s.units['Coast-1']:destroy()
  u.p={x=hill.x,y=7600,z=hill.z};s:advance(3);flag(s,7106)
  u.p=fix(12);s:advance(3);flag(s,7108,0)
  fly(s,12,-140);s:advance(3);flag(s,7108)
end)
test('declaration survives full disconnect before playback, then unlocks once',function()
  local s=flight();bomb(s);s:advance(130)
  s:move('South',{x=rock.x-50*1852,z=rock.z},4450,140,20)
  s:advance(6);s:press('Declare group')
  s:leave(1);s:leave(2);s:leave(3);s:advance(20)
  called(s,'404',0);assert(s.groups.South.c.opts[0]~=2)
  s:join(2);s:advance(2)
  called(s,'404');assert(s.groups.South.c.opts[0]~=2)
  -- The five-second gap begins at the actual end of 404.
  local _,started=s:count('404')
  local due=started+sheet['404'].duration+5+sheet['405'].duration+1.4
  s:run(due-.001);eq(s.groups.South.c.opts[0],2);called(s,'405');called(s,'406',0)
  s:run(due+.001);called(s,'406')
  s:join(1);s:join(3);s:advance(20);called(s,'404');assert(not s:find('Declare group'))
end)
test('abort during unsounded declaration prevents stale clearance',function()
  local s=flight();bomb(s);s:advance(130)
  s:move('South',{x=rock.x-50*1852,z=rock.z},4450,140,20)
  s:advance(6);s:press('Declare group')
  s:press('ALAMO .*abort');s:press('Confirm ALAMO');s:advance(20)
  flag(s,7110);called(s,'404',0);called(s,'405',0);called(s,'406',0)
  assert(s.groups.South.c.opts[0]~=2)
end)
test('ALAMO silences an active unlaunched Hill and prevents reactivation',function()
  local s=flight();bomb(s);fly(s,10,-150);s:advance(40);s.units['Coast-1']:destroy()
  s:move('Uzi 1',hill,7600,0,-180);s:advance(3);flag(s,7106)
  eq(s.groups.Hill.c.on,true);flag(s,7108,0)
  s:press('ALAMO .*abort');s:press('Confirm ALAMO');s:advance(3)
  eq(s.groups.Hill.c.on,false);flag(s,7108)
  fly(s,12,-150);s:advance(30);eq(s.groups.Hill.c.on,false)
  called(s,'413C',0)
end)
test('optional recovery box stays ten miles west of moving deck and replaces both marks',function()
  local s=flight();local a=s.env.trigger.action
  local marks,draws,removed={},0,0
  local function point(p,n,e)
    local deck=s.boat:getPoint()
    assert(math.abs(p.x-deck.x-1852*n)<0.01 and math.abs(p.z-deck.z-1852*(e-10))<0.01)
    eq(p.y,0)
  end
  function a.removeMark(id)
    assert(marks[id],'removed nonexistent mark '..id);marks[id]=nil;removed=removed+1
  end
  function a.quadToAll(side,id,nw,ne,se,sw,col,fill,line,locked)
    eq(side,2);eq(id,72100);eq(locked,true)
    point(nw,1,-1);point(ne,1,1);point(se,-1,1);point(sw,-1,-1)
    assert(not marks[id]);marks[id]=true;draws=draws+1
  end
  function a.markToGroup(id,label,p,g,locked)
    eq(id,72101);eq(g,400);eq(locked,true);assert(label:find('CHECK CLEAR'));point(p,0,0)
    assert(not marks[id]);marks[id]=true
  end
  bomb(s);s:advance(20);eq(draws,0)
  s:press('YORKTOWN');s:advance(1);eq(draws,1);eq(removed,0)
  assert(marks[72100] and marks[72101])
  s.boat.p.x=s.boat.p.x+270;s.boat.p.z=s.boat.p.z-1000
  s:advance(29);eq(draws,1);s:advance(1);eq(draws,2);eq(removed,2)
  for i=1,3 do s:leave(i) end
  s:advance(50);eq(draws,2);s:join(1);s:advance(2)
  eq(draws,3);eq(removed,4);assert(marks[72100] and marks[72101])
end)
local function starts(s,id)
  local times={}
  for _,r in ipairs(s.sounds) do
    if r.name:match('^UZI_(.+)_%d+_%d+$')==id then times[#times+1]=r.t end
  end
  return times
end
local function gap(s,a,b,target,exact)
  local x,y=starts(s,a)[1],starts(s,b)[1]
  assert(x and y,'missing start '..a..' or '..b)
  local d=y-x-sheet[a].duration
  assert(d>=target-1e-6 and (not exact or d<=target+1e-6),'gap '..a..' to '..b..' '..d)
  return d
end
local function declare()
  local s=flight();bomb(s);s:advance(130)
  s:move('South',{x=rock.x-50*1852,z=rock.z},4450,140,20)
  s:advance(10);s:press('Declare group');s:advance(1.2)
  called(s,'404')
  return s
end
test('timing tracks actual playback and separates AI permission from the 5-second reply gap',function()
  local s=declare()
  s:advance(40)
  gap(s,'404','405',5,true)
  gap(s,'405','406',1.4,true)
  local t=starts(s,'404')[1]
  local at
  for _,e in ipairs(s.ctrl) do
    if e.g=='South' and e.kind=='option' and e.a==0 and e.b==2 then at=e.at end
  end
  assert(at and math.abs(at-t-math.max(5,sheet['404'].duration+.4))<.000001)
  s.units['South-1']:destroy();s.units['South-2']:destroy();s:advance(25)
  gap(s,'411','411A',5,true)
  eq(sheet['411'].asset,sheet['213'].asset)
  eq(sheet['216'].asset,sheet['213'].asset)
end)
test('replayed 404 never schedules a second 405 or 406 and cannot overlap the response',function()
  local s=declare()
  s:press('Say again');s:advance(60)
  called(s,'404',2);called(s,'405');called(s,'406')
  gap(s,'404','405',5,false);gap(s,'405','406',1.4,false)
end)
test('abort while awaiting a voiced follow-up suppresses replies',function()
  local s=declare()
  s:advance(sheet['404'].duration)
  s:press('ALAMO .*abort');s:press('Confirm ALAMO');s:advance(40)
  called(s,'405',0);called(s,'406',0)
end)
test('Colt lost before the reply remains silent',function()
  local s=declare()
  s.units['Colt 1-1']:destroy();s:advance(40)
  called(s,'406',0)
  s.units['South-1']:destroy();s.units['South-2']:destroy();s:advance(30)
  called(s,'411A',0)
end)
test('tanker dialogue delayed by client traffic and CAP reply start after actual tails',function()
  local s=flight();s:run(1110)
  s:press('Depart 101');s:press('Depart 102');s:press('Depart 103')
  s:move('Colt 1',fix(1),3050);s:move('Arco 1',fix(1),3050);s:advance(45)
  gap(s,'111','112',1.4,true)
  s:move('Colt 1',cap,9150);s:advance(30)
  gap(s,'214','215',1.4,true)
end)

test('legacy RF calls reachable, correctly routed and without same-channel scheduling overlap',function()
  local cues=sheet
  local seen,assets,available={},{},{}
  for path in io.lines('audio.txt') do available[path]=true end
  for _,s in ipairs(worlds) do
    local played={}
    for _,r in ipairs(s.sounds) do
      local key=r.name:match('^UZI_(.+)_%d+_%d+$')
      local row=assert(cues[key],r.name)
      assert(not played[r.hz] or played[r.hz]<=r.t,'overlap on '..r.hz..' at '..r.t..' '..r.file)
      played[r.hz]=r.t+row.duration
      eq(r.file,'l10n/DEFAULT/'..row.asset)
      assert(available[r.file],'missing audio file '..r.file)
      local valid=false;for _,freq in ipairs(row.mhz) do if freq*1e6==r.hz then valid=true end end
      assert(valid,'unexpected channel '..r.hz..' for '..key)
      assets[row.asset]=true
    end
    for _,row in ipairs(s.trace) do
      if row.text then
        local id=row.text:match('cue ([%w_]+)$')
        if id then seen[id]=true end
      end
    end
  end
  local newCues={} for id in io.lines('new-ids.txt')do newCues[id]=true end
  local missing={}
  for k in pairs(cues) do if not seen[k] and not newCues[k] then missing[#missing+1]=k end end
  assert(#missing==0,'missing cues '..table.concat(missing,', '))
  local function count(t) local n=0;for _ in pairs(t)do n=n+1 end;return n end
  assert(count(assets)>=40 and count(seen)>=42)
end)
print(string.format('TOTAL %d passed, %d failed',pass,fail))
if fail>0 or pass~=39 then os.exit(1) end
