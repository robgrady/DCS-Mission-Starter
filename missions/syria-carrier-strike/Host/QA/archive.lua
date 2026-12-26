-- Archive readback of the pinned Syria Carrier Strike v0.2.1 release.
local env={};setfenv(assert(loadfile('runmission.lua')),env)()
local m=env.mission
assert(m.theatre=='Syria' and m.start_time==20400)
assert(m.date.Year==2005 and m.date.Month==9 and m.date.Day==23)
local slots,groups,units,live={}, {}, {},0
for side,coal in pairs(m.coalition) do
 for _,country in pairs(coal.country) do
  for _,kind in ipairs({'plane','helicopter','vehicle','ship','static'}) do
   for _,g in pairs((country[kind] or {}).group or {}) do
     assert(not groups[g.groupId],g.name..' duplicate group ID')
     groups[g.groupId]=g
     for _,u in pairs(g.units) do
       assert(not units[u.unitId],u.name..' duplicate unit ID')
       units[u.unitId]=u
       assert(u.skill~='Player','single-player crew slot')
       if u.skill=='Client' then
         assert(side=='blue' and kind=='plane' and u.type=='F-14BU','unexpected slot '..u.name)
         assert(g.name=='Uzi 1' and g.groupId==400);live=live+1
         slots[u.name]=u
       end
     end
   end
  end
 end
end
assert(live==3);print('CHECK Exactly three blue F-14BU client units in Uzi 1, zero Player units')
assert(units[101].name=='Roosevelt' and units[101].type=='CVN_71' and units[101].frequency==305000000)
assert(groups[400].start_time==0 and not groups[400].uncontrolled and not groups[400].lateActivation)
local p=groups[400].route.points
assert(#p==15 and p[1].type=='TakeOffParking' and p[1].action=='From Parking Area')
assert(p[1].linkUnit==101 and p[15].linkUnit==101 and p[15].type=='Land')
print('CHECK Cold linked start, 13 route points and landing on CVN_71')
local draw={}
for i=1,3 do
  local u=assert(slots['Uzi 1-'..i]);local n=tostring(i+100)
  assert(u.onboard_num==n and u.callsign[1]==3 and u.callsign[2]==1 and u.callsign[3]==i)
  assert(math.abs(u.heading-math.pi*1.5)<1e-8 and math.abs(u.heading+u.psi)<1e-8,
         'DKS saved heading mismatch '..u.name)
  local cartridge=u.DTC.Cartridges[1]
  assert(cartridge.default and cartridge.name=='UZI'..n and not draw[cartridge.name])
  draw[cartridge.name]=true
  assert(#u.Radio==2)
  for _,radio in ipairs(u.Radio) do
    for k,f in pairs({[1]=305,[2]=264,[3]=271,[4]=268,[5]=255,[6]=254,[7]=360.1,[8]=252,[9]=277.8,[16]=305,[20]=243}) do
      assert(radio.channels[k]==f and radio.modulations[k]==0,'radio mismatch '..u.name..' '..k)
    end
  end
  for j=4,7 do assert(u.payload.pylons[j].CLSID=='{BRU-32 GBU-38}') end
end
print('CHECK Crew numbers, deck headings, distinct native default cartridge references, both radio banks and four GBU-38s per jet')
for _,name in ipairs({'Plane Guard-1','Colt 1-1','Arco 1-1','Dodge 1-1','Kartal 1-1','South-1','South-2','Hill-2','Coast-1','Roosevelt','Cruiser','Stand 25','Stand 24'}) do
 local match=0
 for _,u in pairs(units) do if u.name==name then match=match+1 end end
 assert(match==1,'missing or duplicate script dependency '..name)
end
print('CHECK Script unit names resolve uniquely in archive')
local refs={}
setfenv(assert(loadfile('resources.lua')),refs)()
local assets={}
for path in io.lines('audio.txt') do assets[path]=true end
local start=m.trigrules[1]
assert(start.predicate=='triggerStart' and start.actions[1].predicate=='a_do_script_file')
assert(refs.mapResource[start.actions[1].file]=='Uzi.lua')
local count=0
local scope={mission={trig={actions={},conditions={}}},
  getValueResourceByKey=function(k) return refs.mapResource[k] end,
  a_do_script_file=function(name) assert(name=='Uzi.lua');count=count+1 end}
for _,kind in ipairs({'actions','conditions'}) do
  scope.mission.trig[kind][1]=setfenv(assert(loadstring(m.trig[kind][1])),scope)
end
setfenv(assert(loadstring(m.trig.funcStartup[1])),scope)()
assert(count==1)
for i=2,36 do
  local path='l10n/DEFAULT/'..refs.mapResource['ResKey_Action_'..i]
  assert(assets[path],'missing or duplicate resource '..path)
  assets[path]=nil
end
assert(not next(assets))
print('CHECK Mission startup trigger resolves Uzi.lua once and all 35 audio references resolve')
