-- Nellis 21R profile. Load SimTeamATC.lua first. All distances are DCS metres.
SimTeamATC.start({
  unit='Lancer 1-1-1',groupId=1,menu='Lancer ATC',airbase='Nellis',airbaseId=4,
  tx={x=-397550,y=605,z=-17710},power=100,baseFlag=4810,captions=false,
  preceding={name='Eagle flight',state=4830,cancel=4831,request=4832,ready=4833,
             taxiWait=150,departureWait=300,
             units={'RF83 Eagle CAP-1','RF83 Eagle CAP-2'},
             -- Departure end of 21R on the ramp side, in runway-relative metres.
             towerGate={from=1100,to=1790,left=-330,right=-23},
             voiceFlag=4834,tuneTime=6,flightCueTime=5},
  instructions='ATIS 11 / 270.100    Flight 1 / 305.000    Taxi Foxtrot, Echo to 21R. See card 1.',
  runway={name='21R',x=-397988.8,z=-17462.4,course=0.70058,length=3076,width=46,elevation=566},
  hold={x=-396856,z=-16642,radius=76},
  calls={
    precedingTaxi={channel=3,mhz=275.8,duration=12.36,file='l10n/DEFAULT/EagleGround.ogg',text="EAGLE  |  Nellis Ground, Eagle One, two Eagles on Fox Row with Alpha, ready to taxi.\nGROUND  |  Eagle One, runway two one right, taxi via Foxtrot, Echo. Hold short of runway two one right.\nEAGLE  |  Foxtrot, Echo, hold short two one right, Eagle One."},
    precedingTower={channel=4,mhz=327,duration=8.54,file='l10n/DEFAULT/EagleTower.ogg',text="EAGLE  |  Nellis Tower, Eagle One, flight of two, ready for departure.\nTOWER  |  Eagle One, wind calm, runway two one right, cleared for takeoff.\nEAGLE  |  Two one right, cleared for takeoff, Eagle One."},
    delivery={channel=2,mhz=289.4,duration=17.63,file='l10n/DEFAULT/ATC_Delivery.ogg',text="LANCER  |  Nellis Clearance, Lancer One, two Phantoms at Fox Row with Alpha, request Flex departure.\nDELIVERY  |  Lancer One, Nellis Clearance, Flex departure approved. Cross Flex at or below four thousand, contact Ground two seven five point eight.\nLANCER  |  Flex at or below four thousand, Ground two seven five point eight, Lancer One."},
    startup={channel=3,mhz=275.8,duration=9.93,file='l10n/DEFAULT/ATC_Start.ogg',text="LANCER  |  Nellis Ground, Lancer One, two Phantoms at Fox Row, request start.\nGROUND  |  Lancer One, Nellis Ground, start approved. Let me know when you’re ready to taxi.\nLANCER  |  Start approved, Lancer One."},
    taxi={channel=3,mhz=275.8,duration=17.09,file='l10n/DEFAULT/ATC_Taxi.ogg',text="LANCER  |  Ground, Lancer One, two Phantoms at Fox Row with Alpha. Flex approved, ready to taxi.\nGROUND  |  Lancer One, runway two one right, taxi via Foxtrot, Echo. Hold short of runway two one right. Tower three two seven point zero when ready.\nLANCER  |  Foxtrot, Echo, hold short runway two one right, Tower when ready, Lancer One."},
    takeoff={channel=4,mhz=327,duration=12.55,file='l10n/DEFAULT/ATC_Tower.ogg',text="LANCER  |  Nellis Tower, Lancer One, flight of two holding short of two one right at Echo, ready for departure.\nTOWER  |  Lancer One, Nellis Tower, wind calm, runway two one right, cleared for takeoff.\nLANCER  |  Runway two one right, cleared for takeoff, Lancer One."},
    busy={channel=4,mhz=327,duration=12.44,file='l10n/DEFAULT/ATC_Hold.ogg',text="LANCER  |  Nellis Tower, Lancer One, flight of two holding short of two one right at Echo, ready for departure.\nTOWER  |  Lancer One, Nellis Tower, runway occupied. Hold short of runway two one right.\nLANCER  |  Holding short two one right, Lancer One."},
    interrupt={channel=4,mhz=327,duration=6.91,file='l10n/DEFAULT/ATC_Interrupt.ogg',text="TOWER  |  Lancer One, Nellis Tower, runway occupied. Hold short of runway two one right.\nLANCER  |  Holding short two one right, Lancer One."},
    traffic={channel=3,mhz=275.8,duration=9.19,file='l10n/DEFAULT/ATC_Hueys.ogg',text="SPRINGFIELD  |  Ground, Springfield One, two Hueys crossing the ramp northeastbound.\nGROUND  |  Springfield One, roger. Everybody on Fox Row, two Hueys passing overhead."},
  }
})
