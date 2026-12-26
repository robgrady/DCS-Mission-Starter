-- SimTeam ATC 1.5.0 | One Ford group, one crew on the radio for the flight.
local nm=1852
local units={'Ford 1-1','Ford 1-2','Ford 1-3','Ford 1-4'}
local runway={name='21R',x=-397988.8,z=-17462.4,course=.70058,length=3076,width=46,elevation=566}
local tx={x=-397550,y=605,z=-17710}
local function profile(c)
  c.unit,c.clients,c.groupId,c.menu=units[1],units,5,'Ford ATC'
  c.airbase,c.airbaseId,c.tx,c.power='Nellis',4,tx,100
  c.runway,c.calls=runway,assert(FordCalls,'Load FordCalls before NellisFord')
  return c
end
SimTeamATC.start(profile({
  baseFlag=4840,hold={x=-396856,z=-16642,radius=76},
  welcome='One request per flight. Monitor ATIS 11 / 270.100. ',
  instructions='ATIS 11 / 270.100    Flight 1 / 305.000    Taxi Foxtrot, Echo to 21R. One call per flight.',
}))
SimTeamRecovery.start(profile({
  baseFlag=4850,failFlag=4808,relayApproach=true,
  joins={{x=-298267,z=-5982,radius=6*nm},{x=-343758,z=-4972,radius=6*nm}},
  inbound={x=-1,z=0},serviceRadius=75*nm,
  radial={x=-355836,z=8152},visual={x=-361302,z=15549,radius=5*nm},
  final={min=3*nm,max=10*nm,lateral=.65*nm},exitSide=1,clearance=70,
  ramp={name='Fox Row F55-F58',stands={
    {x=-397559.28125,z=-17439.671875,radius=34},
    {x=-397615.3125,z=-17489.380859375,radius=34},
    {x=-397667.3125,z=-17531.376953125,radius=34},
    {x=-397716.375,z=-17577.1015625,radius=34}}},
  arrivalName='PLAZA ONE',visualName='CRAPS',holdSeconds=5,
}))
