local env={}
setfenv(assert(loadfile(arg[1])),env)()
local m=env.mission
local code
local E={a_do_script=function(s) code=s end}
setfenv(assert(loadstring(m.trig.actions[1])),E)()
assert(code==m.trigrules[1].actions[1].text and loadstring(code))
assert(m.trig.funcStartup[1] and m.trig.funcStartup[7])
print('PASS native trigger and runtime code identical, both startup actions registered')
assert(m.theatre=='Nevada' and m.start_time==28800)
assert(m.date.Year==1983 and m.date.Month==1 and m.date.Day==1)
local route=assert(io.open(arg[2],'wb'))
route:write(code)
route:close()
