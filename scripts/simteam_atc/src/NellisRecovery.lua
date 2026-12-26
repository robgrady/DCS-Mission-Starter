-- SimTeam ATC 1.1.0 / Nevada, Lancer, PLAZA ONE to 21R. Single player + AI.
-- x north, z east. Course points from runway center toward the arrival end.
local nm=1852
SimTeamRecovery.start({
  unit='Lancer 1-1-1',groupId=1,airbase='Nellis',airbaseId=4,menu='Lancer ATC',
  baseFlag=4820,failFlag=4808,tx={x=-397550,y=605,z=-17710},power=100,
  calls=LancerRecoveryCalls,captions=false,relayApproach=true,
  joins={{x=-298267,z=-5982,radius=6*nm},{x=-343758,z=-4972,radius=6*nm}},
  -- Forward track to NUGET and PLAZA. Ignore outbound overflight of either gate.
  inbound={x=-1,z=0},serviceRadius=75*nm,
  radial={x=-355836,z=8152},visual={x=-361302,z=15549,radius=5*nm},
  runway={name='21R',x=-397988.8,z=-17462.4,course=.70058,length=3076,width=46,elevation=566},
  final={min=3*nm,max=10*nm,lateral=.65*nm},
  exitSide=1,clearance=70,ramp={x=-397229,z=-17173,radius=34,name='Fox Row F01 / F03'},
  arrivalName='PLAZA ONE',visualName='CRAPS',holdSeconds=5,
})
