-- Append to autoqa.lua in memory and use the extracted controller.
do
  for _,hold in ipairs({8,33}) do
    local s=join(1)
    s:run(1200);launch(s,1)
    s:move("Uzi 1",{x=P[1].x,z=P[1].z-17*1852},7220,0,205)
    s:run(1260+hold)
    local ack=count(s,"202",1)
    count(s,"202H",0)
    local approach=s.t
    s:move("Uzi 1",{x=P[1].x,z=P[1].z-7*1852},7220,0,205)
    s:advance(28)
    local transfer=count(s,"202H",1)
    assert(transfer>approach and transfer<=approach+2 and transfer>=ack+C["202"].duration+15)
    local rc=count(s,"204",1)
    assert(rc>=transfer+C["202H"].duration+15)
    s:advance(20);count(s,"204H",0)
    s:move("Uzi 1",P[1],7420,0,200)
    s:advance(25)
    assert(count(s,"206",1)>=count(s,"204H",1)+C["204H"].duration+15)
    print("PASS delayed approach "..hold.." s moves the transfer to "..transfer.." s. No change until progress.")
  end
end
do
  local s=join(1)
  s:run(1200);launch(s,1)
  s:move("Uzi 1",{x=P[1].x,z=P[1].z-17*1852},7220,0,205);s:run(1268)
  count(s,"202",1);count(s,"202H",0)
  abort(s);s:move('Uzi 1',P[1],7620,0,-200);s:advance(110)
  for _,id in ipairs({"202H","204","204H","206"})do count(s,id,0) end
  for _,id in ipairs({"503","503H","505","505H"})do count(s,id,1) end
  print("PASS an abort cancels the pending transfer and keeps the recovery.")
end
