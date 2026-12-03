-- Functional fixture: live hauler, refinery and resource rules, no economy overrides.
local player, hauler, lastResources, deliveries, lastPayment, completed
local function capture(name) print('SLAG CAPTURE: '..name) end

WorldLoaded = function()
    player = Player.GetPlayer('Tester')
    Camera.Position = Map.CenterOfCell(CPos.New(23,21))
    lastResources = player.Resources
    deliveries = 0
    completed = false
    Trigger.AfterDelay(1, function()
        local units = player.GetActorsByType('fc.hauler')
        if #units ~= 1 then FatalError('SLAG FAILED: expected one free processor hauler'); return end
        hauler = units[1]
    end)
    Trigger.AfterDelay(25, function() capture('field-initial') end)
    Trigger.AfterDelay(250, function() capture('harvesting') end)
    Trigger.AfterDelay(750, function() capture('depletion-progress') end)
    Trigger.AfterDelay(2500, function()
        if not completed or deliveries ~= 3 or player.Resources ~= 1250 then
            FatalError('SLAG FAILED: expected three loads totaling 50 ore / 1250 credits'); return
        end
        print('SLAG PASSED: three deliveries; all 50 recalculated ore units paid at 25 credits each')
        capture('field-empty-final')
        Trigger.AfterDelay(100, function() print('SLAG PASSED: suite complete') end)
    end)
end

Tick = function()
    if not hauler then return end
    local now = DateTime.GameTime
    -- Every simulation tick: positions at subcell precision, cash and stored resources.
    -- The replay comparison includes the entire harvesting/unloading/pathing timeline.
    print('SLAG TRACE: '..now..'|'..tostring(hauler.CenterPosition)..'|'..
          tostring(hauler.Location)..'|'..player.Cash..'|'..player.Resources)
    if player.Resources ~= lastResources then
        if player.Resources - lastResources ~= 25 then
            FatalError('SLAG FAILED: delivery increment differs from 25 credits'); return
        end
        if not lastPayment or now - lastPayment > 50 then
            deliveries = deliveries + 1
            print('SLAG DELIVERY: '..deliveries..' at tick '..now)
            capture('delivery-'..deliveries)
        end
        lastPayment = now
        lastResources = player.Resources
        if player.Resources == 1250 and not completed then
            completed = true
            print('SLAG PASSED: all resource value delivered at tick '..now)
            Trigger.AfterDelay(100, function() capture('depleted-field') end)
        end
    end
end
