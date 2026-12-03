-- Camera/damage/capture staging only; live actors, terrain and resource rules.
local west
local function at(seconds, action) Trigger.AfterDelay(DateTime.Seconds(seconds), action) end
local function view(seconds, name, x, y, action)
    at(seconds, function()
        Camera.Position = Map.CenterOfCell(CPos.New(x,y))
        if action then action() end
    end)
    at(seconds+2, function() print('BATTLEFIELD CAPTURE: '..name) end)
end

WorldLoaded = function()
    west = {WestHq,WestGenerator,WestProcessor,WestFactory,WestGatewatch,WestTank}
    Camera.Position = Map.CenterOfCell(CPos.New(20,49))
    -- Named noncombatant review players prevent unsolicited engagements.
    -- Movement samples below use actual movement activities on live vehicles.
    view(0,'west-base-intact',20,49)
    view(8,'east-base-intact',79,49)
    view(16,'north-station-neutral',48,23)
    at(24,function() NorthScout.Capture(NorthFacility) end)
    view(30,'north-station-captured',48,23)
    view(38,'central-four-colors',49,47)
    view(46,'central-moving',49,47,function()
        Center0_0.Move(CPos.New(51,45)); Center1_0.Move(CPos.New(55,45))
        Center2_0.Move(CPos.New(59,45)); Center3_0.Move(CPos.New(63,45))
        Center0_1.Move(CPos.New(51,48)); Center1_1.Move(CPos.New(55,48))
        Center2_1.Move(CPos.New(59,48)); Center3_1.Move(CPos.New(63,48))
    end)
    view(56,'west-base-damaged',20,49,function()
        for _, actor in ipairs(west) do actor.Health = math.floor(actor.MaxHealth * .3) end
    end)
    view(64,'north-station-damaged',48,23,function()
        NorthFacility.Health = math.floor(NorthFacility.MaxHealth * .3)
    end)
    view(72,'south-station-neutral',49,74)
    at(80,function() SouthScout.Capture(SouthFacility) end)
    view(86,'south-station-captured',49,74)
    view(94,'west-base-restored',20,49,function()
        for _, actor in ipairs(west) do actor.Health = actor.MaxHealth end
    end)
    at(102,function()
        if NorthFacility.Owner ~= Player.GetPlayer('Tester') or SouthFacility.Owner ~= Player.GetPlayer('Blue') then
            FatalError('BATTLEFIELD FAILED: staged station captures incomplete'); return
        end
        if NorthScout.IsDead or SouthScout.IsDead then
            FatalError('BATTLEFIELD FAILED: capturing scouts did not survive'); return
        end
        for _, actor in ipairs(west) do
            if actor.IsDead or actor.Health ~= actor.MaxHealth then
                FatalError('BATTLEFIELD FAILED: restoration staging failed'); return
            end
        end
        print('BATTLEFIELD PASSED: stations captured, scouts survive, staged damage restored')
        print('BATTLEFIELD PASSED: review tour complete')
    end)
end
