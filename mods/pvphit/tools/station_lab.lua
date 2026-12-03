-- Private fixture: real facility/scout actors retain their runtime rules.
local p, blue, station, scout, blueScout, timerStation
local phase, phaseTick, lastCash, lastBlueCash, lastPayTick, payments, born
local failed = false
local function check(ok, message)
    if failed then return end
    if not ok then failed=true; FatalError('STATION FAILED: '..message); return end
    print('STATION PASSED: '..message)
end
-- DateTime.Seconds takes whole seconds; fractional delays truncate to 0 ticks.
local function laterTicks(ticks, action)
    Trigger.AfterDelay(ticks,function() if not failed then action() end end)
end
local function later(seconds, action) laterTicks(DateTime.Seconds(seconds),action) end
local function capture(name) print('STATION CAPTURE: '..name) end
local function begin(name)
    phase=name; phaseTick=DateTime.GameTime
    lastCash=p.Cash; lastBlueCash=blue.Cash; lastPayTick=nil; payments=0
    print('STATION PHASE: '..name..' at tick '..phaseTick)
end

local function finish()
    phase='finishing'
    North.Health=45000; South.Health=45000
    check(North.Health==45000 and South.Health==45000,'damage state seeded without changing max health')
    later(2,function()
        capture('captured-damaged')
        -- Keep each state visible while the external runner observes its marker
        -- and captures the next rendered frame. Do not mutate on the marker tick.
        later(2,function()
            North.Health=North.MaxHealth; South.Health=South.MaxHealth
            later(2,function()
                capture('captured-restored')
                later(2,function()
                    local redCash,blueCash=p.Cash,blue.Cash
                    North.Kill(); South.Kill()
                    laterTicks(5,function() capture('destruction') end) -- 0.2 s at 25 ticks/s
                    later(7,function()
                        check(North.IsDead and South.IsDead,'both income stations can be destroyed')
                        check(p.Cash==redCash and blue.Cash==blueCash,'destroyed stations stop income')
                        if not failed then print('STATION PASSED: suite complete') end
                    end)
                end)
            end)
        end)
    end)
end

WorldLoaded=function()
    p=Player.GetPlayer('Tester'); blue=Player.GetPlayer('Blue')
    Camera.Position=Map.CenterOfCell(CPos.New(23,15))
    later(4,function() capture('ownership-intact-damaged') end)
    later(8,function()
        check(North.Owner==Player.GetPlayer('Neutral') and South.Owner==Player.GetPlayer('Neutral'),
              'both functional stations start neutral')
        check(p.Cash==5000,'neutral stations do not pay the player')
        Camera.Position=Map.CenterOfCell(CPos.New(23,35))
        timerStation=Actor.Create('fc.facility',true,{Owner=p,Location=CPos.New(22,34)})
        born=DateTime.GameTime
        begin('initial-income')
        check(timerStation.MaxHealth==150000,'facility keeps 150000 max health')
        capture('initial-income')
    end)
    later(145,function() check(phase=='finishing','suite reached final checks before timeout') end)
end

Tick=function()
    if failed or not phase or phase=='finishing' then return end
    local now=DateTime.GameTime
    if now-phaseTick>1250 then check(false,'phase timed out: '..phase); return end
    if phase=='initial-income' then
        if now-born==124 then check(p.Cash==lastCash,'initial delay has not paid early') end
        if p.Cash~=lastCash then
            check(p.Cash-lastCash==25,'initial station payment is exactly 25 credits')
            if lastPayTick then
                -- CashTrickler pre-decrements and pays when negative: configured
                -- Interval 125 produces a 126-tick cadence in this engine.
                check(now-lastPayTick==126,'configured 125-tick counter retains 126-tick payment cadence')
            else
                check(now-born>=125 and now-born<=127,'initial payment follows the configured delay and insertion tick')
                print('STATION INITIAL PAYMENT: '..(now-born)..' ticks after creation request')
            end
            lastCash=p.Cash; lastPayTick=now; payments=payments+1
            if payments==3 then
                timerStation.Destroy()
                scout=Actor.Create('fc.scout',true,{Owner=p,Location=CPos.New(16,35)})
                scout.Stance='HoldFire'
                begin('capturing-neutral')
                Trigger.AfterDelay(1,function()
                    check(scout.CanCapture(North),'Relay Scout can capture the neutral station')
                    scout.Capture(North)
                end)
            end
        end
    elseif phase=='capturing-neutral' and North.Owner==p then
        check(now-phaseTick>=125,'neutral capture retains the configured scout delay')
        check(not scout.IsDead and scout.IsInWorld,'capturing scout survives')
        begin('red-income')
        later(1,function() capture('red-captured') end)
    elseif phase=='red-income' then
        if p.Cash~=lastCash then
            check(p.Cash-lastCash==25,'captured station pays 25 credits to its owner')
            lastCash=p.Cash; payments=payments+1
            if payments==2 then
                blueScout=Actor.Create('fc.scout',true,{Owner=blue,Location=CPos.New(21,35)})
                blueScout.Stance='HoldFire'
                begin('recapturing')
                Trigger.AfterDelay(1,function()
                    check(blueScout.CanCapture(North),'opposing scout can recapture the station')
                    blueScout.Capture(North)
                end)
            end
        end
    elseif phase=='recapturing' and North.Owner==blue then
        check(now-phaseTick>=125,'recapture retains the configured scout delay')
        check(not blueScout.IsDead and not scout.IsDead,'both scouts survive recapture')
        begin('blue-income')
        later(1,function() capture('blue-recaptured') end)
    elseif phase=='blue-income' then
        if p.Cash~=lastCash then check(false,'former owner received income after recapture'); return end
        if blue.Cash~=lastBlueCash then
            check(blue.Cash-lastBlueCash==25,'recaptured station pays 25 credits to the new owner')
            lastBlueCash=blue.Cash; payments=payments+1
            if payments==2 then
                check(p.Cash==lastCash,'former owner receives no subsequent station income')
                begin('capturing-second')
                scout.Capture(South)
            end
        end
    elseif phase=='capturing-second' and South.Owner==p then
        check(not scout.IsDead and scout.IsInWorld,'same surviving scout captures the second station')
        begin('two-owners')
        later(1,function() capture('two-owners') end)
    elseif phase=='two-owners' then
        if p.Cash~=lastCash then
            check(p.Cash-lastCash==25,'second station pays its own owner 25 credits')
            lastCash=p.Cash; payments=payments+1
            if payments==2 then finish() end
        end
    end
end
