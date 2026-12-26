-- SimTeam ATC 1.5.0 | Optional coordination for groups sharing one field.
-- Airbase silence, runway use and AM frequencies are field-wide in DCS.
SimTeamField={}
local fields={}
function SimTeamField.forBase(c)
  if fields[c.airbase] then return fields[c.airbase] end
  local users,channels={},{}
  local original,reservation
  local f={}
  fields[c.airbase]=f
  -- A split flight still has one F10 menu. Its current phase owns the path.
  function f.serving(id)
    for _,group in pairs(users) do if group==id then return true end end
    return false
  end
  function f.join(owner,wasSilent,id)
    if not next(users) then original=wasSilent end
    users[owner]=id
  end
  function f.other(owner)
    for user in pairs(users) do if user~=owner then return true end end
    return false
  end
  function f.leave(owner)
    users[owner]=nil
    return not next(users),original
  end
  function f.canTransmit(owner,clip)
    local tx=channels[clip.mhz]
    return not tx or tx.owner==owner or timer.getTime()>=tx.finish
  end
  function f.transmit(owner,clip)
    if not f.canTransmit(owner,clip) then return false end
    channels[clip.mhz]={owner=owner,finish=timer.getTime()+clip.duration}
    return true
  end
  function f.stop(owner,clip)
    local tx=channels[clip.mhz]
    if tx and tx.owner==owner then channels[clip.mhz]=nil end
  end
  -- A reservation protects the gap between a spoken clearance and entry.
  -- It never replaces the physical search for aircraft on the strip.
  function f.reserved(owner)
    if reservation and timer.getTime()>=reservation.expires then reservation=nil end
    return reservation~=nil and reservation.owner~=owner
  end
  function f.reserve(owner,seconds)
    if f.reserved(owner) then return false end
    reservation={owner=owner,expires=timer.getTime()+seconds}
    return true
  end
  function f.release(owner)
    if reservation and reservation.owner==owner then reservation=nil end
  end
  -- A single Eagle controller owns CAP. All groups respect its release.
  function f.traffic(untilState)
    local q=f.preceding
    if not q or not trigger.misc or not trigger.misc.getUserFlag then return false end
    local function value(k) return tonumber(trigger.misc.getUserFlag(tostring(k))) or 0 end
    return value(q.ready)==1 and value(q.request)==1 and value(q.state)<(untilState or 3)
  end
  return f
end

-- Stick to the original client even if a lower-numbered slot joins later.
-- Only use occupied seats, never an inactive Client placeholder or AI.
function SimTeamField.client(units,preferred,eligible)
  local candidate
  for _,name in ipairs(units) do
    local u=Unit.getByName(name)
    if u and u:isExist() and u:getLife()>0 and (not u.isActive or u:isActive())
      and (not u.getPlayerName or u:getPlayerName()) then
      if u:getID()==preferred then return u end
      if not candidate and (not eligible or eligible(u)) then candidate=u end
    end
  end
  return candidate
end
