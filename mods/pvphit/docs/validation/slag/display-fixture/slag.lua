WorldLoaded = function()
    local function view(y) Camera.Position = Map.CenterOfCell(CPos.New(24,y)) end
    view(21)
    Trigger.AfterDelay(100, function() print('SLAG CAPTURE: density-and-ash') end)
    Trigger.AfterDelay(225, function() view(50) end)
    Trigger.AfterDelay(275, function() print('SLAG CAPTURE: concrete-ownership') end)
    Trigger.AfterDelay(400, function() print('SLAG PASSED: suite complete') end)
end
