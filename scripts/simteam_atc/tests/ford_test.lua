-- Inspect the mission table extracted from the trusted Lancer + Ford variant.
local env={}
setfenv(assert(loadfile(arg[1] or 'mission')),env)()
local m=env.mission
local ford,lancer,slots,ids,groups,clients=nil,nil,{},{},{},0
for _,side in pairs(m.coalition) do
  for _,country in pairs(side.country or {}) do
    for _,kind in ipairs({'plane','helicopter','vehicle','ship','static'}) do
      for _,group in pairs((country[kind] or {}).group or {}) do
        assert(not groups[group.groupId]);groups[group.groupId]=true
        if group.name=='Ford 1' then ford=group;assert(country.id==2) end
        if group.name=='Lancer 1-1' then lancer=group end
        for _,u in pairs(group.units) do
          assert(not ids[u.unitId]);ids[u.unitId]=true
          if u.parking then
            local n=tonumber(u.parking);assert(not slots[n]);slots[n]=u.name
          end
          if u.skill=='Client' then clients=clients+1 end
        end
      end
    end
  end
end
assert(ford and lancer and #ford.units==4 and #lancer.units==2)
assert(lancer.units[2].skill=='High')
for _,u in ipairs(lancer.units)do
  assert(u.type=='F-4E-45MC')
  local r=u.Radio[1]
  for ch,mhz in pairs({[6]=279.7,[11]=270.1})do
    assert(r.channels[ch]==mhz and ((r.modulations or {})[ch] or 0)==0)
  end
end
assert(lancer.units[1].skill=='Player' and clients==4)
assert(#m.trigrules==7 and m.theatre=='Nevada')
print('PASS four Ford clients plus Lancer lead and AI wingman, unique identifiers')
local stands={113,114,112,111}
local locations={{-397559.28125,-17439.671875},{-397615.3125,-17489.380859375},
                 {-397667.3125,-17531.376953125},{-397716.375,-17577.1015625}}
for i,u in ipairs(ford.units) do
  assert(u.type=='F-14BU' and u.skill=='Client' and u.name=='Ford 1-'..i)
  assert(u.callsign[1]==6 and u.callsign[2]==1 and u.callsign[3]==i)
  assert(u.parking_id=='F'..(54+i) and tonumber(u.parking)==stands[i])
  assert(math.abs(u.x-locations[i][1])<0.01 and math.abs(u.y-locations[i][2])<0.01)
  local standHeading = ({130.5,130.1,130.1,130.1})[i]
  assert(math.abs(math.deg(u.heading)-standHeading)<0.001 and math.abs(u.psi+u.heading)<0.00001)
  for j,v in ipairs(ford.units) do if j~=i then assert((u.x-v.x)^2+(u.y-v.y)^2>66^2) end end
  local p=u.payload.pylons
  for n=4,7 do
    assert(p[n].CLSID=='{BRU-32 GBU-12}' and tostring(p[n].settings.laser_code)=='1711')
  end
  for _,n in ipairs({1,10}) do
    assert(p[n] and p[n].CLSID=='{LAU-138 wtip - AIM-9M}',u.name..' missing Sidewinder')
  end
  assert(p[2] and p[2].CLSID=='{SHOULDER AIM-7M}',u.name..' missing Sparrow')
  assert(p[9].CLSID=='{F14-LANTIRN-TP}')
  assert(#u.Radio[1].channels==20 and #u.Radio[2].channels==30)
  for _,r in pairs(u.Radio) do
    for n,f in pairs({[1]=305,[2]=289.4,[3]=275.8,[4]=327,[6]=279.7,[8]=251.475,[11]=270.1,[20]=243}) do
      assert(r.channels[n]==f and (r.modulations or {})[n]==0)
    end
  end
end
print('PASS F55-F58, saved stand headings, two AIM-9Ms, one AIM-7M, GBU-12s, code, pod and both radio banks')
local route=ford.route.points
assert(#route==13 and route[1].type=='TakeOffParking' and route[1].action=='From Parking Area' and route[1].airdromeId==4)
assert(ford.x==ford.units[1].x and ford.y==ford.units[1].y and route[1].x==ford.x and route[1].y==ford.y)
for i=2,13 do
  local a,b=route[i],lancer.route.points[i]
  assert(a.x==b.x and a.y==b.y and a.name==b.name and a.alt==b.alt)
end
assert(route[13].type=='Land' and route[13].airdromeId==4)
print('PASS cold Nellis start, range route and return')
local code
setfenv(assert(loadstring(m.trig.actions[1])),{a_do_script=function(t)code=t end})()
assert(code==m.trigrules[1].actions[1].text)
local poly
for _,l in pairs(m.drawings.layers)do
  for _,o in pairs(l.objects or {})do if o.name=='GROOM LAKE - NO ENTRY' then poly=o end end
end
local x=poly.mapX+(poly.points[11].x+poly.points[12].x)/2
local z=poly.mapY+(poly.points[11].y+poly.points[12].y)/2
local function run(which)
  local alerted,flag,callback,units,now={},0,nil,{},0
  local group={getID=function()return ford.groupId end,isExist=function()return true end,getUnits=function()return units end}
  local runtime=setmetatable({
    env={mission=m,info=function(msg) error(msg) end},
    Group={getByName=function(name)if name==ford.name and next(units) then return group end end},
    timer={getTime=function()return now end,scheduleFunction=function(f)callback=f end},
    trigger={action={
      setUserFlag=function(n,v)assert(n==4808 and v==1);flag=flag+1 end,
      outTextForGroup=function(id,msg)assert(id==ford.groupId);alerted[#alerted+1]=msg end
    }}
  },{__index=_G})
  setfenv(assert(loadstring(code)),runtime)()
  local function tick() now=now+0.5;return callback(nil,now) end
  local function jet(i,px,pz)
    local u=ford.units[i]
    return {isExist=function()return true end,getLife=function()return 1 end,
      getID=function()return u.unitId end,getName=function()return u.name end,
      getPoint=function()return {x=px,z=pz,y=6000} end}
  end
  assert(tick() and flag==0)
  for i,u in ipairs(ford.units)do units[i]=jet(i,u.x,u.y) end
  assert(tick() and #alerted==0)
  units={}
  assert(tick())
  units[which]=jet(which,x+5500,z)
  assert(tick() and #alerted==1 and alerted[1]:find(ford.units[which].name,1,true))
  assert(tick() and #alerted==1)
  units[which]=jet(which,x+7500,z)
  assert(tick())
  units[which]=jet(which,x+5100,z)
  assert(tick() and #alerted==2 and flag==0)
  units[which]=jet(which,x-150,z)
  assert(tick()==nil and flag==1 and #alerted==3)
  print('PASS Ford 1-'..which..' join, rejoin, 3 NM warning, reset and shared failure')
end
for i=1,4 do run(i) end
